"""Text-to-speech, English + Arabic. Output: PCM WAV.

Engines, per language:
- "edge": Microsoft neural voice via edge-tts (e.g. en-US-AvaNeural, Egyptian
  ar-EG-SalmaNeural). Online, unofficial, free, no key; the text is sent to Microsoft.
- Piper (offline, .onnx files in TTS_VOICE_DIR, see README). Always the fallback: if the
  online voice fails or is slower than the timeout, Piper speaks, so VEO works offline.
Both give mono int16 PCM; we resample (soxr) to what the device needs.
Nothing is written to disk. The most recent WAV is kept in memory so "repeat" replays
the exact same audio (Piper's output varies slightly between runs).
"""

import io
import logging
import re
import subprocess
import tempfile
import threading
import wave
from pathlib import Path

import numpy as np
import soxr

log = logging.getLogger(__name__)

SAMPLE_RATES = (16000, 22050, 44100, 48000)

# Calmer + 15% slower than Piper defaults. Measured with scripts/eval_tts-style
# Whisper round trips on number-heavy EN/AR phrases (n=16): mean CER 0.092 -> 0.074,
# worst 0.217 -> 0.136. Values for SynthesisConfig(noise_scale, noise_w_scale, length_scale).
SYNTH = {"noise_scale": 0.3, "noise_w_scale": 0.4, "length_scale": 1.15}
CHANNELS = (1, 2)


class TtsUnavailable(Exception):
    """Voice files missing or failed to load."""


def speech_text(text: str, lang: str = "en") -> str:
    """Adjust text for listening only (the displayed answer is unchanged).
    Digits are never altered or interpreted. Fixes verified with Piper's phonemizer."""
    text = re.sub(r"(?<=\d)/(?=\d)", ", ", text)  # 20/01/2027 -> "20, 01, 2027", not "slash"
    if lang == "ar":
        # The Arabic voice silently DROPS these, changing the meaning:
        text = re.sub(r"(?<=\d)٫(?=\d)", ".", text)  # ١٢٫٥ was spoken "twelve five"
        text = re.sub(r"\s*[%٪]", " بالمئة", text)  # ٢٠٪ was spoken "twenty"
        # "ب30": a letter stuck to a number was read as one garbled word.
        text = re.sub(r"(?<=[ء-ي])(?=[0-9٠-٩])|(?<=[0-9٠-٩])(?=[ء-ي])", " ", text)  # letters only, not ٠-٩
        # English currency after a number ("30 pounds", OCR "30 pands") was read as noise
        # by the Arabic voice: say جنيه. Digits themselves are untouched.
        text = re.sub(r"(?<=[0-9٠-٩])\s*(?:pounds?|p[ao]nds?|EGP|L\.?E\.?)\b", " جنيه", text,
                      flags=re.IGNORECASE)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    out = []
    for i, ln in enumerate(lines):
        # A line break becomes a pause unless the line already ends with punctuation.
        if i < len(lines) - 1 and ln[-1] not in ".!?,:;،؛؟":
            ln += "،" if re.search("[؀-ۿ]", ln) else ","
        out.append(ln)
    return " ".join(out)


