"""Builds Milestone2_Notebook.ipynb from the cells below (run: python build_notebook.py).

Keeping the notebook as plain Python strings makes it easy to review and re-generate.
The notebook itself contains the complete implementation (no imports from this repo).
"""

import json
import sys
from pathlib import Path

import nbformat as nbf

HERE = Path(__file__).parent
ANNOT = HERE / "error_annotations.json"  # manual error-analysis labels (filled after the first run)

cells = []


def md(s):
    cells.append(nbf.v4.new_markdown_cell(s.strip("\n")))


def code(s):
    cells.append(nbf.v4.new_code_cell(s.strip("\n")))


# ======================================================================================
md(r"""
# VEO — Milestone 2: Model Development, Experimental Evaluation, and Error Analysis
**NLP Course Project** · Team: Yousuf Idrees (23-101077) · Hany Yasser (23-101107) · Marawan Khaled (23-101296)

**Task (from Milestone 1):** machine translation **English → Egyptian Arabic** for VEO, smart glasses that read text aloud for blind users.

**How to run:** Google Colab → `Runtime → Change runtime type → T4 GPU` → `Runtime → Run all`.
The fine-tuning step needs a GPU (≈10–20 min on a T4). Translations are cached in `m2_outputs/`, so a re-run is fast.
""")

md(r"""
## 0. Recap of Milestone 1 (what this milestone builds on)
| | |
|---|---|
| **Dataset** | *Egyptian Arabic – English Parallel Corpus* (`IbrahimAmin/arz-en-parallel-corpus`, MIT), 26,851 sentence pairs |
| **After our M1 cleaning** | 24,714 train · 1,695 test pairs (bad pairs, duplicates and test→train leakage removed) |
| **RQ1** | Does a model trained on **Egyptian** data translate English → Egyptian better than a **general** English → Arabic model? |
| **RQ2** | The data is mostly conversation. How well do the models translate the **short written text VEO reads** (signs, labels, menus)? |

**Milestone 2 plan**
- **5 models:** 1 baseline, 1 classic statistical model, 3 Transformer models (2 ready-made, 1 fine-tuned by us).
- **7 experiments**, every model scored on **the same test set**.
- **Error analysis** of 25 failure cases.
""")

# ---------------------------------------------------------------- setup
md("## 1. Setup")
code(r"""
!pip -q install datasets sacrebleu sentencepiece
""")
code(r"""
import json, math, os, random, re, time, unicodedata, warnings, logging
from collections import Counter, defaultdict
from pathlib import Path
warnings.filterwarnings("ignore")
logging.getLogger("transformers").setLevel(logging.ERROR)
logging.getLogger("huggingface_hub").setLevel(logging.ERROR)
logging.getLogger("sacrebleu").setLevel(logging.ERROR)  # silences a harmless tokenisation notice for raw-text BLEU (E3)

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import sacrebleu
import torch
from datasets import load_dataset
from sklearn.feature_extraction.text import TfidfVectorizer
from transformers import (AutoModel, AutoModelForSeq2SeqLM, AutoTokenizer,
                          get_linear_schedule_with_warmup)
from transformers.utils import logging as hf_logging
hf_logging.set_verbosity_error(); hf_logging.disable_progress_bar()

SEED = 42
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
DEVICE = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
OUT = Path("m2_outputs"); OUT.mkdir(exist_ok=True)
pd.set_option("display.max_colwidth", 90)
plt.rcParams["figure.dpi"] = 110
print("device:", DEVICE, "| torch", torch.__version__)
""")

# ---------------------------------------------------------------- M1 pipeline
md(r"""
## 2. Data and preprocessing (unchanged from Milestone 1)
The cleaning code below is **copied unchanged from our Milestone 1 notebook**, so both milestones use exactly the same data.
""")
code(r"""
DIACRITICS = re.compile("[ؗ-ًؚ-ْٰ]")
INVISIBLE  = re.compile("[​-‏‪-‮⁦-⁩﻿]")
AR_DIGITS  = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
TOKEN      = re.compile("[ء-ٰٟ-ۓ]+|[A-Za-z]+(?:'[A-Za-z]+)?|\\d+(?:[.,:]\\d+)*|[^\\w\\s]")

def clean_unicode(text):                                    # step 1
    text = unicodedata.normalize("NFKC", str(text))
    text = INVISIBLE.sub("", text).replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", text).strip()

def remove_tatweel(text):                                   # step 2
    return text.replace("ـ", "")

def normalize_spelling(text, taa=False):                    # step 3
    text = re.sub("[أإآٱ]", "ا", text).replace("ى", "ي")
    return text.replace("ة", "ه") if taa else text

def normalize_digits(text):                                 # step 4
    return text.translate(AR_DIGITS)

def tokenize(text):                                         # step 5
    return TOKEN.findall(text)

def preprocess_en(text):
    return " ".join(tokenize(clean_unicode(text)))

def preprocess_ar(text, remove_diacritics=False, taa=False):
    text = clean_unicode(text)
    if remove_diacritics:
        text = DIACRITICS.sub("", text)
    text = normalize_digits(normalize_spelling(remove_tatweel(text), taa))
    return " ".join(tokenize(text))

def is_bad_pair(en_text, ar_text, max_ratio=3, min_words=5):   # step 6
    if not en_text or not ar_text:                     return "empty"
    if not re.search("[ء-ي]", ar_text):      return "no Arabic in Arabic side"
    if re.search("[ء-ي]", en_text):          return "Arabic in English side"
    e, a = len(en_text.split()), len(ar_text.split())
    if max(e, a) >= min_words and not (1 / max_ratio <= (a + 1) / (e + 1) <= max_ratio):
        return "length mismatch"
    return None

def preprocess_dataset(d):                                  # steps 1–7
    d = d.copy()
    d["en_clean"] = d["en"].fillna("").map(preprocess_en)
    d["arz_clean"] = d["arz"].fillna("").map(preprocess_ar)
    d["problem"] = [is_bad_pair(e, a) for e, a in zip(d["en_clean"], d["arz_clean"])]
    report = d["problem"].value_counts()
    d = d[d["problem"].isna()].drop_duplicates(["en_clean", "arz_clean"])             # step 7
    train_en = set(d.loc[d.split == "train", "en_clean"])
    leaked = (d.split == "test") & d["en_clean"].isin(train_en)
    report["test sentence already in train"] = leaked.sum()
    return d[~leaked].reset_index(drop=True)[["en", "arz", "en_clean", "arz_clean", "split"]], report
""")
code(r"""
data = load_dataset("IbrahimAmin/arz-en-parallel-corpus")
df = pd.concat([data[s].to_pandas().assign(split=s) for s in data], ignore_index=True)[["en", "arz", "split"]]
clean, report = preprocess_dataset(df)
print(f"raw pairs: {len(df):,} -> after M1 cleaning: {len(clean):,}")
print(clean.split.value_counts().to_dict())
assert (clean.split == "train").sum() == 24714 and (clean.split == "test").sum() == 1695, "must match Milestone 1"
""")

