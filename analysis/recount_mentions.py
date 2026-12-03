#!/usr/bin/env python3
"""Compare explicit AI mentions using the pinned jobs-v2 extraction and repost audit."""
import argparse
import csv
import gzip
import json
import re
import unicodedata
from calendar import monthrange

WINDOWS = {
    "p1": ("2025-11-01", "2025-12-31"),
    "p2": ("2026-03-01", "2026-05-31"),
    "p3": ("2026-10-01", "2026-11-30"),
}
NAMED_TOOLS = {
    "claude_code": {"claude code"},
    "cursor": {"cursor"},
    "copilot": {"copilot", "github copilot"},
}


def records(path):
    with gzip.open(path, "rt", encoding="utf-8") as file:
        yield from map(json.loads, file)


def row_key(row):
    return row["dataset"], row["vacancy_id"]


def normalized_name(text):
    return re.sub(r"[^\w]+", " ", unicodedata.normalize("NFKC", text).casefold()).strip()


def summarize(rows, start, end, *, source=None, dataset=None):
    period = [
        row for date, row in rows
        if start <= date <= end
        and (source is None or row["source"] == source)
        and (dataset is None or row["dataset"] == dataset)
    ]
    analyzed = [row for row in period if row["status"] == "ok"]
    counts = dict.fromkeys(
        ("any_ai", "developer_tool", "product_work", "both", "developer_without_product", *NAMED_TOOLS),
        0,
    )
    for row in analyzed:
        mentions = row["extracted"]["ai_mentions"]
        contexts = {mention["context"] for mention in mentions}
        developer = "developer_tool" in contexts
        product = "product_work" in contexts
        tool_names = {
            normalized_name(mention["name"])
            for mention in mentions if mention["context"] == "developer_tool"
        }
        counts["any_ai"] += bool(mentions)
        counts["developer_tool"] += developer
        counts["product_work"] += product
        counts["both"] += developer and product
        counts["developer_without_product"] += developer and not product
        for group, names in NAMED_TOOLS.items():
            counts[group] += bool(tool_names & names)
    denominator = len(analyzed)
    return {
        "distinct_vacancies": len(period),
        "successful_extractions": denominator,
        "mentions": {
            name: {"n": count, "percent": round(100 * count / denominator, 2) if denominator else None}
            for name, count in counts.items()
        },
    }


def write_archive_monthly(path, rows):
    fields = [
        "posted_month", "source", "distinct_vacancies", "successful_extractions",
        "developer_tool_n", "developer_tool_percent", "developer_without_product_n",
        "product_work_n", "both_n",
    ]
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for year in (2025, 2026):
            months = range(6, 13) if year == 2025 else range(1, 11)
            for month in months:
                key = f"{year}-{month:02d}"
                for source in (None, "builtin"):
                    result = summarize(
                        rows, f"{key}-01", f"{key}-{monthrange(year, month)[1]:02d}",
                        source=source, dataset="historical",
                    )
                    mentions = result.pop("mentions")
                    writer.writerow({
                        "posted_month": key,
                        "source": source or "all_archived_sources",
                        **result,
                        "developer_tool_n": mentions["developer_tool"]["n"],
                        "developer_tool_percent": mentions["developer_tool"]["percent"],
                        "developer_without_product_n": mentions["developer_without_product"]["n"],
                        "product_work_n": mentions["product_work"]["n"],
                        "both_n": mentions["both"]["n"],
                    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("historical", help="historical extracted vacancies.jsonl.gz")
    parser.add_argument("live", help="live extracted vacancies.jsonl.gz")
    parser.add_argument("audit", help="reports/dedup-audit.jsonl.gz")
    parser.add_argument("--archive-monthly-csv", help="write the archive series by publication month")
    args = parser.parse_args()
    extracted = [*records(args.historical), *records(args.live)]
    extracted_by_key = {row_key(row): row for row in extracted}
    audit = list(records(args.audit))
    audited_keys = {row_key(row) for row in audit}
    if len(extracted) != len(extracted_by_key) or len(audit) != len(audited_keys) or audited_keys != extracted_by_key.keys():
        parser.error("the extraction and audit inputs must have unique, matching dataset/vacancy IDs")
    original_rows = [
        (entry["original_posted_date"], extracted_by_key[row_key(entry)])
        for entry in audit if not entry["is_repost"] and entry["original_posted_date"]
    ]
    if args.archive_monthly_csv:
        write_archive_monthly(args.archive_monthly_csv, original_rows)

    result = {
        "publication_windows": {
            window: summarize(original_rows, *dates) for window, dates in WINDOWS.items()
        },
        "archive_only": {
            window: summarize(original_rows, *dates, dataset="historical")
            for window, dates in WINDOWS.items()
        },
        "archived_builtin": {
            window: summarize(original_rows, *dates, source="builtin", dataset="historical")
            for window, dates in WINDOWS.items()
        },
        "matched_november_builtin": {
            year: summarize(original_rows, f"{year}-11-01", f"{year}-11-25", source="builtin")
            for year in (2025, 2026)
        },
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
