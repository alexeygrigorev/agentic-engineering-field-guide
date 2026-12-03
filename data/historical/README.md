# Historical vacancies

This directory contains a cleaned historical job-posting archive for the Agentic Engineering Field Guide. It does not contain the raw dump or current live crawl data.

## Files

- `clean/vacancies.jsonl.gz` — 12,522 cleaned postings from the expanded 12,584-row archive.
- `baseline/jobs-v2-vacancies.jsonl.gz` — the exact 11,292-row clean input used for the frozen jobs-v2 extraction.
- `manifest.json` — source commits and hashes, row counts, date coverage, row-ID accounting (including merged and rejected source fields), and privacy scan counts.

## Current archive

The raw input is pinned at `alexeygrigorev/research-dump` commit `7bcf7cc507187b4747850ffcf644c3da7378f04e`. Its SHA-256 is recorded in `manifest.json`. The cleaned file contains 12,522 rows: 9,118 Built In, 3,133 Greenhouse, and 271 Ashby. Archive month ranges from 2025-07 through 2026-10. `month_basis` distinguishes capture month from crawl-batch month; `month` is not a publication-date field. `posted_date` ranges from 2019-02-25 through 2026-10-30, with 50 rows missing that field. The old dates are sparse outliers, so use archive month when describing archive coverage.

The cleaner rejected 9 empty or placeholder descriptions and merged 53 rows with normalized matching titles and full descriptions. Primary row IDs remain unchanged; each merged ID remains in a `dup_ids` list. The manifest records source, month, posted date, URL, and kept ID for merged rows, plus the same original fields for the 9 rejected rows. Thus all 12,584 input IDs and their source/date/URL provenance remain accounted for without shipping a raw dump.

The cleaning recipe is the upstream deterministic `agentic-engineering-field-guide/data/historical/scripts/clean_raw.py` from the pinned commit. It performs text normalization, reverses Built In’s 62-column wrapping, resolves supported ISO-3 regions, performs the second-stage dedupe, and adds language/date flags. It uses no LLM or network calls. From the pinned research-dump checkout root, reproduce it with `uv run --no-project --with beautifulsoup4 python -X utf8 agentic-engineering-field-guide/data/historical/scripts/clean_raw.py agentic-engineering-field-guide/data/historical/raw/vacancies.jsonl.gz <output-directory>`. Row content and order were verified against the pinned cleaned artifact; gzip bytes can differ by Python/zlib version, so `manifest.json` records both compressed and canonical JSONL hashes.

## Frozen jobs-v2 input

The baseline is the exact 11,292-row `clean/vacancies.jsonl.gz` blob from upstream commit `30ab37b7a287ede1d9361ca16ca147914e9a402d` (SHA-256 and size are in the manifest). Its identity set exactly matches the frozen extraction archive at the pinned current commit, and the recorded source/date/URL/company/title/region fields match. Of these frozen identities, 10,849 remain current primary IDs and 443 appear in the latest clean data’s `dup_ids` aliases; the baseline keeps all original clean rows and their source fields available. The extraction file is a derived output, not the clean input; its source hash is referenced in the manifest.

## Sources, license, and privacy

The source README describes Built In postings collected from Common Crawl and the Internet Archive Wayback Machine, plus Greenhouse/Ashby job pages from Common Crawl. Row-level source and URL provenance are retained. No standalone license file was present in the pinned source snapshot or target repository; this directory does not assign a new license to third-party job-posting text.

The clean rows contain no structured contact or credential fields. Public email and phone-like text appears inside some source descriptions; no known credential or private-key patterns were detected. Those strings were retained as part of the public job-posting text, and no redactions were made.
