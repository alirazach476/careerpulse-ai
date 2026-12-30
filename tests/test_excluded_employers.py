import pytest
from india_open_apply import names
from remove_excluded import excluded

KNOWN = names()


@pytest.mark.parametrize("company, url, out", [
    ("Jda", "https://jda.wd5.myworkdayjobs.com/JDA_Careers/job/x", True),  # Blue Yonder
    ("PAE", "https://pae.wd1.myworkdayjobs.com/Amentum_Careers/job/x", True),
    ("Marriott Vacations Worldwide", "https://mymvw.wd5.myworkdayjobs.com/x/job/y", True),
    ("Paytm", "https://jobs.lever.co/paytm/1", False),
])
def test_employers_that_forbid_copying(company, url, out):
    assert excluded({"company": company, "job_url": url}, KNOWN) is out
