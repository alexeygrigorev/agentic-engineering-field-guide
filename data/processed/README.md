# Processed Job Data

We keep the processed job data behind the guide's job market analysis in this folder. We combine two inputs, a historical archive of job pages and the live Built In snapshots in [data/live](../live/). We collected the archive pages from Common Crawl, the Wayback Machine, Greenhouse boards and Ashby boards.

The model turns each job description into a record of explicit skills, AI mentions, experience, workplace mode and salary. For every extracted claim, it cites a quote from the description.

In this guide, we treat agentic engineering as a way software engineers work, not as a job title. So we don't search for an "agentic engineer" title and read ordinary software engineering postings instead.

For each AI mention, the model records one of three contexts:

- `developer_tool` - a tool the engineer uses to build software
- `product_work` - AI that's part of the product
- `general` - any other mention

## Status

As of December 3, 2026, four tabular releases are committed:

- Historical archives. [jobs-v2-historical-2026-11-15](release/jobs-v2-historical-2026-11-15/REPORT.md) has the 11,292 cleaned archive rows frozen for the November 15 extraction. They form 10,869 unique vacancies. 11,206 rows were extracted and 86 failed validation. The rows cover every geography and were captured from July 2025 to October 2026.
- Historical backfill. [jobs-v2-historical-backfill-2026-07-09](release/jobs-v2-historical-backfill-2026-07-09/REPORT.md) adds 1,673 cleaned rows captured from July to September 2026. They were collected after the November 15 extraction. We extracted them on December 3, 2026 with the same upstream extractor. The release report has the outcome counts.
- Live snapshots. [jobs-v2-builtin-live-2026-11](release/jobs-v2-builtin-live-2026-11/REPORT.md) covers the November 14 and November 25 Built In snapshots. It has 7,094 input rows and 7,016 unique vacancies. 7,061 rows were extracted, 32 failed validation and 1 had no description.
- Analysis input. [jobs-v2-analysis-2026-11](release/jobs-v2-analysis-2026-11/REPORT.md) links the historical and live releases into the 18,386 rows and 17,625 unique vacancies behind the [job market analysis](../../job-market/). It rebuilds the published P1, P2 and P3 window figures exactly. It reports the backfill as a sensitivity check, outside the published figures.
- Not processed. The November 13 pilot has 1,341 rows from 15 locations. `normalize` runs offline on all 1,341 rows (1,323 unique texts). On December 3, we ran a live smoke on 3 of those texts, and all 3 were extracted, validated and reported. We didn't commit the smoke output, and it isn't a release.
- December. The December 3 manual Built In snapshot was staged. The repository has no December processed release.
- Inputs and records. The cleaned archive and the frozen analysis input are in the [historical data inventory](../historical/). The [trend inputs](release/jobs-v2-trend-inputs/) hold the raw historical and live extraction records used by the [analysis reproduction](../../analysis/).

## Pipeline

