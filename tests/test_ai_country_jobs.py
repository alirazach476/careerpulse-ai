import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from ai_country_jobs import KIND, LABEL, SRC, mixed, role_library, text, upazila_offices  # noqa: E402
from build_all_jobs import AI, record_type  # noqa: E402
from share_rows import shared  # noqa: E402


def test_rows_count_as_ai_and_never_go_to_the_shareable_file():
    assert record_type(LABEL) == AI
    assert shared({"record_type": AI, "source": "ai_country_role_library", "data_type": LABEL}) is None


def test_every_text_says_it_is_not_a_vacancy():
    t = text("Accountant", "ANZ, a bank", ["keeps books"])
    assert t.startswith("AI-written profile of a typical post, not a real vacancy.") and "- Keeps books" in t


def test_role_library_is_complete():
    lib = role_library()
    assert set(lib) == set(KIND) and all(len(v) >= 12 for v in lib.values())
    for roles in lib.values():
        assert max(Counter(t for t, _, _ in roles).values()) == 1
        assert all(len(d) >= 3 and s.count(";") >= 2 for _, d, s in roles)


@pytest.mark.parametrize("tag", ["newzealand", "westindies", "bangladesh"])
def test_employer_lists(tag):
    names = []
    for ln in (SRC / f"{tag}.txt").read_text(encoding="utf-8").splitlines():
        kind, place, who = ln.split("|")
        assert kind in KIND and place and who
        names += [x.strip() for x in who.split(";")]
    assert all(names) and len(names) > 450


def test_upazila_offices():
    rows = list(upazila_offices())
    assert len(rows) > 2900 and all("{" not in r[0] and r[1].endswith("Bangladesh") and r[3] for r in rows) and len({r[0] for r in rows}) == len(rows)


def test_mixed_keeps_every_role():
    assert mixed([1, 2, 3], ["a", "b"]) == [1, 2, "a", 3, "b"]
