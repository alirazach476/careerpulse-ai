# Phase 4: reading the ad text (NLP)

All numbers below were measured on this data. The hand-checked ones come from small samples read by one person (the assistant), so treat them as rough.

## What was built
| Part | Code | Output |
|---|---|---|
| Skill reading from ad text | `data_platform/nlp/taxonomy.py`, `text.py`, `extract.py`, `run.py` | `data/nlp/ads/`, `data/nlp/skills/`, tables `nlp.ad_text`, `nlp.ad_skill` |
| Job title cleaning (role and level) | `title_norm.py`, `roles.py` | `data/nlp/roles.parquet`, tables `nlp.role`, `nlp.title_role` |
| Meaning vectors (embeddings) | `embed.py` | `data/nlp/embeddings/`, tables `nlp.role_embedding`, `nlp.ad_embedding` (pgvector) |
| Repeated and near-repeated ads | `dedup.py` | `data/nlp/dedup/groups.parquet`, table `nlp.dup` |
| Evaluation | `scripts/eval_*.py`, `scripts/dedup_eval*.py`, `data/nlp_eval/` | `reports/nlp/*.json`, notebook `notebooks/nlp/03_text_reading.ipynb` |

Only ads with employer-written text are read (824,620 of them). AI-written ads and AI profiles are never read; a dbt test (`assert_text_skills_only_from_employer_text`) checks this.

Run order: `python -m data_platform.nlp.run`, `.roles`, `.embed roles`, `.embed ads` (GPU, about 2 hours), `.dedup` (15 to 25 minutes), then `.load` (all parts), then `bash scripts/dbt.sh build`.

## Skills
- A list of 331 skills in 15 groups with spellings (English only). Words are matched in order, up to 5 words long, keeping tokens such as C++, C#, .NET, CI/CD.
- Each hit gets a level (required, preferred, mentioned) from the section heading and cue words, and a confidence score. The score is a rough rule-based number, **not a probability**.
- Company-introduction sentences and standard paragraphs (equal-opportunity, how to apply) lower or drop the score. Letters like Go, R, C count only with another technology skill in the same sentence.
- A second approach (spaCy phrase matching on word stems) was built and compared. The list lookup scored better and ran about 15 times faster, so it is the one in use.
- Result: 7,379,987 skill hits in 824,620 ads, 30 minutes.

Measured (hand-labelled ads, one reader):
| Set | Precision | Recall | F1 | Level right |
|---|---|---|---|---|
| A: 26 ads, 101 skills, used while tuning | 0.73 | 0.91 | 0.81 | |
| B: 19 ads, 56 skills, drawn after tuning | 0.61 | 0.77 | 0.68 | 0.79 |
| B, only confidence 0.6 or more (what the dashboard uses) | 0.70 | 0.59 | 0.64 | |
| B, spaCy rules instead | | | 0.56 | |

Set B is the honest figure: about 6 in 10 found skills are right, and about 3 in 4 real skills are found. It is a very small test.

## Job titles
895,137 different titles became 468,440 roles. In 60 titles read by hand: 78% good, 5% too broad, 17% noise or wrong (place names or notice words left in). The Phase 3 job-field rules still drive the dashboard; roles are an extra key.

## Embeddings
Model `paraphrase-multilingual-MiniLM-L12-v2` (384 numbers per text, English and other languages). It ran in full precision, because half precision was 4 times slower on this GPU (Quadro T1000). Stored in PostgreSQL as half-precision vectors (pgvector). No search index yet: the dashboard does not search by meaning.

Measured: of the 5 nearest roles, how many share the job field (field read from titles by Phase 3 rules, never seen by the model)?
- Roles (5,059 roles, 1,000 queries): embedding 0.698, letter-group TF-IDF 0.663, random 0.068.
- Ads (30,000 ads, 1,000 queries): embedding 0.604, random 0.074. The pool came from a page-based database sample, so it may be clustered; read it as a sanity check only.

## Repeated ads
Ads are compared only inside blocks with the same employer, role and country. Three results:
- **Same vacancy** (merged, one kept): same place, same role, level and work type, and the leftover title words agree. The text must match at least 90% (5-word pieces), or 50 to 90% with embedding similarity of at least 0.95. If one title has extra words, the texts must be identical.
- **Family**: same role and text 90% or more, different place. Not merged; counted separately.
- Nothing is deleted. `nlp.dup.is_kept` marks one ad per group. The Phase 3 tables do **not** use it, so no count was changed.

Result: of 316,234 ads in candidate blocks, 5,855 are repeats in 4,632 groups; 129,621 ads sit in families.

### How good is it (hand-labelled ad pairs, one reader)
| Set | Pairs | Precision | Recall | False merges |
|---|---|---|---|---|
| A (dev, 57) first rule: text 85% + place | | 0.18 | | 27% |
| A, final rule | 57 | 1.00 | 0.60 | 0% |
| B (53), tuned on | | 0.86 | 0.60 | 2% |
| C (54), tuned on | | 0.57 | 0.80 | 6% |
| **D (54), drawn after the last change, not tuned on** | 54 | **0.59** | **1.00** | **16%** |

Set D is the honest figure: **about 4 in 10 merges are wrong**. The pairs were drawn from blocks that already share employer and role, so this is a hard sample; in all ads the share is much smaller, and repeats are only 0.7% of ads read.
Mistakes seen in D: shops of one employer in one city with different street addresses (the place key is the city); different numbered notices in the South African circulars; shift or language differences that live only in the text; "Japanese-speaker" added when the text is otherwise identical.
Mistake found and fixed on the way: the first rule merged ads that differed in level, work type or city (27% false merges). Four ads that appear twice in the input made a group with itself; fixed.

## Limits
1. English-only skill list; ads in Chinese, Korean and others get almost no skills (for example Taiwan: 97% of ads without a skill).
2. No LLM, custom NER or transformer extractor: an LLM would cost money, and NER needs labelled data we do not have. Job-classification model comparison belongs to Phase 5.
3. Labels are small and from one reader; skill precision is about 0.6 to 0.7.
4. Repeat detection should be used for flags and review, not for deleting ads.
5. Skill hits in ads of non-English text come from English words inside them.
