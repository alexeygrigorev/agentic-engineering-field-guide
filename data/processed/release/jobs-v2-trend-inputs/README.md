# Jobs v2 Trend Inputs

These files contain the structured records behind the hiring trends. They correspond to the [frozen clean archive](../../../historical/baseline/jobs-v2-vacancies.jsonl.gz) and the November 14 and 25 [Built In snapshots](../../../live/data/scrapes/).

- `historical.jsonl.gz` has 11,292 archive extraction records, including failed extractions.
- `live.jsonl.gz` has 7,094 live extraction records.
- `dedup-audit.jsonl.gz` records which rows link to the same vacancy and their earliest publication dates.

The [manifest](manifest.json) records the source commit, file hashes, and row counts. The extraction copies omit API request identifiers and request-attempt metadata. The extraction labels and their evidence text are unchanged. See [analysis reproduction](../../../../analysis/) for the commands.
