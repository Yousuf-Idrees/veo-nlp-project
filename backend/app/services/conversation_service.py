"""Temporary context: the LAST capture only (OCR result, recent Q&A turns, last answer).

Memory only. A new capture replaces it; it expires after `ttl_s`. No images are kept.
One slot, because VEO is one wearer + one laptop.
"""

import threading
import time
from dataclasses import dataclass, field


@dataclass
class CaptureContext:
    frame_id: str
    lang: str  # OCR language: "en" | "ar"
    ocr_status: str  # "ok" | "no_text" | "low_quality"
    ocr_text: str
    created_at: float
    turns: list[tuple[str, str]] = field(default_factory=list)  # (request, answer)
    doc_type: str = "unknown"  # from VEO's document-type classifier
    last_answer: tuple[str, str, str] | None = None  # (answer_id, text, lang) for audio/repeat


class ConversationStore:
    def __init__(self, ttl_s: int, max_turns: int, clock=time.monotonic):
        self.ttl_s = ttl_s
        self.max_turns = max_turns
        self._clock = clock
        self._ctx: CaptureContext | None = None
        # Spoken system message not tied to a capture (e.g. "say 'read this' first").
        self._message: tuple[str, str, str, float] | None = None  # (id, text, lang, created_at)
        self._lock = threading.Lock()

    def set_capture(
        self, frame_id: str, lang: str, ocr_status: str, ocr_text: str, doc_type: str = "unknown"
    ) -> None:
        with self._lock:
            self._ctx = CaptureContext(
                frame_id, lang, ocr_status, ocr_text, self._clock(), doc_type=doc_type
            )

    def get(self) -> CaptureContext | None:
        with self._lock:
            if self._ctx and self._clock() - self._ctx.created_at > self.ttl_s:
                self._ctx = None
            return self._ctx

    def add_turn(self, frame_id: str, request: str, answer: str) -> None:
        with self._lock:
            if self._ctx and self._ctx.frame_id == frame_id:
                self._ctx.turns.append((request, answer))
                del self._ctx.turns[: -self.max_turns]

    def set_last_answer(self, frame_id: str, answer_id: str, text: str, lang: str) -> None:
        with self._lock:
            if self._ctx and self._ctx.frame_id == frame_id:
                self._ctx.last_answer = (answer_id, text, lang)

    def set_message(self, answer_id: str, text: str, lang: str) -> None:
        with self._lock:
            self._message = (answer_id, text, lang, self._clock())

    def get_answer(self, answer_id: str) -> tuple[str, str] | None:
        """(text, lang) if answer_id is the last answer of a live capture, or the last message."""
        ctx = self.get()
        if ctx and ctx.last_answer and ctx.last_answer[0] == answer_id:
            return ctx.last_answer[1], ctx.last_answer[2]
        with self._lock:
            m = self._message
        if m and m[0] == answer_id and self._clock() - m[3] <= self.ttl_s:
            return m[1], m[2]
        return None

    def clear(self) -> None:
        with self._lock:
            self._ctx = None
