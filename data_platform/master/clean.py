"""Turns one row of the master job list into typed columns. No guessing: what a row does not say stays None."""

from __future__ import annotations

import datetime
import hashlib
import re
import unicodedata

RECORD = {
    "real job, not known to be closed": "real",
    "real job, old or closed": "real_closed",
    "AI-written, not a real vacancy": "ai_profile",
}
PERIOD = {
    "hour": "hour",
    "day": "day",
    "week": "week",
    "month": "month",
    "year": "year",
    "hourly": "hour",
    "daily": "day",
    "weekly": "week",
    "monthly": "month",
    "yearly": "year",
    "annual": "year",
    "annually": "year",
}
STATES = set(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
    "NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split()
)
US_STATES = (
    "alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|"
    "louisiana|maryland|massachusetts|michigan|minnesota|mississippi|missouri|montana|nebraska|nevada|new hampshire|new jersey|"
    "new york|north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|rhode island|south carolina|south dakota|"
    "tennessee|texas|utah|vermont|virginia|wisconsin|wyoming"
)  # Georgia is also a country
# names that point to one country; used only for datasets that mix countries
COUNTRY_WORDS = {
    "United States": "united states|usa|u\\.s\\.a?|" + US_STATES,
    "United Kingdom": "united kingdom|uk|england|scotland|wales",
    "Canada": "canada",
    "India": "india",
    "Pakistan": "pakistan",
    "Germany": "germany|deutschland",
    "France": "france",
    "Spain": "spain|españa",
    "Italy": "italy|italia",
    "Netherlands": "netherlands",
    "Poland": "poland",
    "Portugal": "portugal",
    "Ireland": "ireland",
    "Switzerland": "switzerland",
    "Austria": "austria",
    "Belgium": "belgium",
    "Sweden": "sweden",
    "Denmark": "denmark",
    "Norway": "norway",
    "Finland": "finland",
    "Czechia": "czechia|czech republic",
    "Romania": "romania",
    "Hungary": "hungary",
    "Greece": "greece",
    "Turkey": "turkey|türkiye",
    "Israel": "israel",
    "Egypt": "egypt",
    "Kenya": "kenya",
    "Nigeria": "nigeria",
    "South Africa": "south africa",
    "Brazil": "brazil|brasil",
    "Mexico": "mexico|méxico",
    "Argentina": "argentina",
    "Chile": "chile",
    "Colombia": "colombia",
    "Peru": "peru",
    "Japan": "japan",
    "China": "china",
    "Hong Kong": "hong kong",
    "Taiwan": "taiwan",
    "South Korea": "south korea|korea",
    "Singapore": "singapore",
    "Malaysia": "malaysia",
    "Indonesia": "indonesia",
    "Philippines": "philippines",
    "Thailand": "thailand",
    "Vietnam": "vietnam|viet nam",
    "Australia": "australia",
    "New Zealand": "new zealand",
    "United Arab Emirates": "united arab emirates|uae",
    "Saudi Arabia": "saudi arabia",
    "Qatar": "qatar",
    "Bangladesh": "bangladesh",
    "Sri Lanka": "sri lanka",
    "Ukraine": "ukraine",
    "Bulgaria": "bulgaria",
    "Jamaica": "jamaica|kingston",
    "Trinidad and Tobago": "trinidad|tobago|port of spain",
    "Barbados": "barbados|bridgetown",
    "Bahamas": "bahamas|nassau",
    "Dominican Republic": "dominican republic|santo domingo|punta cana",
    "Puerto Rico": "puerto rico|san juan",
    "Guyana": "guyana|georgetown",
    "Cayman Islands": "cayman",
    "Bermuda": "bermuda",
    "Haiti": "haiti",
    "Aruba": "aruba",
    "Curaçao": "cura[cç]ao",
    "Saint Lucia": "saint lucia|st\\.? lucia",
    "Antigua and Barbuda": "antigua",
    "Grenada": "grenada",
    "Belize": "belize",
    "Suriname": "suriname",
    "US Virgin Islands": "virgin islands",
    "Turks and Caicos Islands": "turks and caicos",
    "Saint Kitts and Nevis": "kitts|nevis",
}
COUNTRY_RX = {c: re.compile(rf"(?i)(?<![\w-])(?:{w})(?![\w])") for c, w in COUNTRY_WORDS.items()}
MIXED = ("Global", "Sports", "Listed under India", "West Indies")
MAX_SKILL = 60


def norm_name(s: str) -> str:
    """'Nestlé Pakistan Ltd.' -> 'nestlepakistanltd'; keeps letters of every alphabet"""
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if c.isalnum())


def text(s: str | None) -> str | None:
    s = (s or "").replace("\x00", "").strip()
    return s or None


def day(s: str | None) -> datetime.date | None:
    m = re.match(r"\s*((?:19|20)\d\d)-(\d\d)-(\d\d)", s or "")
    if not m:
        return None
    try:
        return datetime.date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        return None


def last_seen(note: str) -> datetime.date | None:
    m = re.search(r"(?:last seen|listed on|^seen) ((?:19|20)\d\d-\d\d-\d\d)", note)
    return day(m[1]) if m else None


def state(record: str, note: str) -> str:
    """open: seen or stated open when collected; unknown: nobody checked since; closed; not_a_vacancy"""
    if record == "ai_profile":
        return "not_a_vacancy"
    if record == "real_closed":
        return "closed"
    return "open" if re.match(r"(?i)(?:listed on|open\b)", note) else "unknown"