md(r"""
### 2.1 Train / dev / test split, and a leakage check
- **Test** = the official test split after M1 cleaning (1,695 pairs). It is used **only for final scores**, and is the **same for every model**.
- **Dev** = 1,000 pairs taken out of training. Used for **all tuning decisions** (hyper-parameters, best epoch, representation).

**A leakage problem we found and fixed.** Our first dev set was a random sample of the training data, but **86/1,000 dev English sentences also appeared in train**, because the corpus repeats short conversational lines. Dev scores were therefore too optimistic. Dev is now drawn only from English sentences that occur **exactly once**, so dev ∩ train = 0 (checked below).
""")
code(r"""
train_all = clean[clean.split == "train"]
once = train_all.en_clean.map(train_all.en_clean.value_counts()) == 1
dev = train_all[once].sample(1000, random_state=SEED)
train = train_all.drop(dev.index).reset_index(drop=True)
dev = dev.reset_index(drop=True)
test = clean[clean.split == "test"].reset_index(drop=True)
tr_en = set(train.en_clean)
print(f"train {len(train):,} | dev {len(dev):,} | test {len(test):,}")
print("dev English also in train :", dev.en_clean.isin(tr_en).sum())
print("test English also in train:", test.en_clean.isin(tr_en).sum())
""")
md(r"""
**Near-duplicates.** Exact repeats are gone, but conversation contains many *almost identical* lines (*"No! No!"*, *"Good evening, doctor."*). We measure how close each dev/test sentence is to its most similar training sentence. Dev and test have the **same** profile, so dev is representative of test. This also explains why a simple retrieval baseline scores reasonably on this corpus.
""")
code(r"""
_v = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4)).fit(train.en_clean)
_X = _v.transform(train.en_clean)
rows = []
for name, d in (("dev", dev), ("test", test)):
    s = (_v.transform(d.en_clean) @ _X.T).max(axis=1).toarray().ravel()
    rows.append({"split": name, "near-identical (>=0.95)": f"{(s >= .95).mean():.1%}",
                 "similar (>=0.80)": f"{(s >= .8).mean():.1%}", "median similarity": round(float(np.median(s)), 2)})
pd.DataFrame(rows)
""")

# ---------------------------------------------------------------- metrics
md(r"""
## 3. Evaluation metrics (and why we chose them)
| Metric | What it measures | Why it suits English → Egyptian Arabic |
|---|---|---|
| **chrF++** (main metric) | Overlap of **character** n-grams (+ word bigrams) with the reference | Arabic packs prefixes and suffixes into one word (*ماتلمسش*, *وبتاعه*). A small spelling or prefix difference wrongly counts as a full word mismatch in BLEU, while chrF++ gives partial credit. chrF correlates better with human judgement for morphologically rich languages. |
| **BLEU** | Overlap of **word** n-grams (1–4) | The standard translation metric, reported so results are comparable with the literature. Harsh on Arabic for the reason above. |
| **Egyptian % / MSA %** | Share of output sentences that contain at least one typical **Egyptian** word (*مش، ده، عايز، فين…*) or typical **Standard Arabic (MSA)** word (*ليس، هذا، يريد، أين…*) | BLEU/chrF only measure closeness to one reference. RQ1 is about **dialect**, so we also measure directly whether the output *sounds Egyptian*. |

- Hypotheses **and** references go through the **same M1 normalisation** (أ/إ/آ → ا, ى → ي, Arabic digits → 0-9, tokenisation) before scoring. A different spelling of the same word is therefore not counted as an error (tested in Experiment 3).
- Scores are computed with **sacreBLEU** (standard implementation) at **corpus level**.
""")
code(r"""
EGY = {"مش","ده","دي","دول","كده","ازاي","ليه","فين","امتي","عايز","عايزه","عاوز","عاوزه","دلوقتي","اوي",
       "خالص","بتاع","بتاعت","بتاعه","بتاعي","ايه","احنا","انتو","اللي","برضه","زي","علشان","عشان","لسه",
       "يلا","كمان","بقي","تاني","حاجه","حاجة","مفيش","اهو","كويس"}
MSA = {"ليس","ليست","هذا","هذه","ذلك","تلك","هؤلاء","كيف","لماذا","اين","متي","يريد","اريد","تريد",
       "الذي","التي","الذين","الان","جدا","سوف","لن","لم","لكي","ماذا","لدي","لديك","لديه","هناك",
       "ايضا","فقط","انه","انها","يجب","حسنا"}

def norm_ar(t):
    return preprocess_ar(t)

def score(hyps, refs, normalize=True):
    if normalize:
        hyps, refs = [norm_ar(h) for h in hyps], [norm_ar(r) for r in refs]
        bleu = sacrebleu.corpus_bleu(hyps, [refs], tokenize="none", force=True)
    else:
        bleu = sacrebleu.corpus_bleu(hyps, [refs])
    chrf = sacrebleu.corpus_chrf(hyps, [refs], word_order=2)          # chrF++
    return {"BLEU": round(bleu.score, 2), "chrF++": round(chrf.score, 2)}

def sent_chrf(h, r):
    return sacrebleu.sentence_chrf(norm_ar(h), [norm_ar(r)], word_order=2).score

def dialect_rates(texts):
    egy = msa = 0
    for t in texts:
        w = set(norm_ar(t).split())
        egy += bool(w & EGY); msa += bool(w & MSA)
    n = max(len(texts), 1)
    return {"Egyptian %": round(100 * egy / n, 1), "MSA %": round(100 * msa / n, 1)}

print("Reference translations (test):", dialect_rates(test.arz.tolist()))
""")

