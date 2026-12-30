"""Phase 8: accounts, sessions, CSRF, ownership, roles, resumes, jobs, recommendations, reports, assistant stream. In-process API against the real database; test accounts are named pytest-*."""
import io
import json
import os
import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from apps.backend.app import appdb
from apps.backend.app import security as S
from apps.backend.app.main import app
from data_platform.warehouse.load import connect

try:
    with connect() as c:
        c.execute("SELECT 1 FROM app.account LIMIT 1"); c.execute("SELECT 1 FROM marts.mart_ad_cube LIMIT 1")
except (KeyError, psycopg.Error):
    pytest.skip("database with app schema needed", allow_module_level=True)

API = "/api/v1"
PW = "correct horse battery 9"
RESUME = ("Synthetic test resume (written for testing, not a real person)\nSummary\nData analyst with SQL and Python.\nExperience\nData Analyst, Acme, Jan 2020 - Present\n"
          "- Built dashboards in Tableau used by 40 people\n- Automated reports with Python and pandas\nEducation\nBSc Statistics, 2019\nSkills\nSQL, Python, Tableau, Excel, statistics\nLooking for work in Canada.\n")


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
        appdb.run("DELETE FROM app.account WHERE email LIKE 'pytest-%'", None, "none")


@pytest.fixture(autouse=True)
def fresh_limits():
    S.reset_limits()


def make_user(client, name, role="candidate"):
    r = client.post(f"{API}/auth/register", json={"email": f"pytest-{name}@example.com", "password": PW}); assert r.status_code == 200
    if role != "candidate": appdb.run("UPDATE app.account SET role=%s WHERE email=%s", (role, f"pytest-{name}@example.com"), "none")
    c = TestClient(app); c.__enter__()
    r = c.post(f"{API}/auth/login", json={"email": f"pytest-{name}@example.com", "password": PW}); assert r.status_code == 200, r.text
    c.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    return c


def test_register_login_logout_and_generic_errors(client):
    u = make_user(client, "a1")
    assert u.get(f"{API}/auth/me").json()["role"] == "candidate"
    assert u.post(f"{API}/auth/logout").status_code == 200 and u.get(f"{API}/auth/me").json()["role"] == "guest"
    bad = client.post(f"{API}/auth/login", json={"email": "pytest-a1@example.com", "password": "nope"}); none = client.post(f"{API}/auth/login", json={"email": "pytest-nobody@example.com", "password": "nope"})
    assert bad.status_code == none.status_code == 401 and bad.json() == none.json()   # no clue whether the account exists


@pytest.mark.parametrize("pw", ["short", "password123", "aaaaaaaaaaaa"])
def test_weak_passwords_are_refused(client, pw):
    assert client.post(f"{API}/auth/register", json={"email": "pytest-weak@example.com", "password": pw}).status_code == 422


def test_password_is_hashed_not_stored(client):
    make_user(client, "hash")
    h = appdb.run("SELECT password_hash FROM app.account WHERE email='pytest-hash@example.com'", None, "one")["password_hash"]
    assert h.startswith("scrypt$") and PW not in h


def test_lockout_after_repeated_failures(client):
    make_user(client, "lock")
    for _ in range(S.MAX_FAILS):
        client.post(f"{API}/auth/login", json={"email": "pytest-lock@example.com", "password": "wrong"}); S.reset_limits()
    assert client.post(f"{API}/auth/login", json={"email": "pytest-lock@example.com", "password": PW}).status_code == 401   # locked even with the right password


def test_login_is_rate_limited(client):
    codes = [client.post(f"{API}/auth/login", json={"email": "pytest-x@example.com", "password": "x"}).status_code for _ in range(12)]
    assert 429 in codes


def test_login_limit_survives_a_restart(client):
    for _ in range(10): client.post(f"{API}/auth/login", json={"email": "nobody-rl@example.com", "password": "x" * 12})
    S._hits.clear()   # what a restart does to the in-memory counters
    assert client.post(f"{API}/auth/login", json={"email": "nobody-rl@example.com", "password": "x" * 12}).status_code == 429


def test_csrf_token_is_required_for_changes(client):
    u = make_user(client, "csrf"); token = u.headers.pop("X-CSRF-Token")
    assert u.post(f"{API}/me/saved-jobs", json={"ad_key": 1}).status_code == 403
    u.headers["X-CSRF-Token"] = token
    assert u.post(f"{API}/me/saved-jobs", json={"ad_key": 999999999999}).status_code == 404   # past the CSRF check, then no such job


