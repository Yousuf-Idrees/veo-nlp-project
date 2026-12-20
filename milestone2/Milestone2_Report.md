# VEO — Milestone 2: Model Development, Experiments and Analysis
**Task:** Machine translation, English → Egyptian Arabic (continuing Milestone 1)  
**Team:** Yousuf Idrees (23-101077) · Hany Yasser (23-101107) · Marawan Khaled (23-101296)  
**Code:** `Milestone2_Notebook.ipynb`. All numbers in this report are produced by that notebook.

---

## 1. Recap and goal
**The project.** VEO is a pair of smart glasses for blind and visually impaired Egyptians. It reads English text (signs, menus, medicine labels) and speaks it in **Egyptian Arabic**, the dialect people actually speak. In Milestone 1 we defined the task as **machine translation English → Egyptian Arabic**.

**Data.** We used the *IbrahimAmin/arz-en-parallel-corpus* (26,851 sentence pairs, MIT licence). After our Milestone 1 cleaning:

- **24,714 training pairs** and **1,695 test pairs**;
- removed: 190 length mismatches, 19 rows without Arabic, 3 rows with Arabic inside the English, 2 empty rows, and 129 test sentences that also appeared in training.

**Research questions.**

- **RQ1:** is a model trained on Egyptian data better than a general English → Arabic model?
- **RQ2:** do the models still work on VEO-style text (signs, labels, menus), which differs from the conversational training data?

**Evaluation protocol** (the same for every model and experiment):

- **Dev split.** 1,000 dev pairs are taken from the training split. They are sampled only from English sentences that occur **once**. Our first attempt leaked: 86/1,000 dev sentences also appeared in training, because subtitles repeat short lines. We detected and fixed this, and now dev ∩ train = 0 and test ∩ train = 0.
- **Final training set:** 23,714 pairs.
- **Test set:** the same **1,695 test pairs for every model**. All settings were chosen on **dev**, never on test.
- **Near-duplicates:** about 4% of test sentences (4.1%) have a near-identical English sentence in training (character TF-IDF cosine ≥ 0.95). Dev has the same profile (4.6%), which comes from the conversational corpus.

## 2. Evaluation metrics and justification
| Metric | What it measures | Why we use it |
|---|---|---|
| **chrF++** (main) | Character n-gram (+ word bigram) overlap with the reference, 0–100 | Arabic attaches prefixes and suffixes to words (*ماتلمسش*, *وبيقول*). BLEU counts a whole word as wrong when one letter differs; chrF++ gives partial credit, and it correlates better with human judgement for morphologically rich languages (Popović, 2017). |
| **BLEU** | Word n-gram (1–4) overlap | The standard MT metric, reported for comparability with the literature. |
| **Egyptian % / MSA %** | Share of output sentences with at least one typical Egyptian word (*مش، ده، عايز، فين…*) or Standard-Arabic word (*ليس، هذا، يريد، أين…*) | RQ1 is about **dialect**. BLEU/chrF do not show which variety a model writes, so we measure it directly. Human references: 57.5% Egyptian, 4.8% MSA. |
| **Paired bootstrap** | 1,000 resamples of the test set; how often the best model still wins (Koehn, 2004) | Shows whether differences are statistically reliable. |

- Both outputs and references pass through the **same Milestone 1 normalisation** before scoring (alef forms unified, final yaa unified, Arabic digits converted, tokenisation), so spelling variants are not counted as errors. Its effect is measured in E3.
- Scores use **sacreBLEU** at corpus level.
- Accuracy/F1 do not apply, because translation is a generation task with many correct answers.

## 3. Models
We built **five models**: two baselines, a classical statistical model, two pretrained Transformers, and one Transformer fine-tuned by us.