# ---------------------------------------------------------------- models
md(r"""
## 4. Models
| # | Model | Type | Trained on our Egyptian data? |
|---|---|---|---|
| M1 | **Translation memory** (TF-IDF retrieval) | **Baseline** | yes (it *stores* it) |
| M2 | **IBM Model 1** word-alignment translation | Classic statistical MT | yes (EM training) |
| M3 | **MarianMT** `opus-mt-en-ar` (ready-made) | Transformer, **general** English → Arabic | no |
| M4 | **NLLB-200** distilled 600M, target = Egyptian (`arz_Arab`) | Large multilingual Transformer | no (zero-shot) |
| M5 | **MarianMT fine-tuned** on our Egyptian pairs | Transformer, **trained by us** | **yes** |

**Why these five.**
- **M1 and M2** are cheap and transparent baselines.
- **M3 is the "general model"** in RQ1.
- **M4** tests whether a big multilingual model already knows Egyptian.
- **M5** is the direct answer to RQ1: same architecture as M3, but trained on Egyptian data.

Every choice below is tuned on **dev** only.
""")

md(r"""
### M1 — Translation memory (baseline)
**Idea:** for a new English sentence, find the **most similar English sentence in the training data** (cosine similarity of TF-IDF vectors) and return **its** Egyptian translation. There is no translation "generation": it can only reuse known sentences.
**Why:** the simplest data-driven baseline. It shows how much you get from the Egyptian data alone.
**Config:** TF-IDF, sublinear tf. The representation (word vs character n-grams vs sentence embeddings) is compared in Experiment 4 and chosen on dev.
""")
code(r"""
class TranslationMemory:
    def __init__(self, analyzer="word", ngram_range=(1, 2)):
        self.vec = TfidfVectorizer(analyzer=analyzer, ngram_range=ngram_range, sublinear_tf=True,
                                   lowercase=True, token_pattern=r"(?u)\b\w+\b|[^\w\s]")
    def fit(self, en, arz):
        self.X = self.vec.fit_transform(en); self.targets = list(arz); return self
    def translate(self, en, batch=512):
        out = []
        for i in range(0, len(en), batch):
            best = np.asarray((self.vec.transform(en[i:i+batch]) @ self.X.T).argmax(axis=1)).ravel()
            out += [self.targets[j] for j in best]
        return out

class EmbeddingMemory(TranslationMemory):
    # same idea, but similarity between pretrained sentence embeddings (semantic match)
    def __init__(self, name="sentence-transformers/all-MiniLM-L6-v2"):
        self.tok = AutoTokenizer.from_pretrained(name); self.model = AutoModel.from_pretrained(name).to(DEVICE).eval()
    def _embed(self, texts, batch=256):
        vecs = []
        for i in range(0, len(texts), batch):
            b = self.tok(list(texts[i:i+batch]), padding=True, truncation=True, max_length=64, return_tensors="pt").to(DEVICE)
            with torch.no_grad(): h = self.model(**b).last_hidden_state
            m = b["attention_mask"].unsqueeze(-1)
            vecs.append(torch.nn.functional.normalize((h * m).sum(1) / m.sum(1), dim=-1).cpu().numpy())
        return np.vstack(vecs)
    def fit(self, en, arz):
        self.X = self._embed(list(en)); self.targets = list(arz); return self
    def translate(self, en, batch=512):
        Q = self._embed(list(en)); out = []
        for i in range(0, len(Q), batch):
            out += [self.targets[j] for j in (Q[i:i+batch] @ self.X.T).argmax(axis=1)]
        return out
""")

md(r"""
### M2 — IBM Model 1 (classic statistical translation)
**Idea:** learn a **word translation table** *t(arabic word | english word)* from the sentence pairs with the **Expectation-Maximisation (EM)** algorithm. No dictionary is given: EM discovers which words tend to appear together. We then translate **word by word**: each English word becomes its most likely Arabic word, numbers and punctuation are copied, and weak or unknown words are dropped.
**Why:** this is the historical foundation of statistical MT. It shows what pure word-level statistics can do with **no word re-ordering and no context**.
**Config:** a `<NULL>` source word, 10 EM iterations, and a minimum translation probability `min_prob` (tuned on dev).
""")
code(r"""
class IBMModel1:
    def __init__(self, iterations=10, min_prob=0.05):
        self.iterations, self.min_prob = iterations, min_prob
    def fit(self, en, arz):
        pairs = [([w.lower() for w in tokenize(e)] + ["<NULL>"], norm_ar(a).split()) for e, a in zip(en, arz)]
        t = defaultdict(lambda: 1e-3)
        for _ in range(self.iterations):                      # EM
            count, total = defaultdict(float), defaultdict(float)
            for es, fs in pairs:
                for f in fs:
                    z = sum(t[(f, e)] for e in es)            # E-step: soft alignment
                    for e in es:
                        c = t[(f, e)] / z; count[(f, e)] += c; total[e] += c
            t = defaultdict(float, {(f, e): c / total[e] for (f, e), c in count.items()})   # M-step
        self.table = {}
        for (f, e), p in t.items():
            if e != "<NULL>" and p > self.table.get(e, ("", 0.0))[1]:
                self.table[e] = (f, p)
        return self
    def translate_one(self, s):
        out = []
        for w in tokenize(clean_unicode(s)):
            if re.fullmatch(r"[\d.,:]+|[^\w\s]", w): out.append(w)
            elif w.lower() in self.table and self.table[w.lower()][1] >= self.min_prob: out.append(self.table[w.lower()][0])
        return " ".join(out)
    def translate(self, en):
        return [self.translate_one(s) for s in en]
""")

