-- Application data (Phase 8): accounts, sessions, resumes, saved jobs, feedback, applications. Personal data lives only in schema `app`.
-- Resume text and the extracted profile are stored encrypted (Fernet); nothing in this schema is ever copied to the search index or the warehouse.
CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE app.account (
  user_id bigserial PRIMARY KEY,
  email text NOT NULL UNIQUE CHECK (email = lower(email) AND length(email) BETWEEN 5 AND 200),
  password_hash text NOT NULL,
  role text NOT NULL DEFAULT 'candidate' CHECK (role IN ('candidate','researcher','administrator')),
  email_verified boolean NOT NULL DEFAULT false,
  disabled boolean NOT NULL DEFAULT false,
  failed_logins int NOT NULL DEFAULT 0,
  locked_until timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE app.session (
  session_id bigserial PRIMARY KEY,
  user_id bigint NOT NULL REFERENCES app.account ON DELETE CASCADE,
  token_hash text NOT NULL UNIQUE,
  csrf_token text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  ip text, user_agent text
);
CREATE INDEX ON app.session (user_id);

-- one-time tokens for email verification and password reset (no email is sent by this build: see outbox)
CREATE TABLE app.one_time_token (
  token_hash text PRIMARY KEY,
  user_id bigint NOT NULL REFERENCES app.account ON DELETE CASCADE,
  purpose text NOT NULL CHECK (purpose IN ('verify','reset')),
  expires_at timestamptz NOT NULL,
  used_at timestamptz
);

CREATE TABLE app.outbox (
  outbox_id bigserial PRIMARY KEY,
  user_id bigint REFERENCES app.account ON DELETE CASCADE,
  purpose text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  note text NOT NULL DEFAULT 'not sent: no mail service is connected'
);

CREATE TABLE app.resume (
  resume_id bigserial PRIMARY KEY,
  user_id bigint NOT NULL REFERENCES app.account ON DELETE CASCADE,
  filename text NOT NULL, mime text NOT NULL, size_bytes int NOT NULL,
  text_enc bytea NOT NULL, profile_enc bytea NOT NULL,
  consent_at timestamptz NOT NULL,
  uploaded_at timestamptz NOT NULL DEFAULT now(),
  retain_until date NOT NULL
);
CREATE INDEX ON app.resume (user_id);

CREATE TABLE app.saved_job (
  user_id bigint NOT NULL REFERENCES app.account ON DELETE CASCADE,
  ad_key bigint NOT NULL,
  title text NOT NULL, employer text, place text, url text,
  note text, saved_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, ad_key)
);

CREATE TABLE app.feedback (
  user_id bigint NOT NULL REFERENCES app.account ON DELETE CASCADE,
  ad_key bigint NOT NULL,
  kind text NOT NULL CHECK (kind IN ('dismiss','relevant','not_relevant')),
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, ad_key, kind)
);

CREATE TABLE app.application (
  application_id bigserial PRIMARY KEY,
  user_id bigint NOT NULL REFERENCES app.account ON DELETE CASCADE,
  ad_key bigint, title text NOT NULL, employer text, url text,
  status text NOT NULL DEFAULT 'saved' CHECK (status IN ('saved','applied','interview','offer','rejected','withdrawn')),
  applied_on date, interview_on date, follow_up_on date, notes text,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON app.application (user_id);

CREATE TABLE app.preference (
  user_id bigint PRIMARY KEY REFERENCES app.account ON DELETE CASCADE,
  data jsonb NOT NULL DEFAULT '{}'
);

-- audit rows keep no personal text; user_id is nulled when an account is deleted
CREATE TABLE app.audit (
  audit_id bigserial PRIMARY KEY,
  at timestamptz NOT NULL DEFAULT now(),
  user_id bigint, action text NOT NULL, target text, ip text, detail jsonb NOT NULL DEFAULT '{}'
);
CREATE INDEX ON app.audit (at DESC);
