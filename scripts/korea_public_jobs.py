"""Real South Korean vacancies from open government files -> reports/korea_jobs/korea_public_jobs.csv

Files (data.go.kr, licence "이용허락범위 제한 없음" = no restriction on use), kept in data/reference/korea:
15151560 Ministry of Personnel Management, public recruitment 2025 | 15118584 Ministry of Land, aviation jobs 2018-2025
15002377 Veterans Affairs, job centre list (autumn 2026) | 15137649 Disabled People's Development Institute, vacancies 2025
15171706 Workers' Compensation and Welfare Service 2025

They hold facts only (employer, title, dates), no ad text: the description is AI-written and says so. A vacancy is open only if its closing date has not passed.
"""
import csv
import datetime
import io
import re
from collections import Counter

from korean_titles import english
from skill_gaps import GENERAL
from uk_open_apply import COLS, write_up
from user_list_companies import ROOT, key

TODAY = datetime.date.today().isoformat()
NOTE = "AI-written from the job title, not the employer's text. The employer, title and dates come from a Korean government open data file.\n"
# notices about a selection already under way, and moves of serving officials: not vacancies
NOT_OPEN = re.compile(r"결과|합격|취소|철회|연기 ?(?:공고|안내)|일정 ?(?:공고|안내|변경)|전입|전보|^선택$|미집계|인재풀|설명회|박람회")
ABROAD = re.compile(r"해외|일본|오사카|도쿄|후쿠오카|싱가포르|싱가폴|말레이시아|필리핀|뉴질랜드|태국|베트남|중국|미국|캐나다|호주|독일|대만|홍콩|인도네시아|두바이")
AGAIN = re.compile(r"\(?\d+차\)? ?(?=재공고)|재공고|변경|정정|수정|긴급|공고문?|[\W_]+")
# parts of a title that name the contract, the exam, a place or an institution, not the work ("무기계약직" holds the letters of "machine")
NOISE = re.compile(r"[무유]기 ?계약(?:직|근로자)?|기간제|공무(?:원|직원?)|광고물 ?정비|(?:임용|채용|경쟁|선발|필기|실기|면접) ?시험|시험 ?(?:시행|계획)|(?:채용|모집|응시|지원) ?안내|기장[군읍]|체험형|"
                   r"[가-힣]*(?:공단|공사|재단|진흥원|개발원|평가원|관리원|대학교|대학|병원|의료원|학교|유치원|교육청|지원청|우체국|우정청|경찰청|경찰서|소방서|위원회|박물관|미술관|과학관|도서관|사무소|시청|군청|구청|연구소|교육원|학술원)(?![가-힣])")
REGION = {"서울": "Seoul", "부산": "Busan", "대구": "Daegu", "인천": "Incheon", "광주": "Gwangju", "대전": "Daejeon", "울산": "Ulsan", "세종": "Sejong", "경기": "Gyeonggi", "강원": "Gangwon", "충청북도": "Chungbuk", "충북": "Chungbuk", "충청남도": "Chungnam", "충남": "Chungnam",
          "전라북도": "Jeonbuk", "전북": "Jeonbuk", "전라남도": "Jeonnam", "전남": "Jeonnam", "경상북도": "Gyeongbuk", "경북": "Gyeongbuk", "경상남도": "Gyeongnam", "경남": "Gyeongnam", "제주": "Jeju"}
