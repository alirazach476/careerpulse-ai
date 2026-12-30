"""SYNTHETIC TEST DATA - invented records mirroring real API schemas. Never real jobs."""

REMOTIVE = {"jobs": [
    {"id": 1, "url": "https://example.test/remotive/1", "title": "Data Engineer (SYNTHETIC)",
     "company_name": "Acme Test Co", "category": "Data", "job_type": "full_time",
     "publication_date": "2026-12-01T10:00:00", "candidate_required_location": "Worldwide",
     "salary": "$100k - $120k", "description": "<p>Use C++ &amp; .NET with CI/CD.</p>"},
    {"id": 2, "url": "https://example.test/remotive/2", "title": "Copywriter (SYNTHETIC)",
     "company_name": "Acme Test Co", "category": "Writing", "publication_date": "2026-12-02T10:00:00",
     "description": "<p>x</p>"},
    {"id": 3, "url": "https://example.test/remotive/3", "title": "   ",
     "company_name": "Bad Co", "category": "Data", "description": "<p>blank title</p>"},
]}

GREENHOUSE = {"jobs": [{
    "id": 77, "title": "ML Engineer (SYNTHETIC)", "absolute_url": "https://example.test/gh/77",
    "location": {"name": "Lahore, Pakistan"}, "first_published": "2026-11-30T09:00:00-05:00",
    "content": "&lt;p&gt;Build &lt;b&gt;models&lt;/b&gt;&lt;/p&gt;", "departments": [{"name": "AI"}],
    "company_name": "GhTest",
}]}

LEVER = [{
    "id": "abc", "text": "Backend Dev (SYNTHETIC)", "hostedUrl": "https://example.test/lv/abc",
    "applyUrl": "https://example.test/lv/abc/apply", "createdAt": 1764500000000,
    "categories": {"location": "Karachi", "commitment": "Full Time", "department": "Eng"},
    "workplaceType": "hybrid", "descriptionPlain": "Python and SQL",
    "salaryRange": {"min": 5000, "max": 7000, "currency": "USD", "interval": "per-month-salary"},
}]

ASHBY = {"jobs": [
    {"id": "x1", "title": "Analyst (SYNTHETIC)", "jobUrl": "https://example.test/ab/x1",
     "applyUrl": "https://example.test/ab/x1/apply", "location": "Remote", "isRemote": True,
     "isListed": True, "workplaceType": "Remote", "publishedAt": "2026-12-01T00:00:00.000+00:00",
     "descriptionPlain": "SQL", "employmentType": "FullTime",
     "compensation": {"scrapeableCompensationSalarySummary": "€50K - €70K", "summaryComponents": [
         {"compensationType": "Salary", "interval": "1 YEAR", "currencyCode": "EUR",
          "minValue": 50000, "maxValue": 70000}]}},
    {"id": "x2", "title": "Hidden (SYNTHETIC)", "jobUrl": "https://example.test/ab/x2",
     "isListed": False, "descriptionPlain": "n/a"},
]}


def himalayas_page(ids, next_cursor):
    return {"jobs": [{
        "title": f"SRE {i} (SYNTHETIC)", "companyName": "HimTest", "companySlug": "himtest",
        "employmentType": "Full Time", "minSalary": 90000, "maxSalary": 110000, "salaryPeriod": "annual",
        "currency": "USD", "locationRestrictions": ["Pakistan"], "parentCategories": ["Developer"],
        "description": "<p>Linux &amp; C</p>", "pubDate": 1797952344, "expiryDate": 1803136343,
        "applicationLink": f"https://example.test/h/{i}/apply", "guid": f"https://example.test/h/{i}",
    } for i in ids], "nextCursor": next_cursor}


ARBEITNOW = {"data": [{
    "slug": "a-1", "company_name": "ArbTest", "title": "Embedded Engineer (SYNTHETIC)", "remote": False,
    "url": "https://example.test/arb/1", "tags": ["Embedded"], "job_types": ["Full time"],
    "location": "Berlin", "created_at": 1797940848, "description": "<p>C and RTOS</p>"}],
    "links": {"next": None}}

REMOTEOK = [{"legal": "notice"}, {
    "id": "9", "position": "Incident Response (SYNTHETIC)", "company": "RokTest", "epoch": 1797870006,
    "tags": ["security"], "location": "US Only", "salary_min": 120000, "salary_max": 140000,
    "url": "https://example.test/rok/9", "apply_url": "https://example.test/rok/9/apply",
    "description": "<p>SOC</p>"},
    {"id": "10", "position": "No Salary (SYNTHETIC)", "company": "RokTest", "epoch": 1797870006,
     "salary_min": 0, "salary_max": 0, "url": "https://example.test/rok/10", "description": "x"}]


SMARTRECRUITERS_LIST = {"totalFound": 1, "content": [{"id": "111"}]}
SMARTRECRUITERS_DETAIL = {
    "id": "111", "name": "Associate Software Engineer (SYNTHETIC)", "company": {"name": "SrTest"},
    "location": {"fullLocation": "Lahore, Punjab, Pakistan", "remote": "False", "hybrid": "True"},
    "releasedDate": "2026-12-01T00:00:00.000Z", "postingUrl": "https://example.test/sr/111",
    "applyUrl": "https://example.test/sr/111?apply", "function": {"label": "Information Technology"},
    "typeOfEmployment": {"label": "Full-time"},
    "jobAd": {"sections": {"jobDescription": {"text": "<p>Build <b>APIs</b></p>"},
                           "qualifications": {"text": "<ul><li>Python</li></ul>"}}}}


WORKABLE = {"name": "WkTest", "jobs": [{
    "title": "Associate Engineer (SYNTHETIC)", "shortcode": "AB12", "employment_type": "Full-time",
    "telecommuting": "False", "department": "Engineering", "url": "https://example.test/wk/AB12",
    "application_url": "https://example.test/wk/AB12/apply", "published_on": "2026-09-03",
    "country": "Pakistan", "city": "Lahore", "state": "Punjab", "description": "<p>Python &amp; SQL</p>"}]}
