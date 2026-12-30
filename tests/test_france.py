"""French places, look-alikes, titles, employers in notices and what counts as a vacancy."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
fr = pytest.importorskip("france_open_apply")
import france_public_jobs as pub  # noqa: E402
from french_titles import english  # noqa: E402
from usa_tidy import NOT_A_JOB  # noqa: E402


@pytest.mark.parametrize("place", ["Paris", "Lyon, FR", "Toulouse Area", "FR - Colmar", "Vélizy-Villacoublay", "Grenoble, Auvergne-Rhône-Alpes", "Remote, France", "Guadeloupe (971)", "FR-OCC-COLOMIERS-036 ~ 36 Ave Jean Monnet"])
def test_france(place):
    assert fr.places([place])


@pytest.mark.parametrize("place", ["Paris, TX", "Paris,TX - 925 Clarksville", "Paris, KY, United States of America", "Bayonne, New Jersey", "Orleans, Massachusetts", "Orleans, ON", "Versailles, MO", "Lyon County Health Center", "FR WATERFORD PARK, United States of America", "La Guadeloupe, Qc", "Frankfurt, Germany", "Venice, Italy"])
def test_abroad(place):
    assert not fr.places([place])


def test_one_spelling():
    assert fr.norm(["Paris, Île-de-France, France"]) == fr.norm(["Paris"]) != fr.norm(["Lyon"])


@pytest.mark.parametrize("title, role", [("Auxiliaire de puériculture H/F", "Childcare Worker"), ("Aide à domicile (H/F)", "Caregiver"), ("Conducteur de travaux F/H", "Civil Engineer"), ("Conducteur PL7", "Truck Driver"), ("Technicien de Maintenance (H/F)", "Maintenance Technician"), ("Gestionnaire de paie", "HR Officer"),
                                         ("Agent d'entretien des locaux", "Cleaner"), ("Policier municipal", "Security Guard"), ("Software Engineer", "Software Engineer"), ("Data Center Technician", "Data Center Technician"), ("Chargé d’affaires F/H", "Sales Representative")])
def test_titles(title, role):
    assert english(title) == role


@pytest.mark.parametrize("title, city, want", [("Agent de gestion comptable - CHALLEX", "Challex", ("Agent de gestion comptable", "CHALLEX")), ("Animateur (h/f) - SIVU SCOLAIRE GABAS LAUDON", "Eyres", ("Animateur (h/f)", "SIVU SCOLAIRE GABAS LAUDON")), ("Agent polyvalent - 2 compétences", "Lyon", ("Agent polyvalent - 2 compétences", ""))])
def test_employer_in_title(title, city, want):
    assert pub.split_employer(title, city, "Communes") == want


def test_not_vacancies():
    assert NOT_A_JOB.search("Candidature spontanée (F/H)") and NOT_A_JOB.search("Forum CentraleSupélec 19/11/26") and not NOT_A_JOB.search("Chef de projet forum numérique")
    assert pub.day("22/11/2026") == "2026-11-22" and pub.day("") == ""


def test_contacts_are_taken_out():
    t = pub.text_of("<p>Renseignements auprès de Madame Inès DUPONT au 02.47.21.66.45, réf 04-05-07-26-42-30-84</p>")
    assert "DUPONT" not in t and "21.66" not in t and "04-05-07-26-42-30-84" in t


def test_town_hall_named_twice():
    r = {"Organisme de rattachement": "Communes", "Employeur": "", "Localisation du poste": "Vaucluse (84)"}
    assert pub.employer(r, "Balayeur (h/f) - COMMUNE DE CAVAILLON - MAIRIE", "Cavaillon") == ("Balayeur (h/f)", "COMMUNE DE CAVAILLON")
    assert pub.employer(r, "Cuisinier (h/f) - MEZE", "Mèze")[1] == "Mairie de MEZE"
