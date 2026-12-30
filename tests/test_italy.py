"""Italian places, American look-alikes, titles, and the official gazette's competition notices."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
it = pytest.importorskip("italy_open_apply")
import collect_gazzetta_concorsi as gz  # noqa: E402
import italy_public_jobs as pub  # noqa: E402
from italian_titles import english  # noqa: E402
from usa_tidy import NOT_A_JOB  # noqa: E402


@pytest.mark.parametrize("place", ["Milan", "Roma (IT)", "IT - Torino - Caselle Nord", "Naples, Napoli", "Assago, Via del Mulino 11a", "Remote, Italy", "Modena, IT", "ITA - Milan Remote", "Sicily"])
def test_italy(place):
    assert it.places([place])


@pytest.mark.parametrize("place", ["Florence, KY", "Florence, South Carolina", "Naples, FL", "Naples Grande Beach Resort", "Rome NY", "Venice, CA", "Milan OH", "Italy, TX", "TX-Italy", "Nueva Italia", "Roma, Queensland", "IT Centre Bengaluru GDTC", "11962 Marche Central", "IT Park"])
def test_abroad(place):
    assert not it.places([place])


def test_american_employer_with_a_bare_town_name():
    assert it.american({"source_slug": "kohls/wd504/x", "locations": ["Florence (1115)"]})
    assert not it.american({"source_slug": "kohls/wd504/x", "locations": ["Florence, Italy"]}) and not it.american({"source_slug": "deliveroo", "locations": ["Florence"]})


def test_one_spelling():
    assert it.norm(["Milan, Lombardy, Italy"]) == it.norm(["Milano"]) != it.norm(["Roma"])


@pytest.mark.parametrize("title, role", [("Infermiere/a di Dialisi", "Registered Nurse"), ("Stage Addetto/a alle vendite - Ravenna", "Retail Sales Associate"), ("Magazziniere (Part Time)", "Warehouse Worker"), ("Tornitore CNC e Programmatore CAM", "Production Operator"),
                                         ("Gestore Affluent - Caserta", "Bank Relationship Officer"), ("Commercialista Senior", "Tax Accountant"), ("Dirigente medico, disciplina di cardiologia", "Doctor"), ("Professore di seconda fascia", "Professor"), ("Agente di polizia locale", "Security Guard"), ("Software Engineer", "Software Engineer")])
def test_titles(title, role):
    assert english(title) == role


def test_not_vacancies():
    assert NOT_A_JOB.search("Candidatura Spontanea - Meccanico") and NOT_A_JOB.search("Career Day - Job Meeting Napoli") and not NOT_A_JOB.search("Career Advisor")
    assert pub.NOT_WORK.search("Conferimento, per titoli e colloquio, di una borsa di ricerca") and pub.NOT_WORK.search("Rettifica della procedura di selezione") and not pub.NOT_WORK.search("Concorso pubblico, per la copertura di un posto di infermiere")


@pytest.mark.parametrize("notice, job, n", [("Concorso pubblico, per titoli ed esami, per la copertura di dieci posti di infermiere, area dei professionisti della salute e dei funzionari, a tempo indeterminato.", "Infermiere", 10),
                                            ("Concorso pubblico, per titoli ed esami, per la copertura di un posto di dirigente medico, disciplina di psichiatria, a tempo pieno ed indeterminato.", "Dirigente medico, disciplina di psichiatria", 1),
                                            ("Procedura di selezione per la chiamata di un professore di seconda fascia, GSD 06/MEDS-17, per il Dipartimento di organi di senso.", "Professore di seconda fascia, GSD 06/MEDS-17", 1),
                                            ("Concorso pubblico, per la copertura di ventidue posti di istruttore amministrativo, categoria C", "Istruttore amministrativo", 22)])
def test_notice(notice, job, n):
    assert pub.role(notice) == job and pub.posts(notice) == n


@pytest.mark.parametrize("who, town", [("COMUNE DI SAN DONA' DI PIAVE", "San Dona' di Piave"), ("AZIENDA SANITARIA LOCALE ROMA 1 DI ROMA", "Roma"), ("MINISTERO DELLA GIUSTIZIA", ""), ("UNIVERSITA' «LA SAPIENZA» DI ROMA", "Roma"), ("UNIVERSITA' DELL'AQUILA", "L'Aquila"), ("ISTITUTO DI CHIMICA", "")])
def test_town(who, town):
    assert pub.town(who) == town


def test_page_reading():
    page = """<span class="rubrica"> ENTI LOCALI</span><span class="emettitore">COMUNE DI VARMO</span><span class="risultato"><a href="/x?atto.codiceRedazionale=26E1"><span class="data">CONCORSO <font>(scad. 6 gennaio 2027)</font></span></a>
    <a href="/x?atto.codiceRedazionale=26E1"> Un  posto di operaio. (26E1) <!-- x --></span>"""
    assert gz.notices(page, "2026-12-22", "98") == [dict(code="26E1", date="2026-12-22", issue="98", section="ENTI LOCALI", employer="COMUNE DI VARMO", kind="CONCORSO", deadline="2027-01-06", title="Un posto di operaio.")]


def test_contacts_are_taken_out():
    t = pub.body("    Rivolgersi alla dott.ssa Anna Rossi, tel. 0961/3695111,\ne-mail: a.rossi@comune.it entro il 12.01.2027 (bando n. 04/2026).")
    assert "Rossi" not in t and "3695111" not in t and "@" not in t and "12.01.2027" in t and "04/2026" in t