We reuse the validated `jobs-v2` pipeline from [research-dump at 7bcf7cc](https://github.com/alexeygrigorev/research-dump/tree/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide) without copying it into this repository. The download script checks each upstream file against the sha256 values in [the manifest](pinned.json) and imports the files unchanged.

[The download script](scripts/pinned.py) fetches these files at that commit:

- the scripts `extract_jobs.py`, `check_extraction.py`, `report_jobs.py` and their two helper modules
- the JSON schema
- the released live and historical extractions

[pipeline.py](scripts/pipeline.py) connects them to the local `data/live/` layout:

1. Normalize (offline). The upstream `extract_jobs.inputs` joins `data/scrapes/<date>/all_jobs_dedup.csv` with the detail YAML files in `data_raw/<date>/`. It strips boilerplate paragraphs such as EEO and privacy notices, keeps paragraphs with requirement markers and hashes the text. In this step, `pipeline.py` also records sha256 values for the listing CSV and the detail files.
2. Extract (online). The upstream `extract_jobs.main` sends each unique text once to GLM-5.3-Flash with the `jobs-v2` prompt. It validates the reply, retries with feedback, caches results by text hash and applies the `conservative-v1` normalizer.
3. Validate (offline). `pipeline.py` runs the upstream regression fixtures and the row invariants from `check_extraction.py`. It checks the JSON schema, model and prompt version, request IDs and an ok rate of at least 99%, excluding missing descriptions. It then reruns the upstream `validate` on every successful row against the locally normalized text, so each evidence quote must still match the source text exactly.
4. Report (offline). The upstream `report_jobs.dedup` links reposts. The upstream `stats` and `tool_group_counts` produce the counts. `pipeline.py` then writes the flattened tables, aggregates, a sample and `REPORT.md`.

## Historical Archives

We collected and cleaned the archives in research-dump. The scripts there read about 10,000 cached Built In job pages from Common Crawl and the Wayback Machine. They also read Greenhouse and Ashby board pages from one Common Crawl crawl. They kept titles that match the six searched software roles, in every geography and with no sampling. See the collection [README](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/data/historical/raw/README.md) for the method.

`clean_raw.py` cleans the rows deterministically, with no model and no network.

The [quality report](https://github.com/alexeygrigorev/research-dump/blob/30ab37b7a287ede1d9361ca16ca147914e9a402d/agentic-engineering-field-guide/data/historical/QUALITY_REPORT.md) lists each cleaning step:

- 9 placeholder descriptions rejected, such as an empty text or `${desc}`
- 58 cross-source duplicates merged after whitespace and line-wrap normalization (Greenhouse twins of Built In pages)
- hard-wrapped Built In text unwrapped, and NBSP, zero-width characters, stray tags and blank-line runs removed
- regions recomputed with ISO-3 country codes, with `regions_all` added for multi-location postings
- `lang` and `posted_month` added, with non-English postings (0.5%) flagged rather than removed

After cleaning, 11,292 of the 11,359 raw rows remained. The frozen release reads that file from [data/historical/baseline](../historical/baseline/). It's a byte-identical copy of the cleaned file at upstream commit `30ab37b`, and the script checks it against the sha256 in [the manifest](pinned.json). The upstream `extract_jobs.inputs` normalizes each description again and strips boilerplate paragraphs. `check` then requires every row's text hash to match the extraction and checks again that every evidence quote appears in that text.

Keep these archive caveats in mind:

- Time. `archive_month` is the month of the first archive capture, not the publication month. The 2,064 Greenhouse and Ashby rows have no capture time, so their `archive_month` is the crawl batch (2025-11, `month_basis=crawl_batch`). We compute trends from `original_posted_date`, which 47 unique historical vacancies lack.
- Coverage. Common Crawl captured few Built In pages from July to September 2026, and the frozen release has only 24 rows from those months. The backfill release adds 1,673 rows from the Wayback Machine and Common Crawl.
- Names. Greenhouse and Ashby companies are board slugs, such as `flowtraders`, so one employer can appear under two names.
- Selection. The archives hold only what the crawlers fetched. The historical sample isn't a market census, and its bias differs from the live Built In searches.

The backfill comes from the later cleaned file in [data/historical/clean](../historical/clean/), byte-identical to upstream commit `7bcf7cc`. We cleaned that file again in research-dump after merging more rows. 443 vacancy IDs from the frozen file no longer appear in it, and 64 descriptions changed. We keep the November 15 rows unchanged in the frozen release because the published analysis uses them. The backfill release contains only the rows that the frozen extraction didn't cover, all captured from July to September 2026.

## Extracted Fields

Each row keeps its identity and provenance columns:

- identity - `vacancy_id`, `job_id`, `url`, `title`, `company`
- location - `locations`, `region`, `regions_all`, `remote`
- posting - `employment_type`, `posted_date`, `snapshot_date`
- text - `text_hash`, `description_chars`, `extraction_chars`
- extraction - `model`, `prompt_version`, `normalizer_version`, `normalization_notes`
- archive (historical rows only, which have no `snapshot_date`) - `dataset`, `archive` (`cc` or `wb`), `crawl`, `archive_month`, `month_basis`, `first_seen`, `last_seen`, `n_captures`, `canonical_dataset`

The model extracts only explicit statements. Missing values are `unknown`, `null` or `[]`.

- `role` - `software_engineer`, `frontend`, `backend`, `fullstack`, `data_ml`, `devops_sre`, `qa_sdet`, `engineering_manager`, `other` or `unknown`. The model takes it from the description.
- `seniority` - `intern`, `junior`, `mid`, `senior`, `staff`, `principal`, `lead`, `manager` or `unknown`. The level must be stated. It's never inferred from years of experience.
- `skills` - a list of `{name, requirement, evidence}`. `requirement` is `required`, `preferred` or `mentioned`. Alternatives such as "React or Vue" and examples should be `mentioned`.
- `ai_mentions` - a list of `{name, context, evidence}`. `context` is `developer_tool`, `product_work` or `general`. AI mentions have no requirement level.
- `experience` - `{min_years, max_years, evidence}`. Only candidate work experience counts, not company age.
- `workplace` - `{mode, evidence}`. `mode` is `remote`, `hybrid`, `office` or `unknown` and comes from the description only.
- `salary` - `{min, max, currency, period, evidence}`. Base pay as stated, with no currency or period conversion.
- `language` - ISO language code of the posting.

The pipeline adds these deterministic columns from the title and metadata:

- `seniority_title` - level matched in the title. Reports use it when known and fall back to the extracted `seniority` otherwise.
- `title_role` - one of the six searched titles (`software_engineer`, `backend`, `full_stack`, `frontend`, `engineering_manager`, `software_developer`) or `other`.
- `tag_qa_sdet`, `tag_intern`, `tag_staff`, `tag_non_english` - descriptive tags, never used as filters.

The upstream [SCHEMA.md](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/data/historical/extracted/SCHEMA.md) gives the full specification. Its [pilot QA](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/reports/PILOT_QA.md) describes a 20-row manual review.

## Evidence, Requirement Levels and Limits

Read the extracted values with these limits in mind:

- Grounding. Every non-null evidence string is an exact substring of the text sent to the model. So we know each quote exists, but not that the model interpreted it correctly.
- Requirement levels. In the manual review, some alternatives were marked `required`. Use all mentions for trends and treat the required/preferred split with caution. In `aggregates/skills.csv`, `required_n`, `preferred_n` and `mentioned_n` count vacancies with at least one mention at that level, so they can add up to more than `vacancies_n`.
- Names. Skill and AI names are normalized for Unicode, case and punctuation only (`name_norm`). Aliases can stay split, for example `js` and `javascript`.
- Salary. The normalizer drops a currency unless the text states a code or an unambiguous currency word or symbol. Most bare `$` ranges therefore have `currency` null. It resets `period` to `unknown` unless the salary quote states it. `aggregates/salary.csv` reports medians only for a confirmed currency and period. Values are never converted.
- AI mentions. An empty list means the posting made no explicit AI mention. It doesn't mean the company doesn't use AI. Company AI marketing can count toward the any-AI share, so we report the developer tool share separately.

## Missing Values and Errors

Each row has one of three statuses:

- `status=ok` - extracted and validated.
- `status=missing_description` - the detail YAML had no description. The row counts toward `vacancies_n` and is excluded from share denominators.
- `status=error` - all 5 extraction attempts failed validation, or the request failed. The reason is in `error`. Each release's `summary.json` lists its error reasons. These rows are excluded from share denominators.

In the live release, 20 errors are "salary bound not in evidence" and 12 are "unsupported evidence". In the historical release, 85 are validation errors and 1 is an HTTP error.

We always compute shares with `extracted_n` (successful extractions) as the denominator. A missing field means "not stated" and is never treated as zero.

## Deduplication and Cohorts

The releases count rows and vacancies in several ways:

- Rows versus vacancies. `vacancies.csv.gz` has one row per listing row in a snapshot. Rows are linked across all processed snapshots when they share a Built In job ID, a normalized URL or the same normalized company, title and location set. The earliest `posted_date` in a linked group is the `original_posted_date`, and its row is the `canonical_id`. Other rows are marked `is_repost`. The 7,094 live rows form 7,016 unique vacancies. When we match on company, title and location, we can merge separate openings that share a title.
- Snapshot cohorts. `cohorts.csv` rows with `cohort_type=snapshot_rows` describe everything Built In showed on that collection day, reposts included. These match the upstream TRENDS snapshot figures.
- Unique-vacancy cohort. `unique_vacancies` and every other aggregate count each linked vacancy once.
- Publication time. `posted_month` in `breakdowns.csv` uses `original_posted_date`. The snapshots are survivor samples. A November snapshot mostly holds jobs posted from July to November that were still open, so older months are under-counted.
- Archive cohorts. In the historical releases, `cohorts.csv` rows with `cohort_type=archive_month_rows` group rows by `archive_month`. We link reposts within each release.
- Analysis cohorts. In the analysis release, `cohort_type=dataset_rows` gives the historical rows and each live snapshot. We link reposts across all of them, as in the published analysis. `aggregates/windows.csv` and `aggregates/windows_tool_groups.csv` give the upstream `report_jobs` windows for all vacancies and each title role. P1 is November to December 2025, P2 is March to May 2026 and P3 is October to November 2026.
- Source. The live rows come from the Built In searches for six software titles in Berlin, London and New York. The historical rows cover every geography but only the pages that archives captured. The shares describe these samples, not the whole market.

## Files

Each tabular release folder under [release](release/) contains these files. The `jobs-v2-trend-inputs` folder has its own README.

The files are:

- `vacancies.csv.gz` - one row per input row with identity, dedup links, status, extracted fields with evidence, and skill and AI counts. The analysis release has `links.csv.gz` with the cross-release repost links instead.
- `skills.csv.gz` - one row per extracted skill mention with `requirement` and `evidence`
- `ai_mentions.csv.gz` - one row per AI mention with `context`, the matching `report_jobs` tool groups and `evidence`
- `aggregates/cohorts.csv` - per-cohort and unique-vacancy totals, AI shares, disclosure counts
- `aggregates/breakdowns.csv` - the same metrics by region, publication month, title role, extracted role, seniority and workplace
- `aggregates/skills.csv` - skills in at least 10 vacancies, with the split by requirement level
- `aggregates/ai_mentions.csv` - AI names in at least 3 vacancies, with the split by context
- `aggregates/ai_tool_groups.csv` - Claude Code, Cursor, Copilot, agents, MCP and other groups, any context versus developer tool
- `aggregates/salary.csv` - salary disclosures by currency and period
- `sample.jsonl` - 18 successful and 2 failed rows in the full upstream record format, except in the analysis release
- `summary.json` - provenance (upstream commit and sha256, input commits and hashes), validation results, counts and file hashes
- `REPORT.md` - generated summary

The backfill release also contains `extraction.jsonl.gz` and `run-summary.json`. The first holds the full extraction records without descriptions, and the second holds the model run summary. No other copy of that extraction exists, so this file is the canonical version.

We don't republish raw descriptions. The pipeline writes normalized inputs with full text only to the git-ignored `work/` folder.

## Reproduce the Releases

You need `uv`, and the commands run offline once the upstream files are downloaded.

```bash
cd data/processed
uv run python scripts/pipeline.py materialize   # rebuild every release in release/
uv run python scripts/pipeline.py check         # what CI runs
```

`check` verifies the upstream sha256 values and runs the upstream regressions, `fixtures` and `report_smoke`. It rebuilds every release in a temporary folder.

Every committed file must then match the rebuild byte for byte:

- Live. The rebuild normalizes the local November 14 and 25 raw files. It requires the same row IDs and text hashes as the upstream extraction and re-grounds all 7,061 successful rows. The raw files on `main` are identical to the frozen input commits `59126d5` and `79ec4c0`.
- Historical. The rebuild normalizes the frozen cleaned file in `data/historical/baseline/` and re-grounds all 11,206 successful rows.
- Backfill. The rebuild normalizes the cleaned file in `data/historical/clean/` and selects the rows that the frozen extraction doesn't cover. It then re-grounds the committed extraction against them.
- Analysis. The rebuild links the components again and recomputes the windows.

Before reading the cleaned archive files, the script checks them against the sha256 values in `pinned.json`. Set `RESEARCH_DUMP_GIT=/path/to/research-dump` to read the upstream files from a local clone instead of GitHub.

To extract the backfill again, use the Z.ai key described below. The extractor doesn't send cached texts again.

```bash
uv run python scripts/pipeline.py historical-backfill --limit 3       # bounded smoke into work/
uv run python scripts/pipeline.py historical-backfill --publish       # full run into release/
```

## Process a New Snapshot

Run these commands after the monthly crawl writes `data/live/data_raw/<date>/` and `data/live/data/scrapes/<date>/`:

```bash
cd data/processed
uv run python scripts/pipeline.py normalize --snapshot 2026-12-25            # offline input counts and hashes
uv run python scripts/pipeline.py run --snapshot 2026-12-25 --limit 3        # bounded live smoke
uv run python scripts/pipeline.py run --snapshot 2026-12-25 --publish        # full run into release/
```

The run works as follows:

- Credential. As in the upstream script, the extractor reads `ZAI_API_KEY` or falls back to the existing local opencode Z.ai Coding Plan key. No paid setup is needed. The key is never printed. We never call the model in CI.
- Cost. The November 25 run of 879 rows used about $0.56 of API-equivalent tokens, billed against the existing Coding Plan subscription.
- Cache and retries. Results are cached per text hash in `~/tmp/jobs-extractor-cache` (override with `--cache` or `JOBS_EXTRACTOR_CACHE`). Up to 5 reruns retry only failed hashes. Remaining failures stay as `status=error`. The script publishes only when the ok rate is at least 99%.
- Dedup. Repost links are computed against every committed release, historical archives included. A vacancy seen in an earlier snapshot or archive is marked `is_repost`.
- Smoke runs. You can't publish a `--limit` run.
- Changing the prompt. The prompt and schema are fixed at `jobs-v2`. Any change has to be made in research-dump under a new prompt version, then recorded here with new sha256 values.

The collector timer and crawl scripts in `data/live/` are unchanged. After each crawl, we run the processing as a separate manual step.

## Not Extracted Yet

These are proposals. The current data has no evidence for them.

- AI requirement level. `ai_mentions` records context but not whether an AI tool is required, preferred or only mentioned. To separate "must use AI coding tools" from "nice to have", we need a new prompt version.
- Agentic engineering practices. No structured field covers reviewing AI-generated code, running coding agents, evaluating agent output or writing specs and context for agents. These appear only when the model happened to list them as a skill or AI mention name.
- Responsibilities and daily tasks. We don't extract these.
- Education, visa sponsorship, benefits, company size and industry. We don't extract these.
- Skill alias merging, for example `k8s` and `kubernetes`. We don't merge aliases.
- Currency for bare `$` amounts and salary conversion. We leave these unresolved on purpose, because a bare `$` doesn't identify the currency.
- November 13 pilot and future snapshots. You can process these with the commands above. So far we've run only the 3-text smoke.
- Backfill in the published analysis. The July to September 2026 backfill is extracted but not yet in the published job market figures. The analysis release reports how the windows change when it's added.
- Historical rows outside the six searched titles. The archive collection kept only titles that match the six roles. Other engineering titles weren't collected.
- Automatic processing after each monthly crawl. The timer doesn't run it yet.
