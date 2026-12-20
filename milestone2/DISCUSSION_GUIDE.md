# VEO Milestone 2 — Discussion Guide (read this before the discussion)

Simple explanations of everything in Milestone 2, plus the questions the teacher will probably ask, with answers.
**Every team member should read all of it**, not only their own part.

---

## Part 1 — The story in 60 seconds
- **Our project (Milestone 1):** VEO is a pair of glasses for blind Egyptians. They read text (signs, menus, medicine) and say it in **Egyptian Arabic**, because most translators give Standard Arabic (فصحى), which isn't how people speak.
- **The NLP task:** **machine translation, English → Egyptian Arabic.**
- **The data:** about 26,000 English sentences, each with its Egyptian translation, written by humans. After our Milestone 1 cleaning: **24,714 training pairs and 1,695 test pairs.**
- **Milestone 2:** we built **5 different translators**, tested them all on **the same 1,695 test sentences**, ran **7 experiments**, and studied **25 of the mistakes**.
- **The main question (RQ1):** is a translator that **learned from Egyptian data** better than a **general** English → Arabic translator?
- **The second question (RQ2):** our data is conversation (films, chats), but VEO reads **signs and labels**. Do the models still work there?

---

## Part 2 — Words you must understand
| Word | Simple meaning |
|---|---|
| **Machine translation (MT)** | A computer turning a sentence from one language into another |
| **Parallel corpus** | A dataset of sentence pairs: an English sentence + the same sentence in Egyptian |
| **Train / dev / test** | **Train:** examples the model learns from. **Dev:** examples we use to make choices (settings). **Test:** the final exam. Used once, never for choices |
| **Data leakage** | When test (or dev) sentences also appear in training, so the model "has seen the exam". Scores look better than reality |
| **Baseline** | A simple method to compare against. A good model must beat it |
| **Hyper-parameter** | A setting we choose (not learned), like learning rate or number of epochs |
| **Epoch** | One full pass over all the training data |
| **Transformer** | The modern neural-network design behind Google Translate, ChatGPT and so on. It reads the whole sentence and uses "attention" to decide which words matter for each output word |
| **Encoder–decoder** | Translator design: the **encoder** reads English, the **decoder** writes Arabic word by word |
| **Pretrained model** | A model someone already trained on huge data, which we download |
| **Fine-tuning** | Taking a pretrained model and **training it a bit more on our own data** so it learns our specific task (here: Egyptian) |
| **Transfer learning** | Re-using what a model learned on one task (Standard Arabic) for a related task (Egyptian) |
| **Zero-shot** | Using a model on a task with **no extra training** |
| **Beam search** | When writing the translation, the model keeps the best *k* partial sentences ("beams") instead of only the single best next word. Usually gives better sentences |
| **MSA** | Modern Standard Arabic (فصحى) |
| **Code-switching** | Mixing languages in one sentence (*"عايز أعمل check-in"*) |

---

## Part 3 — The 5 models, simply
**M1 — Translation memory (our baseline).**
It doesn't really translate. For a new English sentence, it **searches the training data for the most similar English sentence** and gives back **that** sentence's Egyptian translation. Similarity is measured with **TF-IDF**, a way to turn a sentence into numbers where rare, meaningful words count more than common words like "the".
*Why:* the simplest data-driven method. Good when the same sentences repeat; useless for new sentences.

**M2 — IBM Model 1 (classic statistical translation, 1993).**
It learns a **dictionary by itself** from the sentence pairs: which Arabic word usually appears when an English word appears. It uses the **EM algorithm**:
1. guess the word links,
2. count them,
3. improve the guess,
4. repeat (10 times).

It then translates **word by word**.
*Why:* the historical foundation of statistical MT. *Weakness:* no word order and no context. English word order is wrong for Arabic, and one English word often needs several Arabic words.

**M3 — MarianMT `opus-mt-en-ar` (ready-made Transformer, general Arabic).**
A real neural translator (76M parameters) trained on lots of English–Arabic text, mostly **Standard Arabic**. We use it **as-is**.
*Why:* it is the **"general model" in RQ1.**

**M4 — NLLB-200 (Meta, ready-made, 615M parameters, 200 languages).**
One big model for 200 languages, which **includes Egyptian Arabic as an output language**. We ask it for Egyptian, with **no training**.
*Why:* to test whether a big multilingual model already knows Egyptian.