| | Model | Type | Training | Key configuration |
|---|---|---|---|---|
| **M1** | Translation memory | **Baseline**, retrieval | Our 23,714 pairs | TF-IDF over **character 2–4-grams** (chosen on dev over word 1–2-grams: chrF++ 28.27 vs 28.05); cosine similarity; returns the Egyptian side of the nearest training sentence |
| **M2** | IBM Model 1 | Classical statistical MT (Brown et al., 1993) | EM on our pairs | 10 EM iterations; word-by-word translation keeping the most probable Arabic word; `min_prob=0.05` (chosen on dev from 0.02/0.05/0.1/0.2) |
| **M3** | MarianMT `opus-mt-en-ar` | **Advanced**: Transformer encoder–decoder, 76M parameters | Pretrained (mostly MSA), zero-shot | Tag `>>ara<<`, beam 4, max 128 new tokens |
| **M4** | NLLB-200 distilled | **Advanced**: multilingual Transformer, 615M parameters | Pretrained, zero-shot | Target language `arz_Arab` (Egyptian), beam 4 |
| **M5** | MarianMT **fine-tuned** | **Advanced**: transfer learning | **Fine-tuned by us** on our 23,714 Egyptian pairs | AdamW, lr 5e-5, weight decay 0.01, 5% warm-up and linear decay, batch 32 (2×16 gradient accumulation), 3 epochs (best dev epoch kept), max length 128, gradient clipping 1.0, seed 42, tag `>>arz<<`, beam 4 |

**Rationale for each model.**

- **M1** is the simplest data-driven method and shows how much simply "remembering" the corpus gives.
- **M2** is the historical foundation of statistical MT. It learns a bilingual dictionary without supervision but has no word order or context.
- **M3** is the **general model of RQ1**.
- **M4** tests whether a large multilingual model already knows Egyptian.
- **M5** is the same network as M3 plus our Egyptian data, so **M3 vs M5 isolates the effect of Egyptian training (RQ1)**.

**Training detail (M5).** We trained on a laptop GPU (Apple M5, 16 GB).

- **Problem:** the first runs ran out of memory. Our measurements showed that the model needed only 0.86 GB, but the GPU's cache grew to 10.5 GB because every batch had a different length.
- **Fix:** pad lengths to multiples of 32, clear the cache periodically, and use gradient accumulation (2 × 16). The effective batch is still 32, so the optimisation is unchanged.
- **Cost:** each epoch takes about 9–10 minutes.

![Fig 1](m2_outputs/fig1_models.png)

## 4. Experiments
### E1 — Main model comparison

- **Objective:** find the best model.
- **Setup:** all models on the same 1,695 test sentences, with settings chosen on dev.

| Model | BLEU | chrF++ | Egyptian % | MSA % | sec / 100 sentences |
|---|---|---|---|---|---|
| M1 Translation memory | **19.23** | 30.78 | 49.6 | 4.0 | 0.1 |
| M2 IBM Model 1 | 3.04 | 24.86 | 65.1 | 3.1 | 0.0 |
| M3 MarianMT (general) | 2.61 | 21.39 | 0.2 | 47.2 | 7.9 |
| M4 NLLB-200 (Egyptian) | 4.12 | 24.28 | 33.7 | 17.1 | 50.9 |
| **M5 MarianMT fine-tuned** | 14.58 | **37.23** | 56.4 | 5.1 | 10.6 |
| *(human reference)* | – | – | *57.5* | *4.8* | – |

**Results.**

- M5 has the best chrF++ by a wide margin. In the paired bootstrap it beats **every** other model in **100%** of 1,000 resamples.
- The translation memory has the highest **BLEU**. On the roughly 4% of near-duplicate test sentences it returns a perfect human translation, which BLEU (exact 4-gram matches) rewards strongly. On new sentences it returns a translation of a different sentence.
- chrF++ was fixed as the main metric before the experiments, and M1's weakness on new text is confirmed in E5 and E7.

### E2 — Egyptian or Standard Arabic? (RQ1)

