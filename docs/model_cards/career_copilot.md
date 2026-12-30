# Career Copilot (retrieval and tools, no language model)

**What it does**: answers questions about the collected job market and about this platform, using database tools and passages from stored documents.
**What it is not**: it does not write free text, does not predict the future (forecast is refused with reasons), and does not use AI-written profile rows.
**Inputs**: a question of up to 600 characters. **Outputs**: answer, confidence, sample size, coverage, date, limits, evidence list, security notes.
**Method**: rule router, approved queries, hybrid search with cross-encoder rerank, quotes, abstention below a score threshold set on development questions.
**Measured** (hand-made benchmark, see docs/architecture/05_rag.md): numeric 20/20, unanswerable 10/10 refused, injection attempts 0/10 obeyed, document answers show the key phrase in 73% (60% on the held-out half).
**Known weaknesses**: small benchmark; keyword-based router and injection screen can be got around by unusual phrasing; reranker is English-only; job search covers a sample of the ads; document answers are quotes, not summaries.
**Misuse limits**: no personal advice guarantees; pay figures are advertised pay, not what people earn; counts are of ads, not jobs or people.
