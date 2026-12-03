# Recount the Hiring Trends

[Monthly archive counts](archived-ai-mentions-by-month.csv) use the November Jobs v2 release and the repost audit. The historical extraction was generated from the [frozen clean archive](../data/historical/baseline/jobs-v2-vacancies.jsonl.gz). The script joins on dataset and vacancy ID. It uses each canonical vacancy's earliest valid publication date, then counts explicit mentions in successful extractions.

The [trend inputs](../data/processed/release/jobs-v2-trend-inputs/) are included in this repository. Run from the repository root with Python 3.

```bash
inputs=data/processed/release/jobs-v2-trend-inputs
python analysis/recount_mentions.py "$inputs/historical.jsonl.gz" "$inputs/live.jsonl.gz" "$inputs/dedup-audit.jsonl.gz" \
  --archive-monthly-csv analysis/archived-ai-mentions-by-month.csv
```

The script also prints JSON with the counts for the three publication windows and the matched November Built In comparison. See the [hiring trends](../trends/01-ai-tools-over-time.md) for the comparison and its limits.