md(r"""
### M3 and M4 — ready-made Transformer translators (no training)
- **M3 MarianMT `opus-mt-en-ar`** (≈76M parameters): an encoder–decoder Transformer trained by the OPUS-MT project on public English–Arabic data, which is mostly **Standard Arabic**. Its vocabulary has an Egyptian tag `>>arz<<`, but it was trained with almost no Egyptian data.
- **M4 NLLB-200 distilled** (≈615M parameters, Meta): one model for 200 languages. It **does list Egyptian Arabic (`arz_Arab`)** as an output language, so it can be asked for Egyptian directly. That makes it a strong zero-shot competitor.
- **Decoding:** beam search, 4 beams, at most 128 new tokens (beam size is studied in Experiment 6).
""")
code(r"""
MARIAN = "Helsinki-NLP/opus-mt-en-ar"
NLLB = "facebook/nllb-200-distilled-600M"

def generate(model, tok, texts, prefix="", beams=4, batch=32, forced_bos=None, **gen_kw):
    model.eval(); out = []
    for i in range(0, len(texts), batch):
        b = tok([prefix + clean_unicode(t) for t in texts[i:i+batch]], return_tensors="pt",
                padding=True, truncation=True, max_length=128).to(DEVICE)
        kw = dict(gen_kw, **({"forced_bos_token_id": forced_bos} if forced_bos is not None else {}))
        with torch.no_grad():
            g = model.generate(**b, num_beams=beams, max_new_tokens=128, **kw)
        out += tok.batch_decode(g, skip_special_tokens=True)
        if DEVICE == "mps" and (i // batch) % 20 == 0:
            torch.mps.empty_cache()
    return out

def cached(name, fn):
    # translations are saved to disk so the notebook can be re-run quickly
    f = OUT / f"{name}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    t0 = time.time(); res = fn(); secs = time.time() - t0
    f.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    (OUT / f"{name}.time").write_text(f"{secs:.1f}")
    return res

def secs(name):
    f = OUT / f"{name}.time"
    return float(f.read_text()) if f.exists() else float("nan")

_models = {}
def load(name):
    if name not in _models:
        tok = AutoTokenizer.from_pretrained(name, **({"src_lang": "eng_Latn"} if "nllb" in name else {}))
        _models[name] = (AutoModelForSeq2SeqLM.from_pretrained(name).to(DEVICE).eval(), tok)
    return _models[name]

def marian(texts, prefix=">>ara<< ", beams=4):
    m, t = load(MARIAN); return generate(m, t, texts, prefix=prefix, beams=beams)

def nllb(texts, lang="arz_Arab", beams=4):
    m, t = load(NLLB); return generate(m, t, texts, beams=beams, batch=16, forced_bos=t.convert_tokens_to_ids(lang))
""")

md(r"""
### M5 — MarianMT fine-tuned on Egyptian Arabic (trained by us)
**Idea:** start from M3, which already knows English → Standard Arabic, and **continue training it on our 23,714 English → Egyptian pairs**. This is *transfer learning*: the model keeps its general translation ability and learns Egyptian words and grammar (*مش*, *ده*, *عايز*, the *ب-* present tense…).
**Why:** it answers RQ1 directly. M3 vs M5 is the **same model**, with and without Egyptian training data.

| Setting | Value |
|---|---|
| Optimiser | AdamW (weight decay 0.01) |
| Learning rate | 5e-5, linear decay, 5% warm-up |
| Batch size | 32 (2 × 16 with gradient accumulation, to fit a 16 GB laptop GPU) |
| Epochs | max 3, keep the epoch with the best **dev** chrF++ |
| Max length | 128 tokens (padded to a multiple of 32) |
| Gradient clipping | 1.0 |
| Seed | 42 |

- Source sentences get the Egyptian tag `>>arz<<`.
- Targets are cleaned Egyptian text (Unicode cleaning, tatweel removed, natural spelling kept).
""")
code(r"""
TAG = ">>arz<< "

def finetune(train_df, dev_df, out_dir, epochs=3, lr=5e-5, batch=32, micro=16, frac=1.0, seed=SEED):
    out_dir = Path(out_dir)
    if (out_dir / "history.json").exists():                       # already trained -> load
        return json.loads((out_dir / "history.json").read_text())
    random.seed(seed); torch.manual_seed(seed)
    tok = AutoTokenizer.from_pretrained(MARIAN)
    model = AutoModelForSeq2SeqLM.from_pretrained(MARIAN).to(DEVICE)
    data = train_df.sample(frac=frac, random_state=seed) if frac < 1 else train_df
    src = [TAG + clean_unicode(t) for t in data.en]
    tgt = [remove_tatweel(clean_unicode(t)) for t in data.arz]
    idx = list(range(len(src))); steps = epochs * math.ceil(len(idx) / batch)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    sched = get_linear_schedule_with_warmup(opt, int(0.05 * steps), steps)
    history, best = [], -1.0
    for ep in range(1, epochs + 1):
        model.train(); random.shuffle(idx); t0, tot = time.time(), 0.0
        for k in range(0, len(idx), batch):
            j = idx[k:k+batch]
            for h in range(0, len(j), micro):          # gradient accumulation: same maths, less GPU memory
                jj = j[h:h+micro]
                b = tok([src[i] for i in jj], text_target=[tgt[i] for i in jj], return_tensors="pt",
                        padding=True, truncation=True, max_length=128, pad_to_multiple_of=32).to(DEVICE)
                b["labels"][b["labels"] == tok.pad_token_id] = -100
                loss = model(**b).loss * len(jj) / len(j); loss.backward(); tot += loss.item()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step(); opt.zero_grad()
            if DEVICE == "mps" and (k // batch) % 50 == 0:
                torch.mps.empty_cache()   # Apple-GPU cache grows with varying lengths; clearing keeps it < 6 GB
        hyp = generate(model, tok, dev_df.en.tolist(), prefix=TAG)
        s = score(hyp, dev_df.arz.tolist())
        rec = {"epoch": ep, "train_loss": round(tot / math.ceil(len(idx) / batch), 4),
               "minutes": round((time.time() - t0) / 60, 1), "dev_BLEU": s["BLEU"], "dev_chrF++": s["chrF++"]}
        history.append(rec); print(rec)
        if s["chrF++"] > best:                                     # model selection on DEV only
            best = s["chrF++"]; model.save_pretrained(out_dir); tok.save_pretrained(out_dir)
    (out_dir / "history.json").write_text(json.dumps(history))
    return history

def finetuned(texts, path="marian_arz_100", beams=4, **gen_kw):
    m, t = load(path); return generate(m, t, texts, prefix=TAG, beams=beams, **gen_kw)
""")

