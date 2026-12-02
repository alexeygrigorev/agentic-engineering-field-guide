#!/usr/bin/env python3
"""One-command monthly ATS snapshot runner (permitted Greenhouse source)."""
from __future__ import annotations

import argparse
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from pipeline_paths import RAW_YAML_DIR, combined_csv_path, dedup_csv_path


def run_step(label: str, cmd: list[str]) -> None:
    print(f"\n{'=' * 60}\nSTEP: {label}\nCMD: {' '.join(cmd)}\n{'=' * 60}")
    subprocess.run(cmd, cwd=REPO_ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run monthly ATS software dev job snapshot")
    parser.add_argument("--date", default=date.today().isoformat())
    args = parser.parse_args()

    scraped_date = args.date
    py = sys.executable

    run_step(
        "1. Scrape ATS boards (Greenhouse API)",
        [py, str(SCRIPT_DIR / "scrape_ats_boards.py"), "--date", scraped_date],
    )

    raw_csv = combined_csv_path(scraped_date)
    if not raw_csv.exists():
        print(f"No jobs scraped for {scraped_date}; exiting with failure.")
        sys.exit(1)
    df_raw = pd.read_csv(raw_csv)
    if len(df_raw) == 0:
        print(f"Genuine zero: {raw_csv} has 0 rows; exiting with failure.")
        sys.exit(1)

    run_step("2. Clean & deduplicate", [py, str(SCRIPT_DIR / "clean_dedup.py"), str(raw_csv)])

    dedup_csv = dedup_csv_path(scraped_date)
    if not dedup_csv.exists():
        print(f"No dedup CSV found at {dedup_csv}; exiting with failure.")
        sys.exit(1)
    df = pd.read_csv(dedup_csv)
    if len(df) == 0:
        print(f"Genuine zero after dedup for {scraped_date}; exiting with failure.")
        sys.exit(1)

    run_step(
        "3. Write structured YAML from API descriptions",
        [py, str(SCRIPT_DIR / "extract_ats_yaml.py"), "--csv", str(dedup_csv), "--date", scraped_date],
    )

    yaml_dir = RAW_YAML_DIR / scraped_date
    yaml_files = list(yaml_dir.glob("*.yaml")) if yaml_dir.exists() else []
    yaml_ids = {r["id"] for _, r in df.iterrows() if any(
        f.name.startswith(str(r["id"])) for f in yaml_files
    )}

    print(f"\n{'=' * 60}")
    print(f"ATS SNAPSHOT SUMMARY ({scraped_date}) source=greenhouse")
    print(f"{'=' * 60}")
    print(f"{'City':15s} {'Role':22s} {'Listings':>10s}")
    print("-" * 50)
    counts = Counter((str(r.get("city", "unknown")), str(r.get("search_role", "unknown"))) for _, r in df.iterrows())
    for (city, role) in sorted(counts):
        print(f"{city:15s} {role:22s} {counts[(city, role)]:10d}")
    print("-" * 50)
    print(f"{'TOTAL':15s} {'':22s} {len(df):10d}  (YAML files: {len(yaml_ids)})")


if __name__ == "__main__":
    main()
