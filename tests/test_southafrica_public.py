import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from southafrica_public_jobs import date, employer, job_name, nice, place, private  # noqa: E402


def test_nice():
    assert nice("DEPUTY DIRECTOR: ICT SUPPORT") == "Deputy Director: ICT Support" and nice("PROFESSIONAL NURSE GRADE 1") == "Professional Nurse Grade 1" and nice("HEAD OF THE UNIT") == "Head of the Unit"


@pytest.mark.parametrize("t,out", [("25 July 2026 at 16:00", "2026-07-25"), ("08 AUGUST 2025", "2025-08-08"), ("31 February 2026", ""), ("soon", "")])
def test_date(t, out):
    assert date(t) == out


def test_job_name():
    title, ref, n = job_name("ADMINISTRATION CLERK REF NO: HO 2026/07/12 (X3 POSTS)")
    assert title == "Administration Clerk" and ref.startswith("HO 2026/07/12") and n == 3


def test_contacts_go_but_hospitals_stay():
    assert private("Ms J Smith Tel No: (012) 345 6789, j.smith@gov.za") .count("removed]") == 3
    assert place({"centre": ["Dr George Mukhari Academic Hospital"], "province": "Gauteng"}) == "Dr George Mukhari Academic Hospital, Gauteng, South Africa"


@pytest.mark.parametrize("prov,dept,out", [("North-West", "DEPARTMENT OF HEALTH", "North West Provincial Government: Department of Health"), ("North West Province", "PROVINCIAL TREASURY", "North West Provincial Government: Provincial Treasury"), ("Western Cape, Provincial Government", "DEPARTMENT OF HEALTH AND WELLNESS", "Western Cape Provincial Government: Department of Health and Wellness"),
                                           ("Limpopo", "SOUTH AFRICAN POLICE SERVICE", "South African Police Service"), ("", "NORTHERN CAPE DEPARTMENT OF HEALTH", "Northern Cape Provincial Government: Department of Health"), ("", "DEPARTMENT OF HIGHER EDUCATION & TRAINING", "Department of Higher Education and Training"), ("", "THE DEPARTMENT OF ELECTRICITY AND ENERGY", "Department of Electricity and Energy"),
                                           ("", "THE PRESIDENCY", "The Presidency"), ("Gauteng Provincial Treasury", "", "Gauteng Provincial Government")])
def test_one_spelling_per_department(prov, dept, out):
    assert employer(prov, dept) == out