# ---------------------------------------------------------------- tuning on dev
md(r"""
### 4.1 Tuning on dev (before touching the test set)
""")
code(r"""
rows = []
for name, kw in [("word 1-2 grams", dict(analyzer="word", ngram_range=(1, 2))),
                 ("char 2-4 grams", dict(analyzer="char_wb", ngram_range=(2, 4)))]:
    hyp = TranslationMemory(**kw).fit(train.en_clean, train.arz).translate(dev.en_clean.tolist())
    rows.append({"model": "M1 translation memory", "setting": name, **score(hyp, dev.arz.tolist())})
ibm = IBMModel1(iterations=10).fit(train.en.tolist(), train.arz.tolist())
for mp in (0.02, 0.05, 0.1, 0.2):
    ibm.min_prob = mp
    rows.append({"model": "M2 IBM Model 1", "setting": f"min_prob={mp}", **score(ibm.translate(dev.en.tolist()), dev.arz.tolist())})
dev_tuning = pd.DataFrame(rows); dev_tuning
""")
code(r"""
best_tm = dev_tuning[dev_tuning.model.str.startswith("M1")].sort_values("chrF++").iloc[-1]
best_ibm = dev_tuning[dev_tuning.model.str.startswith("M2")].sort_values("chrF++").iloc[-1]
TM_KW = dict(analyzer="word", ngram_range=(1, 2)) if best_tm.setting.startswith("word") else dict(analyzer="char_wb", ngram_range=(2, 4))
ibm.min_prob = float(best_ibm.setting.split("=")[1])
print("chosen on dev -> M1:", best_tm.setting, "| M2:", best_ibm.setting)
tm = TranslationMemory(**TM_KW).fit(train.en_clean, train.arz)
""")
code(r"""
history = finetune(train, dev, "marian_arz_100")
pd.DataFrame(history)
""")

# ---------------------------------------------------------------- experiments
md(r"""
## 5. Experiments
| # | Experiment | Factor investigated |
|---|---|---|
| E1 | Main model comparison | model performance comparison |
| E2 | Egyptian vs Standard Arabic output (**RQ1**) | target language variety |
| E3 | Effect of our M1 preprocessing on evaluation | preprocessing technique |
| E4 | Text representation for retrieval | word vs character n-grams vs embeddings |
| E5 | Amount of training data | training data size |
| E6 | Training epochs and beam size | hyper-parameter tuning |
| E7 | Signs, labels and menus (**RQ2**) | domain shift |
| E8 | Fixing repetition loops found in the error analysis (Section 7.1) | decoding constraint |
""")

md(r"""
### E1 — Main model comparison
- **Objective:** find the best English → Egyptian translator.
- **Setup:** all 5 models on the **same 1,695 test sentences**, with settings chosen on dev; we measure quality, dialect and speed.
""")
code(r"""
test_en, test_ref = test.en.tolist(), test.arz.tolist()
outputs = {
    "M1 Translation memory": cached("test_M1", lambda: tm.translate(test.en_clean.tolist())),
    "M2 IBM Model 1":        cached("test_M2", lambda: ibm.translate(test_en)),
    "M3 MarianMT (general)": cached("test_M3", lambda: marian(test_en)),
    "M4 NLLB-200 (Egyptian)":cached("test_M4", lambda: nllb(test_en, "arz_Arab")),
    "M5 MarianMT fine-tuned":cached("test_M5", lambda: finetuned(test_en)),
}
keys = {"M1 Translation memory": "test_M1", "M2 IBM Model 1": "test_M2", "M3 MarianMT (general)": "test_M3",
        "M4 NLLB-200 (Egyptian)": "test_M4", "M5 MarianMT fine-tuned": "test_M5"}
e1 = pd.DataFrame([{"model": k, **score(v, test_ref), **dialect_rates(v),
                    "sec / 100 sent.": round(100 * secs(keys[k]) / len(test_en), 1)} for k, v in outputs.items()])
e1 = pd.concat([e1, pd.DataFrame([{"model": "(human reference)", **dialect_rates(test_ref)}])], ignore_index=True)
e1
""")
code(r"""
fig, ax = plt.subplots(1, 2, figsize=(12, 4))
m = e1.dropna(subset=["chrF++"])
ax[0].barh(m.model, m["chrF++"], color="#4C72B0"); ax[0].set(title="Fig 1a — chrF++ on test (higher = better)", xlabel="chrF++")
ax[1].barh(m.model, m["BLEU"], color="#DD8452"); ax[1].set(title="Fig 1b — BLEU on test", xlabel="BLEU")
for a in ax: a.invert_yaxis()
plt.tight_layout(); plt.savefig(OUT / "fig1_models.png", bbox_inches="tight"); plt.show()
""")
code(r"""
# Statistical check: paired bootstrap resampling of the test set (1,000 resamples), best model vs each other model
def bootstrap_win_rate(a, b, refs, n=1000, seed=SEED):
    rng = np.random.default_rng(seed); A, B, R = [norm_ar(x) for x in a], [norm_ar(x) for x in b], [norm_ar(x) for x in refs]
    wins = 0
    for _ in range(n):
        i = rng.integers(0, len(R), len(R))
        sa = sacrebleu.corpus_chrf([A[k] for k in i], [[R[k] for k in i]], word_order=2).score
        sb = sacrebleu.corpus_chrf([B[k] for k in i], [[R[k] for k in i]], word_order=2).score
        wins += sa > sb
    return wins / n
best_name = e1.dropna(subset=["chrF++"]).sort_values("chrF++").iloc[-1].model
print("best model on test (chrF++):", best_name)
for k, v in outputs.items():
    if k != best_name:
        print(f"  {best_name} beats {k} in {bootstrap_win_rate(outputs[best_name], v, test_ref):.1%} of 1,000 bootstrap resamples")
""")

md(r"""
### E2 — Egyptian or Standard Arabic? (RQ1)
- **Objective:** does training on Egyptian data, or asking for Egyptian, change *which kind of Arabic* the model writes, and does that improve the score?
- **Setup:** on the same test set we compare:
  - NLLB told to write **Standard Arabic** (`arb_Arab`) vs **Egyptian** (`arz_Arab`);
  - MarianMT **before** fine-tuning (with its Egyptian tag `>>arz<<`) vs **after**.
""")
code(r"""
e2_out = {
    "NLLB -> Standard Arabic (arb_Arab)": cached("test_M4_arb", lambda: nllb(test_en, "arb_Arab")),
    "NLLB -> Egyptian (arz_Arab)":        outputs["M4 NLLB-200 (Egyptian)"],
    "MarianMT base, tag >>ara<<":         outputs["M3 MarianMT (general)"],
    "MarianMT base, tag >>arz<<":         cached("test_M3_arz", lambda: marian(test_en, prefix=">>arz<< ")),
    "MarianMT fine-tuned on Egyptian":    outputs["M5 MarianMT fine-tuned"],
}
e2 = pd.DataFrame([{"system": k, **score(v, test_ref), **dialect_rates(v)} for k, v in e2_out.items()])
e2.loc[len(e2)] = {"system": "(human reference)", **dialect_rates(test_ref)}
e2
""")
code(r"""
d = e2.set_index("system")[["Egyptian %", "MSA %"]]
ax = d.plot(kind="barh", figsize=(9, 4), color=["#55A868", "#C44E52"])
ax.set(title="Fig 2 — Does the output sound Egyptian or Standard Arabic?", xlabel="% of sentences with a marker word")
ax.invert_yaxis(); plt.tight_layout(); plt.savefig(OUT / "fig2_dialect.png", bbox_inches="tight"); plt.show()
""")

