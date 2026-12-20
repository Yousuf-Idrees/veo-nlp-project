# VEO: The Whole Project, Explained Simply
**NLP Course Project** · Yousuf Idrees (23-101077) · Hany Yasser (23-101107) · Marawan Khaled (23-101296)

> **How to read this file**
> - Read it from top to bottom once. Every part is short.
> - **Parts 1–6 are what the teacher grades** (Milestone 1 and Milestone 2). Know them very well.
> - **Part 7 is the "extras"** (the glasses, the app). They are nice to show but are **not** part of the milestones.
> - **Part 9 says who studies what** before the discussion.
> - There is also `milestone2/DISCUSSION_GUIDE.md` with likely teacher questions and answers. Read it after this file.

---

## Part 1: VEO in one minute

- **The problem:** blind people can't read signs, menus, medicine labels or papers. A lot of this text in Egypt is in **English**.
- **Second problem:** translation apps give **formal Arabic (فصحى)**. Egyptians speak **Egyptian Arabic (عامية)** every day.
- **Our idea:** smart glasses with a small camera.
  1. The user says something like *"اقرالي ده"* (read this to me) or *"ترجم ده"* (translate this).
  2. The camera takes a photo of the text.
  3. The computer reads the text from the photo. This is called **OCR**.
  4. **The text is cleaned and translated from English into Egyptian Arabic.** ← **This is the NLP part of our course.**
  5. The answer is spoken into the user's earbuds.
- **Our NLP task (one sentence):** **Machine translation from English to Egyptian Arabic.**
- **Milestone 1:** we defined the problem, chose a dataset, studied it (EDA) and built a cleaning pipeline.
- **Milestone 2:** we built **5 translators**, ran **8 experiments**, compared them and studied **25 mistakes**.
- **The winner:** **M5**, a Transformer translator that **we fine-tuned on Egyptian data**. Score: **chrF++ 37.23** (37.40 with the repetition fix).

---

## Part 2: Words you must understand

| Word | Very simple meaning |
|---|---|
| **NLP** | Natural Language Processing: teaching computers to work with human language |
| **Machine translation (MT)** | A computer turning a sentence from one language into another |
| **OCR** | Reading text from a picture (Optical Character Recognition) |
| **MSA / فصحى** | Modern Standard Arabic, the formal Arabic of news and books |
| **Egyptian Arabic / عامية / arz** | The Arabic people speak in Egypt (مش، ده، عايز، فين). `arz` is its language code |
| **Dataset / corpus** | A big collection of text used to train and test a model |
| **Parallel corpus** | A dataset of **pairs**: an English sentence + the same sentence in Egyptian |
| **Record / pair** | One row in our dataset = one English sentence + its Egyptian translation |
| **EDA** | Exploratory Data Analysis: looking at the data with numbers and charts before building models |
| **Preprocessing / pipeline** | Cleaning steps applied to text, one after another, like a factory line |
| **Normalisation** | Making different spellings of the same thing look the same (أنا and انا → انا) |
| **Tokenisation** | Cutting text into pieces (words, numbers, punctuation) |
| **Token** | One piece after tokenisation |
| **Tatweel (ـ)** | The decorative stretch in Arabic writing (المكتـــوب). It adds no meaning |
| **Diacritics / تشكيل** | The small vowel marks (َ ُ ِ ّ) |
| **Hamza forms** | أ إ آ ٱ, different ways of writing alef |
| **Alef maqsura (ى)** | The ى at the end of words, often written as ي |
| **Taa marbuta (ة)** | The ة at the end of words, sometimes written as ه |
| **Code-switching** | Mixing languages in one sentence (*"بطلت أشتري cosmetics"*) |
| **Misaligned pair** | A pair where the Arabic is **not** a translation of the English (a mistake in the data) |
| **Train / dev / test** | **Train:** what the model learns from. **Dev:** what we use to choose settings. **Test:** the final exam, used only once at the end |
| **Data leakage** | When test (or dev) sentences are also in training, so the model "saw the exam". Scores look better than the truth |
| **Baseline** | A simple method to compare against. A good model must beat it |
| **Advanced model** | A stronger method, here neural networks / Transformers |
| **Transformer** | The modern neural network behind Google Translate and ChatGPT. It uses **attention** to decide which input words matter for each output word |
| **Encoder–decoder** | Translator design: the **encoder** reads the English, the **decoder** writes the Arabic word by word |
| **Parameters** | The numbers inside a neural network that it learns. "76M parameters" = 76 million numbers |
| **Pretrained model** | A model someone else already trained on huge data. We download it |
| **Zero-shot** | Using a model with **no** extra training on our data |
| **Fine-tuning** | Taking a pretrained model and **training it a bit more on our own data** |
| **Transfer learning** | Re-using what a model learned on one task (English → formal Arabic) for a related task (English → Egyptian) |
| **Epoch** | One full pass over all the training data |
| **Loss** | A number showing how wrong the model is during training. Lower = better |
| **Hyper-parameter** | A setting **we** choose (not learned), like learning rate or number of epochs |
| **Learning rate** | How big each learning step is |
| **Batch** | How many sentences the model sees before it updates itself |
| **Beam search** | While writing, the model keeps the best *k* half-written sentences instead of only one. Usually gives better output |
| **Greedy decoding** | Beam size 1: always take the single best next word |
| **TF-IDF** | A way to turn text into numbers where rare, meaningful words count more than common words like "the" |
| **Cosine similarity** | A number from 0 to 1 that says how similar two texts are (after turning them into numbers) |
| **n-gram** | A sequence of n items. Word 2-gram: "the door". Character 3-gram: "doo" |
| **Embedding** | A list of numbers that represents the **meaning** of a word or sentence |
| **EM algorithm** | A method that learns by repeating: guess → count → improve the guess |
| **BLEU** | A translation score based on matching **whole words** with a human translation (0–100) |
| **chrF++** | A translation score based on matching **pieces of words (characters)** plus word pairs (0–100). Our main metric |
| **Bootstrap test** | Re-drawing the test set randomly many times to check that a win is real and not luck |
| **Corpus-level score** | One score computed over the whole test set, not averaged sentence by sentence |
| **RQ** | Research question |

---

## Part 3: Milestone 1, explained (Data and preprocessing)

