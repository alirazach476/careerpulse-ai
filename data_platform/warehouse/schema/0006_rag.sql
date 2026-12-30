-- Retrieval index for the Career Copilot (Phase 6). Documents, their versions and the chunks that are searched.
CREATE SCHEMA IF NOT EXISTS rag;
CREATE TABLE rag.document (
  doc_id bigserial PRIMARY KEY,
  source text NOT NULL CHECK (source IN ('job_ad', 'platform_doc', 'model_card', 'skill_profile', 'employer_profile', 'market_summary', 'model_report')),
  uri text NOT NULL,                       -- file path, job URL or a stable name
  title text NOT NULL,
  version integer NOT NULL DEFAULT 1,
  content_hash text NOT NULL,
  country text,                            -- for filters; null when the document is not about one country
  ad_key bigint REFERENCES wh.fact_job_ads(ad_key) ON DELETE SET NULL,
  metadata jsonb NOT NULL DEFAULT '{}',
  ingested_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (source, uri)
);
CREATE TABLE rag.document_version (doc_id bigint NOT NULL REFERENCES rag.document(doc_id) ON DELETE CASCADE, version integer NOT NULL, content_hash text NOT NULL, changed_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (doc_id, version));
CREATE TABLE rag.chunk (
  chunk_id bigserial PRIMARY KEY,
  doc_id bigint NOT NULL REFERENCES rag.document(doc_id) ON DELETE CASCADE,
  ord integer NOT NULL, section text NOT NULL, text text NOT NULL, n_words integer NOT NULL, content_hash text NOT NULL,
  tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED,
  embedding halfvec(384) NOT NULL,
  UNIQUE (doc_id, ord)
);
CREATE INDEX chunk_tsv_idx ON rag.chunk USING gin (tsv);
CREATE INDEX chunk_embedding_idx ON rag.chunk USING hnsw (embedding halfvec_cosine_ops);
CREATE INDEX chunk_doc_idx ON rag.chunk (doc_id);
CREATE INDEX document_source_idx ON rag.document (source, country);