- **Objective:** does Egyptian training, or simply asking for Egyptian, change the variety and the quality?
- **Setup:**
  - NLLB with target `arb_Arab` (MSA) vs `arz_Arab` (Egyptian);
  - MarianMT base with tag `>>ara<<` vs `>>arz<<`, vs fine-tuned.

| System | BLEU | chrF++ | Egyptian % | MSA % |
|---|---|---|---|---|
| NLLB → Standard Arabic | 2.78 | 21.79 | 0.2 | 48.3 |
| NLLB → Egyptian | 4.12 | 24.28 | 33.7 | 17.1 |
| MarianMT base, `>>ara<<` | 2.61 | 21.39 | 0.2 | 47.2 |
| MarianMT base, `>>arz<<` | 2.63 | 21.31 | 0.2 | 47.1 |
| **MarianMT fine-tuned on Egyptian** | **14.58** | **37.23** | **56.4** | **5.1** |

**Discussion.**

- Marian's Egyptian tag alone changes nothing; the model was trained with almost no Egyptian data.
- NLLB's Egyptian mode moves output towards Egyptian (+2.5 chrF++) but still mixes in MSA.
- Fine-tuning on our data gives **+15.8 chrF++** and a dialect profile almost identical to the human references (Fig 2).

![Fig 2](m2_outputs/fig2_dialect.png)

### E3 — Effect of our Milestone 1 preprocessing on evaluation

- **Objective:** is the M1 spelling normalisation needed, and is it fair to all models?
- **Setup:** each model's outputs are scored without and with normalisation.

| Model | chrF++ raw | chrF++ normalised | Gain | BLEU raw | BLEU normalised |
|---|---|---|---|---|---|
| M1 | 29.53 | 30.78 | +1.25 | 17.76 | 19.23 |
| M2 | 22.17 | 24.86 | +2.69 | 2.23 | 3.04 |
| M3 | 19.33 | 21.39 | +2.06 | 1.80 | 2.61 |
| M4 | 22.17 | 24.28 | +2.11 | 3.03 | 4.12 |
| M5 | 34.71 | 37.23 | +2.52 | 11.33 | 14.58 |

**Discussion.**

- Normalisation removes 1.3–2.7 chrF++ of pure spelling penalties (e.g. *انا* vs *أنا*), which matter for Egyptian because it has no fixed spelling.
- The **ranking of the models is identical** with and without it, so the normalisation favours no model.
- M1 gains least because it copies human-written text, whose spelling already matches the references.

### E4 — Text representation for the retrieval baseline

- **Objective:** which representation finds the most useful similar sentence?
- **Setup:** the M1 method with word TF-IDF, character TF-IDF, and **sentence embeddings** from a pretrained Transformer encoder (MiniLM, Reimers & Gurevych, 2019).

| Representation | dev BLEU | dev chrF++ | test BLEU | test chrF++ |
|---|---|---|---|---|
| TF-IDF word 1–2-grams | 16.89 | 28.05 | 18.77 | 29.55 |
| TF-IDF char 2–4-grams | 16.15 | 28.27 | 19.23 | 30.78 |
| Sentence embeddings (MiniLM) | **20.21** | **32.22** | **21.83** | **33.63** |

**Discussion.**

- Character n-grams beat word n-grams slightly, because they match word variants (*walk/walking*).
- Semantic embeddings are clearly best (+2.9 chrF++ over character TF-IDF on test), because they match **meaning** (*"I'm exhausted"* ≈ *"I'm very tired"*).
- Even so, retrieval stays well below the fine-tuned translator (37.23), because it cannot compose new sentences.

### E5 — Effect of training data size

- **Objective:** how quality grows with the amount of Egyptian data.
- **Setup:**
  - M1/M2 retrained on 10/25/50/100% of training;
  - M5 fine-tuned on 25% and 100% (0% = the base model);
  - all scored on the same test set (chrF++).