**File:** `milestone1/VEO_Milestone1-FINAL.ipynb` (requirements: `milestone1/NLP_Project_Milestone1.pdf`)

### 3.1 What the teacher asked for (Milestone 1 requirements) and where we did it
| Requirement | What we did | Notebook section |
|---|---|---|
| Problem definition: title, problem and motivation, **at least 3 objectives**, target users, **at least 1 research question**, NLP task | All done: **4 objectives, 2 research questions** | §1 |
| Dataset: name, sources, link, number of records, fields and labels, languages, how it was collected | All done | §2 |
| **At least 4** EDA analyses (overview, quality, text length, task-specific) | **5 analyses** with charts | §3.1–3.6 |
| Pipeline with **at least 4** operations, shown on **at least 5** examples, each operation explained; don't automatically remove useful information | **7 steps**, **7 examples**; risky steps are **off by default** | §4 |
| References and team contributions | Done | §5–6 |

### 3.2 Problem definition (§1)
- **Title:** VEO, Smart Glasses that Read and Translate Text into Egyptian Arabic for Blind Users.
- **Problem:** blind people can't read signs, menus, labels and papers, and much of that text is in English. Translation tools give formal Arabic, not Egyptian.
- **Objectives (4):**
  1. Build a cleaning pipeline for English and Egyptian Arabic text.
  2. Analyse the dataset to find problems that affect translation (bad pairs, spelling differences, mixed languages).
  3. Train a model that translates English → Egyptian Arabic (done in Milestone 2).
  4. Measure translation quality and compare it with a model **not** trained on Egyptian data.
- **Target users:** blind and visually impaired Egyptians, and also people who can't read English.
- **Research questions:**
  - **RQ1:** Does training on Egyptian data give better English → Egyptian translations than a general English → Arabic model?
  - **RQ2:** Our training data is mostly conversation (films, chats). How well does the model translate the short written text VEO reads (signs, labels, menus)?
- **NLP task:** machine translation, English (input) → Egyptian Arabic (output).

### 3.3 The dataset (§2)
| | |
|---|---|
| **Name** | Egyptian Arabic – English Parallel Corpus (`IbrahimAmin/arz-en-parallel-corpus`) |
| **Link** | https://huggingface.co/datasets/IbrahimAmin/arz-en-parallel-corpus |
| **Size** | **26,851 pairs**: train 25,000 + test 1,851 |
| **Fields** | `en` = English sentence (input) · `arz` = Egyptian translation (target) |
| **Labels** | No class labels. The "label" is the Egyptian translation |
| **Languages** | English and Egyptian Arabic |
| **Sources** | A merge of public corpora: ArzEn-MultiGenre (song lyrics, novels, subtitles), Egyptian_English_parallel, ArzEn_MultiGenre_subtitles, ArzEn-ST (Egyptian conversations translated to English) |
| **How it was collected** | Humans translated it (original authors). The publisher merged the sets, removed tags like `[LAUGHTER]`, empty rows and duplicates, and shuffled |
| **License** | MIT (free to use) |

- The notebook loads it with the Hugging Face `datasets` library.

### 3.4 EDA: what we found (§3)
**1) Overview (§3.1):** 26,851 pairs; fields `en`, `arz`, `split`; train 25,000 / test 1,851. *(Fig 1: bar chart of pairs per split.)*

**2) Data quality (§3.2):**
| Check | Count |
|---|---|
| Missing text | 0 |
| Empty text | 2 |
| Duplicate pairs | 0 |
| Same English, different Arabic | 1,526 |
| Same Arabic, different English | 6,557 |
| Arabic side has no Arabic letters | 20 |
| English side contains Arabic | 3 |
| Test English sentence also in train (**leakage**) | 137 |

- Short replies repeat a lot with different English: *إيه ده؟* appears 19 times, *إيه؟* 13, *أيوة.* 13, *حاضر* 12. This is normal in conversation, but it can confuse a model.

**3) Text length (§3.3):**
- English: average 11.4 words, median 8. Arabic: average 9.1 words, median 6. Longest: 161 English words, 98 Arabic.
- **34.4% of English sentences have 5 words or fewer**, close to the length of signs and labels.

**4) Task-specific: are the pairs real translations? (§3.4)**
- A sentence and its translation usually have similar lengths. We computed **length ratio = (Arabic words + 1) ÷ (English words + 1)**.
- **201 pairs (0.7%)** have one side 3× longer than the other, so they are probably **misaligned** (e.g. a long Arabic paragraph paired with the English *"s"* or *"Hi!"*).
- Arabic is shorter than English on average (median ratio 0.81), because Arabic glues words together: *ماتكسفش* = "don't be shy". *(Fig 4a histogram, Fig 4b scatter.)*

**5) Arabic-specific (§3.5): spelling, mixed languages, dialect**
| Feature | % of Arabic sentences |
|---|---|
| Contains English words (code-switching) | 2.44% |
| Contains أ إ آ (hamza) | 54.47% |
| Contains ى | 21.29% |
| Contains ة | 41.61% |
| Contains diacritics | 2.31% |
| Contains tatweel ـ | 0.26% |
| Arabic digits ٠-٩ | 0.08% |
| Western digits 0-9 | 0.54% |

- **Same word, two spellings:** أنا 4,107 times vs انا 1,368; اللي 2,407 vs إللي 469; إيه 767 vs ايه 389.
- **It really is Egyptian:** مش 3,147 times, ده 2,104, كده 1,410, دي 1,173, عايز 426, دلوقتي 281.
- **Code-switching examples:** *"عايزين مواد organic"*, *"الanimal cruelty"* (English glued to Arabic ال).

**What we learned (§3.6), in one list:**
1. The data is mostly clean: no missing text, no duplicate pairs, only 2 empty texts.
2. One short Arabic reply has many English translations, which can confuse the model.
3. **Leakage:** some test sentences are also in train, so we remove them from test.
4. About **200 misaligned pairs (0.7%)**, so we filter them.
5. Half of the sentences have 8 words or fewer, a third have 5 or fewer, close to VEO's signs.
6. **Spelling is inconsistent** (54% have hamza forms), so we normalise.
7. **Code-switching** (2.4%), so our tokenizer must split Arabic and English letters.
8. The dialect really is Egyptian.
9. The data is **conversation**, not signs, which is why we ask **RQ2**.

