"""One board code can belong to two companies on two job systems."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from fix_employer_names import right_name


def test_code_is_read_with_its_system():
    assert right_name("https://cc.wd3.myworkdayjobs.com/ChanelCareers/job/x") == "Chanel"
    assert right_name("https://job-boards.greenhouse.io/cc/jobs/1") is None
    assert right_name("https://jobs.lever.co/ifm-us/1") == "Institute of Foundation Models"
