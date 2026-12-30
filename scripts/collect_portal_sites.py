"""Ads on the own sites of employers known from job portals (portal_lookup.json); same rules as collect_user_list_sites.py."""
import asyncio
import sys

import collect_user_list_sites as s

s.LK = s.ROOT / "reports/company_registry/portal_lookup.json"
s.OUT = s.ROOT / "reports/pk_jobs/portal_sites_raw.json"
sys.stdout.reconfigure(encoding="utf-8")
asyncio.run(s.main())