### 3.5 The preprocessing pipeline (§4): 7 steps
| # | Step | Side | What it does | Why |
|---|---|---|---|---|
| 1 | **Unicode and space cleaning** | both | Fixes character encoding (NFKC), removes invisible characters, extra spaces, makes quotes the same (`’` → `'`) | Text from different sources and from OCR uses different characters for the same thing |
| 2 | **Remove tatweel** | Arabic | `المكتـــوب` → `المكتوب` | Decoration only; it creates fake "new" words |
| 3 | **Spelling normalisation** | Arabic | `أ إ آ ٱ` → `ا`, `ى` → `ي` | The same word is written different ways (§3.5). Small cost: a few different words become the same (*كأن* "as if" → *كان* "was"), but it fixes many more differences |
| 4 | **Digit normalisation** | Arabic | `٧` → `7` | OCR can give either type of digit; prices and times must look the same |
| 5 | **Tokenisation** (Arabic + English aware) | both | Splits into words, numbers, punctuation, and separates English glued to Arabic (`الanimal` → `ال animal`) | The model needs clean pieces; code-switching is common |
| 6 | **Filter bad pairs** | pair | Removes empty pairs, wrong-language pairs, and pairs whose length ratio is beyond 3× (only when one side has ≥ 5 words) | Misaligned pairs teach wrong translations |
| 7 | **Remove duplicates and leakage** | dataset | Removes repeated pairs and test sentences already in train | Fair, honest test results |

