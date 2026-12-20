"""VEO's own translator (Milestone 2, model M5): English -> Egyptian Arabic.

MarianMT opus-mt-en-ar fine-tuned by the team on the Egyptian parallel corpus
(milestone2/marian_arz_100). Runs offline. Decoding = the E8 setting chosen on dev:
beam 4 + no_repeat_ngram_size 3.

translate() returns None when the result is not safe to speak (see below); the caller then
uses the general AI translator. The answer's `source` always says which one spoke.
"""

import re
import threading
import unicodedata
from pathlib import Path

from app.nlp.textutil import ascii_digits

TAG = ">>arz<< "  # the tag used in training
_INVISIBLE = re.compile("[​-‏‪-‮⁦-⁩﻿]")
_NUM = re.compile(r"\d+")
# Medicine and clock times: the model made dangerous mistakes here ("Take one tablet twice daily"
# -> "take a board again every day"; "9 AM" lost its AM), so it must not speak them.
_UNSAFE = re.compile(r"\b(tablets?|pills?|capsules?|dos(e|es|age)|mg|ml|mcg|syrup|medicines?|drugs?|"
                     r"doctor|pharmacist|allerg\w*|poison\w*|daily|twice|overdose)\b|\d\s*(am|pm)\b|\d:\d",
                     re.IGNORECASE)
_ARABIC = re.compile("[ء-ي]")


def clean_unicode(text: str) -> str:  # Milestone 1, step 1
    text = unicodedata.normalize("NFKC", text)
    text = _INVISIBLE.sub("", text)
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"')):
        text = text.replace(a, b)
    return re.sub(r"\s+", " ", text).strip()


def prepare(line: str) -> str:
    """Signs are often ALL CAPS; the training text is normal sentences."""
    line = clean_unicode(line)
    return line.capitalize() if line.isupper() else line


def same_numbers(src: str, out: str) -> bool:
    return sorted(_NUM.findall(ascii_digits(src))) == sorted(_NUM.findall(ascii_digits(out)))


class Translator:
    name = "VEO M5 (MarianMT fine-tuned on Egyptian Arabic)"

    def __init__(self, source):
        # `source` is either a local model directory or a Hugging Face repo id.
        p = Path(str(source)).expanduser()
        self.local = p.exists()
        self.source = p if self.local else str(source)
        self._lock = threading.Lock()
        self._m = None

    def _load(self):
        if self._m is None:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

            self._m = (AutoTokenizer.from_pretrained(self.source, local_files_only=self.local),
                       AutoModelForSeq2SeqLM.from_pretrained(self.source, local_files_only=self.local).eval())
        return self._m

    def raw(self, lines: list[str]) -> list[str]:
        import torch

        with self._lock, torch.no_grad():
            tok, model = self._load()
            b = tok([TAG + prepare(x) for x in lines], return_tensors="pt", padding=True,
                    truncation=True, max_length=128)
            g = model.generate(**b, num_beams=4, max_new_tokens=128, no_repeat_ngram_size=3)
            return tok.batch_decode(g, skip_special_tokens=True)

    def translate(self, text: str) -> str | None:
        """Egyptian translation, line by line; None if the text is medical or has clock
        times, a number changed, or a line did not come out as Arabic."""
        lines = [ln for ln in text.splitlines() if ln.strip()]
        if not lines or len(lines) > 30 or _UNSAFE.search(text):
            return None
        out = self.raw(lines)
        for src, o in zip(lines, out):
            if not same_numbers(src, o):
                return None
            if re.search("[A-Za-z]", src) and not _ARABIC.search(o):
                return None
        return "\n".join(out)
