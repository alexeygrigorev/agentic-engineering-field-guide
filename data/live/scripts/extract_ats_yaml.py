#!/usr/bin/env python3
"""Write data_raw YAML files from ATS API descriptions (no HTML download needed).

Reads data/scrapes/{date}/all_jobs_dedup.csv plus the descriptions stash
written by scrape_ats_boards.py (data/ats/descriptions_{YYYYMMDD}.json) and
emits data_raw/{date}/{id}_{company}_{title}.yaml in the same schema as
extract_from_html.py so downstream analysis keeps working.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from pipeline_paths import PIPELINE_DATA_DIR, RAW_YAML_DIR, dedup_csv_path

ATS_JSON_DIR = PIPELINE_DATA_DIR / "ats"

INVALID_YAML_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_yaml_text(value) -> str:
    return INVALID_YAML_CONTROL_CHARS.sub("", str(value))


def sanitize_filename(name: str) -> str:
    name = re.sub(r"[^\w\s-]", "", name or "")
    name = re.sub(r"\s+", "_", name)
    return name.strip("_")[:80]


def yaml_quote(s) -> str:
    if not s:
        return ""
    s = sanitize_yaml_text(s)
    if not s:
        return ""
    if s[0] in ("'", '"') or any(c in s for c in [":", "[", "]", "{", "}", "|", ">", "#", "&"]):
        quoted = s.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{quoted}"'
    return s


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True)
    parser.add_argument("--date", default=None)
    args = parser.parse_args()

    csv_path = Path(args.csv)
    df = pd.read_csv(csv_path)
    scraped_date = args.date or str(df["scraped_date"].dropna().iloc[0])
    stamp = scraped_date.replace("-", "")
    desc_path = ATS_JSON_DIR / f"descriptions_{stamp}.json"
    descriptions = {}
    if desc_path.exists():
        descriptions = json.loads(desc_path.read_text(encoding="utf-8"))

    out_dir = RAW_YAML_DIR / scraped_date
    out_dir.mkdir(parents=True, exist_ok=True)

    written = 0
    for _, row in df.iterrows():
        job_id = str(row.get("id", ""))
        title = str(row.get("title", "") or "")
        company = str(row.get("company", "") or "")
        location = str(row.get("location", "") or "")
        url = str(row.get("link", "") or "")
        source = str(row.get("source", "") or "greenhouse")
        desc = descriptions.get(job_id, {}).get("description", "") if descriptions else ""
        fname = f"{job_id}_{sanitize_filename(company)}_{sanitize_filename(title[:50])}.yaml"
        with open(out_dir / fname, "w", encoding="utf-8") as f:
            f.write(f"job_id: {job_id}\n")
            f.write(f"title: {yaml_quote(title)}\n")
            f.write(f"company: {yaml_quote(company)}\n")
            f.write(f"location: {yaml_quote(location)}\n" if yaml_quote(location) else "location:\n")
            if desc:
                f.write("description: |\n")
                for line in str(desc).split("\n"):
                    clean = sanitize_yaml_text(line)
                    f.write(f"  {clean}\n" if clean else "\n")
            f.write(f"url: {yaml_quote(url)}\n")
            f.write(f"source: {yaml_quote(source)}\n")
        written += 1
    print(f"Saved {written} YAML files to {out_dir}")


if __name__ == "__main__":
    main()
