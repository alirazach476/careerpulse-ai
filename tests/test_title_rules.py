"""Job field and level from titles."""
import pytest

from data_platform.analytics.title_rules import features


@pytest.mark.parametrize("title,field,level", [
    ("Senior Data Scientist", "Data and AI", "Senior"),
    ("Data Entry Operator", "Administration and public office", "Not stated"),
    ("Cyber Security Analyst", "Cybersecurity", "Not stated"),
    ("Physical Design Engineer (VLSI)", "Engineering", "Not stated"),
    ("Junior Graphic Designer", "Marketing, design and media", "Entry level"),
    ("Infermiere", "Healthcare", "Not stated"),
    ("Ingénieur mécanique - Stage", "Engineering", "Intern or trainee"),
    ("Программист", "Software and IT", "Not stated"),
    ("操作工", "Trades, production and maintenance", "Not stated"),
    ("Retail Sales Associate (PT)", "Retail", "Not stated"),
    ("Stage Manager", "Marketing, design and media", "Manager or lead"),
    ("Primary School Teacher (BPS-14)", "Education", "Not stated"),
    ("Forward Deployed Engineer", "Software and IT", "Not stated"),
    ("Xyzzy", "Not classified", "Not stated"),
])
def test_field_and_level(title, field, level):
    assert features(title)[:2] == (field, level)


def test_ai_and_remote_flags():
    assert features("AI Engineer (Remote)")[2:] == (True, True, False)
    assert features("Email Marketing Manager")[2] is False  # 'ai' inside a word does not count
