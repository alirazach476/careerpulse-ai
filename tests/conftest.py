"""Test settings: no background model warm-up inside test apps (it would slow every test app start)."""
import os
from pathlib import Path

os.environ["PREWARM_COUNTRIES"] = ""


# a few script tests read local working data that is not published (see README); without it they are left out instead of failing
_ROOT = Path(__file__).resolve().parents[1]
collect_ignore = [name for name, needs in (("test_excluded_employers.py", "reports/india_jobs/india_jobs.csv"), ("test_pakistan.py", "reports/company_registry/pakistan_government_institutions.csv"), ("test_ai_country_jobs.py", "data/reference/ai_employers"), ("test_sports.py", "data/reference/sports_boards.txt"), ("test_usa_places.py", "data/reference/us_places/place.zip")) if not (_ROOT / needs).exists()]
