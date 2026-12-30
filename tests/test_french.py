"""French skill reading: folding keeps places, French phrases are found, English ads are read exactly as before."""
from data_platform.nlp import extract as X
from data_platform.nlp import french as Fr
from data_platform.nlp.taxonomy import SKILLS

NAME = {s.skill_id: s.name for s in SKILLS}


def names(res):
    return {NAME[f.skill_id] for f in res.found}


def test_fold_keeps_length_and_positions():
    s = "L'équipe de développement à Montréal, ça va"
    assert len(Fr.fold(s)) == len(s) and Fr.fold(s).startswith("L equipe de developpement a Montreal")


def test_french_phrases_found_and_english_reader_misses_them():
    t = "Vous maîtrisez la gestion de projet, l'esprit d'équipe, l'analyse de données et la gestion des risques. Python est un atout."
    assert {"Project Management", "Teamwork", "Data Analysis", "Risk Management", "Python"} <= names(Fr.extract_french(t))
    assert names(X.extract(t)) == {"Python"}


def test_evidence_surface_is_the_original_text():
    t = "Une bonne connaissance de la comptabilité générale est requise."
    f = [x for x in Fr.extract_french(t).found if NAME[x.skill_id] == "Accounting"][0]
    assert t[f.start:f.end] == f.surface == "comptabilité générale"


def test_english_text_is_read_exactly_as_before():
    t = "We need Python, SQL and project management experience. Strong teamwork and communication skills are required."
    a, b = Fr.extract_any(t), X.extract(t)
    assert [(x.skill_id, x.level, x.start, x.end) for x in a.found] == [(x.skill_id, x.level, x.start, x.end) for x in b.found]
