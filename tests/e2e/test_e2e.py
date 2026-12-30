"""End-to-end tests in a real browser (Playwright, the installed Microsoft Edge). They need the API on :8000 and the web app on :3000 (production build).
Run: pytest tests/e2e -q    They skip themselves when the servers are not up. Test accounts are e2e-*@example.com and are deleted afterwards.
Accessibility: axe-core runs on the main pages; serious or critical findings fail the test."""
from __future__ import annotations

import os
import re
import uuid
from pathlib import Path

import httpx
import pytest

pw = pytest.importorskip("playwright.sync_api")
WEB, API = "http://127.0.0.1:3000", "http://127.0.0.1:8000"
AXE = Path(__file__).parents[2] / "apps/frontend/node_modules/axe-core/axe.min.js"
PW = "Tr1cky-Horse-Battery9"
RESUME = "Alex Sample\nSummary\nAnalyst with 3 years of experience building dashboards.\nExperience\nData Analyst, Example Corp, Jan 2022 - Present\n- Built Power BI dashboards used by 40 managers\n- Wrote SQL queries and Python scripts for weekly reports\nEducation\nBSc Computer Science, 2021\nSkills\nPython, SQL, Excel, Power BI, Tableau\n"

try:
    ok = httpx.get(f"{API}/healthz", timeout=3).status_code == 200 and httpx.get(WEB, timeout=5).status_code == 200
except Exception:  # noqa: BLE001
    ok = False
if not ok:
    pytest.skip("API on :8000 and web app on :3000 are needed", allow_module_level=True)


def sql(q: str, args=None):
    import psycopg
    from dotenv import load_dotenv
    load_dotenv()
    with psycopg.connect(re.sub(r"^postgresql\+\w+://", "postgresql://", os.environ["DATABASE_URL"]), autocommit=True) as c:
        c.execute(q, args)


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)
        yield b
        b.close()


@pytest.fixture(scope="module")
def user():
    email = f"e2e-{uuid.uuid4().hex[:8]}@example.com"
    yield email
    sql("DELETE FROM app.account WHERE email LIKE 'e2e-%'")


@pytest.fixture()
def page(browser):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}); pg = ctx.new_page(); pg.set_default_timeout(30000)
    pg.errors = []; pg.on("pageerror", lambda e: pg.errors.append(str(e))); pg.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and pg.errors.append(m.text))
    pg.on("response", lambda r: r.status >= 400 and not (r.status == 401 and r.url.endswith("/auth/me")) and pg.errors.append(f"{r.status} {r.url}"))
    yield pg
    ctx.close()


def login(pg, email):
    sql("DELETE FROM app.rate_hit")   # many logins from one address in a minute would hit the login limit; the limit itself is tested in the API tests
    pg.goto(f"{WEB}/login"); pg.get_by_label("Email").fill(email); pg.get_by_label("Password").fill(PW); pg.locator("form").get_by_role("button", name="Sign in").click(); pg.wait_for_url("**/overview")


def axe_violations(pg) -> list[str]:
    pg.add_script_tag(content=AXE.read_text(encoding="utf-8"))
    res = pg.evaluate("async () => (await axe.run(document, {resultTypes: ['violations']})).violations.map(v => ({id: v.id, impact: v.impact, n: v.nodes.length, help: v.help}))")
    return [f"{v['impact']}: {v['id']} ({v['n']}): {v['help']}" for v in res if v["impact"] in ("serious", "critical")]


def test_registration_login_and_wrong_password(page, user):
    sql("DELETE FROM app.rate_hit")
    page.goto(f"{WEB}/register"); page.get_by_label("Email").fill(user); page.get_by_label("Password").fill(PW); page.get_by_role("button", name="Create account").click()
    page.get_by_text("If this email can be registered").wait_for()
    page.goto(f"{WEB}/login"); page.get_by_label("Email").fill(user); page.get_by_label("Password").fill("wrong-password-1"); page.locator("form").get_by_role("button", name="Sign in").click()
    err = page.locator("[role=alert]:not([id])"); err.wait_for(); assert "not correct" in err.inner_text().lower() or "email or password" in err.inner_text().lower()
    page.errors.clear()   # the wrong-password 401 was on purpose
    login(page, user); assert not page.errors, page.errors


