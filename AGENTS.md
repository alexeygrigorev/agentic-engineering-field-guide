# Agentic Engineering Field Guide

@STYLING.md

- Work from the current `origin/main`. Run the relevant checks and push verified changes directly to `main` using a normal fast-forward push.
- The monthly jobs crawl uses Built In. Keep the existing collection scope and get Alexey's approval before changing the source. No `robots.txt` or Terms of Use check comes before the collection or stops it (Alexey, 2026-12-17: «we don't check robots»); `data/live/scripts/check_docs.py` refuses the opposite wording.
- Scrape output that is not for git goes only to gitignored folders (Alexey, 2026-12-19: «untracked files shouldn't be pushed … use only gitignored folders»): the job pages in `data/live/jobs/raw/`, the failed queue in `data/live/jobs/queue/`, `data/processed/work/`, `data/processed/.pinned/` and `.local/`. Stage named paths, as `data/live/scheduled_run.sh` does, never `git add -A` or `git add .`. When a step writes a new folder, add it to the nearest `.gitignore` and to `NOT_FOR_GIT` in `data/live/scripts/check_output_ignored.py` first; CI fails on an unignored output folder and on a tracked output file.
- This guide studies how software engineering practice changes over time. Ground the distinction between AI engineering and agentic engineering in Alexey's published articles. Keep archive-based trends, live Built In snapshots, and firsthand workflow evidence distinguishable.