md(r"""
### E3 — Effect of our Milestone 1 preprocessing on evaluation
- **Objective:** M1 added spelling normalisation (أ/إ/آ → ا, ى → ي, digits). Does it change the scores, and is it fair?
- **Setup:** score every model's test output **with** vs **without** M1 normalisation, using the same outputs.
""")
code(r"""
e3 = pd.DataFrame([{"model": k,
                    **{f"{m} raw": s for m, s in score(v, test_ref, normalize=False).items()},
                    **{f"{m} M1-normalised": s for m, s in score(v, test_ref, normalize=True).items()}}
                   for k, v in outputs.items()])
e3["chrF++ gain"] = (e3["chrF++ M1-normalised"] - e3["chrF++ raw"]).round(2)
e3
""")

md(r"""
### E4 — Text representation for the retrieval baseline (M1)
- **Objective:** which representation finds the most useful "similar sentence": word n-grams, character n-grams, or **semantic sentence embeddings** (a pretrained Transformer encoder, MiniLM)?
- **Setup:** the same translation-memory method with 3 representations, on dev and test.
""")
code(r"""
reps = {"TF-IDF word 1-2 grams": lambda: TranslationMemory("word", (1, 2)),
        "TF-IDF char 2-4 grams": lambda: TranslationMemory("char_wb", (2, 4)),
        "Sentence embeddings (MiniLM)": lambda: EmbeddingMemory()}
rows = []
for name, make in reps.items():
    mdl = make().fit(train.en_clean.tolist() if "TF-IDF" in name else train.en.tolist(), train.arz.tolist())
    col = "en_clean" if "TF-IDF" in name else "en"
    d_out = mdl.translate(dev[col].tolist())
    t_out = cached(f"test_E4_{name[:12].replace(' ', '_')}", lambda: mdl.translate(test[col].tolist()))
    rows.append({"representation": name, **{f"dev {k}": v for k, v in score(d_out, dev.arz.tolist()).items()},
                 **{f"test {k}": v for k, v in score(t_out, test_ref).items()}})
e4 = pd.DataFrame(rows); e4
""")

md(r"""
### E5 — How much training data is needed?
- **Objective:** how quality grows with the amount of Egyptian training data, for different model types.
- **Setup:**
  - M1 and M2 retrained on 10%, 25%, 50% and 100% of train.
  - M5 fine-tuned on 25% and 100% (0% = the base model M3).
  - Everything is scored on the same test set.
""")
code(r"""
rows = []
for frac in (0.1, 0.25, 0.5, 1.0):
    sub = train.sample(frac=frac, random_state=SEED) if frac < 1 else train
    tm_f = TranslationMemory(**TM_KW).fit(sub.en_clean, sub.arz)
    rows.append({"model": "M1 Translation memory", "train %": int(frac * 100), **score(tm_f.translate(test.en_clean.tolist()), test_ref)})
    ibm_f = IBMModel1(iterations=10, min_prob=ibm.min_prob).fit(sub.en.tolist(), sub.arz.tolist())
    rows.append({"model": "M2 IBM Model 1", "train %": int(frac * 100), **score(ibm_f.translate(test_en), test_ref)})
rows.append({"model": "M5 MarianMT fine-tuned", "train %": 0, **score(outputs["M3 MarianMT (general)"], test_ref)})
history_25 = finetune(train, dev, "marian_arz_25", frac=0.25)
rows.append({"model": "M5 MarianMT fine-tuned", "train %": 25,
             **score(cached("test_M5_25", lambda: finetuned(test_en, path="marian_arz_25")), test_ref)})
rows.append({"model": "M5 MarianMT fine-tuned", "train %": 100, **score(outputs["M5 MarianMT fine-tuned"], test_ref)})
e5 = pd.DataFrame(rows); e5
""")
code(r"""
fig, ax = plt.subplots(figsize=(7, 4))
for name, g in e5.groupby("model"):
    ax.plot(g["train %"], g["chrF++"], marker="o", label=name)
ax.set(title="Fig 3 — chrF++ vs amount of Egyptian training data", xlabel="% of training data used", ylabel="chrF++ (test)")
ax.legend(); ax.grid(alpha=.3); plt.tight_layout(); plt.savefig(OUT / "fig3_data_size.png", bbox_inches="tight"); plt.show()
""")

md(r"""
### E6 — Hyper-parameters: training epochs and beam size
- **Objective:** how many fine-tuning epochs are useful, and does a wider beam search help?
- **Setup:**
  - Dev chrF++ after each epoch (from training).
  - Beam 1 (greedy) vs 4 vs 8 for M5, measured on dev.
""")
code(r"""
h = pd.DataFrame(history)
fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
ax[0].plot(h.epoch, h.train_loss, marker="o"); ax[0].set(title="Fig 4a — training loss", xlabel="epoch")
ax[1].plot(h.epoch, h["dev_chrF++"], marker="o", color="#55A868"); ax[1].set(title="Fig 4b — dev chrF++", xlabel="epoch")
plt.tight_layout(); plt.savefig(OUT / "fig4_epochs.png", bbox_inches="tight"); plt.show()
rows = []
for beams in (1, 4, 8):
    t0 = time.time(); out = cached(f"dev_M5_beam{beams}", lambda: finetuned(dev.en.tolist(), beams=beams))
    rows.append({"beam size": beams, **score(out, dev.arz.tolist()), "sec / 100 sent.": round(100 * secs(f"dev_M5_beam{beams}") / len(dev), 1)})
e6 = pd.DataFrame(rows); e6
""")