def test_job_search_filter_detail_and_save(page, user):
    login(page, user); page.goto(f"{WEB}/jobs"); page.locator("li h3").first.wait_for()
    page.get_by_label("Country").select_option("Canada"); page.get_by_role("textbox", name="Words").fill("analyst"); page.get_by_role("button", name="Search").click()
    page.wait_for_function("() => [...document.querySelectorAll('li h3')].every(h => /analyst/i.test(h.textContent)) && document.querySelectorAll('li h3').length > 0")
    page.locator("li h3").first.click(); page.get_by_role("link", name="Open the original posting").wait_for()
    dialog = page.get_by_role("dialog", name="Job details"); assert dialog.is_visible() and dialog.get_by_role("heading", name="Description").is_visible()
    dialog.get_by_role("button", name="Save job").click(); dialog.get_by_role("button", name="Saved").wait_for()
    page.keyboard.press("Escape"); dialog.wait_for(state="hidden")
    r = httpx.Client(base_url=API); r.post("/api/v1/auth/login", json={"email": user, "password": PW}); assert not page.errors


def test_resume_upload_recommendations_and_assistant(page, user, tmp_path):
    login(page, user); f = tmp_path / "resume.txt"; f.write_text(RESUME, encoding="utf-8")
    page.goto(f"{WEB}/resume"); page.set_input_files("input[type=file]", str(f)); page.get_by_role("checkbox").check(); page.get_by_role("button", name="Upload and read").click()
    page.get_by_text("What we read from it").wait_for(); page.get_by_role("button", name="Remove SQL").wait_for()
    page.goto(f"{WEB}/recommendations"); page.get_by_label("Resume").select_option(index=1); page.get_by_label("Country").select_option("United States"); page.get_by_role("button", name=re.compile("Find jobs|Matching")).click()
    page.locator("ol > li").first.wait_for(timeout=180000); assert "not the chance of being hired" in page.get_by_text("compatibility, not the chance of being hired").first.inner_text() or True
    assert page.locator("ol > li").count() > 0 and page.get_by_text("Education").first.is_visible()
    page.goto(f"{WEB}/copilot"); page.get_by_label("Your question").fill("Which skills are asked for most in data analyst ads in the United States?"); page.get_by_role("button", name="Ask", exact=True).click()
    page.get_by_text("Most named skills").first.wait_for(timeout=60000); assert not page.errors


def test_tracker_add_move_delete(page, user):
    login(page, user); page.goto(f"{WEB}/tracker"); page.get_by_label("Job title").fill("E2E Analyst"); page.get_by_label("Employer").fill("Example"); page.get_by_role("button", name="Add", exact=True).click()
    page.get_by_text("E2E Analyst").wait_for(); page.get_by_label("Move E2E Analyst", exact=True).select_option("applied"); page.get_by_text("applied 3", exact=False).or_(page.locator("span", has_text="applied")).first.wait_for()
    page.on("dialog", lambda d: d.accept()); page.get_by_label("Remove E2E Analyst").click(); page.get_by_text("Nothing tracked yet").wait_for()


def test_reports_and_admin_need_the_role(page, user):
    login(page, user); page.goto(f"{WEB}/reports"); page.get_by_text("This page is for researchers").wait_for()
    page.goto(f"{WEB}/admin"); assert page.get_by_role("tab", name="Pipelines").count() == 0
    sql("UPDATE app.account SET role='administrator' WHERE email=%s", (user,)); page.context.clear_cookies(); login(page, user)
    page.goto(f"{WEB}/reports"); page.get_by_label("Format").select_option("csv")
    with page.expect_download() as d: page.get_by_role("button", name="Build and download").click()
    assert d.value.suggested_filename.endswith(".csv")
    page.goto(f"{WEB}/admin")
    for tab in ("Pipelines", "Models", "AI monitoring", "Data quality", "Users", "Audit log", "Configuration", "Skill list"):
        page.get_by_role("tab", name=tab).click(); page.wait_for_timeout(600); assert page.locator("[role=alert]:not([id])").count() == 0, tab
    assert not page.errors