| Train data | 0% | 10% | 25% | 50% | 100% |
|---|---|---|---|---|---|
| M1 Translation memory | – | 17.04 | 19.79 | 23.55 | 30.78 |
| M2 IBM Model 1 | – | 21.25 | 23.05 | 23.74 | 24.86 |
| M5 MarianMT fine-tuned | 21.39 | – | 32.99 | – | 37.23 |

**Discussion.**

- The translation memory depends heavily on data size: it can only copy what it has seen.
- IBM Model 1 saturates early because its word-by-word model is too simple.
- The fine-tuned Transformer gains most from the first 25%: +11.6 of its total +15.8. Pretraining makes it **data-efficient**, and it still improves with more data.

![Fig 3](m2_outputs/fig3_data_size.png)

### E6 — Hyper-parameters: training epochs and beam size (dev set)
**Training epochs:**

| Epoch | Train loss | dev BLEU | dev chrF++ |
|---|---|---|---|
| 1 | 3.42 | 12.54 | 35.29 |
| 2 | 2.59 | 14.44 | 36.87 |
| 3 | 2.32 | 14.98 | **37.56** |

**Beam size:**

| Beam size | dev BLEU | dev chrF++ | sec / 100 sentences |
|---|---|---|---|
| 1 (greedy) | 14.38 | 36.59 | 2.0 |
| **4** | **14.98** | **37.56** | 10.1 |
| 8 | 14.86 | 37.44 | 19.5 |

**Discussion.**

- Dev chrF++ is still rising at epoch 3, with no overfitting yet, so more epochs would probably help. This is limited by laptop time.
- Beam 4 is best. Beam 8 costs twice the time for no gain.
- Greedy decoding is 5× faster for −1.0 chrF++, an option if VEO needs lower latency.

![Fig 4](m2_outputs/fig4_epochs.png)

### E7 — Signs, labels and menus (RQ2: domain shift)

- **Objective:** how do models trained or evaluated on conversation behave on VEO-style short written text?
- **Setup:** 40 VEO-style sentences (12 signs, 7 menu items, 7 medicine instructions, 6 labels, 8 notices) with Egyptian references written by the team (`veo_signs_test.tsv`).

| Model | chrF++ conversation (test) | chrF++ signs/labels | Change |
|---|---|---|---|
| M1 Translation memory | 30.78 | 13.04 | −17.74 |
| M2 IBM Model 1 | 24.86 | 19.63 | −5.23 |
| M3 MarianMT (general) | 21.39 | 32.58 | +11.19 |
| M4 NLLB-200 (Egyptian) | 24.28 | 34.59 | +10.31 |
| **M5 MarianMT fine-tuned** | 37.23 | **43.29** | +6.06 |

**Discussion.**

- **The models that rely only on our data collapse.** The translation memory returns unrelated film lines.
- **The pretrained Transformers do better on signs than on conversation**, because short formal text is close to their pretraining data, and M5 remains best.
- **The remaining M5 errors are safety-relevant:**
  - *"Take one tablet twice a day"* → *خد لوح تاني في اليوم* ("take a second sheet a day");
  - *"Shake well"* → *ارقصي كويس* ("dance well");
  - *"Toilets"* → *الطوابع* ("stamps");
  - times are cut off (*"from 4 to 8 pm"* → *من الساعة 4:*);
  - feminine imperatives for signs (*ادفعي / شدي*).
- **Caveat:** with only 40 sentences the result is indicative.

![Fig 5](m2_outputs/fig5_domain.png)

### E8 — Fixing repetition loops (motivated by the error analysis, Section 6)

- **Objective:** remove the decoder repetition loops found in the error analysis.
- **Setup:** M5 with no constraint, `repetition_penalty=1.2`, or `no_repeat_ngram_size=3`; chosen on dev, measured once on test. A loop is an output of ≥ 6 words where one word is more than half of them.

| Decoding | dev chrF++ | dev loops | test chrF++ | test BLEU | test loops |
|---|---|---|---|---|---|
| No constraint (E1) | 37.56 | 4 | 37.23 | 14.58 | 12 |
| `repetition_penalty=1.2` | 37.59 | 2 | – | – | – |
| **`no_repeat_ngram_size=3`** (chosen) | **37.64** | **0** | **37.40** | 14.50 | **0** |

