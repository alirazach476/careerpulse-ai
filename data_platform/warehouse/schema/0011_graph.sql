-- Skill and career graph (Phase 10). Built from the stored ads by python -m data_platform.analytics.graph
CREATE TABLE IF NOT EXISTS wh.skill_edge (skill_a smallint NOT NULL REFERENCES nlp.skill(skill_id), skill_b smallint NOT NULL REFERENCES nlp.skill(skill_id),
  together integer NOT NULL, lift real NOT NULL, npmi real NOT NULL, PRIMARY KEY (skill_a, skill_b), CHECK (skill_a < skill_b));
CREATE INDEX IF NOT EXISTS skill_edge_b_idx ON wh.skill_edge (skill_b);
CREATE TABLE IF NOT EXISTS wh.skill_cluster (skill_id smallint PRIMARY KEY REFERENCES nlp.skill(skill_id), cluster smallint NOT NULL, label text NOT NULL);
CREATE TABLE IF NOT EXISTS wh.role_neighbor (role_key text NOT NULL, neighbor_key text NOT NULL, cosine real NOT NULL, shared jsonb NOT NULL, PRIMARY KEY (role_key, neighbor_key));
CREATE TABLE IF NOT EXISTS wh.role_field (role_key text PRIMARY KEY, field text NOT NULL);
