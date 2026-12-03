# Agentic Engineering Field Guide - analysis and folder design

This records Fable's design proposal. The implemented structure is linked from the [Field Guide](README.md). See the [data inventory](data/) for the files that shipped.

Status on December 3, 2026: `data/processed/` landed on `main` after this design was drafted, with the live release `jobs-v2-builtin-live-2026-11`. The layout below uses that folder for extracted data and reports instead of a separate `data/extracted/` and `data/reports/`.

## Why the copied setup does not fit

The AI Engineering Field Guide describes a role: skills, interviews, learning paths, portfolio. This guide describes a change in existing roles over a year. The unit is a trend, the time axis is the posting's publication month, and there are two kinds of evidence that must not be mixed: what employers write in postings, and what Alexey and Hugo do or surveyed.

The tree before the reorganization had three issues:

- `role/` holds trend pages, not a role description.
- `interview/`, `learning-paths/`, `portfolio/`, `webinars/`, `awesome.md` are one-line placeholders.
- `job-market/_internal/` is placeholder scaffolding. `PIPELINE.md` says nothing runs and lists TheirStack, Indeed, Lever and HN, none of which are in the dataset. The real collector lives in `data/live/scripts/`, and the real extraction and reports live in research-dump.

## Recommended layout

```
README.md              headline number and a map of the two evidence types
trends/                hiring-text findings (was role/)
  README.md
  01-ai-tools-over-time.md
  02-roles.md
  03-tools-and-skills.md
practice/              first-person workflow evidence
  README.md            states the evidence type and its limits
  01-verification.md
  02-agent-teams.md
  03-dark-factories.md
job-market/            how the numbers are made
  README.md            sources, method, reproduction
  coverage.md          what the sample cannot say
  schema.md            extraction fields
  historical/          archive scripts (research-dump data/historical/scripts)
  extract/             jobs-v3 prompt and field checks, when added
  analysis/            per-analysis scripts (monthly series, mix checks)
data/
  live/                unchanged: Built In collector and crawl-date snapshots
  historical/raw/      12,584 rows
  historical/clean/    12,522 rows, plus the frozen 11,292-row release input
  processed/           existing: pinned jobs-v2 pipeline and releases
    release/jobs-v2-builtin-live-2026-11/      existing live release
    release/jobs-v2-historical-2026-11/        the 11,292-row extraction, dedup audit, P1-P3 report
    release/jobs-v2-historical-monthly-2026-12/  the first new analysis
```

Data is laid out by stage (raw, clean, processed releases), with origin as a column. Each release keeps its tables, aggregates and `REPORT.md` together, as the live release already does. The old `data_raw/{scrape-date}/*.yaml` layout cannot hold archive rows, which have a publication date and no scrape date.

## Migration

1. Move `role/README.md` to `trends/README.md`, `role/02-trends.md` to `trends/01-ai-tools-over-time.md`, and split `role/01-skills.md` into `trends/02-roles.md` and `trends/03-tools-and-skills.md`. Fix the links in `README.md` and `job-market/README.md`.
2. Delete `job-market/_internal/`, `job-market/data_raw/`, `job-market/data_structured/` and the five placeholder sections. Re-add a section when it has content.
3. Import the historical rows from research-dump at the pinned commit into `data/historical/`, and materialize the historical extraction as a release under `data/processed/release/` with the existing `pipeline.py` checks. Keep fetching the extraction code through `data/processed/scripts/pinned.py` rather than copying it, so `job-market/extract/` and `job-market/analysis/` hold only code written for this guide. Leave `ANALYSIS.md` there: it is written as course marketing. Leave `data/hn-hiring/` there too until a page uses it, and never pool it with the extraction (it is regex-only).
4. Split `job-market/README.md`: method stays, limits move to `coverage.md`, fields to `schema.md`.
5. Do not move `data/live/` now. The systemd unit, CI working directory, the pinned extraction inputs and the README links all use those paths, and the crawl source has an approval rule. Moving the collector to `job-market/collect/` is a later mechanical change.

Tradeoffs: keeping `data/live/` leaves code under `data/` for now. Importing data makes the repo heavier (about 50 MB of gzip plus the existing 69 MB of YAML) but removes the dependency on a pinned external commit for every number on the page.

## First analysis: monthly series from the archive

Question: in which months did the share of software engineering postings mentioning AI development tools rise, from June 2025 to October 2026?