**Discussion.** Forbidding a repeated 3-token sequence removes **all** loops on dev and test and slightly improves chrF++. It is the decoding setting we recommend for VEO.

## 5. Comparative analysis
| Rank | Model | chrF++ (test) | BLEU (test) | chrF++ (signs) | Egyptian % | MSA % | Speed (s/100) | Size |
|---|---|---|---|---|---|---|---|---|
| **1** | **M5 MarianMT fine-tuned** | **37.23** | 14.58 | **43.29** | 56.4 | 5.1 | 10.6 | 76M |
| 2 | M1 Translation memory | 30.78 | **19.23** | 13.04 | 49.6 | 4.0 | 0.1 | – |
| 3 | M2 IBM Model 1 | 24.86 | 3.04 | 19.63 | 65.1 | 3.1 | 0.0 | – |
| 4 | M4 NLLB-200 (Egyptian) | 24.28 | 4.12 | 34.59 | 33.7 | 17.1 | 50.9 | 615M |
| 5 | M3 MarianMT (general) | 21.39 | 2.61 | 32.58 | 0.2 | 47.2 | 7.9 | 76M |

**Best model: M5, with `no_repeat_ngram_size=3` (E8).**

- It has the best chrF++ on **both** test sets.
- Its lead is statistically reliable (bootstrap 100% vs every model).
- Its dialect profile matches human Egyptian references (56.4% / 5.1% vs 57.5% / 4.8%).
- It is small and fast enough for a laptop.

**Points to note.**

- **M1 BLEU.** The translation memory's higher BLEU comes from exact copies of near-duplicates. It fails on new text (E5, E7).
- **IBM dialect score.** IBM Model 1's high "Egyptian %" shows that dialect markers must be read together with quality. It outputs Egyptian words, but with no grammar.
- **NLLB.** It is the strongest zero-shot model on signs, but it is 8× larger, 5× slower than M5, only partly Egyptian, and licensed for non-commercial use.

## 6. Error analysis
**Method.**

- **Which cases:** the 25 test sentences with the lowest sentence-level chrF++ from the best model (M5), among sentences with ≥ 4 English words. Very short replies are ambiguous by nature.
- **Labelling:** each case was read manually and given a category and a likely cause.
- **Full test set:** automatic checks over all 1,695 sentences show how frequent each pattern is overall.

