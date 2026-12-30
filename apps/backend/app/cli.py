"""Administration from the command line. First administrator: register in the app, then run
   .venv\\Scripts\\python -m apps.backend.app.cli make-admin you@example.com"""
from __future__ import annotations

import sys
import time

from . import appdb
from . import security as S


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] not in ("make-admin", "make-researcher"):
        print(__doc__); return 2
    appdb.open_pool(); email = sys.argv[2].strip().lower(); role = "administrator" if sys.argv[1] == "make-admin" else "researcher"
    time.sleep(1.5)
    r = appdb.run("UPDATE app.account SET role=%s WHERE email=%s RETURNING user_id", (role, email), "one")
    if not r: print("No such account. Register it first."); return 1
    S.audit("role_set_by_cli", r["user_id"], role); print(f"{email} is now {role}"); return 0


if __name__ == "__main__":
    sys.exit(main())
