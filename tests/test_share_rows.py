"""The public file must never carry an employer's own ad wording, or invented jobs."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from share_rows import shared  # noqa: E402

ROW = dict(record_type="real job, not known to be closed", data_type="real ad", company="Acme", job_title="Welder", description="We are a family of dreamers.", skills="Welding | Safety", location="Pune, India; Delhi", source="open_apply_lever")


def test_employer_text_is_replaced():
    r = shared(ROW)
    assert "dreamers" not in r["description"] and "Acme advertised this job: Welder in Pune, India." in r["description"] and "Welding; Safety" in r["description"]
    assert ROW["description"].startswith("We are")  # the private row is untouched


def test_any_unknown_source_is_replaced_too():
    assert "dreamers" not in shared(ROW | dict(source="something_new"))["description"]


def test_open_text_stays_with_its_credit():
    r = shared(ROW | dict(source="gazzetta_ufficiale_concorsi"))
    assert "dreamers" in r["description"] and "Gazzetta Ufficiale" in r["credit"] and "not the authentic" in r["credit"]


def test_labelled_ai_description_of_a_real_job_stays():
    assert shared(ROW | dict(data_type="real job title, AI-written description", description="AI-written from the job title."))["description"] == "Welder at Acme.\nAI-written from the job title."


def test_ad_words_printed_before_the_ai_part_are_dropped():
    r = shared(ROW | dict(data_type="real newspaper position, AI-written description", description="Welder at Acme.\nText shown with the ad:\nWe are dreamers.\n\nAI-written description of this type of role (not from the ad):\nJoins metal.\nFrom the notice: We are dreamers."))
    assert "dreamers" not in r["description"] and r["description"].endswith("Joins metal.")


def test_invented_jobs_and_closed_lists_stay_out():
    assert shared(ROW | dict(record_type="AI-written, not a real vacancy")) is None and shared(ROW | dict(source="indeed_2021_dataset (user file)")) is None
