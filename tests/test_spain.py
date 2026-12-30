import datetime

import spain_public_jobs as pub
from collect_boe_jobs import CALL, NOT_CALL, lines
from share_rows import shared
from spain_open_apply import elsewhere, in_spain, norm, places
from spanish_titles import english


def test_places():
    for p in ("Madrid", "ES - Lleida_Avenida Francesc Macia", "Málaga, Spain", "Sevilla, ES", "Palma de Mallorca", "Santiago de Compostela, Galicia", "ES - Pontevedra_Uruguay"):
        assert in_spain(p), p
    for p in ("VIC - Melbourne, Kew", "Oviedo, FL", "Port of Spain", "Barcelona, Venezuela", "Malaga, WA, Australia", "Guadalajara, Mexico", "Salamanca, NY", "Lisbon, Portugal"):
        assert not in_spain(p), p
    assert places(["Madrid; Paris", None]) == ["Madrid"]
    assert norm(["Madrid, Spain"]) == norm(["madrid"])


def test_same_name_in_america():
    assert elsewhere({"source_slug": "promedica/wd5/x", "locations": ["Toledo"]}) and elsewhere({"source_slug": "xepelin", "locations": ["Santiago"]})
    assert not elsewhere({"source_slug": "acciona/wd3/x", "locations": ["Toledo"]}) and not elsewhere({"source_slug": "xepelin", "locations": ["Toledo, Spain"]})


def test_titles_look_at_the_job_not_the_workplace():
    assert english("Auxiliar administratiu a la Direcció General de la Policia (Barcelona)") == "Administrative Assistant"
    for t, e in (("Agent de la Policia Local", "Security Guard"), ("Infermera", "Registered Nurse"), ("Dependiente/a 20 horas", "Retail Sales Associate"), ("Técnico/a de mantenimiento", "Maintenance Technician"), ("Diplomat en treball social", "Social Worker"), ("Software Engineer", "Software Engineer")):
        assert english(t) == e, t


def notice(title, text, body="ADMINISTRACIÓN LOCAL"):
    return dict(title=title, text=text, body=body, heading="Personal funcionario y laboral")


def test_gazette_names_body_and_posts():
    r = notice("Resolución de 15 de diciembre de 2026, del Ayuntamiento de Meira (Lugo), referente a la convocatoria para proveer varias plazas.",
               ["En el «Boletín Oficial» se han publicado las bases:", "Una plaza de Auxiliar Administrativo/a, perteneciente a la escala de Administración General, en turno libre.", "Dos plazas de Oficial/a Conductor/a de la plantilla de personal laboral fijo, en turno libre."])
    assert pub.employer(r) == ("Ayuntamiento de Meira", "Lugo")
    assert pub.posts(r) == [("Auxiliar Administrativo/a", 1), ("Oficial/a Conductor/a", 2)]


def test_only_calls_and_no_signature():
    assert CALL.search("referente a la convocatoria para proveer una plaza") and NOT_CALL.search("por la que se publica la relación de personas aprobadas")
    page = '<div id="textoxslt"><p>Una plaza de Arquitecto.</p><p>Meira, 15 de diciembre de 2026.–El Alcalde, Nombre Apellido.</p></div>'
    assert lines(page) == ["Una plaza de Arquitecto."]


def test_status_and_repeats():
    assert pub.status("2025-01-10", "2025-02-01")[0] == "closed" and pub.status("", "2999-01-01")[0] == "open" and pub.status("2020-01-01", "")[0] == "closed"
    rep, day = pub.Repeats(), datetime.date(2026, 5, 1)
    assert not rep.seen("Ajuntament d'Olot", "Conserge", str(day))
    assert rep.seen("Ajuntament d'Olot", "conserge", str(day - datetime.timedelta(20))) and not rep.seen("Ajuntament d'Olot", "Conserge", "2025-01-01")


def test_place_is_not_the_neighbour_town():
    known = {"Olot", "Badia del Vallès", "Girona"}
    assert pub.where("Ajuntament d'Olot", "Conserge", 42.18, 2.48, known)[0] == "Olot, Catalonia, Spain"
    assert pub.where("Universitat Autònoma de Barcelona (UAB)", "Tècnic", 41.50, 2.107, known)[0] == "Catalonia, Spain"
    assert pub.where("Generalitat", "Tècnic superior (Girona)", 41.39, 2.17, known)[0] == "Girona, Catalonia, Spain"


def test_sources_are_credited():
    row = dict(record_type="real job", source="boe_open_data", data_type="real ad", description="x", company="A", job_title="B", location="C", skills="")
    assert "boe.es" in shared(row)["credit"]


def test_large_numbers_in_words():
    assert pub.posts(notice("x", ["Ciento ocho plazas de Bombero/a Especialista, pertenecientes a la escala"]))[0][0] == "Bombero/a Especialista"