# Korean words -> English role, for work the private-company list does not cover; first match wins
_T = """
집배원|배달원|우편물|택배 ~ Mail Carrier
조종사|기장|운항승무원|비행교관 ~ Airline Pilot
객실|승무원 ~ Cabin Crew
수하물|조업|램프|하역|적재|상하역|탑재 ~ Baggage Handler
미화|청소|재활용|환경정비 ~ Cleaner
정비|판금|도장 ~ Aircraft Maintenance Technician
지상직|여객|공항서비스|탑승|체크인|발권|수속 ~ Airport Ground Staff
검색원|보안검색|보안원|경비|청원경찰|보안관|방호|당직|배움터지킴이|순찰|경호|보안요원|특수경비|공항보안|항공보안|보안직 ~ Security Guard
경찰 ~ Police Officer
소방|화재|산불|산림보호|산사태 ~ Firefighter
주차 ~ Parking Attendant
안마사 ~ Massage Therapist
네일 ~ Nail Technician
요양보호|간병|활동지원|돌봄|의료복지 ~ Caregiver
세탁|다림질 ~ Laundry Worker
세차 ~ Cleaner
영양사 ~ Dietitian
바리스타|커피|음료 ~ Barista
제빵|제과 ~ Baker
주방보조|급식보조|단체급식 ~ Kitchen Helper
써빙|서빙 ~ Waiter
조리|급식|케이터링 ~ Cook
사회복지|생활지도|직업상담|청소년지도 ~ Social Worker
상담교사|상담사|심리 ~ School Counselor
보육|유치원|늘봄|에듀케어|통학|교육공무|교무|특수교육|방과 ?후 ~ Childcare Worker
사서 ~ Librarian
교사|교원|교수|강사|훈련 ?교사 ~ Teacher
간호|보건교사 ~ Nurse
방사선|임상병리|물리치료|작업치료|치과위생|의료기술 ~ Medical Technologist
의사|전문의|의무사무관|보건소장|수의 ~ Doctor
약사 ~ Pharmacist
변호사|송무 ~ Legal Counsel
학예|큐레이터 ~ Curator
연구 ~ Research Scientist
체육|선수|스포츠|수영|코치 ~ Sports Coach
운전 ~ Driver
전산|정보화|정보시스템|(?<![A-Za-z])IT(?![A-Za-z]) ~ IT Support Engineer
토목|건축|측량 ~ Civil Engineer
전기|통신 ~ Electrician
시설|기계|영선|냉난방|보일러 ~ Building Maintenance Technician
조경|녹지|공원|임업|농업|원예 ~ Gardener
조립|생산|제조|가공|포장|단순종사|기계조작 ~ Assembly Worker
화가|조각|작가 ~ Graphic Designer
홍보|마케팅 ~ Marketing Specialist
예약|고객|콜센터|안내 ~ Reservation Agent
매장|판매 ~ Retail Sales Associate
비서 ~ Administrative Assistant
화물|포워딩|수출입|물류 ~ Logistics Coordinator
채용 ?담당|인사 ~ HR Officer
회계|경리|재무 ~ Accountant
사무|행정|경영지원|업무지원|업무보조|주사|서기|사무관|총무|민원|전문임기제|시간선택제|일반임기제|군무원|통계 ~ Administrative Officer
"""
TITLES = [(re.compile(k), v) for k, v in (x.split(" ~ ") for x in _T.strip().splitlines())]
OWN = {  # roles the shared library does not know
    "Mail Carrier": ("postal or parcel delivery worker", "sorts and delivers letters and parcels on a set route, gets signatures and reports problems", "Route Knowledge; Safe Driving; Sorting; Customer Service; Time Management"),
    "Airline Pilot": ("pilot", "plans and flies aircraft, checks systems and weather, and follows air traffic and safety rules", "Flight Operations; Navigation; Decision Making; Crew Coordination; Safety Procedures"),
    "Cabin Crew": ("cabin crew member", "looks after passengers' safety and comfort, serves on board and handles emergencies", "Passenger Service; Safety Procedures; First Aid; Communication; Teamwork"),
    "Baggage Handler": ("ramp or cargo worker", "loads and unloads baggage and cargo, drives ground equipment and follows ramp safety rules", "Loading and Unloading; Ground Equipment; Safety Procedures; Teamwork; Physical Stamina"),
    "Airport Ground Staff": ("airport passenger service agent", "checks in passengers, helps at gates, answers questions and handles delays", "Passenger Service; Check-in Systems; Communication; Problem Solving; Foreign Languages"),
    "Parking Attendant": ("parking attendant", "guides vehicles, checks payments and permits, and keeps the site safe", "Customer Service; Cash Handling; Traffic Guidance; Observation"),
    "Firefighter": ("fire or forest protection worker", "watches for fires, checks equipment, responds to alarms and explains prevention rules", "Fire Safety; Emergency Response; Patrol; Equipment Checks; Teamwork"),
    "Curator": ("curator or heritage officer", "studies and looks after collections, plans exhibitions and keeps records", "Collections Care; Research Methods; Exhibition Planning; Documentation"),
}


def role(*parts, company=""):
    """the first text that says what the work is: post name, then title, both without the employer's own name"""
    for p in parts:
        for w in re.split(r"[\s()]+", company):
            if len(w) > 2:
                p = p.replace(w, " ")
        p = NOISE.sub(" ", p)
        for k, v in TITLES:
            if k.search(p):
                return v
        if (e := english(p)) != p:
            return e
    return ""


def describe(en):
    if en in OWN:
        who, does, sk = OWN[en]
        return f"This job title matches the work of {'an' if who[0] in 'aeiou' else 'a'} {who}. Usually, a person in this role {does}.\nSkills usually asked for: {sk.replace('; ', ', ')}.", sk, "AI-written from the job title"
    if not en:
        return "The job title does not say clearly what the work is, so no duties are guessed here.", GENERAL, "AI-written general work skills (the title does not say enough)"
    return write_up(en)


