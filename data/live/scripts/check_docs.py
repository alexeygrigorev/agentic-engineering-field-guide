#!/usr/bin/env python3
"""CI guard: the guide's instruction docs never ask for a robots.txt or Terms of Use check.

Alexey (2026-12-17): "we don't check robots". The wording stopped the Built In collection in the
AI guide; this check refuses it here.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DOCS = (
    "AGENTS.md",
    "README.md",
    "DESIGN.md",
    "data/README.md",
    "data/live/SOURCE_CHANGE.md",
    "job-market/README.md",
)
RULE = "we don't check robots"

# A line that treats a source's robots.txt or Terms of Use as a reason to check, stop or ask.
# The line carrying RULE is the rule itself and is skipped.
STOP_WORDING = (
    r"robots?\W{0,12}(and|or|/)\W{0,6}(tos|terms)",
    r"robots.{0,60}(disallow|refus|prohibit|forbid|restrict|not permitted|suspend|circumvent)",
    r"(disallow|refus|prohibit|forbid|restrict|circumvent).{0,60}robots",
    r"terms of use\W{0,80}(restrict|prohibit|forbid)\w*\W{0,60}(automated|scrap|crawl|collect|access)",
    r"permitted fetch",
    r"refuses collection",
)

assert RULE in (ROOT / "AGENTS.md").read_text(encoding="utf-8"), "AGENTS.md lost the rule"
for name in DOCS:
    text = (ROOT / name).read_text(encoding="utf-8")
    flagged = [
        line for line in text.splitlines()
        if RULE not in line and any(re.search(pattern, line, re.I) for pattern in STOP_WORDING)
    ]
    assert flagged == [], f"{name} asks for a robots.txt or Terms of Use check: {flagged[0]}"
print("docs ok")
