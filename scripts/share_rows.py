"""Which rows, and which words in them, can go in the file meant for publishing (reports/all_jobs/all_jobs_safe_to_share.csv).

Kept as they are: texts under an open licence (credited in the `credit` column) and descriptions written by AI for a real job, labelled as such.
Replaced: the wording of an employer's own ad, by one factual sentence built from the row's other columns; the ad is at the link.
Left out: invented roles (they name real employers but are not vacancies) and lists whose origin does not allow passing them on.
"""
import re

OPEN = {
    "boe_open_data": "Basado en datos de la Agencia Estatal Boletín Oficial del Estado (https://www.boe.es); arranged and shortened, not official",
    "catalan_open_data": "Source: Generalitat de Catalunya, Consorci AOC; data of CIDO, Diputació de Barcelona; open information licence of Catalonia; descriptions are AI-written",
    "russia_trudvsem": "Source: Работа России (trudvsem.ru), open data, free use without restrictions; contact details removed",
    "gazzetta_ufficiale": "Source: Gazzetta Ufficiale della Repubblica Italiana, 4th special series; free electronic text, not the authentic one",
    "france_open_data": "Source: French open data (data.gouv.fr), Licence Ouverte / Etalab",
    "taiwanjobs_open_data": "Source: TaiwanJobs, Workforce Development Agency, Open Government Data License v1.0",
    "taipei_city": "Source: Taipei City Government, Open Government Data License v1.0",
    "hongkong_government": "Source: Civil Service Bureau, Government of the Hong Kong SAR, via data.gov.hk",
    "korea_open_data": "Source: Korean Public Data Portal (data.go.kr), no restriction on use",
    "uk_teaching": "Source: Teaching Vacancies, Department for Education; contains public sector information licensed under the Open Government Licence v3.0",
}
LEFT_OUT = ("indeed_2021", "user_city_list", "himalayas", "remoteok", "skillzdunya")
OWN_WORDS = "Employer's text not repeated here"


def shared(row):
    """the row for the public file, or None"""
    src = row["source"]
    if row["record_type"].startswith("AI-written") or src.startswith(LEFT_OUT):
        return None
    if credit := next((v for k, v in OPEN.items() if src.startswith(k)), ""):
        return row | dict(credit=credit)
    if src.startswith("open_apply"):
        credit = "Job facts from the Open-Apply dataset (Hugging Face, edwarddgao/open-apply-jobs, MIT)"
    if "AI-written description" in row["data_type"]:
        # some of these texts open or end with words from the printed ad: only the part marked as AI-written is passed on
        said = row["description"]
        at = re.search(r"AI[- ]written", said)
        said = said[at.start():] if at else "AI-written description of this type of role (not from the ad):\n" + said.strip()
        said = re.split(r"\n\s*(?:From the notice:|(?:Text shown|Printed) with the ad)", said)[0].strip()
        return row | dict(description=f"{row['job_title']} at {row['company']}.\n{said}", credit=credit)
    place = f" in {row['location'].split('; ')[0]}" if row["location"] else ""
    skills = "; ".join(x.strip() for x in row["skills"].replace("|", ";").split(";") if x.strip())
    said = f"{row['company']} advertised this job: {row['job_title']}{place}." + (f" Skills for the job: {skills}." if skills else "")
    return row | dict(description=f"{OWN_WORDS}; read it at the link.\n{said}", credit=credit)