**What we deliberately do NOT do** (the requirement says: don't remove useful information automatically):
- **No lowercasing of English.** Capital letters show names and places (*Cairo*), which matter in translation.
- **No stop-word removal.** Words like *not*, *مش*, *ده* change the meaning.
- **No stemming.** The model must produce full, correct Egyptian words.
- **Diacritics removal and ة → ه exist as options but are OFF by default.** Diacritics are in only about 2% of sentences.

**The 7 examples (§4.1), original → processed:**
1. `Don’t   touch the  door!` / `ماتلمسش البـــاب!` → quotes fixed, spaces fixed, tatweel removed.
2. `Where is the exit?` / `المخرج فين؟` → short sign-like text.
3. `The pharmacy opens at 9 AM` / `الصيدلية بتفتح الساعة ٩ الصبح` → Arabic digit ٩ → 9.
4. `I stopped buying cosmetics.` / `بطلت أشتري cosmetics عشان الanimal cruelty!` → code-switching split (`ال animal`).
5. `What did I do?` / `أنا عملت إيه؟` → hamza normalised (انا، ايه).
6. `Who is on the phone?` / `مين اللى على التليفون؟` → ى → ي.
7. `Close​ the window, please.` (has an invisible character) → invisible character removed.

- The notebook also shows real bad pairs that the filter removes, and demonstrates the optional steps on *الشنطة دي بتاعتّك؟*.

**Result on the whole dataset (§4.2):**
- **26,851 → 26,409 pairs. Removed 442:**
  - 190 length mismatches;
  - 19 with no Arabic on the Arabic side;
  - 3 with Arabic on the English side;
  - 2 empty;
  - **129 test sentences already in train (leakage).**
- *(EDA counted 137 leaked raw sentences. After cleaning, some of them became different or were removed by other filters, leaving 129.)*
- **Final: train 24,714 · test 1,695.**
- The Arabic vocabulary shrank from **35,629 → 26,657** different words, because spelling variants were merged.
- Output file: `veo_clean.csv`, the input for Milestone 2.

### 3.6 Milestone 1 contributions (as submitted in the notebook)
| Member | Contribution |
|---|---|
| Yousuf | Problem definition (§1), preprocessing pipeline (§4), putting the notebook together |
| Hany | Dataset search and description (§2), overview and data-quality analysis (§3.1–3.2) |
| Marawan | Sentence-length, alignment and Arabic-specific analysis (§3.3–3.6) |

---

## Part 4: Milestone 2, explained (Models, experiments, errors)

**Files:**
- `milestone2/Milestone2_Notebook.ipynb`: all code and results.
- `milestone2/Milestone2_Report.pdf` (also `.md` and `.html`): the written report.
- `NLP_Project_Milestone 2.pdf`: the requirements.

### 4.1 What the teacher asked for (Milestone 2 requirements) and where we did it
| Requirement | What we did | Where |
|---|---|---|
| **At least 3 models**, with **at least 1 baseline** and **at least 1 advanced**; description, rationale, settings | **5 models**: 2 baselines (M1, M2) + 3 Transformers (M3, M4, M5) | Notebook §4, Report §3 |
| **At least 4 experiments**, each with objective, setup, results, discussion | **8 experiments** (E1–E8) | Notebook §5 + §7.1, Report §4 |
| Metrics, and **why** they suit the task | chrF++ (main), BLEU, Egyptian %/MSA %, bootstrap | Notebook §3, Report §2 |
| Comparison table of **all** models, best model, justification | Table + figures + ranking | Notebook §6, Report §5 |
| **At least 20** wrong outputs: expected vs actual, cause, categories, patterns, improvements | **25 cases** + automatic checks on all 1,695 | Notebook §7, Report §6 |
| Same test set for all models, **no leakage** | Same 1,695 test pairs; dev and test overlap with train checked = 0 | Notebook §2.1 |
| Notebook runs, references, contributions | Done (re-run checked) | §9–10 |

### 4.2 Data split and leakage check (§2.1)
- We start from Milestone 1's clean data: **24,714 train, 1,695 test**.
- We need a **dev set** to choose settings without touching the test. We took **1,000 pairs out of train** as dev, so the **final train set = 23,714 pairs**.
- **The leak we found and fixed:** our first dev set had **86 of 1,000** sentences that also appeared in train (subtitles repeat short lines like "No!"). We rebuilt dev using **only English sentences that occur once** in the data. Now **dev ∩ train = 0** and **test ∩ train = 0**, and the code checks it.
- **Near-duplicates:** about **4.1%** of test sentences have an almost identical English sentence in train (character TF-IDF cosine ≥ 0.95). Dev has the same profile (4.6%). That's just the nature of conversation data.
- **Rule we followed:** every choice was made on **dev**; **test** was used only for final scores.

### 4.3 Metrics and why (§3)
| Metric | Simple meaning | Why we use it |
|---|---|---|
| **chrF++ (main)** | Compares output with the human translation using **character pieces** (+ word pairs), 0–100 | Arabic glues pieces onto words (*ماتلمسش*, *وبيقول*). If one letter differs, BLEU counts the whole word wrong; chrF++ gives **partial credit**. It agrees better with human judgement for languages like Arabic (Popović 2017) |
| **BLEU** | Compares **whole words and word sequences** (1–4 words), 0–100 | The standard MT metric, so others can compare with us |
| **Egyptian % / MSA %** | % of output sentences with at least one typical Egyptian word (مش، ده، عايز، فين…) or formal word (ليس، هذا، يريد، أين…) | RQ1 is about **dialect**, and BLEU/chrF++ don't show which Arabic a model writes. Human references: **57.5% Egyptian, 4.8% MSA** |
| **Paired bootstrap** | Re-draw the test set 1,000 times; how often does the best model still win? (Koehn 2004) | Proves the difference is **real, not luck** |

- **Accuracy / F1 don't apply:** translation is generation, and one sentence has many correct translations.
- **Before scoring**, both outputs and references go through the **same Milestone 1 normalisation**, so *انا* vs *أنا* isn't counted as a mistake (E3 measures this). Scores are computed with the **sacreBLEU** library at corpus level.
- **Why the scores look "low":** we compare with **one** human translation, there are many correct ways to translate, and Egyptian has no fixed spelling. So we compare **models with each other**, not against 100.

### 4.4 The 5 models (§4)
| | Model | Type | Training | Key settings |
|---|---|---|---|---|
| **M1** | **Translation memory** | **Baseline**, retrieval | Our 23,714 pairs | TF-IDF on **character 2–4-grams** (chosen on dev over word 1–2-grams: 28.27 vs 28.05 chrF++); cosine similarity; returns the Egyptian side of the most similar training sentence |
| **M2** | **IBM Model 1** | **Baseline**, classic statistical MT (1993) | EM on our pairs | 10 EM iterations; word-by-word translation using the most probable Arabic word; `min_prob = 0.05` (chosen on dev from 0.02/0.05/0.1/0.2) |
| **M3** | **MarianMT `opus-mt-en-ar`** | **Advanced**, Transformer encoder–decoder, **76M parameters** | Pretrained (mostly formal Arabic), **zero-shot** | Tag `>>ara<<`, beam 4, max 128 new tokens |
| **M4** | **NLLB-200 distilled** (Meta) | **Advanced**, multilingual Transformer, **615M parameters**, 200 languages | Pretrained, **zero-shot** | Target language `arz_Arab` (Egyptian), beam 4 |
| **M5** | **MarianMT fine-tuned by us** | **Advanced**, transfer learning | **Fine-tuned on our 23,714 Egyptian pairs** | AdamW, learning rate 5e-5, weight decay 0.01, 5% warm-up then linear decay, batch 32 (as 2 × 16 gradient accumulation), 3 epochs (best dev epoch kept), max length 128, gradient clipping 1.0, seed 42, tag `>>arz<<`, beam 4 |

**Each model in plain words:**
- **M1, translation memory:** it doesn't really translate. It **finds the most similar English sentence in the training data** and gives back **that sentence's** Egyptian translation. *Why:* the simplest data-driven method; it shows how much "just remembering" gets you.
- **M2, IBM Model 1:** it learns a **dictionary on its own** from the pairs, with no one labelling which word matches which. It uses EM:
  1. **E-step:** guess how likely each English word goes with each Arabic word.
  2. **M-step:** recount using those guesses.
  3. Repeat 10 times; the guesses get sharper.

  Then it translates **word by word**. *Why:* the historical foundation of statistical MT. *Weakness:* no word order and no context.
- **M3, general Marian:** a real neural translator, used **as-is**. It writes formal Arabic. *Why:* it's the **"general model" in RQ1**.
- **M4, NLLB:** a big model that **has Egyptian as an output option**, used with **no training**. *Why:* to see whether a big multilingual model already knows Egyptian.
- **M5, our fine-tuned Marian:** we took **M3** and trained it **3 more epochs on our Egyptian data**. *Why:* **M3 vs M5 is the cleanest answer to RQ1**: same network, and the only difference is our Egyptian training.

**How fine-tuning works:** the model sees an English sentence, writes Arabic, and we compare it with the human Egyptian translation. The difference is the **loss**, and the model adjusts its weights to make the loss smaller. Loss per epoch: **3.42 → 2.59 → 2.32**.

**The GPU memory problem we solved (M5):** we trained on a laptop GPU (Apple M5, 16 GB).
- **Problem:** the first runs crashed (out of memory). We measured that the model needed only **0.86 GB**, but the GPU cache grew to **10.5 GB**, because every batch had a different length.
- **Fix:** pad lengths to multiples of 32, clear the cache regularly, and use **gradient accumulation** (2 × 16 = 32 sentences per update, so the maths is the same).
- **Cost:** about 9–10 minutes per epoch.

**Tuning on dev (§4.1):** M1's representation, M2's threshold and M5's best epoch and beam were all chosen on **dev**, before touching test.

### 4.5 The 8 experiments (§5 and §7.1)

**E1: Which model is best? (all on the same 1,695 test sentences)**
| Model | BLEU | chrF++ | Egyptian % | MSA % | sec per 100 sentences |
|---|---|---|---|---|---|
| M1 Translation memory | **19.23** | 30.78 | 49.6 | 4.0 | 0.1 |
| M2 IBM Model 1 | 3.04 | 24.86 | 65.1 | 3.1 | 0.0 |
| M3 Marian (general) | 2.61 | 21.39 | 0.2 | 47.2 | 7.9 |
| M4 NLLB (Egyptian) | 4.12 | 24.28 | 33.7 | 17.1 | 50.9 |
| **M5 Marian fine-tuned** | 14.58 | **37.23** | 56.4 | 5.1 | 10.6 |
| *(human reference)* | – | – | *57.5* | *4.8* | – |

- **M5 has the best chrF++**, and the bootstrap shows it beats **every** model in **100% of 1,000 resamples**.
- **Why does M1 have the highest BLEU?** For the ~4% near-duplicate test sentences, M1 copies a perfect human translation, and BLEU loves exact matches. For new sentences, it returns the translation of a **different** sentence. We chose chrF++ as the main metric **before** the experiments, and E5/E7 confirm M1 fails on new text.

**E2: Egyptian or formal Arabic? (RQ1)**
| System | BLEU | chrF++ | Egyptian % | MSA % |
|---|---|---|---|---|
| NLLB → formal Arabic (`arb_Arab`) | 2.78 | 21.79 | 0.2 | 48.3 |
| NLLB → Egyptian (`arz_Arab`) | 4.12 | 24.28 | 33.7 | 17.1 |
| Marian base, `>>ara<<` | 2.61 | 21.39 | 0.2 | 47.2 |
| Marian base, `>>arz<<` | 2.63 | 21.31 | 0.2 | 47.1 |
| **Marian fine-tuned on Egyptian** | **14.58** | **37.23** | **56.4** | **5.1** |

- **Just asking** Marian for Egyptian (the `>>arz<<` tag) changes **nothing**: it never learned Egyptian.
- NLLB's Egyptian mode helps a bit (+2.5 chrF++) but still mixes in formal Arabic.
- **Fine-tuning gives +15.8 chrF++**, and its dialect mix is almost the same as the humans'. *(Fig 2.)*

**E3: Does our Milestone 1 normalisation matter when scoring?**
| Model | chrF++ raw | chrF++ normalised | Gain | BLEU raw | BLEU normalised |
|---|---|---|---|---|---|
| M1 | 29.53 | 30.78 | +1.25 | 17.76 | 19.23 |
| M2 | 22.17 | 24.86 | +2.69 | 2.23 | 3.04 |
| M3 | 19.33 | 21.39 | +2.06 | 1.80 | 2.61 |
| M4 | 22.17 | 24.28 | +2.11 | 3.03 | 4.12 |
| M5 | 34.71 | 37.23 | +2.52 | 11.33 | 14.58 |

- It removes 1.3–2.7 points of pure **spelling** penalties.
- The **ranking stays the same**, so it's fair to all models.
- M1 gains least because it copies human text, whose spelling already matches the references.

**E4: Best text representation for the retrieval baseline (M1)**
| Representation | dev BLEU | dev chrF++ | test BLEU | test chrF++ |
|---|---|---|---|---|
| TF-IDF word 1–2-grams | 16.89 | 28.05 | 18.77 | 29.55 |
| TF-IDF character 2–4-grams | 16.15 | 28.27 | 19.23 | 30.78 |
| **Sentence embeddings (MiniLM)** | **20.21** | **32.22** | **21.83** | **33.63** |

- Character n-grams beat words slightly, because they match word variants (*walk / walking*).
- **Embeddings are best (+2.9 chrF++)**, because they match **meaning** (*"I'm exhausted"* ≈ *"I'm very tired"*).
- Retrieval still stays far below M5 (37.23), because it can't build new sentences.

**E5: How much training data do we need? (test chrF++)**
| Train data | 0% | 10% | 25% | 50% | 100% |
|---|---|---|---|---|---|
| M1 Translation memory | – | 17.04 | 19.79 | 23.55 | 30.78 |
| M2 IBM Model 1 | – | 21.25 | 23.05 | 23.74 | 24.86 |
| M5 Marian fine-tuned | 21.39 | – | 32.99 | – | 37.23 |

- M1 depends heavily on data size: it can only copy what it has seen.
- M2 stops improving early: its model is too simple.
- **M5 gets most of its gain from only 25% of the data** (+11.6 of its +15.8). Pretraining makes it **data-efficient**, and it still improves with more data. *(Fig 3.)*

**E6: Hyper-parameters (epochs and beam size, on dev)**
| Epoch | Train loss | dev BLEU | dev chrF++ |
|---|---|---|---|
| 1 | 3.42 | 12.54 | 35.29 |
| 2 | 2.59 | 14.44 | 36.87 |
| 3 | 2.32 | 14.98 | **37.56** |

| Beam | dev BLEU | dev chrF++ | sec per 100 |
|---|---|---|---|
| 1 (greedy) | 14.38 | 36.59 | 2.0 |
| **4** | **14.98** | **37.56** | 10.1 |
| 8 | 14.86 | 37.44 | 19.5 |

- The dev score was **still rising** at epoch 3, so more epochs would probably help (limited by laptop time).
- **Beam 4 is best.** Beam 8 is 2× slower for no gain. Greedy is 5× faster and only 1 point worse. *(Fig 4.)*

**E7: Signs, labels and menus (RQ2, domain shift)**
- **Test set:** 40 VEO-style sentences (12 signs, 7 menu items, 7 medicine instructions, 6 labels, 8 notices). The team wrote the Egyptian references. File: `milestone2/veo_signs_test.tsv`.

| Model | chrF++ conversation (test) | chrF++ signs | Change |
|---|---|---|---|
| M1 Translation memory | 30.78 | 13.04 | −17.74 |
| M2 IBM Model 1 | 24.86 | 19.63 | −5.23 |
| M3 Marian (general) | 21.39 | 32.58 | +11.19 |
| M4 NLLB (Egyptian) | 24.28 | 34.59 | +10.31 |
| **M5 Marian fine-tuned** | 37.23 | **43.29** | +6.06 |

- The models that rely **only on our data collapse**: M1 returns unrelated film lines.
- **The pretrained Transformers do better on signs**, because short formal text is close to their pretraining data. **M5 is still best.**
- **M5's remaining errors are dangerous:**
  - *"Take one tablet twice a day"* → *خد لوح تاني في اليوم* ("take a second sheet a day");
  - *"Shake well"* → *ارقصي كويس* ("dance well");
  - *"Toilets"* → *الطوابع* ("stamps");
  - times cut off (*"from 4 to 8 pm"* → *من الساعة 4:*);
  - feminine commands for signs (*ادفعي / شدي*).
- **Caveat:** only 40 sentences, so the result is a hint, not proof. *(Fig 5.)*

**E8: Fixing repetition loops (§7.1, motivated by the error analysis)**
- **The problem:** sometimes M5 repeats a word forever (*لا، لا، لا…*). We call it a **loop** when the output has 6 or more words and one word is more than half of them.

| Decoding | dev chrF++ | dev loops | test chrF++ | test BLEU | test loops |
|---|---|---|---|---|---|
| No constraint (E1) | 37.56 | 4 | 37.23 | 14.58 | 12 |
| `repetition_penalty = 1.2` | 37.59 | 2 | – | – | – |
| **`no_repeat_ngram_size = 3`** (chosen) | **37.64** | **0** | **37.40** | 14.50 | **0** |

- "Never repeat the same 3-token sequence" removes **all loops** on dev and test and slightly **raises** chrF++. It was chosen on dev and measured once on test.

### 4.6 Comparison and the best model (§6)
| Rank | Model | chrF++ test | BLEU test | chrF++ signs | Egyptian % | MSA % | Speed (s/100) | Size |
|---|---|---|---|---|---|---|---|---|
| **1** | **M5 fine-tuned** | **37.23** | 14.58 | **43.29** | 56.4 | 5.1 | 10.6 | 76M |
| 2 | M1 Translation memory | 30.78 | **19.23** | 13.04 | 49.6 | 4.0 | 0.1 | – |
| 3 | M2 IBM Model 1 | 24.86 | 3.04 | 19.63 | 65.1 | 3.1 | 0.0 | – |
| 4 | M4 NLLB (Egyptian) | 24.28 | 4.12 | 34.59 | 33.7 | 17.1 | 50.9 | 615M |
| 5 | M3 Marian (general) | 21.39 | 2.61 | 32.58 | 0.2 | 47.2 | 7.9 | 76M |

**Best model: M5 with `no_repeat_ngram_size=3`.** Why:
1. Best chrF++ on **both** test sets.
2. The win is statistically reliable (bootstrap 100%).
3. Its dialect mix matches human Egyptian (56.4% / 5.1% vs 57.5% / 4.8%).
4. It's small and fast enough for a laptop.

**Points to note:**
- **M1's high BLEU** comes from exact copies of near-duplicates; it fails on new text (E5, E7).
- **M2's high "Egyptian %"** shows the dialect score must be read **with** quality: it outputs Egyptian words, but with no grammar.
- **NLLB** is the strongest zero-shot model on signs, but it is 8× bigger, about 5× slower, only partly Egyptian, and licensed for non-commercial use only.

### 4.7 Error analysis (§7): 25 wrong outputs
- **How we picked them:** the **25 test sentences with the lowest chrF++ from M5**, among sentences with **4 or more English words** (very short replies are ambiguous anyway).
- We read each one by hand and gave it a **category** and a **likely cause**. Each case has English, expected (reference), actual (M5 output), chrF++, category and cause. The full table is in Report §6 and `milestone2/error_annotations.json`.

| Category | Count | Example |
|---|---|---|
| **Misaligned reference** (dataset noise: the "translation" is a different subtitle line) | 6 | *"My brother got married two years ago"* → reference *"ايه الجمال ده!"*; our *اخويا اتجوز من سنتين* was correct |
| **Valid paraphrase** (correct, but worded differently from the one reference) | 5 | *مش شغلي* vs *ماليش علاقة بالموضوع* |
| **Repetition loop** | 4 | *لا، لا، لا…* (fixed in E8) |
| **Wrong meaning** | 4 | *"It'd be an honor"* → *الحمدلله* |
| **Idiom / cultural expression** translated word by word | 3 | *"The early bird catches the prey"* → *العصفور البكر مسك الفريسة* |
| **Code-switching** (Egyptians keep English words) | 2 | *dating app*, *EPG* |
| **Formal (MSA) word** | 1 | *علم الوراثة* instead of *جينات* |

**Automatic checks over all 1,695 test sentences (M5):**
| Signal | Sentences | % |
|---|---|---|
| Output has formal words while the reference is Egyptian | 60 | 3.5% |
| Reference keeps English words that the output lost | 32 | 1.9% |
| Output shorter than half the reference (something omitted) | 47 | 2.8% |
| Output more than 2× the reference length | 23 | 1.4% |
| Repetition loops | 12 | 0.7% |
| A number in the reference is missing from the output | 4 | 0.2% |

**The big lessons:**
1. **11 of 25 "errors" aren't really the model's fault** (6 wrong references + 5 valid paraphrases). Cause: subtitles were aligned automatically, and we compare with only **one** reference. **The real quality is better than the numbers say.**
2. Loops are the most harmful error (the user hears nothing useful), and they were fixed in E8.
3. **Gender pattern across categories:** English "you" has no gender, and in **7 of 25** outputs the model chose **feminine** forms, once even for a man's name (*رضا، إنتي فين؟*) and for signs (*ادفعي*).

**Suggested improvements:**
1. Filter misaligned pairs with a cross-lingual similarity model (e.g. LaBSE).
2. Use several references or a small human evaluation.
3. Use `no_repeat_ngram_size=3` (done in E8).
4. Train more epochs (dev was still improving).
5. Copy English terms, numbers and times unchanged.
6. Use masculine/neutral commands for signs.
7. Add some sign/label/medicine training data.
8. **For VEO:** always also read the original text for medicine, numbers and times, because the translation isn't safe enough for those.

### 4.8 Conclusions (§8)
- **RQ1: YES.** Egyptian training clearly beats a general model. The same Marian goes from **21.39 → 37.23** chrF++ and switches from formal to Egyptian. Just asking for Egyptian isn't enough.
- **RQ2: PARTLY.** On signs, M5 is still best (43.29) and retrieval collapses. But errors on medicine, numbers and times are safety-critical, so VEO must pair translation with reading the original text.
- **Limitations:**
  - one reference per sentence, and some references are wrong;
  - the signs set is small (40) and its references were written by us;
  - the dialect % is a word-list heuristic;
  - only 3 epochs (laptop time);
  - NLLB's licence is non-commercial.
- **Next steps (Milestone 3):** clean misaligned pairs; train longer with sign-domain data; protect numbers and English terms; human evaluation with native Egyptian speakers.

### 4.9 Milestone 2 contributions (as submitted in the report)
| Member | Contribution |
|---|---|
| Yousuf | Baselines M1 and M2 (code + dev tuning), E3, E5, comparison table and figures |
| Hany | Transformers M3, M4, M5 fine-tuning (training loop, GPU-memory fix), E1, E2, E6, best-model justification |
| Marawan | Metrics, dev/test split, leakage check, bootstrap, E4, E7, E8, error analysis (25 cases) |

---

## Part 5: The full story in 10 sentences (memorise this)
1. VEO is glasses that read English text and say it in Egyptian Arabic for blind Egyptians.
2. Our NLP task is machine translation, English → Egyptian Arabic.
3. Dataset: IbrahimAmin/arz-en-parallel-corpus, 26,851 human-translated pairs, MIT licence.
4. EDA found inconsistent spelling, code-switching, ~200 misaligned pairs, leakage, and that the data is conversation.
5. Our 7-step pipeline cleaned it to 24,714 train / 1,695 test pairs.
6. In Milestone 2 we took 1,000 dev pairs (fixing an 86-sentence leak), leaving 23,714 for training.
7. We built 5 models: translation memory and IBM Model 1 (baselines), general Marian and NLLB (pretrained), and Marian fine-tuned by us.
8. Our main metric is chrF++, because Arabic glues pieces onto words; we also report BLEU, dialect %, and a bootstrap test.
9. Our fine-tuned model wins (37.23, 37.40 with the loop fix), proving RQ1, and it's still best on signs (RQ2), but medicine and numbers are risky.
10. 25 errors analysed: 11 are reference problems, plus loops (fixed), wrong meaning, idioms, code-switching, formal words, and wrong gender.

---

## Part 6: How Milestone 2 connects to the real glasses
*(Good to say if asked "how is this used in the product?". It's integration, not a milestone requirement.)*
- In the working system, **our M5 model is plugged in** (`backend/app/services/mt_service.py`). When you say *"ترجمها"* about English text, VEO answers with **our** model, and the app shows **"Answer from: mt"**.
- It uses **exactly the Milestone 2 setup:** tag `>>arz<<`, beam 4, `no_repeat_ngram_size=3`, and the same Milestone 1 Unicode cleaning.
- **Safety rules, directly from our error analysis (E7):** our model is **skipped** (and the general AI is used instead) when:
  - the text looks like medicine or dosing (tablet, dose, mg, daily…);
  - it has times (5 pm, 9:30);
  - the numbers in the translation differ from the original;
  - an English line produced no Arabic;
  - the text is very long.

  ALL-CAPS text is changed to normal case first. On the 40 signs, the model scored 42.2 chrF++ on normal text but only 23.9 on ALL CAPS. With this fix, ALL CAPS goes back up to 41.4.
- A known weakness: it translates **line by line**, so *"THE SHOP / IS OPEN"* → *"الدكان / مفتوحة"* (gender doesn't agree across lines).

---

## Part 7: The extras (NOT part of the milestones, do NOT list them as contributions)
These make the project better and are nice for a demo, but the teacher grades Milestones 1 and 2. If asked, call them "extra work on top of the milestones".

| Extra | What it is, simply |
|---|---|
| **The glasses hardware** | ESP32 board + OV7670 camera. Takes a 320×240 black-and-white photo and sends it to the laptop over Bluetooth or USB |
| **Firmware** (`firmware/`, `test/src/main.cpp`) | The C++ program on the ESP32 that controls the camera and sends pictures |
| **Backend** (`backend/`) | The laptop program (Python, FastAPI): receives the photo → OCR → understands the command → answers → makes speech |
| **OCR** | PaddleOCR (pretrained) reads English and Arabic text from the photo |
| **Command understanding** | A small model **we trained** (TF-IDF + logistic regression) that understands commands like *"اقرا ده"*, *"ترجمها"*, *"الكيك بكام؟"* in English and Egyptian |
| **Other small NLP parts** | Language detection (incl. Arabizi like *"e2ra da"*), document type (menu/receipt/sign/medicine), key-info extraction (prices, dates), hallucination check, receipt reader (CORD dataset), offline question answering |
| **AI answers** | Google Gemini explains, summarises and answers questions, in Egyptian Arabic (Claude can be used too if API credit is added) |
| **Voice** | Ready-made voices, **not our model**. Arabic: Egyptian Microsoft voice "Salma"; English: Microsoft voice "Ava" (both online, through the free edge-tts library). If there is no internet, the offline Piper voices take over by themselves (Arabic "Kareem", English "Lessac") |
| **Companion web app** (`frontend/`) | React website for testing, English/Arabic |
| **Live test page** (`test/live_view.py`) | Shows what the camera sees, with buttons to talk to VEO |

---

## Part 8: Questions the teacher may ask (short answers)
*(More in `milestone2/DISCUSSION_GUIDE.md`.)*
- **Why translation and not classification?** Milestone 1 defined VEO's NLP task as English → Egyptian translation, and Milestone 2 must build on Milestone 1.
- **Baseline vs advanced?** Baselines: M1, M2. Advanced: M3, M4 (pretrained Transformers), M5 (fine-tuned by us).
- **Why chrF++?**
  - Accuracy doesn't apply: there are many correct translations.
  - BLEU punishes a whole Arabic word for one letter, while chrF++ gives partial credit.
  - We still report BLEU for comparison with other work.
- **How do you know there's no leakage?** 129 leaked test sentences were removed in Milestone 1. The 86 leaked dev sentences were found and fixed in Milestone 2. The code checks that the overlap is 0. All choices were made on dev.
- **Why did you not lowercase / remove stop words / stem?** Those steps remove meaning: names, negation (*مش*), and full Egyptian word forms.
- **Why is normalisation fair?** It's applied to **both** outputs and references, and E3 shows the ranking doesn't change.
- **Your scores look low. Is the model bad?** Translation scores are always lower than classification accuracy, and 11 of the 25 worst cases are reference problems. What matters is the **comparison**: +15.8 over the same model without Egyptian training.
- **What does the bootstrap show?** We re-drew the test set 1,000 times, and M5 won every time, so it's not luck.
- **What is EM?** Guess the word links, count them, improve, repeat (10 times).
- **What is fine-tuning?** Training a pretrained model a bit more on our data. Here: 3 epochs on 23,714 Egyptian pairs, loss 3.42 → 2.32.
- **Why not NLLB, it's bigger?** It's 8× bigger, about 5× slower, only partly Egyptian, non-commercial, and 13 points worse than M5.
- **What would you improve?** Clean misaligned pairs (LaBSE), more epochs, sign/medicine data, keep numbers and English terms, neutral gender, human evaluation.
- **Who wrote the 40 sign sentences?** We did. That's why we call E7 "indicative".

---

## Part 9: Who studies what before the discussion
The split follows **exactly the contributions written in our submitted notebooks and report** (Milestone 1 §5 and Milestone 2 §9). The teacher will compare what you say with those tables, so **don't change them**. Each person gets roughly one third of the Milestone 1 + Milestone 2 requirements. Extras (Part 7) are **not** included.

### Everyone (must know)
- This file, Parts 1, 2, 5 and 8, and `milestone2/DISCUSSION_GUIDE.md`.
- The key numbers:
  - dataset 26,851 → **24,714 train / 1,695 test**, and **23,714** after taking dev;
  - **5 models, 8 experiments, 25 errors**;
  - best model **M5, chrF++ 37.23 (37.40 with the fix)**;
  - RQ1 = yes, RQ2 = partly;
  - 11/25 errors are reference problems.
- **Everyone must check `milestone2/veo_signs_test.tsv` (40 lines)**, because the team wrote those translations.

### Yousuf Idrees (23-101077): Problem, pipeline, baselines, preprocessing and data-size experiments
| Milestone | Study these | Files / sections |
|---|---|---|
| M1 | **Problem definition** (title, problem, 4 objectives, users, RQ1/RQ2, task) | `milestone1/VEO_Milestone1-FINAL.ipynb` §1 |
| M1 | **Preprocessing pipeline**: 7 steps, why each, what we don't do, 7 examples, the whole-dataset run (442 removed, 24,714/1,695, vocabulary 35,629 → 26,657) | M1 notebook §4, §4.1, §4.2; this file §3.5 |
| M2 | **M1 Translation memory** (TF-IDF, cosine, char vs word n-grams) | M2 notebook §4 "M1"; report §3 |
| M2 | **M2 IBM Model 1** (EM, `min_prob` tuning) | M2 notebook §4 "M2"; report §3 |
| M2 | **E3** (normalisation effect) and **E5** (data size) | M2 notebook §5 E3, E5; report §4; `m2_outputs/fig3_data_size.png` |
| M2 | **Comparison table and figures**, and why M1 has a high BLEU | M2 notebook §6; report §5; `m2_outputs/fig1_models.png` |

**Be ready to explain:** TF-IDF, cosine similarity, n-grams, EM, why no lowercasing/stemming/stop-word removal, why M1's BLEU is high, the data-size curve.

### Hany Yasser (23-101107): Dataset, data quality, Transformers and fine-tuning
| Milestone | Study these | Files / sections |
|---|---|---|
| M1 | **Dataset** (name, link, size, fields, sources, collection, licence) | M1 notebook §2; this file §3.3 |
| M1 | **EDA overview and data quality** (counts, duplicates, empties, wrong language, leakage 137) | M1 notebook §3.1–3.2 |
| M2 | **Setup** and the pretrained models **M3 Marian** and **M4 NLLB** (sizes, tags, beam) | M2 notebook §1, §4 "M3 and M4"; report §3 |
| M2 | **M5 fine-tuning**: all hyper-parameters, loss, GPU memory fix, tuning on dev | M2 notebook §4 "M5", §4.1; report §3 "Training detail"; folder `milestone2/marian_arz_100` (the trained model) |
| M2 | **E1** (main comparison), **E2** (RQ1 dialect), **E6** (epochs and beam) | M2 notebook §5 E1, E2, E6; report §4; `fig2_dialect.png`, `fig4_epochs.png` |
| M2 | **Best-model justification** | Report §5 "Best model" |

**Be ready to explain:** Transformer, attention, encoder–decoder, pretrained vs zero-shot vs fine-tuning, transfer learning, learning rate, batch, epoch, loss, beam search, gradient accumulation, the RQ1 answer, why not NLLB.

### Marawan Khaled (23-101296): Text analysis, evaluation design, error analysis
| Milestone | Study these | Files / sections |
|---|---|---|
| M1 | **Text length, alignment (length ratio, 201 suspicious pairs), Arabic-specific analysis** (hamza, ى, ة, code-switching, dialect words), and "what we learned" | M1 notebook §3.3–3.6; this file §3.4 |
| M2 | **Dev/test split and leakage fix** (86 leaked → rebuilt; overlap = 0; near-duplicates 4.1%) | M2 notebook §2.1; report §1 |
| M2 | **Metrics**: chrF++, BLEU, dialect %, normalisation before scoring, **bootstrap** | M2 notebook §3 and bootstrap code in E1; report §2 |
| M2 | **E4** (representation: word/char TF-IDF vs embeddings), **E7** (signs, RQ2), **E8** (loop fix) | M2 notebook §5 E4, E7, §7.1 E8; `veo_signs_test.tsv`; `fig5_domain.png` |
| M2 | **Error analysis**: 25 cases, categories, automatic signals, patterns, gender, improvements | M2 notebook §7; report §6; `error_annotations.json`; `fig6_errors.png` |

**Be ready to explain:** why chrF++ over BLEU, what leakage is and how we found it, the bootstrap test, sentence embeddings vs TF-IDF, the RQ2 answer and the dangerous sign errors, `no_repeat_ngram_size`, the 7 error types and the "11 of 25" lesson.

### Is it equal?
| | Milestone 1 share | Milestone 2 share |
|---|---|---|
| Yousuf | Problem definition + full pipeline (2 of the 4 M1 requirement areas) | 2 baseline models + 2 experiments + comparison |
| Hany | Dataset + overview/quality EDA | 3 Transformer models (incl. training) + 3 experiments + best model |
| Marawan | Length/alignment/Arabic EDA (most of the EDA) | Evaluation design + 3 experiments + error analysis |

Each person owns **one area of M1 requirements**, **at least one model or the evaluation**, **2–3 experiments**, and **one required M2 section** (comparison / best model / error analysis). That covers every requirement in both PDFs, with nothing left over.
