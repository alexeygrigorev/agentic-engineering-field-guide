# Processed Job Data

This folder turns the raw Built In snapshots in [data/live](../live/) into structured, validated tables. Each job description becomes a record of explicit skills, AI mentions, experience, workplace mode and salary. Every extracted claim cites a quote from the description.

The guide treats agentic engineering as a way software engineers work, not as a job title. So the extraction does not search for an "agentic engineer" title. It reads ordinary software engineering postings. For each AI mention, it records whether the AI is a tool the engineer uses to build software (`developer_tool`), part of the product (`product_work`) or a general mention (`general`).

## Status

As of December 3, 2026:

- Processed and committed. The release [jobs-v2-builtin-live-2026-11](release/jobs-v2-builtin-live-2026-11/REPORT.md) covers the November 14 and November 25 snapshots. It has 7,094 input rows and 7,016 unique vacancies. 7,061 rows were extracted, 32 failed validation and 1 had no description.
- Not processed. The November 13 pilot has 1,341 rows from 15 locations. Normalization runs offline on all 1,341 rows (1,323 unique texts). On December 3, a live smoke run extracted, validated and reported 3 of those texts with 3 successes. Smoke output is not committed and is not a release.
- December. The December 3 manual Built In snapshot was staged. The repository has no December processed release.
- Historical archives. See [the historical data inventory](../historical/) for the cleaned archive and the frozen input used for the initial analysis. The [trend inputs](release/jobs-v2-trend-inputs/) include both archive and live extractions. The tabular release covers the November live Built In snapshots.

## Pipeline

