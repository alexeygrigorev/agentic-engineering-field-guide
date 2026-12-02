#!/usr/bin/env python3
"""
Permitted ATS job-board collector (Greenhouse Job Board API).

Replaces the legacy Built In listing scraper, which is blocked by:
  - robots.txt: `Disallow: /jobs*?search=` (covers the `?search=<role>`
    listing queries used by scrape_builtin_requests.py) and `Disallow: *?state=`
  - Built In Community Terms of Use (2025-05-23) section 3:
    "access, use or copy any portion of the Site or Services through the use
    of bots, spiders, scrapers, web crawlers, indexing agents, or other
    automated devices or mechanisms" is prohibited.

This collector only uses the documented public Greenhouse Job Board API
(https://developers.greenhouse.io/job-board.html):
  GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true
No auth, no proxy, no robots bypass. Direct requests with a descriptive UA.

Scope (matches the agreed acceptance criteria):
  cities: berlin, london, newyork (matched against Greenhouse location/offices)
  roles:  Software Engineer, Software Developer, Backend, Frontend,
          Full Stack, Engineering Manager (matched against job titles)
  pages:  all jobs on every configured board (no sampling, no per-city cap)
  dedup:  within-scrape by id and (title, company); global via clean_dedup.py
  text:   full description from the API `content` field (HTML -> text)
  dated:  dated JSON/CSV/YAML outputs under data/live, same layout as before

Coverage note: this is a curated sample of 12 Greenhouse boards, NOT a
Built In census. Counts are not directly comparable to the Nov 2026 Built In
snapshots. Coverage is quantified in data/ats/stats_<city>_<date>.json and in
SOURCE_CHANGE.md. Old Built In datasets are preserved untouched.
"""
from __future__ import annotations

import argparse
import csv
import html as html_mod
import json
import re
import sys
import time
from datetime import date
from pathlib import Path

import requests
from bs4 import BeautifulSoup

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from pipeline_paths import PIPELINE_DATA_DIR, combined_csv_path

ATS_JSON_DIR = PIPELINE_DATA_DIR / "ats"

ROLES = [
    "Software Engineer",
    "Software Developer",
    "Backend",
    "Frontend",
    "Full Stack",
    "Engineering Manager",
]

# city_id -> substrings matched (lowercased) against location/offices text
ATS_CITIES = {
    "berlin": {"name": "Berlin, Germany", "match": ["berlin"]},
    "london": {"name": "London, UK", "match": ["london"]},
    "newyork": {"name": "New York, USA", "match": ["new york", "new york city", "nyc"]},
}

# Verified Greenhouse board tokens (boards-api.greenhouse.io returns 200).
# Chosen for Berlin/London/NYC presence + six-role coverage (checked 2026-12-02).
GREENHOUSE_BOARDS = [
    "datadog",
    "stripe",
    "coinbase",
    "reddit",
    "anthropic",
    "figma",
    "mongodb",
    "airbnb",
    "elastic",
    "hellofresh",
    "intercom",
    "contentful",
]

CSV_FIELDS = [
    "title",
    "company",
    "location",
    "work_type",
    "level",
    "compensation",
    "link",
    "id",
    "city",
    "search_role",
    "scraped_date",
    "source",
]

USER_AGENT = (
    "agentic-engineering-field-guide monthly-crawl/1.0 "
    "(+https://github.com/alexeygrigorev/agentic-engineering-field-guide; "
    "contact via repo issues; uses documented Greenhouse Job Board API)"
)

API_BASE = "https://boards-api.greenhouse.io/v1/boards"


def html_to_text(html_content: str) -> str:
    """Convert Greenhouse `content` HTML to plain text."""
    if not html_content:
        return ""
    text = html_mod.unescape(html_content)
    soup = BeautifulSoup(text, "html.parser")
    out = soup.get_text(separator="\n")
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def match_city(location_text: str) -> str | None:
    low = (location_text or "").lower()
    for city_id, cfg in ATS_CITIES.items():
        if any(m in low for m in cfg["match"]):
            return city_id
    return None


def match_role(title: str) -> str | None:
    """Map a job title to one of the six agreed roles (most specific first)."""
    t = (title or "").lower()
    has_engineer = "engineer" in t or "developer" in t or "engineering" in t
    if not has_engineer:
        return None
    if "engineering manager" in t or ("manager" in t and "engineer" in t):
        return "Engineering Manager"
    if "frontend" in t or "front-end" in t or "front end" in t:
        return "Frontend"
    if "backend" in t or "back-end" in t or "back end" in t:
        return "Backend"
    if "full stack" in t or "full-stack" in t or "fullstack" in t:
        return "Full Stack"
    if "software developer" in t:
        return "Software Developer"
    if "software engineer" in t:
        return "Software Engineer"
    # Fallback: generic engineer/developer posting counts as Software Engineer
    # so city coverage is not silently dropped (documented in SOURCE_CHANGE.md).
    if "developer" in t:
        return "Software Developer"
    return "Software Engineer"


def fetch_board(board: str, retries: int = 3) -> list[dict] | None:
    url = f"{API_BASE}/{board}/jobs?content=true"
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
            resp.raise_for_status()
            payload = resp.json()
            jobs = payload.get("jobs", [])
            return jobs if isinstance(jobs, list) else []
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2 * (attempt + 1))
            else:
                print(f"  board {board}: FAILED after {retries} attempts: {e}")
                return None


