"""Look up employers known only from job portals: website + careers page (find) or public job boards by name (boards <provider>). Same code and rules as the user-list lookups."""
import asyncio
import csv
import sys

import user_list_companies as u

sys.stdout.reconfigure(encoding="utf-8")
REG = u.ROOT / "reports/company_registry"


def load():
    out = {}
    for r in csv.DictReader(open(u.ROOT / "reports/pk_jobs/missing_companies.csv", encoding="utf-8-sig")):
        if r["known_from"] != "your uploaded lists" and len(u.key(r["company"])) > 3:
            out[u.key(r["company"])] = dict(company=r["company"], core=u.core(r["company"]), cities=[], phones=[], lists=["portal"])
    return len(out), out, []


u.load = load
mode = sys.argv.pop(1)
if mode == "find":
    import user_list_find as f
    f.OUT = REG / "portal_lookup.json"
    asyncio.run(f.main())
else:
    import pathlib
    (REG / "portal").mkdir(exist_ok=True)
    src = pathlib.Path(__file__).with_name("user_list_boards.py").read_text("utf-8").replace('R = ROOT / "reports/company_registry"', 'R = ROOT / "reports/company_registry/portal"')
    exec(compile(src, "user_list_boards.py", "exec"), {"__name__": "boards"})  # noqa: S102 - our own script with another output folder