def test_roles_and_guests(client):
    u = make_user(client, "role")
    assert client.get(f"{API}/me/saved-jobs").status_code == 401
    assert u.get(f"{API}/admin/users").status_code == 403 and u.get(f"{API}/admin/pipelines").status_code == 403
    assert u.post(f"{API}/reports/generate", json={"kind": "skills", "country": "Canada"}).status_code == 403
    adm = make_user(client, "adm", "administrator")
    assert adm.get(f"{API}/admin/users").status_code == 200 and adm.get(f"{API}/admin/config").json()["environment"]["DATABASE_URL"] in ("set", "not set")
    assert "RESUME_KEY" not in json.dumps(adm.get(f"{API}/admin/config").json()).replace('"RESUME_KEY": "set"', "").replace('"RESUME_KEY": "not set"', "")


def test_admin_cannot_demote_self(client):
    adm = make_user(client, "adm2", "administrator"); uid = appdb.run("SELECT user_id FROM app.account WHERE email='pytest-adm2@example.com'", None, "one")["user_id"]
    assert adm.patch(f"{API}/admin/users/{uid}", json={"role": "candidate"}).status_code == 409


def upload(c, text=RESUME, name="cv.txt", consent="true", data=None):
    return c.post(f"{API}/resumes/upload", files={"file": (name, data if data is not None else text.encode(), "application/octet-stream")}, data={"consent": consent, "retain_days": "30"})


def test_resume_upload_encryption_ownership_and_deletion(client):
    a, b = make_user(client, "ra"), make_user(client, "rb")
    r = upload(a); assert r.status_code == 200, r.text
    d = r.json(); rid = d["resume_id"]; assert "SQL" in d["profile"]["skills"] and d["profile"]["estimated_years_from_dates"] > 5 and d["completeness"]["score"] >= 0.5
    raw = bytes(appdb.run("SELECT text_enc, profile_enc FROM app.resume WHERE resume_id=%s", (rid,), "one")["text_enc"])
    assert b"Synthetic test resume" not in raw   # stored encrypted
    assert b.get(f"{API}/resumes/{rid}").status_code == 404 and b.delete(f"{API}/resumes/{rid}").status_code == 404 and b.get(f"{API}/resumes").json()["resumes"] == []
    assert b.post(f"{API}/resumes/analyze", json={"resume_id": rid, "country": "Canada"}).status_code == 404
    assert b.post(f"{API}/assistant/chat", json={"message": "Which jobs fit my resume in Canada?", "resume_id": rid}).status_code == 404   # no cross-user retrieval
    assert a.get(f"{API}/resumes/{rid}/report").status_code == 200
    assert a.delete(f"{API}/resumes/{rid}").status_code == 200 and a.get(f"{API}/resumes/{rid}").status_code == 404


@pytest.mark.parametrize("name,data,consent", [("cv.txt", b"x" * 10, "true"), ("cv.pdf", b"not a pdf at all, just text " * 10, "true"), ("cv.exe", b"MZ" + b"0" * 200, "true"),
                                                ("cv.txt", b"y" * (2 * 1024 * 1024 + 10), "true"), ("cv.txt", RESUME.encode(), "false"), ("cv.docx", b"PK\x03\x04junk" + b"0" * 200, "true")])
def test_resume_upload_validation(client, name, data, consent):
    u = make_user(client, "val"); assert upload(u, name=name, data=data, consent=consent).status_code == 422


def test_docx_and_pdf_text_files(client):
    from docx import Document
    d = Document(); [d.add_paragraph(line) for line in RESUME.splitlines()]; buf = io.BytesIO(); d.save(buf)
    u = make_user(client, "docx"); r = upload(u, name="cv.docx", data=buf.getvalue()); assert r.status_code == 200 and "Python" in r.json()["profile"]["skills"]
    assert upload(u, name="cv.txt", data=RESUME.encode()).status_code == 200   # a txt next to the docx


