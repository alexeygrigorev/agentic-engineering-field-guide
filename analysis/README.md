# Recount the Hiring Trends

[Monthly archive counts](archived-ai-mentions-by-month.csv) use the November Jobs v2 release and the repost audit. The historical extraction was generated from the [frozen clean archive](../data/historical/baseline/jobs-v2-vacancies.jsonl.gz). The script joins on dataset and vacancy ID. It uses each canonical vacancy's earliest valid publication date, then counts explicit mentions in successful extractions.

Download the [historical extraction](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/data/historical/extracted/vacancies.jsonl.gz), [live extraction](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/data/live/extracted/vacancies.jsonl.gz), and [deduplication audit](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/reports/dedup-audit.jsonl.gz) from the pinned release. Run from the repository root with Python 3.

```bash
python analysis/recount_mentions.py historical.jsonl.gz live.jsonl.gz dedup-audit.jsonl.gz   --archive-monthly-csv analysis/archived-ai-mentions-by-month.csv
```

The script also prints JSON with the counts for the three publication windows and the matched November Built In comparison. See the [hiring trends](../trends/01-ai-tools-over-time.md) for the comparison and its limits.
