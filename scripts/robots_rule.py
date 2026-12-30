"""robots.txt as RFC 9309 reads it: the longest matching rule wins, Allow wins a tie. (urllib.robotparser stops at the first match.)"""
import re
from urllib.parse import unquote, urlsplit

TOKEN = "student-research-job-index"


class Robots:
    def __init__(self, txt):
        groups, agents, fresh = {}, [], True
        for line in ("" if not txt or "<html" in txt[:800].lower() else txt).lstrip("\ufeff").splitlines():
            k, _, v = line.split("#")[0].partition(":")
            k, v = k.strip().lower(), v.strip()
            if k == "user-agent":
                agents = [v.lower()] if fresh else [*agents, v.lower()]
                fresh = False
                groups.setdefault(v.lower(), [])
            elif k in ("allow", "disallow"):
                fresh = True
                for a in agents:
                    if v:
                        groups[a].append((k == "allow", v))
            elif k and k != "sitemap":
                fresh = True
        self.rules = groups.get(TOKEN, groups.get("*", []))

    def can_fetch(self, _ua, url):
        s = urlsplit(url)
        path = unquote(s.path or "/") + ("?" + unquote(s.query) if s.query else "")
        best = (0, True)
        for ok, p in self.rules:
            rx = re.escape(unquote(p)).replace(r"\*", ".*")
            rx = rx[:-2] + "$" if rx.endswith(r"\$") else rx
            if re.match(rx, path):
                best = max(best, (len(p), ok))
        return best[1]