def employment(s: str) -> str:
    s = s.lower()
    for rx, code in (
        ("intern(?!ation)|apprentic|trainee|stage|praktik", "internship"),
        (r"part[\s_-]?time|teilzeit|parttime", "part_time"),
        ("temp|season|89 days", "temporary"),
        ("contract|freelance|project|rotation", "contract"),
        (r"full[\s_-]?time|fulltime|regular|permanent|vollzeit|shift", "full_time"),
    ):
        if re.search(rx, s):
            return code
    return "other" if s.strip() else "unknown"


def number(s: str) -> float:
    return float(s.replace(",", ""))


def salary(s: str) -> tuple[float | None, float | None, str | None, str | None]:
    """(min, max, currency, period) when currency and amount are both written clearly, else four times None"""
    none = (None, None, None, None)
    num = r"(\d[\d,]*(?:\.\d+)?)"
    if m := re.fullmatch(rf"([A-Z]{{3}}) {num} - {num} per ([\w -]+)", s.strip()):
        lo, hi, cur, per = (
            number(m[2]),
            number(m[3]),
            m[1],
            PERIOD.get(re.sub(r"^per-|-(?:wage|salary)$", "", m[4].lower())),
        )
    elif m := re.fullmatch(rf"(?:from |up to )?{num}(?:-{num})? ([A-Z]{{3}})", s.strip()):
        one = number(m[1])
        up = s.strip().startswith("up to")
        lo, hi, cur, per = (None if up else one), (one if up else number(m[2]) if m[2] else None), m[3], None
    else:
        return none
    if lo and hi and lo > hi or max(lo or 0, hi or 0) <= 2:  # 'USD 1 - 1' stands for 'not told'
        return none
    return lo or None, hi or None, cur, per


def skills(row: dict) -> tuple[list[tuple[str, str]], int]:
    """([(skill, origin)], phrases too long to be a skill). origin: stated (from the ad), ai, or unknown"""
    how, known = row.get("skills_source") or "", "skills_source" in row
    if "ai_typical_skills" in row:
        parts = [(row["skills"], "unknown")]
    elif " | " in row["skills"] and "after the |" in how:
        a, b = row["skills"].split(" | ", 1)
        parts = [(a, "stated"), (b, "ai")]
    else:
        origin = (
            "ai"
            if how.startswith("AI")
            or "ai_profile" == row.get("_record")
            or not how and row.get("_text") == "ai"  # no source noted and no ad text: the list was written by AI
            else "stated"
            if known
            else "unknown"
        )
        parts = [(row["skills"].replace(" | ", ";"), origin)]
    out, long = {}, 0
    for s, origin in parts:
        for x in re.split(r"[;\n]", s):
            x = " ".join(x.split()).strip(" .,-")
            if len(x) > MAX_SKILL:
                long += 1
            elif re.search(r"\w", x):
                out.setdefault(x.lower(), (x, origin))
    return list(out.values()), long


def country(dataset: str, place: str) -> str | None:
    if not dataset.startswith(MIXED):
        return re.split(r",| \(| schools| colleges| 2021", dataset)[0]
    found = {c for c, rx in COUNTRY_RX.items() if rx.search(place)}
    if (
        re.search(r", ([A-Z]{2})(?: \d{5})?(?:;|$)", place)
        and re.search(r", ([A-Z]{2})(?: \d{5})?(?:;|$)", place)[1] in STATES
    ):
        found.add("United States")
    return found.pop() if len(found) == 1 else "Several countries" if found else None


def text_origin(data_type: str, record: str) -> str:
    if record == "ai_profile" or "AI-written" in data_type or "plus_ai_text" in data_type:
        return "ai"
    return "employer"


def clean(dataset: str, own: dict, row: dict, today: datetime.date) -> tuple[dict, str | None]:
    """(typed row, reason to reject or None)"""
    record = RECORD[row["record_type"]]
    note = row["closed_or_date_note"].strip()
    title, company = text(row["job_title"]), text(row["company"])
    posted = day(row["posted_at"])
    lo, hi, cur, per = salary(row["pay_in_list"])
    sk, long = skills(own | {"skills": row["skills"], "_record": record, "_text": text_origin(row["data_type"], record)})
    out = dict(
        dataset=dataset,
        record_type=record,
        state=state(record, note),
        text_origin=text_origin(row["data_type"], record),
        company=company,
        company_norm=norm_name(company or ""),
        title=title,
        description=text(row["description"]),
        location_raw=text(row["location"]),
        country=country(dataset, row["location"]),
        employment_type=employment(row["employment_type"]),
        posted_date=posted if posted and posted <= today else None,
        last_seen_date=last_seen(note),
        status_note=text(note),
        pay_text=text(row["pay_in_list"]),
        salary_min=lo,
        salary_max=hi,
        salary_currency=cur,
        salary_period=per,
        job_url=text(row["job_url"]),
        source=text(row["source"]),
        skills=[a for a, _ in sk],
        skill_origins=[b for _, b in sk],
        long_phrases=long,
    )
    bad = (
        "no job title"
        if not title
        else "no employer"
        if not out["company_norm"]
        else "no source"
        if not out["source"]
        else None
    )
    return out, bad


def ad_hash(r: dict, ordinal: int) -> str:
    """stable id of a row inside its dataset; the ordinal tells exact repeats apart"""
    return hashlib.md5(
        "\x1f".join(
            str(r[k] or "") for k in ("company", "title", "location_raw", "job_url", "posted_date")
        ).encode()
        + f"\x1f{ordinal}".encode()
        , usedforsecurity=False,
    ).hexdigest()