**M5 — MarianMT fine-tuned on our Egyptian data (trained by us).**
We took **M3** and **trained it 3 more epochs on our 23,714 Egyptian pairs** on the laptop GPU. Same model as M3, but it has now seen Egyptian.
*Why:* **M3 vs M5 is the cleanest answer to RQ1**: same architecture, the only difference is the Egyptian training data.

---

## Part 4 — How we measured (metrics)
| Metric | Simple meaning | Why we use it |
|---|---|---|
| **chrF++** (our main metric) | Compares the output with the human translation **letter-chunk by letter-chunk** (plus word pairs). 0–100, higher is better | Arabic glues prefixes onto words (*ماتلمسش*, *وبيقول*). If one letter differs, BLEU counts the **whole word** as wrong; chrF++ gives **partial credit**. Fairer for Arabic |
| **BLEU** | Compares **whole words and word sequences** (1–4 words) with the human translation. 0–100 | The standard MT metric, so others can compare with us. Harsh on Arabic |
| **Egyptian % / MSA %** | % of output sentences that contain typical Egyptian words (مش، ده، عايز، فين…) or typical Standard Arabic words (ليس، هذا، يريد، أين…) | BLEU/chrF don't tell you **which kind of Arabic** the model writes. RQ1 is about dialect, so we measure it directly |
| **Bootstrap test** | Re-sample the test set 1,000 times and check how often the best model still wins | Shows that the difference between models is **real, not luck** |

- **Important detail:** before scoring, we pass **both** the model output and the human translation through **our Milestone 1 normalisation** (أ/إ/آ → ا, ى → ي, Arabic digits → 0–9). Writing *انا* or *أنا* is then not counted as a mistake. Experiment 3 shows how much this matters.
- **Why are the scores "low"?** Translation scores are always much lower than classification accuracy. A sentence can be translated correctly in many different ways, but we compare with **only one** human translation. Egyptian has no fixed spelling, which makes it even harder. That's why we compare **models against each other** rather than reading the numbers alone.

---

## Part 5 — Things we did carefully (say these, they impress)
1. **The same test set for every model**: the official test split after our M1 cleaning, 1,695 sentences.
2. **All choices made on dev, never on test**: the best TF-IDF representation, IBM's threshold, the best fine-tuning epoch.
3. **We found and fixed a leakage problem.** Our first dev set had **86/1,000 sentences that were also in training**, because the corpus repeats short conversational lines. We rebuilt dev from sentences that occur only once, so dev ∩ train = 0.
4. **Near-duplicates analysis:** about 4% of test sentences have an almost identical sentence in training (*"No! No!"*). That's the nature of conversation data, and dev has the same profile. It explains why the simple translation memory isn't terrible.
5. **The GPU memory problem we solved:** fine-tuning crashed on the laptop. We measured that the model needs only 0.86 GB, but Apple's GPU cache grew to 10.5 GB because every batch had a different length. We fixed it with padding to multiples of 32, clearing the cache, and gradient accumulation (2 × 16 = 32 sentences per update, so the maths is unchanged).

## Part 6 — Our results, simply
**The scoreboard (main metric chrF++, higher = better, same 1,695 test sentences):**

| Rank | Model | chrF++ | What it means |
|---|---|---|---|
| 1 | **M5 fine-tuned by us** | **37.23** | Best. It writes Egyptian like a human |
| 2 | M1 translation memory | 30.78 | Good only when a very similar sentence was in training |
| 3 | M2 IBM Model 1 | 24.86 | Right Egyptian words, wrong grammar and order |
| 4 | M4 NLLB (big, asked for Egyptian) | 24.28 | Half Egyptian, half Standard Arabic, and slow |
| 5 | M3 general Marian | 21.39 | Writes Standard Arabic, so it doesn't match Egyptian references |

**The 8 experiments, one line each:**
- **E1 — which model is best?**
  - M5 is best, and it wins in 100% of 1,000 bootstrap re-samples, so the win is not luck.
- **E2 — RQ1: does Egyptian data matter?** Yes.
  - The same Marian model goes from 21.39 to 37.23 after our training.
  - Its Egyptian words go from 0.2% to 56.4% (humans: 57.5%).
  - Just *asking* for Egyptian doesn't work: Marian's `>>arz<<` tag changes nothing, and NLLB's Egyptian mode helps only a bit.