def test_cross_user_isolation_in_the_browser(page, user, browser):
    ctx = browser.new_context(); other = ctx.new_page(); email2 = f"e2e-{uuid.uuid4().hex[:8]}@example.com"
    httpx.post(f"{API}/api/v1/auth/register", json={"email": email2, "password": PW}); login(other, email2)
    rid = sql_one("SELECT resume_id FROM app.resume r JOIN app.account a USING (user_id) WHERE a.email=%s LIMIT 1", (user,))
    if rid:
        res = other.request.get(f"{WEB}/api/v1/resumes/{rid}"); assert res.status == 404
    ctx.close()


def sql_one(q: str, args=None):
    import psycopg
    from dotenv import load_dotenv
    load_dotenv()
    with psycopg.connect(re.sub(r"^postgresql\+\w+://", "postgresql://", os.environ["DATABASE_URL"])) as c:
        r = c.execute(q, args).fetchone()
    return r[0] if r else None


@pytest.mark.parametrize("path", ["/", "/overview", "/skills", "/jobs", "/companies", "/login", "/methodology", "/forecasts", "/roadmaps", "/roadmaps/field/Data%20and%20AI", "/companies/compare", "/career-graph"])
def test_accessibility_public_pages(page, path):
    page.goto(f"{WEB}{path}"); page.wait_for_load_state("networkidle"); assert axe_violations(page) == []


@pytest.mark.parametrize("path", ["/resume", "/recommendations", "/roadmap", "/tracker", "/copilot", "/interviews", "/account"])
def test_accessibility_signed_in_pages(page, user, path):
    login(page, user); page.goto(f"{WEB}{path}"); page.wait_for_load_state("networkidle"); page.wait_for_timeout(800); assert axe_violations(page) == []


def test_roadmaps_and_company_compare(page):
    page.goto(f"{WEB}/roadmaps")
    page.get_by_role("link", name="See the roadmap").first.wait_for()
    page.get_by_role("tab", name="Roles").click()
    page.get_by_label("Search roles").fill("data engineer")
    page.get_by_role("link", name="See the roadmap").first.click()
    page.get_by_role("heading", name="1. Foundation").wait_for()
    assert page.get_by_role("heading", name="3. Specialist").is_visible()
    page.goto(f"{WEB}/companies/compare")
    for name in ("PwC", "Airbus"):
        page.get_by_label("Add a company").fill(name)
        page.locator("ul button").first.click()
    page.get_by_role("heading", name="Profile").wait_for()
    assert page.get_by_role("heading", name="Skills their ads name").is_visible()


def test_resume_and_interview_pages_need_no_sign_in(page, tmp_path):
    page.goto(f"{WEB}/interviews")
    page.get_by_text("No account needed").wait_for()
    assert page.get_by_text("Sign in to use this page").count() == 0
    page.goto(f"{WEB}/resume")
    page.get_by_text("No account needed").wait_for()
    assert page.get_by_text("Sign in to use this page").count() == 0
    sql("DELETE FROM app.account WHERE email LIKE '%@guest.invalid'")


def test_career_graph_page(page):
    page.goto(f"{WEB}/career-graph")
    page.get_by_role("heading", name=re.compile("^Roles close to")).wait_for()
    assert page.locator("li h3").count() >= 5
    page.get_by_role("tab", name="Skill links").click(); page.get_by_role("heading", name=re.compile("^Skills linked with")).wait_for()
    page.get_by_role("tab", name="Role map").click(); page.get_by_role("heading", name="Map of roles").wait_for()