The published comparison uses three unequal windows, skips summer, and its last window is mostly live-crawl rows (only 198 archive vacancies). The archive alone gives one method across 17 months.

A quick tally I ran on the pinned 11,292-row extraction (successful extractions, by posted month, repost audit not applied, so indicative only):

| Posted month | Postings | AI dev tools |
|---|---|---|
| June 2025 | 530 | 12.6% |
| November 2025 | 1,049 | 16.1% |
| February 2026 | 585 | 18.5% |
| May 2026 | 728 | 30.8% |
| October 2026 | 199 | 41.7% |

Specification:

- Unit: one vacancy at its earliest posted date, using the dedup audit. Drop rows with no date and rows posted before June 2025.
- Input: extract the 1,230 clean rows the frozen input lacks first. The frozen set has 3 rows for July 2026 and about 260 each for August and September, exactly where the backfill added data. At pilot rates this costs under $1. Keep the 11,292-row release as release 1 and check that its numbers still reproduce.
- Headline series: Built In only. Greenhouse and Ashby rows in the frozen set have posted dates only in June to November 2025, so an all-source line changes its source mix mid-series. Show all sources as a sensitivity check.
- Mix checks: a fixed title-group by region weighting, and a company panel (employers posting in both halves of the period). Also report the share of companies, since one template repeats across a company's postings.
- Cuts: six title groups by quarter (frontend and software developer are too small monthly), US versus non-US only.
- Live crawl: plot as separate points. The November 14 crawl is a stock of open postings; later crawls are increments, which are closer to a flow. Start the live series at the first full increment.
- Label check before publishing: hand-label about 200 `developer_tool` positives and 200 negatives, stratified by period. In a 22-string sample of evidence I read, several looked like product work (RAG, NLP, a ServiceNow virtual agent). The published manual check covered 20 rows. If precision differs by period, the trend is biased.

## Future questions and extraction fields

Add these as `jobs-v3`, leaving `jobs-v2` fields unchanged so the series stays comparable. Each field carries an evidence quote and fixed values, and gets a hand-labelled check before use.

| Question | Field | Values |
|---|---|---|
| Is AI tool use required or nice to have? | `ai_dev.strength` | required, preferred, mentioned, team_practice |
| What work is it for? | `ai_dev.activities` | write_code, review, test, debug, docs, plan, ops, build_tooling, govern |
| Assistants or delegated agents? | `ai_dev.mode` | assistant, agent, multi_agent, unspecified |
| Do postings ask for verification and accountability? | `ai_dev.accountability` | true, false |
| Does AI appear in the interview process? | `interview_ai` | allowed, required, prohibited, not_mentioned |
| Does the employer build developer AI itself? | `employer_builds_dev_ai` | true, false |

Tool names also need a deterministic alias map (`claude_code`, `cursor`, `copilot`, `codex`, `windsurf`, `devin`). A seventh question needs no new field: whether junior and intern postings shrink and whether they mention the tools, from `seniority_title` and `experience`.

## Separating the two evidence types

- `trends/` pages cite only posting counts. Wording is "postings mention", never "engineers use".
- `practice/` pages open with one line stating the evidence: my own workflow with dates, or Hugo's survey with its group sizes (34 and 39; the full sample size is not published). No percentages from one person's workflow.
- A measurable first-person source that fits `practice/`: agent-authored commit share and review-loop counts from Alexey's own repositories.
- The closest posting text gets to practice is an employer describing its own team ("most of our code is now drafted by AI agents"). That is the `team_practice` value, and it stays in `trends/`.

## Coverage limits for `job-market/coverage.md`

- Source mix of the 12,584 raw rows: Built In 9,127 (72.5%), Greenhouse 3,186 (25.3%), Ashby 271 (2.2%). US 6,974 (55.4%).
- The archive holds pages crawlers happened to capture. Counts do not measure demand.
- Greenhouse and Ashby come from sampled panels; 1,922 clean rows from one November 2025 crawl have no capture timestamp.
- Thin posted months in raw: July 2026 446, September 328, October 199. 51 rows have no posted date; 227 were posted more than a year before capture.
- Live: Built In only, six titles, Berlin, London and New York, with New York at 74.3% of city-attributed vacancies.
- Title groups come from a regex and include 226 QA titles, 193 interns and 59 non-software managers.
- Extraction: 86 of 11,292 rows failed validation (0.8%). Evidence checks confirm the quote exists, not that the label is right.
- A posting that does not mention AI says nothing about whether the team uses it.