- **E3 — does our M1 spelling cleaning matter?**
  - It adds about 1–3 points to every model, because *انا* and *أنا* stop counting as different.
  - The **ranking doesn't change**, so it is fair to all models.
- **E4 — best way to find similar sentences for M1?**
  - Sentence embeddings (meaning) 33.63 > character TF-IDF 30.78 > word TF-IDF 29.55.
- **E5 — how much data do we need?**
  - M5 with only 25% of the data already reaches 32.99, most of the gain.
  - The translation memory needs all the data.
  - IBM barely improves.
- **E6 — settings.**
  - Dev score kept rising for 3 epochs (35.29 → 36.87 → 37.56), so more epochs would probably help.
  - Beam 4 is best; beam 8 is 2× slower for no gain.
  - Greedy (beam 1) is 5× faster and only 1 point worse.
- **E7 — RQ2: signs, menus, medicine (40 sentences).**
  - M5 is still best (43.29).
  - The translation memory collapses (13.04).
  - **But** M5 made dangerous mistakes:
    - *"Take one tablet twice a day"* → "take a second sheet a day";
    - *"Shake well"* → "dance well" (ارقصي);
    - times were cut off.
  - So VEO must always read the original text for medicine and numbers too.
- **E8 — fixing the loops.**
  - Sometimes M5 repeats one word forever (*لا، لا، لا…*): 12 of 1,695 sentences.
  - We tested 2 fixes on dev. `no_repeat_ngram_size=3` (never repeat the same 3 pieces) removed **all 12 loops** and even raised the score a little (37.40).

**Why does the translation memory have a higher BLEU (19.23) than M5 (14.58)?**
- About 4% of test sentences have an almost identical sentence in training. For those, the memory copies a perfect human translation.
- BLEU only rewards exact word matches, so it loves that.
- For new sentences, the memory gives the translation of a *different* sentence.
- We chose chrF++ as the main metric **before** seeing results, because it is fairer for Arabic words.
- E5 and E7 show that the memory fails on new text.

**Error analysis (25 worst sentences of M5):**

| Type | Count | Example |
|---|---|---|
| Reference is wrong (dataset noise: the "translation" is a different subtitle line) | 6 | *"My brother got married two years ago"* → reference *"ايه الجمال ده!"*; our output *اخويا اتجوز من سنتين* was correct |
| Correct, but worded differently from the single reference | 5 | *مش شغلي* vs *ماليش علاقة بالموضوع* |
| Repetition loop | 4 | *لا، لا، لا…* (fixed in E8) |
| Wrong meaning | 4 | *"It'd be an honor"* → *الحمدلله* |
| Idioms translated word by word | 3 | *"The early bird catches the prey"* → *العصفور البكر مسك الفريسة* |
| English words Egyptians keep (code-switching) | 2 | *dating app*, *EPG* |
| Too formal (Standard Arabic) word | 1 | *علم الوراثة* instead of *جينات* |

- **The big lesson:** **11 of 25 "errors" are not really the model's fault.** The metric compares against **one** human translation, and some of those are wrong, so the real quality is better than the numbers say.
- **Pattern across types:** English "you" has no gender, so the model often guessed **feminine** (*إنتي، تعالي، ادفعي*).

---

## Part 7 — Questions the teacher will probably ask (with answers)
**Q: Why machine translation? Why not classification?**
A: Milestone 1 defined VEO's NLP task as English → Egyptian translation. Milestone 2 must build on Milestone 1.

**Q: Which model is your baseline and which is advanced?**
A: Baselines are M1 (translation memory) and M2 (IBM Model 1). Advanced are M3 and M4 (pretrained Transformers) and M5 (Transformer fine-tuned by us).

**Q: Why chrF++ and not accuracy or BLEU?**
- Accuracy doesn't apply: a sentence has many correct translations.
- BLEU counts a whole Arabic word as wrong if one letter differs, but Arabic glues pieces onto words. chrF++ compares character pieces, so it gives partial credit.
- We still report BLEU so others can compare with us.