def test_profile_edit_is_cleaned_and_used(client):
    u = make_user(client, "edit"); rid = upload(u).json()["resume_id"]; prof = u.get(f"{API}/resumes/{rid}").json()["profile"]
    prof["skills"]["Kubernetes"] = {"surface": "Kubernetes", "source": "added by you"}; prof["bogus_key"] = "<script>alert(1)</script>"
    out = u.put(f"{API}/resumes/{rid}/profile", json={"profile": prof}).json()["profile"]
    assert "Kubernetes" in out["skills"] and "bogus_key" not in out
    cov = u.post(f"{API}/resumes/analyze", json={"resume_id": rid, "job_field": "Software and IT", "country": "Canada"}).json()
    assert cov["keyword_coverage"]["available"] and "not an ATS score" in cov["keyword_coverage"]["not"]


def test_account_deletion_removes_everything(client):
    u = make_user(client, "del"); rid = upload(u).json()["resume_id"]; assert rid
    assert u.post(f"{API}/auth/delete-account", json={"password": "wrong"}).status_code == 403
    assert u.post(f"{API}/auth/delete-account", json={"password": PW}).status_code == 200
    assert appdb.run("SELECT count(*)::int AS n FROM app.resume WHERE resume_id=%s", (rid,), "one")["n"] == 0
    assert appdb.run("SELECT count(*)::int AS n FROM app.account WHERE email='pytest-del@example.com'", None, "one")["n"] == 0


def test_password_reset_ends_sessions(client):
    u = make_user(client, "reset"); t = client.post(f"{API}/auth/password-reset/request", json={"email": "pytest-reset@example.com"}).json()["dev_token"]
    assert client.post(f"{API}/auth/password-reset/confirm", json={"token": t, "new_password": "another long pass 77"}).status_code == 200
    assert u.get(f"{API}/auth/me").json()["role"] == "guest"   # old session is gone
    assert client.post(f"{API}/auth/password-reset/confirm", json={"token": t, "new_password": "yet another pass 88"}).status_code == 400   # token works once


def test_jobs_filters_pagination_and_injection(client):
    d = client.get(f"{API}/jobs", params={"country": "Canada", "q": "analyst", "page_size": 10}).json()
    assert d["items"] and all(j["country"] == "Canada" and "analyst" in j["title"].lower() for j in d["items"]) and all(j["state"] != "closed" for j in d["items"])
    p2 = client.get(f"{API}/jobs", params={"country": "Canada", "page_size": 5, "page": 2}).json(); p1 = client.get(f"{API}/jobs", params={"country": "Canada", "page_size": 5}).json()
    assert not {j["ad_key"] for j in p1["items"]} & {j["ad_key"] for j in p2["items"]}
    assert client.get(f"{API}/jobs", params={"min_pay": 50000}).status_code == 422
    assert client.get(f"{API}/jobs", params={"q": "'; DROP TABLE wh.fact_job_ads; --"}).status_code == 200
    assert client.get(f"{API}/jobs", params={"country": "Canada' OR '1'='1"}).json()["items"] == []
    s = client.get(f"{API}/jobs", params={"skills": "SQL", "country": "Canada", "page_size": 5}).json()["items"][0]
    assert "SQL" in client.get(f"{API}/jobs/{s['ad_key']}").json()["skills_required"] + client.get(f"{API}/jobs/{s['ad_key']}").json()["skills_preferred"]
    assert client.get(f"{API}/jobs/-5").status_code == 404 or client.get(f"{API}/jobs/-5").status_code == 422


def test_company_profile_has_no_invented_facts(client):
    first = client.get(f"{API}/companies", params={"country": "Canada", "page_size": 3}).json()["items"][0]
    d = client.get(f"{API}/companies/{first['employer_key']}").json()
    assert d["verified_company_information"] is None and d["career_page"] is None and d["totals"]["active"] > 0


