"""Real vacancies from the open government files of Taiwan and Hong Kong -> reports/taiwan_jobs/taiwan_public_jobs.csv, reports/hongkong_jobs/hongkong_public_jobs.csv

taiwanjobs.jsonl            TaiwanJobs, the public job service (https://data.gov.tw/dataset/44062), saved by collect_taiwanjobs.py
taipei_city_jobs.xml        posts in Taipei City's own offices and schools (https://data.gov.tw/dataset/128467)
gov-job-vacancies-en.json   Hong Kong government vacancies (https://data.gov.hk/en-data/dataset/hk-csb-csb-gov-vacancies)

Taiwan: Open Government Data License, version 1.0. Hong Kong: DATA.GOV.HK terms, reuse allowed with the source named.
The employer's own text is kept. Skills are AI-written from the job title and official job group. Names, phones and emails of private people are taken out.
"""
import csv
import datetime
import html
import json
import re
from collections import Counter

from chinese_titles import english
from uk_open_apply import COLS, write_up
from user_list_companies import ROOT, key

TODAY = datetime.date.today().isoformat()
SURNAMES = "陳林黃張李王吳劉蔡楊許鄭謝郭洪邱曾廖賴徐周葉蘇莊江呂何羅高蕭潘朱簡鍾彭游詹胡施沈余盧梁趙顏柯翁魏孫戴方宋范鄧杜傅侯曹薛丁卓馬阮董唐溫藍蔣石古紀姚連歐馮程湯黎姜"
FIRM = re.compile(r"[行店社坊館廠所會院堂屋家號園局處校司室部舖鋪站場樓館軒記莊鋪餐食]$|公司|企業|工作|工程|診所|醫|股份|有限|中心|集團|銀行|大學|國小|國中|超商|髮|美|咖啡|麵|飯|車|茶|藥|幼兒")
PERSON = re.compile(r"(?:先生|小姐|女士|太太|老師|君)$")
# 0900-1800 is working hours, 04-1000-1252 a road section: neither is a phone
PHONE = re.compile(r"(?<![\d,./])(?!0\d[0-5]\d ?[-~～至] ?[0-2]\d[0-5]\d(?!\d))(?:\+?886[- ]?|[(（]?0)\d{1,3}[)）]?[- ]?\d{3,4}[- ]?\d{3,4}(?:(?:轉|分機|#|ext\.?) ?\d+)?(?!\d)")
PRIVATE = [(re.compile(r"(?<![\d/])09\d{3}-\d{5}(?!\d)"), "[phone removed]"), (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email removed]"), (PHONE, "[phone removed]"),
           (re.compile(rf"[{SURNAMES}][\u4e00-\u9fff]{{0,2}}(?:先生|小姐|女士|太太)"), "[name removed]"),
           (re.compile(rf"(?<![\u4e00-\u9fff])[{SURNAMES}][\u4e00-\u9fff]{{1,2}}(?= ?\[phone)"), "[name removed] "),
           (re.compile(rf"(?<=聯絡人|承辦人|請洽詢)[:： ]*[{SURNAMES}][\u4e00-\u9fff]{{1,2}}(?![\u4e00-\u9fff])"), " [name removed]"), (re.compile(rf"[{SURNAMES}](?:老闆|店長|經理|主任)(?![\u4e00-\u9fff])"), "[name removed]"), (re.compile(r"(?i)line ?(?:id|帳號)? ?[:：] ?@?[\w.-]+"), "[LINE id removed]")]