md(r"""
### E7 — Signs, labels and menus (RQ2: domain shift)
- **Objective:** the training data is conversation (films, chats), but VEO reads **short written text**. How well does each model handle it?
- **Setup:** 40 VEO-style English texts (signs, menus, medicine, labels, notices) with Egyptian reference translations, written by the team (`veo_signs_test.tsv`). All models are scored on them, and compared with the conversation test set.
""")
code(r"""
signs = pd.read_csv("veo_signs_test.tsv", sep="\t")
s_en, s_ref = signs.en.tolist(), signs.arz.tolist()
s_out = {
    "M1 Translation memory": tm.translate([preprocess_en(x) for x in s_en]),
    "M2 IBM Model 1": ibm.translate(s_en),
    "M3 MarianMT (general)": marian(s_en),
    "M4 NLLB-200 (Egyptian)": nllb(s_en, "arz_Arab"),
    "M5 MarianMT fine-tuned": finetuned(s_en),
}
e7 = pd.DataFrame([{"model": k, "chrF++ conversation (test)": score(outputs[k], test_ref)["chrF++"],
                    "chrF++ signs/labels": score(v, s_ref)["chrF++"], **dialect_rates(v)} for k, v in s_out.items()])
e7["change"] = (e7["chrF++ signs/labels"] - e7["chrF++ conversation (test)"]).round(2)
e7
""")
code(r"""
ax = e7.set_index("model")[["chrF++ conversation (test)", "chrF++ signs/labels"]].plot(kind="barh", figsize=(9, 4))
ax.set(title="Fig 5 — Conversation vs signs/labels (RQ2)", xlabel="chrF++"); ax.invert_yaxis()
plt.tight_layout(); plt.savefig(OUT / "fig5_domain.png", bbox_inches="tight"); plt.show()
sample = signs.assign(**{k.split()[0]: v for k, v in s_out.items()})[["category", "en", "arz", "M3", "M4", "M5"]]
sample.head(12)
""")

# ---------------------------------------------------------------- comparative analysis
md(r"""
## 6. Comparative analysis
One table with all models on the **same test set**, plus the signs/labels set (RQ2).
""")
code(r"""
summary = e1.dropna(subset=["chrF++"]).merge(e7[["model", "chrF++ signs/labels"]], on="model")
summary = summary.sort_values("chrF++", ascending=False).reset_index(drop=True)
summary.index = summary.index + 1
summary
""")
md("COMPARATIVE_DISCUSSION_PLACEHOLDER")

# ---------------------------------------------------------------- error analysis
md(r"""
## 7. Error analysis
**Which outputs we analyse.** We take the **best model's** test outputs and pick the **25 sentences with the lowest sentence-level chrF++** among sentences with at least 4 English words (very short replies are ambiguous by nature). For each one we show the expected and actual output, and assign a category and a likely cause by reading it manually.
""")
code(r"""
best_out = outputs[best_name]
cand = pd.DataFrame({"en": test_en, "reference": test_ref, "output": best_out})
cand["n_words"] = cand.en.str.split().str.len()
cand["chrF++"] = [round(sent_chrf(h, r), 1) for h, r in zip(cand.output, cand.reference)]
errors = cand[cand.n_words >= 4].sort_values(["chrF++", "en"]).head(25).reset_index()
errors[["index", "en", "reference", "output", "chrF++"]]
""")
code(r"""
ANNOTATIONS = ANNOTATIONS_PLACEHOLDER
ea = errors.copy()
ea["category"] = ea["index"].map(lambda i: ANNOTATIONS.get(str(i), ["?", "?"])[0])
ea["likely cause"] = ea["index"].map(lambda i: ANNOTATIONS.get(str(i), ["?", "?"])[1])
ea[["index", "en", "reference", "output", "category", "likely cause"]]
""")
code(r"""
freq = ea.category.value_counts()
ax = freq.plot(kind="barh", figsize=(8, 4), color="#8172B2"); ax.invert_yaxis()
ax.set(title="Fig 6 — Error categories in 25 analysed failures", xlabel="number of cases")
plt.tight_layout(); plt.savefig(OUT / "fig6_errors.png", bbox_inches="tight"); plt.show()
freq.rename("cases").to_frame()
""")
md(r"""
**Automatic error signals over the whole test set** (best model, all 1,695 sentences). Manual analysis covers 25 cases. These simple automatic checks show how common some patterns are across the full test set:
""")
code(r"""
def has_digits(s): return bool(re.search(r"\d", normalize_digits(s)))
auto = pd.DataFrame({
    "signal": ["output uses Standard-Arabic words but reference is Egyptian",
               "reference contains English words (code-switching) missing from output",
               "number in reference missing from output",
               "output much shorter than reference (< 50% words)",
               "output much longer than reference (> 200% words)"],
    "sentences": [
        sum(bool(set(norm_ar(o).split()) & MSA) and bool(set(norm_ar(r).split()) & EGY) for o, r in zip(best_out, test_ref)),
        sum(bool(re.search("[A-Za-z]", r)) and not re.search("[A-Za-z]", o) for o, r in zip(best_out, test_ref)),
        sum(has_digits(r) and not set(re.findall(r"\d+", normalize_digits(r))) <= set(re.findall(r"\d+", normalize_digits(o))) for o, r in zip(best_out, test_ref)),
        sum(len(o.split()) < 0.5 * len(r.split()) for o, r in zip(best_out, test_ref)),
        sum(len(o.split()) > 2.0 * max(len(r.split()), 1) for o, r in zip(best_out, test_ref)),
    ]})
auto["% of test"] = (100 * auto.sentences / len(test_ref)).round(1)
auto
""")

