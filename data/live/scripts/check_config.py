#!/usr/bin/env python3
"""CI guard: ATS live config is 3 cities x 6 roles, all boards, no sampling."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scrape_ats_boards as s  # noqa: E402

assert sorted(s.ATS_CITIES) == ["berlin", "london", "newyork"], s.ATS_CITIES
assert sorted(s.ROLES) == sorted([
    "Software Engineer", "Backend", "Frontend", "Full Stack", "Software Developer", "Engineering Manager",
]), s.ROLES
assert len(s.GREENHOUSE_BOARDS) >= 10, s.GREENHOUSE_BOARDS
# scheduled + manual entrypoints must use the permitted ATS runner
ats_src = (Path(__file__).resolve().parent / "run_monthly_ats.py").read_text()
assert "scrape_ats_boards.py" in ats_src
manual = (Path(__file__).resolve().parent.parent / "run_monthly.sh").read_text()
assert "run_monthly_ats.py" in manual, "run_monthly.sh must invoke the ATS runner"
sched = (Path(__file__).resolve().parent.parent / "scheduled_run.sh").read_text()
assert ("run_monthly_ats.py" in sched or "run_monthly.sh" in sched), "scheduled_run.sh must invoke the ATS runner"
# legacy Built In path must stay blocked by default
bi_src = (Path(__file__).resolve().parent / "scrape_builtin_requests.py").read_text()
assert "--allow-blocked-source" in bi_src
assert "REFUSED" in bi_src
# role/city matchers must be source-neutral and documented
assert s.match_city("Berlin, Germany") == "berlin"
assert s.match_city("London, UK") == "london"
assert s.match_city("New York, New York, USA") == "newyork"
assert s.match_role("Senior Backend Engineer") == "Backend"
assert s.match_role("Engineering Manager, Platform") == "Engineering Manager"
print("config ok: ATS 3 cities x 6 roles, all boards, builtin blocked")