The extraction code is the validated `jobs-v2` pipeline from [research-dump at 7bcf7cc](https://github.com/alexeygrigorev/research-dump/tree/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide). It is not copied into this repository. [pinned.py](scripts/pinned.py) downloads `extract_jobs.py`, `check_extraction.py`, `report_jobs.py`, their two helper modules, the JSON schema and the released extraction at that commit. It checks each file against the sha256 values in [pinned.json](pinned.json) and imports the files unchanged. [pipeline.py](scripts/pipeline.py) connects them to the local `data/live/` layout.

1. Normalize (offline). The pinned `extract_jobs.inputs` joins `data/scrapes/<date>/all_jobs_dedup.csv` with the detail YAML files in `data_raw/<date>/`. It strips boilerplate paragraphs such as EEO and privacy notices, keeps paragraphs with requirement markers and hashes the text. This step also records sha256 values for the listing CSV and the detail files.
2. Extract (online). The pinned `extract_jobs.main` sends each unique text once to GLM-5.3-Flash with the `jobs-v2` prompt. It validates the reply, retries with feedback, caches results by text hash and applies the `conservative-v1` normalizer.
3. Validate (offline). This step runs the pinned regression fixtures and the row invariants from `check_extraction.py`. It checks the JSON schema, model and prompt version, request IDs and an ok rate of at least 99%, excluding missing descriptions. It then reruns the pinned `validate` on every successful row against the locally normalized text, so each evidence quote must still match the source text exactly.
4. Report (offline). The pinned `report_jobs.dedup` links reposts. The pinned `stats` and `tool_group_counts` produce the counts. This step writes the flattened tables, aggregates, a sample and `REPORT.md`.

## What We Extract

Each row keeps its identity and provenance: `vacancy_id`, `job_id`, `url`, `title`, `company`, `locations`, `region`, `regions_all`, `remote`, `employment_type`, `posted_date`, `snapshot_date`, `text_hash`, `description_chars`, `extraction_chars`, `model`, `prompt_version`, `normalizer_version` and `normalization_notes`.

The model extracts only explicit statements. Missing values are `unknown`, `null` or `[]`.

- `role` - `software_engineer`, `frontend`, `backend`, `fullstack`, `data_ml`, `devops_sre`, `qa_sdet`, `engineering_manager`, `other` or `unknown`. Taken from the description.
- `seniority` - `intern`, `junior`, `mid`, `senior`, `staff`, `principal`, `lead`, `manager` or `unknown`. The level must be stated. It is never inferred from years of experience.
- `skills` - a list of `{name, requirement, evidence}`. `requirement` is `required`, `preferred` or `mentioned`. Alternatives such as "React or Vue" and examples should be `mentioned`.
- `ai_mentions` - a list of `{name, context, evidence}`. `context` is `developer_tool`, `product_work` or `general`. AI mentions have no requirement level.
- `experience` - `{min_years, max_years, evidence}`. Only candidate work experience counts, not company age.
- `workplace` - `{mode, evidence}`. `mode` is `remote`, `hybrid`, `office` or `unknown` and comes from the description only.
- `salary` - `{min, max, currency, period, evidence}`. Base pay as stated, with no currency or period conversion.
- `language` - ISO language code of the posting.

Deterministic columns added from the title and metadata:

- `seniority_title` - level matched in the title. Reports use it when known and fall back to the extracted `seniority` otherwise.
- `title_role` - one of the six searched titles (`software_engineer`, `backend`, `full_stack`, `frontend`, `engineering_manager`, `software_developer`) or `other`.
- `tag_qa_sdet`, `tag_intern`, `tag_staff`, `tag_non_english` - descriptive tags, never used as filters.

The pinned [SCHEMA.md](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/data/historical/extracted/SCHEMA.md) is the full specification. Its [pilot QA](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/reports/PILOT_QA.md) describes a 20-row manual review.

## Evidence, Requirement Levels and Limits

- Grounding. Every non-null evidence string is an exact substring of the text sent to the model. Grounding proves the quote exists. It does not prove the model interpreted it correctly.
- Requirement levels. The manual review found alternatives sometimes marked `required`. Use all mentions for trends and treat the required/preferred split with caution. In `aggregates/skills.csv`, `required_n`, `preferred_n` and `mentioned_n` count vacancies with at least one mention at that level, so they can add up to more than `vacancies_n`.
- Names. Skill and AI names are normalized for Unicode, case and punctuation only (`name_norm`). Aliases can stay split, for example `js` and `javascript`.
- Salary. The normalizer drops a currency unless the text states a code or an unambiguous currency word or symbol. Most bare `$` ranges therefore have `currency` null. It resets `period` to `unknown` unless the salary quote states it. `aggregates/salary.csv` reports medians only for a confirmed currency and period. Values are never converted.
- AI mentions. An empty list means the posting made no explicit AI mention. It does not mean the company does not use AI. Company AI marketing can count toward the any-AI share, which is why the developer tool share is reported separately.

## Missing Values and Errors

- `status=ok` - extracted and validated.
- `status=missing_description` - the detail YAML had no description. The row counts toward `vacancies_n` and is excluded from share denominators.
- `status=error` - all 5 extraction attempts failed validation. The reason is in `error`. In the release, 20 errors are "salary bound not in evidence" and 12 are "unsupported evidence". These rows are excluded from share denominators.

Shares always use `extracted_n` (successful extractions) as the denominator. A missing field means "not stated" and is never treated as zero.

## Deduplication and Cohorts

- Rows versus vacancies. `vacancies.csv.gz` has one row per listing row in a snapshot. Rows are linked across all processed snapshots when they share a Built In job ID, a normalized URL or the same normalized company, title and location set. The earliest `posted_date` in a linked group is the `original_posted_date`, and its row is the `canonical_id`. Other rows are marked `is_repost`. The 7,094 release rows form 7,016 unique vacancies. Company, title and location matching can merge separate openings that share a title.
- Snapshot cohorts. `cohorts.csv` rows with `cohort_type=snapshot_rows` describe everything Built In showed on that collection day, reposts included. These match the pinned TRENDS snapshot figures.
- Unique-vacancy cohort. `unique_vacancies` and every other aggregate count each linked vacancy once.
- Publication time. `posted_month` in `breakdowns.csv` uses `original_posted_date`. The snapshots are survivor samples. A November snapshot mostly holds jobs posted from July to November that were still open, so older months are under-counted.
- Source. All rows come from the Built In searches for six software titles in Berlin, London and New York. The archives in `job-market/` have a different selection bias. The shares describe this sample, not the whole market.

## Files

The [release](release/jobs-v2-builtin-live-2026-11/) folder contains:

- `vacancies.csv.gz` - one row per input row: identity, dedup links, status, scalar extracted fields with evidence, and skill and AI counts
- `skills.csv.gz` - one row per extracted skill mention with `requirement` and `evidence`
- `ai_mentions.csv.gz` - one row per AI mention with `context`, the matching `report_jobs` tool groups and `evidence`
- `aggregates/cohorts.csv` - per-snapshot and unique-vacancy totals, AI shares, disclosure counts
- `aggregates/breakdowns.csv` - the same metrics by region, publication month, title role, extracted role, seniority and workplace
- `aggregates/skills.csv` - skills in at least 10 vacancies, with the split by requirement level
- `aggregates/ai_mentions.csv` - AI names in at least 3 vacancies, with the split by context
- `aggregates/ai_tool_groups.csv` - Claude Code, Cursor, Copilot, agents, MCP and other groups, any context versus developer tool
- `aggregates/salary.csv` - salary disclosures by currency and period
- `sample.jsonl` - 18 successful and 2 failed rows in the full pinned record format
- `summary.json` - provenance (pinned commit and sha256, raw input commits and hashes), validation results, counts and file hashes
- `REPORT.md` - generated summary

Raw descriptions are not republished. Normalized inputs that contain full text are written only to the git-ignored `work/` folder.

## Reproduce the Release

Requires `uv`. The commands run offline after the pinned files have been downloaded once.

```bash
cd data/processed
uv run python scripts/pipeline.py materialize   # rebuild release/ from the pinned extraction
uv run python scripts/pipeline.py check         # what CI runs
```

`check` verifies the pinned sha256 values and runs the pinned `fixtures` and `report_smoke` regressions. It rebuilds the release in a temporary folder and requires every committed file to match byte for byte. The rebuild normalizes the local November 14 and 25 raw files. It requires the same row IDs and text hashes as the pinned extraction and re-grounds all 7,061 successful rows. The raw files on `main` are identical to the frozen input commits `59126d5` and `79ec4c0`. Set `RESEARCH_DUMP_GIT=/path/to/research-dump` to read the pinned files from a local clone instead of GitHub.

## Process a New Snapshot

After the monthly crawl writes `data/live/data_raw/<date>/` and `data/live/data/scrapes/<date>/`:

```bash
cd data/processed
uv run python scripts/pipeline.py normalize --snapshot 2026-12-25            # offline input counts and hashes
uv run python scripts/pipeline.py run --snapshot 2026-12-25 --limit 3        # bounded live smoke
uv run python scripts/pipeline.py run --snapshot 2026-12-25 --publish        # full run into release/
```

- Credential. As in the pinned script, extraction reads `ZAI_API_KEY` or falls back to the existing local opencode Z.ai Coding Plan key. No paid setup is needed. The key is never printed. CI never calls the model.
- Cost. The November 25 run of 879 rows used about $0.56 of API-equivalent tokens, billed against the existing Coding Plan subscription.
- Cache and retries. Results are cached per text hash in `~/tmp/jobs-extractor-cache` (override with `--cache` or `JOBS_EXTRACTOR_CACHE`). Up to 5 reruns retry only failed hashes. Remaining failures stay as `status=error`. Publishing requires an ok rate of at least 99%.
- Dedup. Repost links are computed against every committed release, so a vacancy seen in an earlier snapshot is marked `is_repost`.
- Smoke runs. `--limit` runs cannot be published.
- Changing the prompt. The pinned prompt and schema are fixed at `jobs-v2`. Any change has to be made in research-dump under a new prompt version, then pinned here with new sha256 values.

The collector timer and crawl scripts in `data/live/` are unchanged. Processing is a separate manual step after each crawl.

## Not Extracted Yet

These are proposals. The current data has no evidence for them.

- AI requirement level. `ai_mentions` records context but not whether an AI tool is required, preferred or only mentioned. Separating "must use AI coding tools" from "nice to have" needs a new prompt version.
- Agentic engineering practices. No structured field covers reviewing AI-generated code, running coding agents, evaluating agent output or writing specs and context for agents. These appear only when the model happened to list them as a skill or AI mention name.
- Responsibilities and daily tasks. Not extracted.
- Education, visa sponsorship, benefits, company size and industry. Not extracted.
- Skill alias merging, for example `k8s` and `kubernetes`. Not done.
- Currency for bare `$` amounts and salary conversion. Deliberately left unresolved.
- November 13 pilot and future snapshots. These can be processed with the commands above. Only the 3-text smoke has been run.
- Automatic processing after each monthly crawl. Not wired into the timer.
