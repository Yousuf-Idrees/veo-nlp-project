"""Command understanding (intent detection) for EN / AR / Arabizi utterances.

Intents:
  capture    take a NEW picture ("read this", "what's this", "اقرأ ده")
  read       read the LAST picture again in full ("read it again", "اقرأها كلها")
  explain | summarize | translate   act on the last picture
  question   a question about the last picture ("how much is the milk")
  repeat     replay the last answer
  stop       stop speaking
  out_of_scope  not something VEO does ("set an alarm", "what's the weather")

Out-of-scope examples are REAL voice-assistant requests from Amazon MASSIVE 1.1
(CC-BY-4.0, en-US + ar-SA), sampled by scripts/make_massive_data.py.

Model: TF-IDF word 1-2 grams + char 2-5 grams -> logistic regression, trained on
app/nlp/data/intent_train.tsv. Below CONFIDENCE_MIN, VEO asks instead of guessing.
"""

import re
import threading
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline, make_union

from app.nlp.textutil import load_tsv, normalize

INTENTS = (
    "capture", "read", "explain", "summarize", "translate", "question", "repeat", "stop",
    "out_of_scope",
)
CONFIDENCE_MIN = 0.40  # see docs/testing.md (accuracy vs. coverage)
# Say "out of scope" only when confident; otherwise fall back to the best VEO intent.
# Chosen on DEV sets (intent_dev.tsv + MASSIVE dev): 0 real commands wrongly rejected.
OOS_MIN = 0.80
OOS_TRAIN_PER_LANG = 500  # of the 1000/lang in oos_train.tsv (chosen on dev)
FOLLOW_UPS = {"read", "explain", "summarize", "translate", "question"}


def build_model(rows: list[tuple[str, str]]) -> Pipeline:
    features = make_union(
        TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"(?u)\b\w+\b"),
        TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True),
    )
    model = make_pipeline(
        features, LogisticRegression(C=10, max_iter=3000, class_weight="balanced", random_state=0)
    )
    model.fit([normalize(t) for _, t in rows], [lab for lab, _ in rows])
    return model


def training_rows() -> list[tuple[str, str]]:
    oos = load_tsv("oos_train.tsv")  # 1000 en rows, then 1000 ar rows
    n = OOS_TRAIN_PER_LANG
    return load_tsv("intent_train.tsv") + oos[:n] + oos[1000 : 1000 + n]


_model: Pipeline | None = None
_lock = threading.Lock()


def _get_model() -> Pipeline:
    global _model
    with _lock:
        if _model is None:
            _model = build_model(training_rows())
        return _model


@dataclass
class IntentResult:
    intent: str  # one of INTENTS, or "unclear"
    confidence: float
    top: list[tuple[str, float]]  # top-3 (intent, prob) for transparency


def classify(text: str, model: Pipeline | None = None) -> IntentResult:
    model = model or _get_model()
    probs = dict(zip(model.classes_, model.predict_proba([normalize(text)])[0]))
    ranked = sorted(probs.items(), key=lambda kv: -kv[1])
    top = [(str(k), round(float(v), 3)) for k, v in ranked[:3]]
    p_oos = probs.pop("out_of_scope", 0.0)
    if p_oos >= OOS_MIN:
        return IntentResult("out_of_scope", round(float(p_oos), 3), top)
    best = max(probs, key=probs.get)
    p = probs[best]
    if p < CONFIDENCE_MIN:
        return IntentResult("unclear", round(float(p), 3), top)
    return IntentResult(str(best), round(float(p), 3), top)


# --- Keyword baseline (for comparison in evaluation only) ---
_RULES = [
    ("stop", r"\b(stop|enough|quiet|shut|cancel|pause|bas|kefaya|khalas|osket)\b|كفاي|اسكت|توقف|خلاص|وقف|بس$"),
    ("repeat", r"\b(repeat|again|pardon|3eed)\b|كرر|عيد|تاني|اعد"),
    ("translate", r"\b(translat|arabic|english|targem|3araby|engleezy)|ترجم|بالعربي|بالانجليزي"),
    ("summarize", r"\b(summar|gist|short|brief|tldr|lakhas|kholasa)|لخص|ملخص|باختصار|الخلاصه"),
    ("explain", r"\b(explain|mean|understand|eshra7|ma3na|fahem)|اشرح|معنا|فاهم|يعني"),
    ("read", r"\b(all|whole|entire|full|rest|kollaha|kollo)\b|كلها|كله|الباقي|بالكامل"),
    ("capture", r"\b(this|da|di|picture|scan|snap|look)\b|ده|دي|هذا|هذه|صور|شوف"),
]


def baseline(text: str) -> str:
    t = normalize(text)
    for label, pattern in _RULES:
        if re.search(pattern, t):
            return label
    return "question"  # anything else is treated as a question