# official job group (Chinese) -> English role; first match wins
_T = """
園藝|花卉|植栽 ~ Gardener
內外場|外場|內場 ~ Waiter
照顧服務|居家|看護|長照|照服 ~ Caregiver
護理|護士 ~ Nurse
藥師|藥劑 ~ Pharmacist
醫師|獸醫 ~ Doctor
治療師|檢驗師|放射|營養師|醫事|醫院|驗光 ~ Medical Technologist
美髮|美容|美甲|芳療|按摩|整體 ~ Beautician
家事|清潔|環境|洗滌|廚務清|工友|資源回收|洗車 ~ Cleaner
房務|旅館|飯店|客房 ~ Housekeeper
櫃檯|接待員$|總機|訂房 ~ Hotel Receptionist
咖啡|吧檯|調酒|飲料 ~ Barista
麵包|西點|烘焙 ~ Baker
廚師|廚房|烹飪|食品加工 ~ Cook
餐飲|餐廳|服務生 ~ Waiter
保全|警衛|大樓管理|守衛 ~ Security Guard
保母|幼|教保|托育 ~ Childcare Worker
教師|老師|教授|講師|補習|教練|助教 ~ Teacher
社工|社會工作|輔導|公益 ~ Social Worker
會計|出納|記帳|稅務|審計 ~ Accountant
財務|金融|證券|銀行 ~ Financial Analyst
保險|理賠|核保 ~ Insurance Advisor
人資|人力|人事 ~ HR Officer
法務|律師|智財|專利 ~ Legal Counsel
採購 ~ Purchasing Officer
倉|物流|運輸規劃|理貨|堆高機|資材|船務|報關|生管 ~ Logistics Coordinator
司機|駕駛|外務|快遞|外送|送貨 ~ Driver
軟體|程式|網站|韌體|系統分析|資訊工程|演算法 ~ Software Engineer
網路|資訊|MIS|電腦|系統維護 ~ IT Support Engineer
半導體|IC|電子|電機|電力|光電|通訊 ~ Electrical Engineer
水電|配線|電工 ~ Electrician
機械設計|機構|模具 ~ Mechanical Design Engineer
維修|技術員|空調|保養|汽車|機車|機電|修護|設備 ~ Maintenance Technician
焊|鉚 ~ Welder
CNC|車床|銑床|沖壓|鈑金|噴漆|木工|操作|作業員|包裝|組裝|生產|製造|加工|裁縫|印刷 ~ Production Operator
品管|品質|檢驗 ~ Quality Assurance Engineer
職業安全|勞安|環安|安全衛生 ~ Health and Safety Officer
工地|營建|土木|建築|結構|泥作|裝潢|監工|工務|施工|測量|油漆|粗工 ~ Civil Engineer
製圖|室內設計|繪圖 ~ CAD Drafter
美編|設計|美術|動畫 ~ Graphic Designer
行銷|廣告|公關|企劃|社群|媒體 ~ Marketing Specialist
編輯|記者|文案|翻譯 ~ Content Writer
專案 ~ Project Manager
客服|客戶服務|電話 ~ Customer Service Representative
門市|專櫃|店員|收銀|賣場|店長|銷售 ~ Retail Sales Associate
房地產|不動產|仲介 ~ Real Estate Agent
國貿|業務|營業 ~ Sales Representative
農|林|漁|牧|養殖 ~ Farm Worker
研究|研發|實驗|化學|化工|生技 ~ Research Scientist
主管|經理|儲備幹部|店長 ~ Manager
行政|秘書|總務|文書|助理|事務|書記|科員|幹事|工讀 ~ Administrative Assistant
"""
ROLES = [(re.compile(k), v) for k, v in (x.split(" ~ ") for x in _T.strip().splitlines())]
VAGUE = re.compile(r"兼職|儲備|其他|工讀|助理$|不拘")  # job groups that say little: read the title first
GROUP = {"醫療": "Medical Assistant", "旅遊": "Waiter", "業務": "Sales Representative", "經營": "Administrative Assistant", "清潔": "Cleaner", "客服": "Customer Service Representative", "財務": "Accountant", "營建": "Construction Worker", "物流": "Logistics Coordinator", "保全": "Security Guard",
         "技術": "Maintenance Technician", "行銷": "Marketing Specialist", "教育": "Teacher", "資訊": "IT Support Engineer", "品管": "Production Operator", "工程": "Engineer", "人資": "HR Officer", "廣告": "Graphic Designer", "農林": "Farm Worker", "新聞": "Content Writer", "傳播": "Video Editor"}


