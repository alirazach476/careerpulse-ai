"""Export real collected jobs for master-list companies and Pakistan-located jobs.
Skills = terms from a fixed vocabulary literally found in the description (no inference)."""
import csv
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).parent))
from skills_vocab import skills  # noqa: E402

norm=lambda s:re.sub(r"[^a-z0-9]","",str(s).lower())
master=json.load(open("reports/company_registry/pakistan_companies_master.json",encoding="utf-8"))
names={norm(x["company"]):x for x in master}
out=[]; pk_re=re.compile(r"pakistan|karachi|lahore|islamabad|rawalpindi|peshawar|faisalabad|multan|quetta|sialkot|hyderabad, sindh",re.I)
for f in glob.glob("data/silver/source=*/**/jobs.parquet",recursive=True):
    for r in pq.read_table(f).to_pylist():
        k=norm(r["company_name"]); in_master=k in names
        pk=bool(pk_re.search(r["location_raw"] or ""))
        if not(in_master or (pk and r["source_id"]!="himalayas")): continue
        d=r["description_text"] or ""
        out.append({"company":r["company_name"],"in_master_list":in_master,"industry":names[k]["industry"] if in_master else "",
          "job_title":r["title"],"location":r["location_raw"],"department":r["department"],"employment_type":r["employment_type_raw"],
          "skills_mentioned":"; ".join(skills(d+" "+(r["title"] or ""))),"description":d,"salary_text":r["salary_text"],
          "posted_at":r["posted_at"],"job_url":r["source_url"],"source":r["source_id"],"license_attribution":r["attribution"]})
out.sort(key=lambda x:(not x["in_master_list"],str(x["company"]).lower(),str(x["job_title"])))
w=csv.DictWriter(open("reports/pk_jobs/pakistan_it_jobs.csv","w",newline="",encoding="utf-8-sig"),fieldnames=list(out[0]));w.writeheader();w.writerows(out)
json.dump(out,open("reports/pk_jobs/pakistan_it_jobs.json","w",encoding="utf-8"),ensure_ascii=False)
c=Counter(o["company"] for o in out if o["in_master_list"])
print(len(out),"jobs;",sum(o["in_master_list"] for o in out),"from master-list companies;",len({o["company"] for o in out}),"companies")
print(c.most_common(40)); print(Counter(o["source"] for o in out))
print("with skills:",sum(1 for o in out if o["skills_mentioned"]),"| with description:",sum(1 for o in out if len(o["description"])>50))