class TtsService:
    def __init__(self, voice_dir: Path, voices: dict[str, str], max_chars: int,
                 online: dict[str, str] | None = None, online_timeout_s: float = 5.0):
        self.voice_dir = Path(voice_dir).expanduser()
        self.voices = voices  # lang -> Piper voice, e.g. "en" -> "en_US-lessac-medium"
        self.online = online or {}  # lang -> edge voice, e.g. "ar" -> "ar-EG-SalmaNeural"
        self.online_timeout_s = online_timeout_s
        self.max_chars = max_chars
        self.last_engine = ""  # which engine produced the latest audio (for logs / eval)
        self._loaded: dict[str, object] = {}
        self._lock = threading.Lock()
        self._last: tuple[tuple, bytes] | None = None  # (key, wav) of the latest render

    def _voice(self, lang: str):
        if lang not in self._loaded:
            name = self.voices.get(lang)
            path = self.voice_dir / f"{name}.onnx"
            if not name or not path.exists() or not path.with_suffix(".onnx.json").exists():
                raise TtsUnavailable(f"voice for '{lang}' not found at {path}")
            from piper import PiperVoice  # heavy import, only when TTS is used

            self._loaded[lang] = PiperVoice.load(str(path))
        return self._loaded[lang]

    def synthesize(self, text: str, lang: str) -> tuple[np.ndarray, int]:
        """Return (mono int16 samples, sample_rate) at the voice's native rate."""
        text = text.strip()
        if not text:
            raise ValueError("empty text")
        if len(text) > self.max_chars:
            raise ValueError(f"text longer than {self.max_chars} chars")
        spoken = speech_text(text, lang)
        online = self.online.get(lang)
        if online:
            try:
                pcm, rate = edge_speak(spoken, online, self.online_timeout_s)
                self.last_engine = f"edge:{online}"
                return pcm, rate
            except Exception as e:  # any failure (no internet, timeout, service change) -> Piper
                log.warning("online voice %s failed (%s: %s); using offline Piper",
                            online, type(e).__name__, e)
        from piper.config import SynthesisConfig

        with self._lock:  # Piper voices are not thread-safe
            voice = self._voice(lang)
            chunks = list(voice.synthesize(spoken, syn_config=SynthesisConfig(**SYNTH)))
        if not chunks:
            raise TtsUnavailable("voice produced no audio")
        rate = chunks[0].sample_rate
        pcm = np.concatenate([c.audio_int16_array.reshape(-1) for c in chunks])
        self.last_engine = f"piper:{self.voices.get(lang)}"
        return pcm, rate

    def wav(self, text: str, lang: str, sample_rate: int = 16000, channels: int = 1) -> bytes:
        if sample_rate not in SAMPLE_RATES or channels not in CHANNELS:
            raise ValueError("unsupported sample_rate/channels")
        key = (text, lang, sample_rate, channels)
        last = self._last
        if last and last[0] == key:
            return last[1]
        pcm, rate = self.synthesize(text, lang)
        data = to_wav(pcm, rate, sample_rate, channels)
        self._last = (key, data)
        return data


def edge_speak(text: str, voice: str, timeout_s: float = 5.0) -> tuple[np.ndarray, int]:
    """Microsoft Edge neural voice. Free, no key, needs internet; the text is sent to
    Microsoft. The download must finish within timeout_s, else TtsUnavailable. Runs in its
    own thread with its own event loop, so it works inside or outside asyncio. Returns mono
    int16 PCM like Piper; the MP3 lives only in a temp folder that is deleted right away."""
    import asyncio

    import edge_tts

    with tempfile.TemporaryDirectory() as d:
        mp3 = f"{d}/a.mp3"
        err: list[Exception] = []

        def run():
            try:
                asyncio.run(asyncio.wait_for(edge_tts.Communicate(text, voice).save(mp3), timeout_s))
            except BaseException as e:  # network errors, timeouts, service changes
                err.append(e)

        t = threading.Thread(target=run, daemon=True)
        t.start()
        t.join(timeout_s + 0.5)
        if t.is_alive() or err:
            why = type(err[0]).__name__ if err else "timeout"
            raise TtsUnavailable(f"online voice '{voice}' failed: {why}")
        return mp3_to_pcm(mp3, d)


def mp3_to_pcm(mp3: str, workdir: str, rate: int = 24000) -> tuple[np.ndarray, int]:
    """MP3 -> mono int16 PCM. macOS afconvert, else ffmpeg. Raises TtsUnavailable."""
    wav_path = f"{workdir}/a.wav"
    cmds = (["afconvert", "-f", "WAVE", "-d", f"LEI16@{rate}", "-c", "1", mp3, wav_path],
            ["ffmpeg", "-loglevel", "error", "-y", "-i", mp3, "-ac", "1", "-ar", str(rate),
             "-c:a", "pcm_s16le", wav_path])
    for cmd in cmds:
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=30)
            with wave.open(wav_path) as w:
                pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
                got = w.getframerate()
        except (OSError, subprocess.SubprocessError, wave.Error, EOFError):
            continue  # tool missing or failed: try the next one
        if not len(pcm):
            raise TtsUnavailable("online voice returned no audio")
        return pcm, got
    raise TtsUnavailable("cannot convert MP3: need afconvert (macOS) or ffmpeg")


def to_wav(pcm: np.ndarray, src_rate: int, dst_rate: int, channels: int) -> bytes:
    """Mono int16 -> 16-bit PCM WAV at dst_rate with 1 or 2 (duplicated) channels."""
    if src_rate != dst_rate:
        pcm = soxr.resample(pcm, src_rate, dst_rate)  # int16 in -> int16 out
    pcm = pcm.astype(np.int16)
    if channels == 2:
        pcm = np.repeat(pcm, 2)  # interleave L,R
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(dst_rate)
        w.writeframes(pcm.astype("<i2").tobytes())
    return buf.getvalue()
