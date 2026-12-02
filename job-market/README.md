# Software Engineering Job Market Data

I analyzed 18,386 input rows from job archives and live Built In snapshots. After linking reposts, the data contains 17,625 distinct vacancies. This is the source for the [skills analysis](../role/01-skills.md) and [job market trends](../role/02-trends.md). [Analysis release](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/ANALYSIS.md)

## Analysis Inputs

I combined archival data with two live Built In crawls.

- Historical input. I used 11,292 cleaned rows frozen for the November 15 extraction. The postings come from archived Built In, Greenhouse, and Ashby pages. [Historical input and checks](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/data/historical/QUALITY_REPORT.md)
- Live input. I used 7,094 rows from the November 14 and November 25 Built In crawls. The crawl searched for six software development titles in Berlin, London, and New York. [Release inputs](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/reports/input-manifest.json)

A later archive backfill brought the raw historical dataset to 12,584 vacancies. The published analysis uses the frozen 11,292-row input above. [Backfill merge](https://github.com/alexeygrigorev/research-dump/pull/20) · [Raw archive counts](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/data/historical/raw/summary.json)

## Live Built In Snapshots

The November 13 pilot sampled 15 locations. For the two later Built In crawls, I fetched all available result pages across the three cities and removed jobs already in the live collection. These counts come from the dated deduplicated CSV files. [Collector change](https://github.com/alexeygrigorev/agentic-engineering-field-guide/pull/2)

- [November 13, 2026](../data/live/data/scrapes/2026-11-13/all_jobs_dedup.csv). The 15-location pilot added 1,341 postings.
- [November 14, 2026](../data/live/data/scrapes/2026-11-14/all_jobs_dedup.csv). The three-city crawl added 6,215 postings.
- [November 25, 2026](../data/live/data/scrapes/2026-11-25/all_jobs_dedup.csv). The three-city crawl added 879 postings. Berlin contributed 68, London 209 and New York 602.

As of November 25, the live collection contains 8,435 retained listings, including the pilot. [November 25 cumulative CSV](https://github.com/alexeygrigorev/agentic-engineering-field-guide/blob/79ec4c08d849cfd9320dbb5438b74bcf223f7353/data/live/data/all_jobs_dedup.csv)

## Skill and AI Mention Counts

I used GLM-5.3-Flash with the `jobs-v2` schema to extract explicit mentions from cleaned job descriptions. Each extracted claim had to cite matching text from the description. Unavailable descriptions and failed validations stay in the extraction records. Shares use successful extractions as the denominator. The developer-tool field tracks AI used for software development, alongside a broader field for AI mentioned anywhere in the job. [Extraction schema](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/data/historical/extracted/SCHEMA.md) · [Quality checks](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/reports/PILOT_QA.md)

For the trend analysis, I linked reposts when they shared a job ID or normalized URL. I also linked them when their company, title and location matched. The resulting 17,625 vacancies had 48 entries without a usable publication date, which are excluded from publication-period counts. I assign each vacancy its earliest valid publication date and use that date to place it in a comparison period. [Deduplication and time windows](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/reports/TRENDS.md)

The sample reflects the archive pages that were available and the vacancies Built In showed on collection days. The three cities in the live crawls account for a large share of the autumn sample. The cohorts also cover different lengths of time. Take the sample size into account when comparing titles or periods. [Methodology and source sensitivity](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/reports/TRENDS.md)

## Greenhouse Collection From December 2026

The monthly collector now uses the Greenhouse Job Board API. It searches twelve employer boards for jobs in Berlin, London and New York. I track those postings as a separate series because the source and employer coverage changed. The analysis above uses the November Built In extractions. [Source change](../data/live/SOURCE_CHANGE.md)

## Run the Live Collector

From the repository root, run the collector for the current date.

```bash
cd data/live
./run_monthly.sh
```

Pass `--date YYYY-MM-DD` if you need to label the collection with an explicit date. The [monthly timer](../data/live/systemd/agentic-jobs-monthly.timer) runs on the 25th.
