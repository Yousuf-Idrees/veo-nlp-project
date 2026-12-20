"""Offline extractive question answering (pretrained, used as-is; no fine-tuning).

Model: a multilingual XLM-RoBERTa fine-tuned by deepset on SQuAD 2.0 (chosen on ARCD train,
see docs/nlp.md). It returns a SPAN of the OCR text, so it cannot invent words or numbers,
and it can say "not in the text" (SQuAD 2.0 no-answer). Used when the LLM is unavailable
(no key, quota, outage), so VEO still answers questions about what it read.
"""

import threading
from dataclasses import dataclass

MODEL_NAME = "deepset/xlm-roberta-large-squad2"  # chosen on ARCD train (dev); see docs/nlp.md
MIN_SCORE = 0.10  # below this: "not in the text" (ARCD dev: F1 flat up to 0.10, drops after)


@dataclass
class Span:
    text: str  # exact substring of the context ("" = no answer)
    score: float
    start: int
    end: int


class QaModel:
    def __init__(self, name: str = MODEL_NAME):
        from transformers import AutoModelForQuestionAnswering, AutoTokenizer

        self.name = name
        self.tok = AutoTokenizer.from_pretrained(name)
        self.model = AutoModelForQuestionAnswering.from_pretrained(name).eval()

    def __call__(self, question: str, context: str, max_answer_tokens: int = 30) -> Span:
        import torch

        enc = self.tok(question, context, truncation="only_second", max_length=512,
                       return_offsets_mapping=True, return_tensors="pt")
        offsets = enc.pop("offset_mapping")[0].tolist()
        seq_ids = enc.sequence_ids(0)
        with torch.no_grad():
            out = self.model(**enc)
        start = torch.softmax(out.start_logits[0], -1)
        end = torch.softmax(out.end_logits[0], -1)
        ctx_idx = [i for i, s in enumerate(seq_ids) if s == 1]
        null = float(start[0] * end[0])  # SQuAD 2.0 "no answer" ([CLS])
        best = (0.0, 0, 0)
        for i in ctx_idx:
            for j in ctx_idx:
                if j < i or j - i >= max_answer_tokens:
                    continue
                p = float(start[i] * end[j])
                if p > best[0]:
                    best = (p, i, j)
        p, i, j = best
        if p <= null:
            return Span("", p, 0, 0)
        a, b = offsets[i][0], offsets[j][1]
        return Span(context[a:b].strip(), p, a, b)


_models: dict[str, QaModel] = {}
_lock = threading.Lock()


def get_model(name: str = MODEL_NAME) -> QaModel:
    with _lock:
        if name not in _models:
            _models[name] = QaModel(name)
        return _models[name]


def answer(question: str, context: str, model: QaModel | None = None, min_score: float = MIN_SCORE) -> Span:
    span = (model or get_model())(question, context)
    if not span.text or span.score < min_score:
        return Span("", span.score, 0, 0)
    return span
