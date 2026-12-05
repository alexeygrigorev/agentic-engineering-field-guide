#!/usr/bin/env python3
"""CI guard: live config is 3 cities x 6 roles, all pages, no sampling, run by the shared collector."""
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from field_guide_core import cli, configure, listings  # noqa: E402
from guide_config import CONFIG  # noqa: E402

configure(CONFIG)
assert sorted(CONFIG.cities) == ["berlin", "london", "newyork"], CONFIG.cities
assert sorted(CONFIG.roles) == sorted([
    "Software Engineer", "Backend", "Frontend", "Full Stack", "Software Developer", "Engineering Manager",
]), CONFIG.roles
assert CONFIG.default_sample_per_city == 0 and CONFIG.default_pages_per_role == 0
# Every entry point must dispatch to the shared implementation.
for script, command in {
    "scrape_builtin_requests": "scrape", "clean_dedup": "dedup", "download_all_html": "download",
    "extract_from_html": "extract", "run_monthly": "monthly",
}.items():
    text = (Path(__file__).resolve().parent / f"{script}.py").read_text()
    assert f'cli.run(CONFIG, "{command}")' in text, script
    assert cli.COMMANDS[command].__module__.startswith("field_guide_core."), command
html = '<a href="?page=2">2</a><a href="?page=3">3</a>'
assert listings.extract_max_page(html) == 3
with patch.object(listings, "fetch_page", side_effect=RuntimeError("upstream rate limited")) as fetch:
    try:
        listings.scrape_city("berlin", CONFIG.cities["berlin"], CONFIG.roles, "2026-01-01", 0, 0, set(), 0, 1)
    except RuntimeError as error:
        assert str(error) == "upstream rate limited"
        assert fetch.call_count <= 2
    else:
        raise AssertionError("A failed role became a successful partial crawl")
print("config ok")