def where(text):
    got = list(dict.fromkeys(v for k, v in REGION.items() if k in text))
    return "; ".join(f"{x}, South Korea" for x in got[:3]) or "South Korea (place not given)"


def read(n):
    b = (ROOT / f"data/reference/korea/{n}.csv").read_bytes()
    try:
        t = b.decode("utf-8-sig")
    except UnicodeDecodeError:
        t = b.decode("cp949", "replace")
    return csv.DictReader(io.StringIO(t))


def listings():
    """(file, employer, title, text for the role, place, start, end, type, extra fact, link)"""
    page = "https://www.data.go.kr/data/{}/fileData.do".format
    for r in read(15151560):
        if r["채용정보구분"] != "전입공모":
            post = r["선발예정직급"].strip()
            n = r["선발예정인원"].strip()
            yield "ministry_of_personnel", r["선발기관명"], r["제목"], (post, r["제목"]), where(r["선발기관명"] + " " + r["제목"][:25]), r["접수시작일"], r["접수마감일"], r["채용정보구분"], "; ".join(x for x in (f"post: {post}" if post not in ("", "0") else "", f"people wanted: {n}" if n not in ("", "0") else "") if x), page(15151560)
    for r in read(15118584):
        if not ABROAD.search(r["주소"][:25]):
            yield "ministry_of_land_aviation", r["회사"], r["채용정보"], (r["채용정보"],), (r["주소"].strip() + ", South Korea" if r["주소"].strip() else where("")), r["시작일자"], r["종료일자"], "", "", r["홈페이지"].strip() if r["홈페이지"].strip().startswith("http") else page(15118584)
    for r in read(15002377):
        if "해외" not in r["근무예정지"]:
            yield "veterans_job_centre", r["회사명"], r["채용공고명"], (r["직종분류3"], r["직종분류2"], r["채용공고명"]), where(r["근무예정지"]), r["접수시작일"], r["접수종료일"], "", f"job group: {r['직종분류3'] or r['직종분류2'] or r['직종분류1']}", page(15002377)
    for r in read(15137649):
        yield "disabled_peoples_employment", r["사업체명"], r["구인직무"], (r["구인직무"],), where(r["사업체명"] + " " + r["기관명"]), r["구인시작일"], r["구인종료일"], "", f"people wanted: {r['구인인원']}; through {r['기관명']}", page(15137649)
    for r in read(15171706):
        yield "workers_compensation_service", r["기관명"], r["채용제목"], (r["채용제목"],), where(r["근무지"]), r["등록일"], r["마감일"], r["고용형태"], "", page(15171706)


def main():
    c, rows, seen, cache = Counter(), [], set(), {}
    for src, co, title, say, place, start, end, kind, fact, url in sorted(listings(), key=lambda x: x[6], reverse=True):  # newest copy of a repeat stays
        c[src + " read"] += 1
        co, title = " ".join(co.split()), " ".join(title.split())
        if not co or not title or NOT_OPEN.search(title):
            c["not a vacancy, or no employer or title"] += 1
            continue
        same = key(co), AGAIN.sub("", title.lower()), re.sub(r"\W", "", say[0]) if src == "ministry_of_personnel" else place
        if same in seen:
            c["repeat"] += 1
            continue
        seen.add(same)
        en = role(*(s for s in say if s.strip()), company=co)
        if en not in cache:
            cache[en] = describe(en)
        d, sk, how = cache[en]
        still = end >= TODAY
        facts = f"\nFacts in the file: applications {start or 'date not given'} to {end or 'date not given'}" + (f"; {fact}" if fact else "") + "."
        c["open" if still else "closed", src] += 1
        c[how] += 1
        rows.append(dict(data_type="real job title, AI-written description" if still else "real job title, no longer listed (closed), AI-written description", company=co, job_title=title, description=NOTE + d + facts, skills=re.sub(r";\s*", "; ", sk), location=place, employment_type=kind, pay_in_list="",
                         posted_at=start, may_be_closed=f"open until {end}" if still else f"closed; applications ended {end}", job_url=url, source="korea_open_data_" + src, skills_source=how))
    rows.sort(key=lambda r: (r["company"], r["job_title"]))
    with (ROOT / "reports/korea_jobs/korea_public_jobs.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS, restval="")
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "jobs", len({key(r["company"]) for r in rows}), "employers")
    print(dict(c))
    return rows


if __name__ == "__main__":
    main()