# work the shared role library has no skills for; written by AI
OWN_SKILLS = [(re.compile(k), v) for k, v in (
    (r"船|漁|海洋|養殖|水產", "Deck and Net Work; Fish Handling; Boat or Pond Safety; Equipment Care; Teamwork; Physical Stamina"),
    (r"畜|牧|飼育|豬|雞|鴨|牛", "Animal Feeding; Animal Health Checks; Barn Cleaning; Disease Prevention; Record Keeping; Physical Stamina"),
    (r"農|栽培|蔬菜|果園|花卉|採收|有機", "Planting and Harvesting; Watering and Fertilising; Pest Control; Farm Tool Use; Sorting and Packing; Physical Stamina"),
    (r"林業|造林|伐木", "Tree Planting; Pruning; Forest Tool Use; Work Safety; Physical Stamina"),
    (r"派報|發傳單", "Leaflet Delivery; Route Planning; Time Keeping; Polite Contact with People"),
)]


def role(*texts, group=""):
    for t in texts:
        for k, v in ROLES:
            if t and k.search(t):
                return v
    for t in texts:
        if t and (e := english(t)) != t:
            return e
    return next((v for k, v in GROUP.items() if group.startswith(k)), "")


def employer(name):
    """a private person who hires at home is not named"""
    name = " ".join(name.split())
    if PERSON.search(name) or (2 <= len(name) <= 3 and name[0] in SURNAMES and not FIRM.search(name)):
        return "Private household or person (name removed)"
    return name


def clean(text):
    text = html.unescape(re.sub(r"(?i)<br ?/?>|&lt;br ?/?&gt;", "\n", text))
    text = re.sub(r"<[^>]+>", " ", text)
    for rx, new in PRIVATE:
        text = rx.sub(new, text)
    return "\n".join(x.strip() for x in text.splitlines() if x.strip())


def day(s):
    """20261231 or the Taiwanese year 1151231 -> 2026-12-31"""
    if re.fullmatch(r"20\d{6}", s or ""):
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"
    if re.fullmatch(r"1\d{6}", s or ""):
        return f"{int(s[:3]) + 1911}-{s[3:5]}-{s[5:]}"
    return ""


def taiwan():
    f = ROOT / "data/reference/taiwan/taiwanjobs.jsonl"
    seen_on = datetime.date.fromtimestamp(f.stat().st_mtime).isoformat()
    for line in f.open(encoding="utf-8"):
        r = json.loads(line)
        lo, hi = r["NT_L"], r["NT_U"]
        pay = f"TWD {int(lo):,} - {int(hi):,} ({r['SALARYCD']})" if lo.isdigit() and hi.isdigit() and int(lo) else r["SALARYCD"]
        end = day(r["STOP_DATE"])
        facts = "; ".join(x for x in (f"job group: {r['CJOB_NAME2']}", f"people wanted: {r['JOB_PERSON']}", f"hours: {r['WKTIME']}", f"experience: {r['EXPERIENCE']}", f"education: {r['EDGRDESC']}") if not x.endswith(": "))
        yield dict(company=employer(r["COMPNAME"]), job_title=clean(r["OCCU_DESC"]) or r["CJOB_NAME2"], text=clean(r["JOB_DETAIL"]), facts=facts, en=role(*((r["OCCU_DESC"], r["CJOB_NAME2"]) if VAGUE.search(r["CJOB_NAME2"]) else (r["CJOB_NAME2"], r["OCCU_DESC"])), group=r["CJOB_NAME1"]), location=r["CITYNAME"] + ", Taiwan",
                   employment_type={"全職": "Full time", "兼職": "Part time"}.get(r["WK_TYPE"], r["WK_TYPE"]), pay_in_list=pay, posted_at=day(r["TRANDATE"]), end=end, seen=seen_on, job_url=r["URL_QUERY"], source="taiwanjobs_open_data")
    f = ROOT / "data/reference/taiwan/taipei_city_jobs.xml"
    for b in re.findall(r"(?s)<Job>(.*?)</Job>", f.read_text("utf-8-sig")):
        g = {k: html.unescape(v).strip() for k, v in re.findall(r"(?s)<(\w+)>(.*?)</\1>", b)}
        facts = "; ".join(x for x in (f"grade: {g.get('level', '')}", f"people wanted: {g.get('member_no_desc', '')}", "some posts are only for serving officials: see the notice") if not x.endswith(": "))
        yield dict(company=g["dept_name"], job_title=g["title"], text=clean(g.get("job_desc", "") + "<br>" + g.get("apply_rule", "")), facts=facts, en=role(g.get("job_Kind_Name", "").replace("無", ""), g["title"]) or "Administrative Assistant", location="台北市, Taiwan", employment_type="", pay_in_list="",
                   posted_at=day(g.get("apply_sdate")), end=day(g.get("apply_edate")), seen=datetime.date.fromtimestamp(f.stat().st_mtime).isoformat(), job_url="https://data.gov.tw/dataset/128467", source="taipei_city_open_data")