def test_saved_feedback_applications_preferences(client):
    u = make_user(client, "me"); ad = client.get(f"{API}/jobs", params={"country": "Canada", "page_size": 2}).json()["items"][0]["ad_key"]
    assert u.post(f"{API}/me/saved-jobs", json={"ad_key": ad, "note": "check"}).status_code == 200 and u.get(f"{API}/me/saved-jobs").json()["items"][0]["ad_key"] == ad
    assert u.post(f"{API}/me/feedback", json={"ad_key": ad, "kind": "relevant"}).status_code == 200 and u.post(f"{API}/me/feedback", json={"ad_key": ad, "kind": "not_relevant"}).status_code == 200
    assert [r["kind"] for r in appdb.run("SELECT kind FROM app.feedback WHERE ad_key=%s AND user_id=(SELECT user_id FROM app.account WHERE email='pytest-me@example.com')", (ad,))] == ["not_relevant"]
    a = u.post(f"{API}/me/applications", json={"title": "Analyst", "status": "applied", "follow_up_on": "2020-01-01", "url": "https://example.com/x"}).json()["application_id"]
    d = u.get(f"{API}/me/applications").json(); assert d["funnel"]["applied"] == 1 and len(d["follow_ups_due"]) == 1
    assert u.post(f"{API}/me/applications", json={"title": "x y", "url": "javascript:alert(1)"}).status_code == 422
    other = make_user(client, "me2"); assert other.put(f"{API}/me/applications/{a}", json={"title": "Hijack"}).status_code == 404 and other.get(f"{API}/me/applications").json()["items"] == []
    assert u.put(f"{API}/me/preferences", json={"country": "Canada", "work_mode": "Remote"}).status_code == 200 and u.get(f"{API}/me/preferences").json()["work_mode"] == "Remote"
    assert u.post(f"{API}/auth/delete-account", json={"password": PW}).status_code == 200


def test_recommendations_follow_rules(client):
    u = make_user(client, "rec"); rid = upload(u).json()["resume_id"]
    r = u.post(f"{API}/recommendations/jobs", json={"resume_id": rid, "country": "Canada", "limit": 6, "exclude_words": ["intern"]}, timeout=300)
    assert r.status_code == 200, r.text; d = r.json(); items = d["items"]
    assert items and all(i["country"] == "Canada" and i["url"] and i["education_compatibility"] is None and 0 <= i["compatibility"] <= 1 for i in items)
    assert all("intern" not in i["title"].lower() for i in items) and "not the chance of being hired" in d["notes"][0]
    assert set(d["weights_used"]) == {"required_skills", "semantic", "experience", "location_and_mode"}
    u.post(f"{API}/me/feedback", json={"ad_key": items[0]["ad_key"], "kind": "dismiss"})
    again = u.post(f"{API}/recommendations/jobs", json={"resume_id": rid, "country": "Canada", "limit": 6}, timeout=300).json()["items"]
    assert items[0]["ad_key"] not in [i["ad_key"] for i in again]   # dismissed jobs are hidden
    gap = u.post(f"{API}/career/skill-gap", json={"resume_id": rid, "country": "Canada", "job_field": "Data and AI"}).json()
    assert gap["gap"] and not {g["skill"].lower() for g in gap["gap"]} & {s.lower() for s in gap["skills_used"]}
    road = u.post(f"{API}/career/roadmap", json={"resume_id": rid, "country": "Canada", "job_field": "Data and AI"}).json()
    assert road["steps"][0]["order"] == 1 and road["not_included"]


def test_reports_for_researchers_only_and_safe_cells(client):
    r = make_user(client, "res", "researcher")
    c = r.post(f"{API}/reports/generate", json={"kind": "skills", "country": "Canada", "format": "csv"}); assert c.status_code == 200 and "Most named skills" in c.text and "text/csv" in c.headers["content-type"]
    x = r.post(f"{API}/reports/generate", json={"kind": "market", "country": "Canada", "format": "xlsx"}); assert x.status_code == 200 and x.content[:2] == b"PK"
    assert r.post(f"{API}/reports/generate", json={"kind": "salary", "format": "md"}).status_code == 422
    assert r.get(f"{API}/admin/models").status_code == 200 and r.get(f"{API}/admin/users").status_code == 403


def test_assistant_streams_steps_and_final_answer(client):
    with client.stream("POST", f"{API}/assistant/chat", json={"message": "How many job ads do you have for Canada?"}) as r:
        text = "".join(r.iter_text())
    events = [blk.split("\n")[0].replace("event: ", "") for blk in text.split("\n\n") if blk.startswith("event:")]
    assert events[0] == "plan" and "final" in events and events[-1] == "done"
    final = json.loads([blk for blk in text.split("\n\n") if blk.startswith("event: final")][0].split("data: ", 1)[1])
    assert final["status"] == "answered" and final["usage"]["language_model_tokens"] == 0 and "99,247" in final["answer"]


