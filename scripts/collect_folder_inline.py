"""Jobs written directly on careers pages of companies from companies/*.txt; same rules as collect_inline_careers.py."""
import asyncio
import sys

import collect_inline_careers as s

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    s.SOURCES = ("company_registry/folder_lookup.json", "pk_jobs/folder_sites_raw.json")
    s.OUT = s.R / "folder_inline_raw.json"
    asyncio.run(s.main())
