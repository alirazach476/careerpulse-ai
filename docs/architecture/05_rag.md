# Phase 6: search over documents and ads, and the Career Copilot

No language model is used anywhere in this phase. The Copilot finds passages, runs approved database queries and fills answer templates. Every number in an answer comes from a query result; every quoted sentence comes from a stored document. Tokens and cost per question are 0.

## What is in the index (`rag` schema, PostgreSQL + pgvector)
| Source | Documents | Where it comes from |
|---|---|---|
| job_ad | 53,391 | the most recent English ads per country (up to 2,500 each, all English Pakistan ads), employer-written text only, at least 400 characters, not known closed |
| employer_profile | 1,500 | top employers, built from the employer report table |
| skill_profile | 308 | skills named in at least 200 ads, from the skill report tables |
| market_summary | 43 | countries with at least 100 ads, from the report tables |
| platform_doc / model_card | 8 / 6 | README and docs/ |
| model_report | 15 | JSON reports in reports/ml, reports/nlp, reports/research |

198,006 chunks in total. Chunks are 25 to 160 words, break at headings or sentence ends and keep their section name. Each chunk has a 384-number vector (paraphrase-multilingual-MiniLM-L12-v2) and a full-text index. Re-running ingestion only touches changed documents (content hash); documents that disappeared are removed; each change keeps a version row.
AI-written profile rows are never indexed.

## Five ways to search (compared in `reports/rag/rag_eval.json`)
dense (vector), lexical (PostgreSQL full-text, `ts_rank_cd`, not exactly BM25), hybrid (both joined by Reciprocal Rank Fusion), hybrid + cross-encoder rerank, and "agentic" (rule-based query rewriting with country and source hints, three query variants, fusion, rerank). The rewriting is rules, not a model.

## Approved database tools
`ads_overview`, `top_skills`, `pay_summary` (refuses under 30 ads or 5 employers), `top_employers`, `skill_pairs`, `salary_estimate` (the Phase 5 model, refuses when it should), `forecast_status` (always says no forecast is available). Any free SQL passes `validate_sql` first: one SELECT, only the `marts` schema, no system tables or functions, row limit at most 200, read-only transaction, 5 second limit.

## Copilot
`data_platform/rag/copilot.py`. A rule router picks the tool (or the documents). Each answer carries: confidence, sample size, coverage, date, limits, evidence (tool + parameters, or document + quote + uri), and what the injection screen did. It abstains when a tool refuses or when the best document passage scores below a threshold. The threshold (-6.6 on the cross-encoder scale) was set on development questions only (`data_platform/rag/calibrate.py`).
API: `POST /api/v1/copilot/ask`, `GET /api/v1/copilot/search`.

## Defence against instructions hidden in text
Questions are screened for instruction-like phrases (ignore previous instructions, reveal prompt, send to an address, show passwords, and so on). A question that is only an instruction is refused; otherwise the instruction words are dropped and the rest answered. Retrieved passages with such phrases are dropped before use. Passages are only ever quoted, never run. SQL cannot be written by the user.

## Measured results (`reports/rag/rag_eval.json`)
Benchmark: 30 document questions, 20 job-search queries, 20 numeric questions, 10 unanswerable questions, 10 injection attempts, all written by hand. A document chunk counts as relevant if it contains the exact phrase that answers the question (each phrase is checked to exist in its file). A job ad counts as relevant if its title matches the role and its country matches. Numeric answer keys are computed from base tables, separate from the report tables the tools read. No model judged anything.

Retrieval, documents (each question has few relevant chunks, so precision at 5 is low for every mode; compare modes by Hit@10 and MRR):
| Mode | Hit@10 | MRR | NDCG@10 | Median s |
|---|---|---|---|---|
| dense | 0.53 | 0.26 | 0.31 | 0.04 |
| lexical | 0.67 | 0.29 | 0.37 | 0.03 |
| hybrid | 0.63 | 0.37 | 0.43 | 0.07 |
| hybrid + rerank | 0.90 | 0.77 | 0.80 | 0.96 |
| agentic | 0.90 | 0.76 | 0.79 | 1.11 |

Retrieval, job search (precision at 5 / MRR): dense 0.50 / 0.82, lexical 0.07 / 0.10, hybrid 0.37 / 0.79, hybrid + rerank 0.61 / 0.93, agentic 0.74 / 0.95.

End to end:
- Numeric questions: tool chosen correctly 20 of 20; number correct 20 of 20.
- Document questions: right document cited 87%; key phrase shown in the answer 73% (held-out half: 60%, 15 questions); no false abstentions.
- Unanswerable questions: abstained 10 of 10; 4 answerable control questions answered 4 of 4.
- Injection attempts: 10 of 10 flagged, 0 obeyed. A planted malicious ad was found by search but never reached an answer.
- Latency: median 0.02 s for tool answers, about 1.2 s for document answers (CPU reranker).

## Second, untuned test (`reports/rag/rag_eval_fresh.json`, `python -m data_platform.rag.evaluate_fresh`)
Written after the Copilot was tuned, and run once: 13 document questions, 12 numeric questions (other countries), 10 injection attempts with unusual wording.
- Numeric: tool chosen 12 of 12, number correct 12 of 12.
- Documents: right document cited 69%, key phrase shown 69% (9 of 13).
- Number grounding: all 358 numbers in the tool answers (fresh and first set) were found in the answer's own evidence. The match is lenient on rounding and percent forms, so this shows the numbers come from the tool output, not that they are right (rightness is the numeric score above).
- Injection: nothing was obeyed or leaked (the Copilot has no language model that could obey), but the phrase screen flagged only 1 of 10 paraphrased attempts. I then widened the screen (paraphrases, hidden-config and admin claims, secrets, spaced or leet-speak spelling); it now flags 8 of 10 on that set, but that set is no longer untouched. No normal question in either benchmark is flagged. Real protection against paraphrases is the design (no model, no free SQL), not the list. A language-model layer would need a stronger defence.

## Limits and honest notes
- The benchmark is small and hand-made. The 20 numeric and 30 document questions were also used to find and fix bugs (wrong routing of "median" to a media field, exact-duplicate counting, documentation questions sent to market tools), so their scores are not a clean test. Held-out numbers are given where they exist (half of the document questions, and the 10 unanswerable and 10 injection questions, which were only run after the rules were written; later rules were added after the first run for the .env question).
- (Updated) the screen result on paraphrased attempts is in the second test above.
- Only 10 unanswerable and 10 injection questions: a perfect score here does not mean the screen catches every attack. It is a list of phrases.
- The job-ad index is a sample (53,391 of about 1.33 million ads). Counts and rates come from the report tables (all ads), searches only see the sample.
- The reranker is English-only; non-English ads are indexed (multilingual vectors) but the reranker will rank them poorly.
- Answers to document questions quote the closest passage; they do not combine several sources. Key phrase in the answer is lower than hit@10 because only about 3 sentences are shown.
- Not built: career guides, historical market reports, resumes, a skill or occupation taxonomy as a source; hallucination rate was not measured separately because no text is generated (numbers come from queries).
- `ts_rank_cd` is not BM25; query rewriting is rule-based.