def test_interview_prep_uses_real_skills_and_labels_templates(client):
    u = make_user(client, "iv"); rid = upload(u).json()["resume_id"]
    r = u.post(f"{API}/interviews/prep", json={"job_field": "Data and AI", "country": "United States", "resume_id": rid, "topics": 4}); assert r.status_code == 200, r.text
    d = r.json(); assert len(d["topics"]) == 4 and all(len(t["practice_prompts"]) == 3 and t["on_your_resume"] in (True, False) for t in d["topics"])
    assert any("not questions this employer will ask" in n for n in d["notes"]) and any("no language model" in n for n in d["notes"])
    assert client.post(f"{API}/interviews/prep", json={"job_field": "Data and AI", "country": "United States"}).status_code == 401
    assert u.post(f"{API}/interviews/prep", json={"job_field": "Data and AI", "country": "United States", "resume_id": rid + 99999}).status_code == 404


def test_answer_check_is_rule_based(client):
    u = make_user(client, "ans")
    short = u.post(f"{API}/interviews/check-answer", json={"answer": "I did it."}).json(); assert short["words"] == 3 and any("Only 3 words" in n for n in short["notes"]) and "not a score" in short["not"]
    good = ("At the time the team was losing a day each week to manual reports. I built a Python script that pulled the data and wrote the report, and I set it up to run every night. "
            "As a result the weekly report took 10 minutes instead of 6 hours and the team used the time for analysis. I also wrote a short guide so my colleagues could run it themselves.")
    d = u.post(f"{API}/interviews/check-answer", json={"answer": good}).json(); assert d["has"] == {"situation": True, "action": True, "result": True} and d["has_a_figure"]


def test_scanned_pdf_is_read_with_ocr(client):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1240, 1754), "white"); dr = ImageDraw.Draw(img); f = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 34) if os.name == "nt" else ImageFont.load_default()
    for k, line in enumerate(["Alex Sample", "Experience", "Data Analyst, Example Corp, Jan 2022 - Present", "- Wrote SQL queries and Python scripts for weekly reports", "- Built dashboards in Tableau used by managers", "Education", "BSc Computer Science, 2021", "Skills", "Python, SQL, Excel, Tableau"]): dr.text((90, 100 + k * 70), line, fill="black", font=f)
    buf = io.BytesIO(); img.save(buf, "PDF", resolution=150)
    u = make_user(client, "ocr"); r = upload(u, name="scan.pdf", data=buf.getvalue()); assert r.status_code == 200, r.text
    assert "Python" in r.json()["profile"]["skills"] and "SQL" in r.json()["profile"]["skills"]


def test_pdf_exports(client):
    u = make_user(client, "pdf"); rid = upload(u).json()["resume_id"]
    r = u.get(f"{API}/resumes/{rid}/report?format=pdf"); assert r.status_code == 200 and r.content[:5] == b"%PDF-" and r.headers["content-type"] == "application/pdf"
    rs = make_user(client, "pdfr", "researcher").post(f"{API}/reports/generate", json={"kind": "skills", "country": "Canada", "format": "pdf"}); assert rs.status_code == 200 and rs.content[:5] == b"%PDF-"


def test_email_is_sent_only_when_smtp_is_set(client, monkeypatch):
    import socketserver
    import threading
    import time
    got: list[str] = []

    class H(socketserver.StreamRequestHandler):
        def handle(self):
            w = lambda t: self.wfile.write((t + "\r\n").encode())  # noqa: E731
            w("220 test"); data = False; buf = []
            while (ln := self.rfile.readline()):
                t = ln.decode(errors="replace").rstrip("\r\n")
                if data:
                    if t == ".": got.append("\n".join(buf)); data = False; w("250 ok")
                    else: buf.append(t)
                elif t.upper().startswith("DATA"): data = True; w("354 go")
                elif t.upper().startswith("QUIT"): w("221 bye"); return
                else: w("250 ok")
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        monkeypatch.setenv("SMTP_HOST", "127.0.0.1"); monkeypatch.setenv("SMTP_PORT", str(srv.server_address[1])); monkeypatch.setenv("SMTP_SECURITY", "none")
        email = f"pytest-mail-{uuid.uuid4().hex[:8]}@example.com"
        r = client.post(f"{API}/auth/register", json={"email": email, "password": "Tr1cky-Horse-Battery9"}); assert r.status_code == 200 and "dev_token" not in r.json()
        for _ in range(50):
            if got: break
            time.sleep(0.1)
        assert got and "/verify?token=" in got[0] and "Confirm your CareerPulse AI email" in got[0]
        assert appdb.run("SELECT o.note FROM app.outbox o JOIN app.account a USING (user_id) WHERE a.email=%s", (email,), "one")["note"] == "sent"
        appdb.run("DELETE FROM app.account WHERE email=%s", (email,), "none")
    finally:
        srv.shutdown()
    monkeypatch.delenv("SMTP_HOST")
    r = client.post(f"{API}/auth/register", json={"email": f"pytest-nomail-{uuid.uuid4().hex[:8]}@example.com", "password": "Tr1cky-Horse-Battery9"}); assert "dev_token" in r.json()


