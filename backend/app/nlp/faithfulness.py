"""Hallucination check: is an AI answer supported by the OCR text it was based on?

Per answer sentence:
  1. Number check (exact): every digit run in the sentence must occur in the source.
  2. NLI (pretrained multilingual cross-encoder): P(source entails sentence).
     Cross-lingual works too (Arabic source, English translation).
An answer is "unsupported" if any sentence fails the number check or its entailment
probability is below ENTAIL_MIN (threshold chosen on faith_dev.jsonl; see docs/testing.md).
Disclaimer sentences ("not medical advice", "استشر الطبيب") are skipped: they aren't claims.
"""

import re
import threading
from dataclasses import dataclass, field

from app.nlp.textutil import ascii_digits

# Chosen on faith_dev.jsonl over multilingual-MiniLMv2-L6 (dev AUROC 1.000 vs 0.969;
# ~120 ms vs 5 ms per answer, negligible next to the LLM call). See docs/testing.md.
MODEL_NAME = "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"
ENTAIL_MIN = 0.5  # middle of the dev range (0.4-0.7) that had 0 misses and 0 false alarms

_DISCLAIMER = re.compile(
    r"not (?:medical|legal|financial|professional) advice|consult|check with|ask (?:a|your) "
    r"(?:doctor|pharmacist)|ليست? نصيحة|استشر|راجع الطبيب",
    re.I,
)
_SPLIT = re.compile(r"(?<=[.!?؟])\s+|\n+")
_NUM = re.compile(r"\d+")


@dataclass
class SentenceCheck:
    sentence: str
    entailment: float
    contradiction: float
    missing_numbers: list[str]
    supported: bool


@dataclass
class Faithfulness:
    supported: bool
    score: float  # lowest entailment probability over checked sentences (1.0 if none checked)
    sentences: list[SentenceCheck] = field(default_factory=list)
    model: str = MODEL_NAME


class NliModel:
    def __init__(self, name: str = MODEL_NAME):
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.name = name
        self.tok = AutoTokenizer.from_pretrained(name)
        self.model = AutoModelForSequenceClassification.from_pretrained(name).eval()
        labels = {v.lower(): int(k) for k, v in self.model.config.id2label.items()}
        self.i_ent, self.i_con = labels["entailment"], labels["contradiction"]

    def __call__(self, premise: str, hypotheses: list[str]) -> list[tuple[float, float]]:
        import torch

        enc = self.tok([premise] * len(hypotheses), hypotheses, truncation=True,
                       max_length=512, padding=True, return_tensors="pt")
        with torch.no_grad():
            probs = torch.softmax(self.model(**enc).logits, dim=-1)
        return [(float(p[self.i_ent]), float(p[self.i_con])) for p in probs]


_models: dict[str, NliModel] = {}
_lock = threading.Lock()


def get_model(name: str = MODEL_NAME) -> NliModel:
    with _lock:
        if name not in _models:
            _models[name] = NliModel(name)
        return _models[name]


def claim_sentences(answer: str) -> list[str]:
    parts = [p.strip() for p in _SPLIT.split(answer) if p.strip()]
    return [p for p in parts if not _DISCLAIMER.search(p)]


def check(source: str, answer: str, model: NliModel | None = None,
          entail_min: float = ENTAIL_MIN, use_nli: bool = True, use_numbers: bool = True) -> Faithfulness:
    sents = claim_sentences(answer)
    if not sents:
        return Faithfulness(True, 1.0)
    source_nums = set(_NUM.findall(ascii_digits(source)))
    scores = (model or get_model())(source, sents) if use_nli else [(1.0, 0.0)] * len(sents)
    checks = []
    for s, (ent, con) in zip(sents, scores):
        missing = [n for n in _NUM.findall(ascii_digits(s)) if n not in source_nums] if use_numbers else []
        ok = not missing and ent >= entail_min
        checks.append(SentenceCheck(s, round(ent, 3), round(con, 3), missing, ok))
    return Faithfulness(
        supported=all(c.supported for c in checks),
        score=round(min(c.entailment for c in checks), 3),
        sentences=checks,
        model=(model.name if model else MODEL_NAME) if use_nli else "numbers-only",
    )