def hongkong():
    f = ROOT / "data/reference/hongkong/gov-job-vacancies-en.json"
    for d in json.loads(f.read_text("utf-8-sig"))["common"]:
        for r in d.get("vacancies", []):
            text = clean(f"{r['duties']}\n\nEntry requirements:\n{r['entreq']}")
            yield dict(company=f"Hong Kong Government, {r['deptnamejve']}", job_title=r["jobname"], text=text, facts=f"vacancy number {r['jobid']} in the Civil Service Bureau's list", en=r["jobname"], location="Hong Kong", employment_type="Civil service" if r["iscs"] == "Y" else "Non-civil service",
                       pay_in_list=" ".join((r["entrypay"] or "").split())[:300], posted_at=(r["pubdate"] or "")[:10], end="" if (r["enddate"] or "").startswith("2099") else (r["enddate"] or "")[:10], seen=datetime.date.fromtimestamp(f.stat().st_mtime).isoformat(), job_url="https://data.gov.hk/en-data/dataset/hk-csb-csb-gov-vacancies", source="hongkong_government_open_data")


def build(tag, items):
    c, seen, cache, rows = Counter(), set(), {}, []
    for j in items:
        c["read"] += 1
        same = key(j["company"]) or j["company"], re.sub(r"\W", "", j["job_title"].lower()), j["location"], re.sub(r"\W", "", j["text"])[:400]
        if not j["company"] or not j["job_title"] or same in seen:
            c["repeat, or no employer or title"] += 1
            continue
        seen.add(same)
        if j["en"] not in cache:
            cache[j["en"]] = write_up(j["en"])
        _, sk, how = cache[j["en"]]
        still = not j["end"] or j["end"] >= TODAY
        c["open" if still else "closed"] += 1
        if "general" in how and (own := next((v for k, v in OWN_SKILLS if k.search(j["job_title"] + j["facts"].split(";")[0])), "")):
            sk, how = own, "AI-written from the job title"
        c[how] += 1
        rows.append(dict(data_type="real ad" if still else "real ad, no longer listed (closed)", company=j["company"], job_title=j["job_title"], description=(j["text"] or "The notice gives no duties.") + "\n\nFacts in the notice: " + j["facts"] + ".", skills=re.sub(r";\s*", "; ", sk), skills_source=how, location=j["location"], employment_type=j["employment_type"],
                         pay_in_list=j["pay_in_list"], posted_at=j["posted_at"], may_be_closed=(f"listed on {j['seen']}; apply by {j['end'] or 'date not fixed'}" if still else f"closed; applications ended {j['end']}"), job_url=j["job_url"], source=j["source"]))
    rows.sort(key=lambda r: (r["company"], r["job_title"]))
    out = ROOT / f"reports/{tag}_jobs"
    out.mkdir(exist_ok=True)
    with (out / f"{tag}_public_jobs.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS, restval="")
        w.writeheader()
        w.writerows(rows)
    print(tag, len(rows), "jobs", len({key(r["company"]) for r in rows}), "employers", dict(c))
    return rows


if __name__ == "__main__":
    build("taiwan", taiwan())
    build("hongkong", hongkong())