def board_location_text(job: dict) -> str:
    parts: list[str] = []
    loc = job.get("location") or {}
    if isinstance(loc, dict) and loc.get("name"):
        parts.append(str(loc["name"]))
    for office in job.get("offices") or []:
        if isinstance(office, dict):
            if office.get("name"):
                parts.append(str(office["name"]))
            loc2 = office.get("location")
            if loc2:
                parts.append(str(loc2))
    return "; ".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect dev jobs from Greenhouse boards")
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--boards", nargs="*", default=GREENHOUSE_BOARDS)
    args = parser.parse_args()

    scraped_date = args.date
    ATS_JSON_DIR.mkdir(parents=True, exist_ok=True)

    per_city_role: dict[tuple[str, str], dict] = {}
    for city in ATS_CITIES:
        for role in ROLES:
            per_city_role[(city, role)] = {
                "city": city,
                "search_role": role,
                "boards_queried": 0,
                "boards_failed": 0,
                "raw_cards": 0,
                "raw_unique_ids": 0,
                "kept_after_dedup": 0,
            }

    all_rows: list[dict] = []
    seen_ids: set[str] = set()
    boards_failed: list[str] = []
    raw_per_board: dict[str, int] = {}

    for board in args.boards:
        jobs = fetch_board(board)
        for key in per_city_role:
            per_city_role[key]["boards_queried"] += 1
        if jobs is None:
            boards_failed.append(board)
            for key in per_city_role:
                per_city_role[key]["boards_failed"] += 1
            continue
        raw_per_board[board] = len(jobs)
        print(f"board {board}: {len(jobs)} jobs")
        for job in jobs:
            title = str(job.get("title", "") or "")
            role = match_role(title)
            if not role:
                continue
            city = match_city(board_location_text(job))
            if not city:
                continue
            jid = f"gh_{board}_{job.get('id')}"
            if jid in seen_ids:
                continue
            seen_ids.add(jid)
            company = str(job.get("company_name") or board)
            location = board_location_text(job)
            link = str(job.get("absolute_url") or "")
            all_rows.append(
                {
                    "title": title,
                    "company": company,
                    "location": location,
                    "work_type": "",
                    "level": "",
                    "compensation": "",
                    "link": link,
                    "id": jid,
                    "city": city,
                    "search_role": role,
                    "scraped_date": scraped_date,
                    "source": f"greenhouse:{board}",
                    "_description": html_to_text(str(job.get("content") or "")),
                }
            )

    # Per (city, role) raw counts before within-scrape dedup
    for row in all_rows:
        per_city_role[(row["city"], row["search_role"])]["raw_cards"] += 1
    for key, stat in per_city_role.items():
        stat["raw_unique_ids"] = stat["raw_cards"]

    # Within-scrape dedup by (title, company) mirroring clean_dedup.py
    seen_tc: set[tuple[str, str]] = set()
    deduped: list[dict] = []
    for row in all_rows:
        tc = (row["title"].strip().lower(), row["company"].strip().lower())
        if tc in seen_tc:
            continue
        seen_tc.add(tc)
        deduped.append(row)
    for row in deduped:
        per_city_role[(row["city"], row["search_role"])]["kept_after_dedup"] += 1

    if not deduped:
        print("ERROR: no ATS jobs matched Berlin/London/NewYork x six roles.")
        print(f"boards queried: {len(args.boards)}, failed: {boards_failed}")
        print("Genuine zero: collector fetched boards but filters matched nothing.")
        sys.exit(1)

    # Write combined CSV (drop helper _description; YAML step re-reads API? no:
    # stash descriptions alongside as JSON for the YAML writer).
    csv_path = combined_csv_path(scraped_date)
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in deduped:
            writer.writerow({k: row.get(k, "") for k in CSV_FIELDS})
    print(f"Saved: {csv_path} ({len(deduped)} jobs)")

    # Stash full descriptions for YAML writing (same date stamp dir)
    desc_path = ATS_JSON_DIR / f"descriptions_{scraped_date.replace('-', '')}.json"
    with open(desc_path, "w", encoding="utf-8") as f:
        json.dump(
            {r["id"]: {"title": r["title"], "description": r["_description"]} for r in deduped},
            f,
            ensure_ascii=False,
        )

    # Per-city stats JSONs (same shape as builtin stats + source/boards fields)
    for city in ATS_CITIES:
        stats = [per_city_role[(city, role)] for role in ROLES]
        for s in stats:
            s["source"] = "greenhouse"
        out = ATS_JSON_DIR / f"stats_{city}_{scraped_date.replace('-', '')}.json"
        with open(out, "w", encoding="utf-8") as f:
            json.dump(stats, f, indent=2, ensure_ascii=False)
        total = sum(s["kept_after_dedup"] for s in stats)
        print(f"city {city}: {total} kept across {len(ROLES)} roles")

    # Per-board raw JSON (provenance: what each board returned)
    prov_path = ATS_JSON_DIR / f"boards_{scraped_date.replace('-', '')}.json"
    with open(prov_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "date": scraped_date,
                "source": "greenhouse",
                "api_docs": "https://developers.greenhouse.io/job-board.html",
                "boards": args.boards,
                "boards_failed": boards_failed,
                "raw_per_board": raw_per_board,
                "matched_rows": len(deduped),
            },
            f,
            indent=2,
        )

    if boards_failed:
        print(f"WARNING: {len(boards_failed)} boards failed: {boards_failed}")


if __name__ == "__main__":
    main()
