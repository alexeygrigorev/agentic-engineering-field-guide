#!/usr/bin/env bash
# Manual monthly entrypoint (permitted source).
# Previously invoked run_monthly.py (Built In scraper, now blocked - see
# scrape_builtin_requests.py guard). Now invokes the Greenhouse ATS runner.
set -euo pipefail
cd "$(dirname "$0")"
exec uv run python scripts/run_monthly_ats.py "$@"