| # | English | Expected (reference) | Actual (M5 output) | chrF++ | Category | Likely cause |
|---|---|---|---|---|---|---|
| 1 | Stop being so rude! | احترم بقى | لا، لا، لا، لا، لا، لا، لا، لا، لا، لا،  … (loop) | 0.4 | Repetition loop | Decoder fell into a loop repeating 'لا،' until the length limit; no meaning produced |
| 2 | You can calm down. | متتوتريش! | اهدي. | 1.7 | Valid paraphrase (reference wording differs) | Output 'اهدي' (calm down) is correct; reference uses a different phrase 'متتوتريش' (don't stress), so chrF++ sees no overlap |
| 3 | I better get the sack and put it over my shoulders. | أحسن لي أجيب الشوال وأحطه على كتافي. | أه، أه، أه، أه، أه، أه، أه، أه، أه، أه،  … (loop) | 1.8 | Repetition loop | Longer sentence with rare words (sack, shoulders); decoder looped on 'أه،' instead of translating |
| 4 | I think I'm just blunt. | يمكن الكلام موصلكيش صح عشان أنا طروبش | لا، لا، لا، لا، لا، لا، لا، لا، لا، لا،  … (loop) | 2.2 | Repetition loop | Decoder looped on 'لا،'; 'blunt' is rare and the reference is a long free rendering |
| 5 | That's so nice of you. | تسلم إيدك يا أبلة | حلو أوي. | 3.0 | Idiom / cultural expression | Politeness formula translated literally ('حلو أوي' = very nice); Egyptian uses the fixed formula 'تسلم إيدك' |
| 6 | Go and get some rest. | مانمتش بقالك قد إيه؟ | استريحي شوية. | 3.1 | Misaligned reference (dataset noise) | Reference ('how long since you slept?') is a different sentence; output 'استريحي شوية' is a correct translation |
| 7 | It's not my business | ماليش علاقة بالموضوع | مش شغلي | 4.1 | Valid paraphrase (reference wording differs) | Both 'مش شغلي' and 'ماليش علاقة بالموضوع' mean 'not my business'; single-reference metric penalises the synonym |
| 8 | You're a package deal now. A package like this one here. | باكدج زي ده. | أنت بقى بقى بقى بقى بقى بقى بقى بقى بقى  … (loop) | 4.4 | Repetition loop | Decoder looped on 'بقى'; reference also covers only the second half of the English |
| 9 | Get a new boyfriend? | رجل المرحلة؟ رجل المرحلة. | نجيب حبيب جديد؟ | 4.7 | Valid paraphrase (reference wording differs) | Output is a faithful translation; reference is a creative slang rendering ('رجل المرحلة') |
| 10 | Raeefa, you're full of surprises. | عشنا وشوفنا | رئيفة، إنتي كويسة المفاجآت. | 4.9 | Idiom / cultural expression | 'full of surprises' translated word-for-word into an ungrammatical phrase; reference uses the Egyptian idiom 'عشنا وشوفنا' |
| 11 | Reda, where are you? Be careful. | اصبحت ضيف الله وضيف الله لا يضام | رضا، إنتي فين؟ | 4.9 | Misaligned reference (dataset noise) | Reference is unrelated text; output also drops 'Be careful' and uses feminine 'إنتي' for a male name |
| 12 | She's up there, and there, and there, and there. | وبعدين أمي أمي أمي ! | هي فوق هناك و هناك و هناك و هناك | 5.0 | Misaligned reference (dataset noise) | Reference ('then my mother, my mother') does not match; output is a faithful translation |
| 13 | When he woke up he said, “Did you get up early? | اكلنا و بعد كده رحنا وسط البلد. | ولما صحى قالي: "صحيتي بدري؟" | 5.1 | Misaligned reference (dataset noise) | Reference ('we ate then went downtown') is another subtitle line; output is correct |
| 14 | You're cooler than I thought! | طلعتي جامدة بقى | إنت أحلى من اللي كنت فاكر! | 5.1 | Valid paraphrase (reference wording differs) | Output is acceptable ('أحلى' = nicer); reference uses slang 'جامدة' for 'cool' |
| 15 | Not a big deal. | إيه المشكلة يعني؟ | مش حاجة مهمة. | 5.3 | Valid paraphrase (reference wording differs) | Correct translation ('مش حاجة مهمة'); reference is a rhetorical question with the same intent |
| 16 | The early bird catches the prey. | وآخر واحد بياخد منابه | العصفور البكر مسك الفريسة. | 5.3 | Idiom / cultural expression | Proverb translated literally ('العصفور البكر مسك الفريسة'); reference uses a different Egyptian saying |
| 17 | but that is just genetics | لأن دي جينات | بس ده مجرد علم الوراثة | 5.4 | Formal / MSA-style wording | Chose the formal term 'مجرد علم الوراثة' (the science of genetics) instead of everyday 'جينات' |
| 18 | I said, "They should be home." | أنا قولت زمانهم روحوا زمانهم روحوا | فقلتلهم: "يبقوا في البيت". | 5.5 | Wrong meaning | 'should be home' (expectation: 'زمانهم روحوا') translated as an order ('يبقوا في البيت'); modal verb ambiguity |
| 19 | I don't want to use a dating app! | ايه dating app وبتاع؟ | أنا مش عايزة أستخدم تطبيق المواعيد | 5.6 | Code-switching / English term | Reference keeps the English 'dating app' (code-switching); model translated it, and wrongly ('تطبيق المواعيد' = appointments app) |
| 20 | But if you think about it | لكن أنا وشكري، أظن ممكن يبقى | بس لو فكرتي في الموضوع | 5.7 | Misaligned reference (dataset noise) | Sentence fragment; reference continues a different fragment ('me and Shukri…'); output is correct |
| 21 | It'd be an honor. | طبعا، ده أنا يشرفني. | الحمدلله. | 5.7 | Wrong meaning | 'It'd be an honor' became 'الحمدلله' (thank God): the model replaced it with a frequent subtitle formula |
| 22 | My brother got married two years ago. | ايه الجمال ده! | اخويا اتجوز من سنتين. | 5.7 | Misaligned reference (dataset noise) | Reference ('how beautiful!') is unrelated; output 'اخويا اتجوز من سنتين' is a perfect Egyptian translation |
| 23 | And what about the EPG? | وأنا طالب EPG | و إي بي جي إيه؟ | 5.8 | Code-switching / English term | Acronym 'EPG' transliterated into Arabic letters; Egyptians keep such terms in English letters |
| 24 | Come on and follow me. | اتفضلوا! | تعالي وريني. | 5.8 | Wrong meaning | 'follow me' translated as 'show me' ('وريني') |
| 25 | Listen, I'm really sorry. | بصي، أنا آسفة بجد. | معلش، معلش، معلش. | 5.8 | Wrong meaning | 'I'm really sorry' became 'معلش، معلش، معلش' (never mind ×3) and 'Listen' was dropped |

![Fig 6](m2_outputs/fig6_errors.png)

**Automatic signals over the full test set (M5):**

| Signal | Sentences | % of test |
|---|---|---|
| Output contains MSA words while the reference is Egyptian | 60 | 3.5 |
| Reference keeps English words (code-switching) that the output lost | 32 | 1.9 |
| Output < 50% of reference length (omission) | 47 | 2.8 |
| Output > 200% of reference length | 23 | 1.4 |
| Repetition loops | 12 | 0.7 |
| Number in reference missing from output | 4 | 0.2 |

**Patterns and causes.**

1. **Reference problems (11/25):**
   - **6 misaligned references.** The "translation" is a neighbouring subtitle line.
   - **5 valid paraphrases.** The output is correct but worded differently from the single reference.
   - **Cause:** automatic subtitle alignment, which our length-based M1 cleaning cannot detect, combined with single-reference metrics. **Absolute scores therefore underestimate quality.**
2. **Repetition loops (4/25; 0.7% of test).** The most damaging error, since the user hears nothing useful. It was fixed in E8 (12 → 0).
3. **Wrong meaning (4/25).**
   - Ambiguous modals (*should* = expectation vs obligation).
   - Polite formulas replaced by frequent subtitle phrases (*"It'd be an honor"* → *الحمدلله*).
   - Confused verbs.
4. **Idioms and cultural expressions (3/25).** Proverbs and formulas are translated literally, although Egyptian has its own fixed expressions (*تسلم إيدك، عشنا وشوفنا*).
5. **Code-switching (2/25; 1.9% of test).** Egyptians keep English terms (*dating app*, *EPG*); the model translates or transliterates them.
6. **Formal (MSA) wording (1/25; 3.5% of test).** Fine-tuning did not remove every Standard-Arabic habit.
7. **Pattern across categories: gender.** English *you* has no gender. In 7/25 outputs the model chose feminine forms, once for a male name (*رضا، إنتي فين؟*), and also for signs (*ادفعي*).

**Suggested improvements.**

1. Filter misaligned pairs with cross-lingual similarity (e.g. LaBSE) before training and testing.
2. Use multiple references or a small human evaluation.
3. Use `no_repeat_ngram_size=3` (done in E8).
4. Train for more epochs (dev was still improving).
5. Copy Latin-script terms and all numbers and times unchanged.
6. Use masculine/neutral imperatives for signs.
7. Add a small amount of sign, label and medicine data.
8. **For VEO:** always also read the original text for medicine, numbers and times. The translation is not reliable enough for safety-critical content.

## 7. Conclusions

- **RQ1: yes.** Training on Egyptian data clearly beats a general model. The same MarianMT network improves from 21.39 to 37.23 chrF++ and switches from MSA to Egyptian. Prompting a general model for Egyptian is not enough: Marian's tag has no effect and NLLB is only partly Egyptian.
- **RQ2: partly.** On signs and labels the fine-tuned model is still the best (43.29), and retrieval collapses. But the remaining errors on medicine, numbers and times are safety-critical, so VEO must pair translation with reading the original text.
- **Limitations:**
  - one reference per sentence, with misaligned references in the test set;
  - the signs set is small (40) and its references were written by the team;
  - the dialect markers are a word-list heuristic;
  - only 3 epochs, limited by laptop time;
  - NLLB is licensed for non-commercial use only.
- **Next steps (Milestone 3):**
  1. clean the misaligned pairs;
  2. train longer with some sign-domain data;
  3. protect numbers and English terms;
  4. run a small human evaluation with native Egyptian speakers.

## 8. Team contributions
| Member | Contribution (Milestone 2) |
|---|---|
| **Yousuf Idrees** (23-101077) | Baselines: M1 translation memory and M2 IBM Model 1 (implementation and dev tuning). Experiments E3 (preprocessing) and E5 (data size). Comparison table and figures |
| **Hany Yasser** (23-101107) | Transformer models: M3 MarianMT, M4 NLLB-200 and M5 fine-tuning (training loop, GPU-memory fix). Experiments E1 (model comparison), E2 (RQ1 dialect), E6 (epochs/beam). Best-model justification |
| **Marawan Khaled** (23-101296) | Evaluation design: metrics, dev/test split, leakage check, bootstrap test. Experiments E4 (representation), E7 (signs set, RQ2) and E8 (repetition fix). Error analysis (25 cases) |

## 9. References

1. IbrahimAmin. *Egyptian Arabic – English Parallel Corpus* (MIT). huggingface.co/datasets/IbrahimAmin/arz-en-parallel-corpus
2. Hamed, I. et al. (2022). *ArzEn-ST: A Three-way Speech Translation Corpus for Code-Switched Egyptian Arabic–English.* WANLP 2022.
3. Al-Sabbagh, R. (2024). *ArzEn-MultiGenre: An aligned parallel dataset of Egyptian Arabic song lyrics, novels, and subtitles, with English translations.* Data in Brief.
4. Tiedemann, J. & Thottingal, S. (2020). *OPUS-MT — Building open translation services for the World.* EAMT 2020.
5. Junczys-Dowmunt, M. et al. (2018). *Marian: Fast Neural Machine Translation in C++.* ACL 2018 (demo).
6. NLLB Team (2022). *No Language Left Behind: Scaling Human-Centered Machine Translation.* arXiv:2207.04672.
7. Brown, P. et al. (1993). *The Mathematics of Statistical Machine Translation: Parameter Estimation.* Computational Linguistics 19(2).
8. Papineni, K. et al. (2002). *BLEU: a Method for Automatic Evaluation of Machine Translation.* ACL 2002.
9. Popović, M. (2017). *chrF++: words helping character n-grams.* WMT 2017.
10. Post, M. (2018). *A Call for Clarity in Reporting BLEU Scores.* WMT 2018.
11. Koehn, P. (2004). *Statistical Significance Tests for Machine Translation Evaluation.* EMNLP 2004.
12. Reimers, N. & Gurevych, I. (2019). *Sentence-BERT.* EMNLP 2019.
13. Wolf, T. et al. (2020). *Transformers: State-of-the-Art Natural Language Processing.* EMNLP 2020 (demo).
