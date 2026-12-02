# Source change: Built In -> Greenhouse ATS API

## Status
Active monthly source from Dec 2025 onward: Greenhouse Job Board API.
Legacy Built In datasets are preserved untouched (see below). No new Built In
requests are made by CI or the monthly timer.

## Why the change
- `https://builtin.com/robots.txt` (fetched 2026-12-02) contains:
  - `Disallow: /jobs*?search=` - covers the `?search=<role>` listing queries
    used by `data/live/scripts/scrape_builtin_requests.py`
    (e.g. `/jobs?city=London&...&search=Backend&page=2`).
  - `Disallow: *?state=` - covers the `&state=` city filters in the same URLs.
- Built In Community Terms of Use (2025-05-23, https://builtin.com/legal/community-terms-of-use),
  section 3: "access, use or copy any portion of the Site or Services through
  the use of bots, spiders, scrapers, web crawlers, indexing agents, or other
  automated devices or mechanisms" is prohibited.
- No sanctioned Built In feed, API key, or written permission exists in this
  repo (searched code, docs, env docs 2026-12-02; none found). No requests were
  made to disallowed paths during this change; no proxy/identity bypasses,
  messages, or purchases were used.
- `scrape_builtin_requests.py` now refuses by default (exit 2) unless
  `--allow-blocked-source` is passed. CI and the monthly timer never pass it.

## Permitted replacement
- Greenhouse Job Board API, public docs:
  https://developers.greenhouse.io/job-board.html
  `GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true`
  No auth, no proxy, direct requests with a descriptive User-Agent.
  This endpoint exists precisely for programmatic access to public postings.
- Boards (12, all returning HTTP 200 on 2026-12-02):
  datadog, stripe, coinbase, reddit, anthropic, figma, mongodb, airbnb,
  elastic, hellofresh, intercom, contentful.
- Scope preserved: cities berlin/london/newyork (matched on Greenhouse
  location + offices strings), six agreed roles
  (Software Engineer, Software Developer, Backend, Frontend, Full Stack,
  Engineering Manager, matched on titles), all boards/all jobs (no sampling),
  dedup by id + (title, company), full description text from the API `content`
  field, dated outputs under `data/live` (`data/ats/`, `data/scrapes/<date>/`,
  `data_raw/<date>/`), monthly 25th cadence unchanged.
- Reused source-neutral pieces: `pipeline_paths.py`, `clean_dedup.py`
  (spam + within-scrape + global dedup), YAML schema from
  `extract_from_html.py` (adapted to API descriptions), per-city/per-role
  stats JSONs, `check_config.py` CI guard pattern.

## Coverage quantification (not comparable to Built In census)
Staged ATS collection 2026-12-02 (this change, before merge):
- ATS total: 345 listings (berlin 10, london 53, newyork 282)
- per (city, role), ATS staged (genuine zeros exposed in stats JSONs):
  - berlin: Backend 1, Engineering Manager 2, Software Engineer 7,
    Software Developer 0, Frontend 0, Full Stack 0
  - london: Software Engineer 47, Engineering Manager 5, Full Stack 1,
    Backend 0, Frontend 0, Software Developer 0
  - newyork: Software Engineer 213, Engineering Manager 44,
    Software Developer 14, Full Stack 7, Backend 2, Frontend 2
- Last Built In snapshot 2026-11-25 (preserved data, for reference only):
  - Built In dedup total: 879 (berlin 68, london 209, newyork 602)
- Interpretation: the ATS sample is ~39% of the Built In census volume and is
  NYC-heavy; Berlin is thin because the 12 configured Greenhouse boards are
  US/UK-heavy (HelloFresh is the main Berlin contributor, and most of its
  Berlin postings are non-engineering and correctly excluded by the role
  filter). Do NOT compare ATS months to Built In months as a trend; treat Dec
  2025 onward as a new ATS-sample series. Analysis must label the source break.

## Provenance
- Old datasets preserved: `data/live/data/builtin/`,
  `data/live/data/scrapes/2026-11-*`, `data/live/data/all_jobs_dedup.csv`
  (Built In rows, no `source` column = legacy). New ATS rows carry
  `source=greenhouse:<board>` and `id=gh_<board>_<jobid>` so they never
  collide with numeric Built In ids.
- New provenance files per snapshot: `data/live/data/ats/boards_<stamp>.json`
  (boards queried/failed, raw per-board counts),
  `data/live/data/ats/descriptions_<stamp>.json` (full-text stash),
  `data/live/data/ats/stats_<city>_<stamp>.json` (per-role kept counts,
  zeros preserved).
- Timer unchanged: `agentic-jobs-monthly.timer` OnCalendar `*-*-25 06:00:00
  Europe/Berlin`, active waiting, next trigger 2026-12-25 06:00 CET; service
  ExecStart verified as
  `/home/alexey/git/agentic-engineering-field-guide-monthly/data/live/scheduled_run.sh`;
  last run 2026-11-25 exit 0. Only the script it invokes changed
  (now the ATS runner); no duplicate timers were created.
