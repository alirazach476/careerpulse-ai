from scripts.robots_rule import Robots


def test_longest_rule_wins():
    r = Robots("User-agent: *\nDisallow: /\nAllow: /$\nAllow: /careers\n")
    assert r.can_fetch("", "https://x.com/careers/job/1") and r.can_fetch("", "https://x.com/")
    assert not r.can_fetch("", "https://x.com/api/x")


def test_groups_wildcards_and_empty():
    r = Robots("User-agent: a\nUser-agent: *\nDisallow: /jobs/*/apply\nDisallow:\n\nUser-agent: bad\nDisallow: /")
    assert r.can_fetch("", "https://x.com/jobs/1") and not r.can_fetch("", "https://x.com/jobs/1/apply")
    assert not Robots("User-agent: *\nDisallow: /").can_fetch("", "https://x.com/jobs")
    assert Robots("").can_fetch("", "https://x.com/")