def test_security_headers_and_request_id(client):
    r = client.get(f"{API}/auth/me"); assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY" and r.headers["x-request-id"]


def test_roadmaps_flows_and_pay_whiskers(client):
    lst = client.get(f"{API}/roadmaps", params={"kind": "field"}).json()["items"]
    assert len(lst) >= 10 and all(r["kind"] == "field" for r in lst)
    d = client.get(f"{API}/roadmaps/field/{lst[0]['name']}").json()
    assert {"foundation", "core", "specialist"} == set(d["stages"]) and d["stages"]["foundation"]
    assert all(0 < s["share"] <= 1 for v in d["stages"].values() for s in v)
    assert client.get(f"{API}/roadmaps/field/Nothing%20here").status_code == 404
    f = client.get(f"{API}/analytics/flows").json()
    assert f["field_to_level"] and all(x["ads"] > 0 for x in f["field_to_level"])
    pay = client.get(f"{API}/analytics/salaries").json()
    g = pay["by_field"][0]
    assert g["p10"] <= g["q1"] <= g["median"] <= g["q3"] <= g["p90"]


def test_guest_session_can_use_resume_and_interviews_without_signing_in(client):
    g = TestClient(app); g.__enter__()
    r = g.post(f"{API}/auth/guest"); assert r.status_code == 200 and r.json()["guest"] and r.json()["email"].endswith("@guest.invalid")
    g.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    rid = upload(g).json()["resume_id"]
    assert g.post(f"{API}/interviews/prep", json={"job_field": "Data and AI", "country": "United States", "resume_id": rid, "topics": 3}).status_code == 200
    assert g.post(f"{API}/auth/guest").status_code == 409   # one session at a time
    other = make_user(client, "gs")
    assert other.get(f"{API}/resumes/{rid}").status_code == 404   # nobody else can open it
    assert client.get(f"{API}/resumes").status_code == 401
    # the guest account cannot be signed in to with a guessed password
    assert client.post(f"{API}/auth/login", json={"email": r.json()["email"], "password": PW}).status_code == 401
    appdb.run("DELETE FROM app.account WHERE email LIKE '%%@guest.invalid'", None, "none")


def test_graph_endpoints(client):
    s = client.get(f"{API}/graph/skills/Python").json()
    assert s["related"] and all(0 < r["npmi"] <= 1 and r["lift"] > 1 for r in s["related"]) and client.get(f"{API}/graph/skills/Nonexistent").status_code == 404
    roles = client.get(f"{API}/graph/roles", params={"search": "engineer"}).json()["items"]; assert roles
    r = client.get(f"{API}/graph/roles/{roles[0]['key']}").json()
    assert 0 < len(r["neighbours"]) <= 12 and all(0 < n["similarity"] <= 1.0001 for n in r["neighbours"]) and r["notes"]
    assert [n["similarity"] for n in r["neighbours"]] == sorted((n["similarity"] for n in r["neighbours"]), reverse=True)
    m = client.get(f"{API}/graph/role-map", params={"top": 40}).json()
    keys = {n["key"] for n in m["nodes"]}; assert len(keys) == 40 and all(e["a"] in keys and e["b"] in keys for e in m["links"])


def test_graph_evaluation_beats_chance():
    import json
    from pathlib import Path
    rep = json.loads((Path(__file__).resolve().parents[2] / "reports/graph/graph_eval.json").read_text(encoding="utf-8"))
    assert rep["role_graph"]["top5_same_field"] > 3 * rep["role_graph"]["same_field_by_chance"]
    assert rep["skill_graph"]["category_purity"] > rep["skill_graph"]["purity_if_one_big_cluster"]
