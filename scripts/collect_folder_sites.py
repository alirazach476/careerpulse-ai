"""Read ads on the own sites of companies from companies/*.txt, with the same rules as collect_user_list_sites.py."""
import asyncio
import sys

import collect_user_list_sites as s

s.LK = s.ROOT / "reports/company_registry/folder_lookup.json"
s.OUT = s.ROOT / "reports/pk_jobs/folder_sites_raw.json"
sys.stdout.reconfigure(encoding="utf-8")
asyncio.run(s.main())
