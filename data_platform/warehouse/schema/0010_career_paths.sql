-- Career paths: for each job field and each common role, which skills the ads name and how often. Counted from stored ads only (unique ads, employer-written text).
CREATE TABLE IF NOT EXISTS wh.career_path (
    kind text NOT NULL CHECK (kind IN ('field','role')), name text NOT NULL, label text NOT NULL, ads integer NOT NULL, ads_with_skills integer NOT NULL,
    levels jsonb NOT NULL, countries jsonb NOT NULL, employers jsonb NOT NULL, pay jsonb, PRIMARY KEY (kind, name));
CREATE TABLE IF NOT EXISTS wh.career_path_skill (
    kind text NOT NULL, name text NOT NULL, skill_id smallint NOT NULL REFERENCES nlp.skill(skill_id), ads integer NOT NULL, required_ads integer NOT NULL,
    PRIMARY KEY (kind, name, skill_id));
CREATE TABLE IF NOT EXISTS wh.career_path_pair (
    kind text NOT NULL, name text NOT NULL, skill_a smallint NOT NULL, skill_b smallint NOT NULL, together integer NOT NULL, PRIMARY KEY (kind, name, skill_a, skill_b));
