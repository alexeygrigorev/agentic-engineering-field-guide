#!/usr/bin/env python3
"""CI guard: scrape output that is not for git lives only in gitignored folders.

An `git add -A` in the AI guide pushed 3,210 raw job pages and eval batches on 2026-12-18:
its `.gitignore` rule `jobs/raw` was anchored at the repository root and did not match the
real folder, so every new page showed as untracked. Alexey (2026-12-19): «untracked files
shouldn't be pushed … use only gitignored folders». This check keeps the output folders here
ignored and empty in git.
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RULE_DOC = ROOT / "AGENTS.md"
RULE = "gitignored folders"

# Folders the pipeline writes to and git never takes, each with a file a run creates there.
# A new output folder is added here first: the check then fails until a `.gitignore` covers it.
NOT_FOR_GIT = (
    ("data/live/jobs/raw", "2026-12-25/1234567_Company_Title.html"),
    ("data/live/jobs/queue", "failed_urls.txt"),
    ("data/processed/work", "normalize/2026-12-25/inputs.jsonl"),
    ("data/processed/.pinned", "jobs-v2/README.md"),
    (".local", "hub2-prompts/session.txt"),
    (".tmp", "scratch.txt"),
)


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)


unignored = [
    f"{folder}/" for folder, name in NOT_FOR_GIT
    if git("check-ignore", "-q", f"{folder}/{name}").returncode != 0
]
assert not unignored, f"add these output folders to .gitignore: {unignored}"

listed = git("ls-files", "-z")
assert listed.returncode == 0, listed.stderr
folders = tuple(f"{folder}/" for folder, _ in NOT_FOR_GIT)
tracked = [name for name in listed.stdout.split("\0") if name.startswith(folders)]
assert not tracked, f"scrape output is tracked; take it out of the commit: {tracked[:5]}"

assert RULE in RULE_DOC.read_text(encoding="utf-8"), f"{RULE_DOC.name} lost the rule"
print("output folders ok")
