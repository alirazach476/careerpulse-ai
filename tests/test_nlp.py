"""Text reading: cleaning, language, sections, skills, titles and repeated ads."""
import pytest

from data_platform.nlp import dedup
from data_platform.nlp import extract as X
from data_platform.nlp import text as T
from data_platform.nlp.taxonomy import SKILLS
from data_platform.nlp.title_norm import normalise

NAME = {s.skill_id: s.name for s in SKILLS}


def skills(text: str) -> dict[str, X.Found]:
    return {NAME[f.skill_id]: f for f in X.extract(text).found}


def test_taxonomy_names_are_unique_and_categories_valid():
    assert len({s.name.lower() for s in SKILLS}) == len(SKILLS) >= 300


def test_clean_removes_html_and_keeps_technical_tokens():
    t = T.clean("<p>We use C++, C# and .NET &amp; Node.js</p><li>CI/CD</li><br>Next&nbsp;line")
    assert "C++" in t and "C#" in t and ".NET" in t and "Node.js" in t and "CI/CD" in t and "<" not in t and "&amp;" not in t


def test_language_from_common_words_and_script():
    assert T.language("We are looking for an experienced engineer to join our team and work with you on the platform. " * 3) == "en"
    assert T.language("Wir suchen eine erfahrene Entwicklerin für unser Team. Sie arbeiten mit uns an der Plattform und den Aufgaben. " * 3) == "de"
    assert T.language("Мы ищем опытного инженера для работы в нашей команде над проектами компании " * 3) == "ru"
    assert T.language("short") == "und"


def test_sections_are_found_from_headings():
    text = "About us\nWe build things.\n\nRequirements:\n- Python\n- SQL\n\nNice to have:\n- Docker\n\nBenefits\nFree lunch"
    sec = {s.text: s.section for s in T.split(text)}
    assert sec["- Python"] == "required" and sec["- Docker"] == "preferred" and sec["Free lunch"] == "benefits"


def test_technical_terms_found_whole():
    s = skills("Experience with C++, C#, .NET, Node.js, CI/CD and Spring Boot is required. Java and JavaScript are different things.")
    assert {"C++", "C#", ".NET", "Node.js", "CI/CD", "Spring Boot", "Java", "JavaScript"} <= set(s)
    assert "C" not in s and "Go" not in s


def test_ambiguous_letters_need_a_second_skill_in_the_sentence():
    assert "R" in skills("We use Python, R and SQL for analysis.") and "R" not in skills("Pay grade R and level B.")
    assert "Go" not in skills("Ready to go the extra mile.") and "Go" in skills("Services written in Go and Python.")
    assert "C" not in skills("C-level executives and Python are mentioned.")


def test_exact_case_words():
    assert "Rust" in skills("Backend in Rust and Python.") and "Rust" not in skills("Remove the rust from the pipes.")


def test_levels_from_section_and_cues():
    s = skills("Requirements:\n- Strong Python\n\nNice to have:\n- Kubernetes\n\nWe also use Jenkins sometimes.")
    assert s["Python"].level == "required" and s["Kubernetes"].level == "preferred"
    assert skills("Familiarity with Docker is a plus.")["Docker"].level == "preferred"
    assert skills("Our stack includes Jenkins.")["Jenkins"].level == "mentioned"


def test_standard_company_text_is_dropped():
    r = X.extract("We are an equal opportunity employer and value collaboration, with e-verify and Python tests.")
    assert r.dropped_standard >= 1 and not r.found


def test_company_introduction_skills_have_low_confidence():
    s = skills("About us\nWe are a global company known for machine learning.\n\nRequirements:\n- Python")
    assert s["Machine Learning"].confidence < 0.5 < s["Python"].confidence


def test_evidence_span_points_to_the_text():
    text = T.clean("Requirements: strong PostgreSQL and AWS")
    for f in X.finalize(text, X.match_dictionary(text)).found:
        assert text[f.start : f.end] == f.surface


def test_skill_words_do_not_join_across_lines():
    assert "Cybersecurity" not in skills("information\n\nsecurity")


@pytest.mark.parametrize("raw, role, level", [
    ("Sr. Software Engineer (m/f/d) - Berlin", "software engineer", "Senior"),
    ("Senior Software Engineer II", "software engineer", "Senior"),
    ("Software Engineer, Senior", "software engineer", "Senior"),
    ("Registered Nurses (RN) Day Shift R-20261029-0082", "registered nurse", ""),
    ("Staff Data Scientists", "data scientist", "Principal"),
    ("Machine Learning Engineer", "machine learning engineer", ""),
])
def test_title_normalisation(raw, role, level):
    assert normalise(raw) == (role, level)


def test_same_role_words_in_other_order_share_a_key():
    a, b = normalise("Engineer, Data")[0], normalise("Data Engineer")[0]
    assert sorted(a.split()) == sorted(b.split())


def test_repeats_need_same_place_but_families_do_not():
    a = dedup.shingles("we are hiring a nurse to care for patients on the ward " * 5)
    assert dedup.jaccard(a, a) == 1.0 and dedup.jaccard(a, dedup.shingles("completely different words about welding steel pipes and tanks")) < 0.1
    g = dedup.Groups()
    g.union("b", "a")
    g.union("c", "b")
    assert g.find("c") == g.find("a") == "a"
    assert dedup.place_key("Leeds, West Yorkshire") == dedup.place_key("leeds") == "leeds"


@pytest.mark.parametrize("a, b, same", [
    ("Tax Analyst", "Sr. Tax Analyst", False),
    ("Software Engineer", "Software Engineer II", False),
    ("Production Planner I", "Production Planner II", False),
    ("Registered Nurse (Temporary)", "Registered Nurse (Permanent)", False),
    ("Account Executive - Melbourne", "Account Executive - Sydney", False),
    ("Account Executive, Spain - Sales", "Account Executive, Italy - Sales", False),
    ("Service Planner - Thane (East)", "Service Planner - Thane", True),
    ("Product Data Analyst", "Product Data Analyst (m/f/d) - Barcelona", True),
    ("Software Engineer (Java/ Go, AWS | 8-12 years)", "Software Engineer (GO/Java | 8-12 years)", True),
])
def test_same_vacancy_rule_on_titles(a, b, same):
    from data_platform.nlp.title_norm import describe, same_vacancy_possible

    # identical text: a shorter or fuller title is still the same ad
    assert same_vacancy_possible(describe(a), describe(b), text_identical=True) is same


@pytest.mark.parametrize("a,b", [
    ("Retail Associate, PT - Nike", "Retail Associate, FT - Nike"),
    ("Aircraft Cleaner", "Aircraft Cleaner - Nights"),
    ("Business Development Representative - Nordics", "Business Development Representative, Turkish Speaking"),
    ("Representative (French Speaking)", "Representative (German Speaking)"),
    ("Cashier - 54 (F/H)", "Cashier - 71 (F/H)"),
])
def test_extra_or_different_words_mean_different_vacancy_unless_text_identical(a, b):
    from data_platform.nlp.title_norm import describe, same_vacancy_possible

    assert not same_vacancy_possible(describe(a), describe(b))


def test_shorter_title_with_the_same_text_is_the_same_ad():
    from data_platform.nlp.title_norm import describe, same_vacancy_possible

    assert not same_vacancy_possible(describe("Claims Processor I - PGBA"), describe("Claims Processor I"))
    assert same_vacancy_possible(describe("Claims Processor I - PGBA"), describe("Claims Processor I"), text_identical=True)