md(r"""
### 7.1 E8 — Testing a fix for the worst error type: repetition loops
- **Objective:** the manual analysis showed that the worst failures of M5 are **repetition loops** (the decoder repeats one word, e.g. *لا، لا، لا…*, until the length limit). Can a decoding constraint remove them without hurting normal sentences?
- **Setup:** M5 with three decoding settings: no constraint (as in E1); `repetition_penalty=1.2` (makes already-used tokens less likely); `no_repeat_ngram_size=3` (forbids repeating any 3-token sequence). The setting is **chosen on dev**, then measured **once** on test. A *loop* is counted when an output has ≥ 6 words and one word makes up more than half of them (at least 5 times).
""")
code(r"""
def is_loop(s):
    w = re.findall(r"\w+", s)
    if len(w) < 6: return False
    c = Counter(w).most_common(1)[0][1]
    return c >= 5 and c / len(w) > 0.5

fixes = {"no constraint (E1 setting)": {}, "repetition_penalty=1.2": {"repetition_penalty": 1.2},
         "no_repeat_ngram_size=3": {"no_repeat_ngram_size": 3}}
rows = []
for name, kw in fixes.items():
    key = "beam4" if not kw else "_".join(f"{k}{v}" for k, v in kw.items())
    out = cached(f"dev_M5_{key}", lambda: finetuned(dev.en.tolist(), **kw))
    rows.append({"decoding": name, **{f"dev {k}": v for k, v in score(out, dev.arz.tolist()).items()},
                 "dev loops": sum(map(is_loop, out))})
e8 = pd.DataFrame(rows)
best_fix = e8.sort_values("dev chrF++").iloc[-1].decoding           # chosen on DEV
print("chosen on dev:", best_fix)
kw = fixes[best_fix]
fixed_out = outputs["M5 MarianMT fine-tuned"] if not kw else cached(
    "test_M5_" + "_".join(f"{k}{v}" for k, v in kw.items()), lambda: finetuned(test_en, **kw))
e8_test = pd.DataFrame([{"system": "M5 (E1 setting)", **score(outputs["M5 MarianMT fine-tuned"], test_ref),
                         "test loops": sum(map(is_loop, outputs["M5 MarianMT fine-tuned"]))},
                        {"system": f"M5 + {best_fix}", **score(fixed_out, test_ref), "test loops": sum(map(is_loop, fixed_out))}])
display(e8); e8_test
""")
md("ERROR_DISCUSSION_PLACEHOLDER")

# ---------------------------------------------------------------- conclusion
md("CONCLUSION_PLACEHOLDER")
md(r"""
## 9. Team contributions
| Member | Milestone 2 contribution |
|---|---|
| **Yousuf Idrees** (23-101077) | Baselines: **M1 translation memory** and **M2 IBM Model 1**. Experiments **E3** (preprocessing) and **E5** (training data size). Comparison table and figures |
| **Hany Yasser** (23-101107) | Transformer models: **M3 MarianMT**, **M4 NLLB-200** and **M5 fine-tuning**. Experiments **E1** (model comparison), **E2** (RQ1 dialect) and **E6** (epochs/beam). Best-model justification |
| **Marawan Khaled** (23-101296) | Evaluation design (metrics, dev/test split, leakage check, bootstrap test). Experiments **E4** (representation), **E7** (signs/labels set, RQ2) and **E8** (repetition fix). **Error analysis** (25 cases) |

## 10. References
1. IbrahimAmin. *Egyptian Arabic – English Parallel Corpus* (MIT). https://huggingface.co/datasets/IbrahimAmin/arz-en-parallel-corpus
2. Hamed, I. et al. (2022). *ArzEn-ST: A Three-way Speech Translation Corpus for Code-Switched Egyptian Arabic–English.* WANLP 2022.
3. Al-Sabbagh, R. (2024). *ArzEn-MultiGenre: An aligned parallel dataset of Egyptian Arabic song lyrics, novels, and subtitles, with English translations.* Data in Brief.
4. Tiedemann, J. & Thottingal, S. (2020). *OPUS-MT — Building open translation services for the World.* EAMT 2020. Model `Helsinki-NLP/opus-mt-en-ar` (CC-BY-4.0).
5. Junczys-Dowmunt, M. et al. (2018). *Marian: Fast Neural Machine Translation in C++.* ACL 2018 (demo).
6. NLLB Team (2022). *No Language Left Behind: Scaling Human-Centered Machine Translation.* arXiv:2207.04672. Model `facebook/nllb-200-distilled-600M` (CC-BY-NC-4.0, research use).
7. Brown, P. et al. (1993). *The Mathematics of Statistical Machine Translation: Parameter Estimation.* Computational Linguistics 19(2).
8. Papineni, K. et al. (2002). *BLEU: a Method for Automatic Evaluation of Machine Translation.* ACL 2002.
9. Popović, M. (2017). *chrF++: words helping character n-grams.* WMT 2017.
10. Post, M. (2018). *A Call for Clarity in Reporting BLEU Scores* (sacreBLEU). WMT 2018.
11. Koehn, P. (2004). *Statistical Significance Tests for Machine Translation Evaluation* (bootstrap resampling). EMNLP 2004.
12. Reimers, N. & Gurevych, I. (2019). *Sentence-BERT.* EMNLP 2019. Model `sentence-transformers/all-MiniLM-L6-v2` (Apache-2.0).
13. Wolf, T. et al. (2020). *Transformers: State-of-the-Art Natural Language Processing.* EMNLP 2020 (demo). Also: PyTorch, scikit-learn (Pedregosa et al., 2011), pandas, matplotlib, Hugging Face `datasets`.
""")


def build(texts: dict) -> nbf.NotebookNode:
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    ann = json.loads(ANNOT.read_text(encoding="utf-8")) if ANNOT.exists() else {}
    out = []
    for c in cells:
        c = c.copy()
        src = c.source
        if src == "COMPARATIVE_DISCUSSION_PLACEHOLDER":
            src = texts.get("comparative", "### Discussion\n*(written after the results)*")
        elif src == "ERROR_DISCUSSION_PLACEHOLDER":
            src = texts.get("errors", "### Error patterns\n*(written after the results)*")
        elif src == "CONCLUSION_PLACEHOLDER":
            src = texts.get("conclusion", "## 8. Conclusions\n*(written after the results)*")
        src = src.replace("ANNOTATIONS_PLACEHOLDER", json.dumps(ann, ensure_ascii=False, indent=1))
        c.source = src
        out.append(c)
    nb.cells = out
    return nb


if __name__ == "__main__":
    texts_file = HERE / "discussion_texts.json"
    texts = json.loads(texts_file.read_text(encoding="utf-8")) if texts_file.exists() else {}
    nb = build(texts)
    dest = HERE / "Milestone2_Notebook.ipynb"
    nbf.write(nb, dest)
    print(f"wrote {dest} ({len(nb.cells)} cells)", file=sys.stderr)
