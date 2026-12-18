#!/usr/bin/env python3
"""CI guard: the guide's instruction docs never bring up a robots.txt or Terms of Use check.

Alexey (2026-12-17): "we don't check robots". The wording stopped the Built In collection in the
AI guide; this check refuses it here.
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RULE_DOC = "AGENTS.md"
RULE = "we don't check robots"

# Sentences that stopped or could stop the Built In collection before the rule.
REMOVED = (
    "Built In's `robots.txt` disallows the `/jobs*?search=` pattern and its Community Terms of Use prohibit automated access.",
    "if the documented source refuses collection, stop and provide the exact evidence",
    "Check `robots.txt` before scraping.",
    "Confirm the site's Terms of Service allow automated collection.",
)

# A line that brings up a source's robots.txt, robots in the crawl sense, ToS or Terms of Use.
# A neutral sentence about them was read as a preflight that stops the collection, so any mention counts.
# The line carrying RULE is the rule itself and is skipped.
STOP_WORDING = (
    r"robots?\.txt",
    r"\brobots?\b.{0,80}(scrap|crawl|fetch|collect|access|spider|http)",
    r"(scrap|crawl|fetch|collect|access|spider|http).{0,80}\brobots?\b",
    r"\btos\b",
    r"terms? of (use|service)",
    r"robots?\W{0,12}(and|or|/)\W{0,6}(tos|terms)",
    r"robots.{0,60}(disallow|refus|prohibit|forbid|restrict|not permitted|suspend|circumvent)",
    r"(disallow|refus|prohibit|forbid|restrict|circumvent).{0,60}robots",
    r"permitted fetch",
    r"refuses collection",
)


def instruction_docs():
    """Every tracked agent file, command, design or source note, technical note and data or analysis README."""
    listed = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True, check=True)
    return tuple(
        name for name in listed.stdout.splitlines()
        if name in ("AGENTS.md", "CLAUDE.md", "README.md", "DESIGN.md")
        or (name.startswith(".claude/") and name.endswith(".md"))
        or name.endswith(("/AGENTS.md", "/CLAUDE.md", "/DESIGN.md", "/SOURCE_CHANGE.md"))
        or (name.startswith(("data/", "analysis/", "job-market/")) and name.endswith("README.md"))
        or ("/_internal/" in f"/{name}" and name.endswith(".md"))
    )


def stop_lines(text):
    kept = (line for line in text.splitlines() if RULE not in line)
    return [line for line in kept if any(re.search(pattern, line, re.I) for pattern in STOP_WORDING)]


assert RULE in (ROOT / RULE_DOC).read_text(encoding="utf-8"), f"{RULE_DOC} lost the rule"
for sentence in REMOVED:
    assert stop_lines(sentence) == [sentence], f"the check no longer recognizes: {sentence}"
docs = instruction_docs()
assert docs, "no instruction docs found; run from a git checkout"
for name in docs:
    text = (ROOT / name).read_text(encoding="utf-8")
    flagged = stop_lines(text)
    assert flagged == [], f"{name} brings up a robots.txt or Terms of Use check: {flagged[0]}"
print(f"docs ok ({len(docs)} instruction docs)")