**Q: How do you know there is no data leakage?**
- Test sentences that appeared in training were removed in Milestone 1 (129 of them).
- Our first dev set had 86 leaked sentences. We caught it and rebuilt dev from sentences that appear only once.
- We check in code that dev ∩ train = 0 and test ∩ train = 0.
- All choices were made on dev; test was used only for final scores.

**Q: What exactly did fine-tuning do?**
- We started from M3, which knows English → Standard Arabic, and trained it 3 more passes (epochs) over our 23,714 Egyptian pairs.
- Each step shows English, compares the model's Arabic with the human Egyptian, and adjusts the weights to reduce the error (the loss).
- Loss went 3.42 → 2.59 → 2.32. We kept the epoch with the best dev score.

**Q: What are the hyper-parameters, and why these values?**
- Learning rate 5e-5, batch 32, 3 epochs, AdamW with weight decay 0.01, 5% warm-up. These are the usual safe values for fine-tuning Marian/Transformer translators.
- Epochs and beam size were checked in E6.
- Batch 32 is done as 2×16 (gradient accumulation) only to fit in laptop memory; the maths is the same.

**Q: What is IBM Model 1 / EM?**
- It learns a dictionary from sentence pairs without anyone labelling word links.
- **E-step:** guess how likely each English word goes with each Arabic word.
- **M-step:** recount with those guesses.
- Repeat 10 times. The probabilities get sharper each time.

**Q: What is a translation memory / TF-IDF?**
- It finds the most similar training sentence and returns its human translation.
- TF-IDF turns a sentence into numbers, where rare words count more than common words.
- Cosine similarity finds the closest one.

**Q: What does the bootstrap test show?**
- We randomly re-draw the 1,695 test sentences (with repeats) 1,000 times and recompute scores.
- M5 won every time, so the difference is not luck.

**Q: Why does the IBM model have the most "Egyptian words"?**
- It outputs common Egyptian words one by one (*ده، مش*), but with no grammar.
- So the dialect % shows *which* Arabic is used, not *quality*. That's why we read it together with chrF++.

**Q: Your scores look low. Is the model bad?**
- Translation scores are always much lower than classification accuracy, because there are many correct translations and we compare with only one.
- The error analysis showed that 11 of the 25 worst cases were correct outputs or wrong references.
- What matters is the **comparison**: M5 is 15.8 points above the same model without Egyptian training.

**Q: What would you improve?**
1. Remove misaligned pairs using a cross-lingual similarity model (e.g. LaBSE).
2. Train more epochs (dev was still rising).
3. Add sign/medicine data.
4. Keep English terms and numbers unchanged.
5. Default to the masculine/neutral form for signs.
6. Run a small human evaluation by native speakers.

**Q: Why not use NLLB, it's bigger?**
- It is 8× bigger and about 5× slower, only partly Egyptian (17% of its sentences still use Standard Arabic words), and non-commercial licence.
- Our small fine-tuned model beats it by 13 points.

**Q: Who made the 40 signs test sentences?**
- We wrote them ourselves as VEO-style examples, with Egyptian translations.
- It's small, so we treat it as indicative only (we say this in the report).

**Q: How does this connect to the glasses?**
- The camera image goes through OCR (text reading), which gives English text. Our translator turns it into Egyptian, and text-to-speech reads it aloud.
- Milestone 2 evaluates the translation step on its own.

---

## Part 8 — Who presents what
| Member | Presents | Must be able to explain |
|---|---|---|
| **Yousuf** | M1 translation memory, M2 IBM Model 1, E3, E5, comparison table and figures | TF-IDF, cosine similarity, EM, why the memory has high BLEU, the data-size curve |
| **Hany** | M3, M4, M5 fine-tuning, E1, E2, E6, best model | Transformer, encoder–decoder, fine-tuning, hyper-parameters, beam search, RQ1 answer, GPU memory fix |
| **Marawan** | Metrics, dev/test split and leakage, bootstrap, E4, E7, E8, error analysis | chrF++ vs BLEU, leakage fix, bootstrap, embeddings, RQ2 answer, the 7 error types, the loop fix |

**Everyone** must know: the task, the dataset numbers (24,714 / 1,695), the best model and its score (37.23), RQ1 and RQ2 answers, and the main error lesson (11/25 are reference problems).

**Before submitting, all three must check `veo_signs_test.tsv`** (40 lines). The Egyptian translations must be how *you* would really say them. If you change any, tell me and I'll re-run E7.

