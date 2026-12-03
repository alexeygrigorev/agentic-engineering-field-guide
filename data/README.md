# Data Inventory

## Historical Postings

The historical dataset contains job ads recovered from archived pages. I use Common Crawl and the Wayback Machine to recover pages from the sites that published the original ads.

The latest raw archive contains 12,584 postings.

- Common Crawl. Built In (8,365), Greenhouse (3,186), and Ashby (271).
- Wayback Machine. Built In (762).

The latest backfill has 12,575 records with at least 200 characters of description text. Browse the original [historical raw archive](https://github.com/alexeygrigorev/research-dump/tree/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/data/historical/raw) or check the [source counts and dates](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/data/historical/raw/summary.json).

The [clean archive](historical/clean/vacancies.jsonl.gz) has 12,522 records after cleaning and deduplication. The first trend analysis uses the [frozen 11,292-row clean archive](historical/baseline/jobs-v2-vacancies.jsonl.gz) and its validated Jobs v2 extraction. I identify the exact input version so readers can see which records the published numbers cover. [Hiring trends from the archives](../trends/01-ai-tools-over-time.md)

## Live Built In Postings

The [dated live snapshots](live/data/scrapes/) contain only Built In postings. The initial pilot covered 15 locations. The subsequent monthly collector searches six software engineering title groups in Berlin, London, and New York. Folder names are crawl dates. The original publication date, when available, is what places a vacancy in a hiring trend period. [Live snapshot counts](../job-market/README.md#live-built-in-snapshots)

## Processed Records

The analysis uses structured extractions from job descriptions, including AI used to develop software, AI work in the product, and other explicitly mentioned skills. Each extracted claim is tied to text in the source description. See the [processed trend inputs](processed/release/jobs-v2-trend-inputs/) for historical and live extraction records. The [processing pipeline](processed/) shows how to process new snapshots.
