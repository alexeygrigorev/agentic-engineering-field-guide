"""Fetch the pinned jobs-v2 extraction code and release from research-dump, verify, import.

The extraction, validation and dedup logic is not copied into this repository. It is
fetched unmodified from alexeygrigorev/research-dump at the commit in `pinned.json`,
checked against the recorded sha256 values and imported from `.pinned/<commit>/`.

Sources, in order:

1. `RESEARCH_DUMP_GIT=/path/to/research-dump` - a local clone (`git show <commit>:<path>`)
2. `https://raw.githubusercontent.com/<repo>/<commit>/<path>` - the public repository
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((HERE / 'pinned.json').read_text())
COMMIT = MANIFEST['commit']
CACHE = HERE / '.pinned' / COMMIT
PREFIX = 'agentic-engineering-field-guide'


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def _download(path):
    local = os.environ.get('RESEARCH_DUMP_GIT')
    if local:
        return subprocess.run(['git', '-C', local, 'show', f'{COMMIT}:{path}'],
                              check=True, capture_output=True).stdout
    url = f"https://raw.githubusercontent.com/{MANIFEST['repo']}/{COMMIT}/{path}"
    resp = requests.get(url, timeout=120)
    resp.raise_for_status()
    return resp.content


def fetch():
    """Ensure every pinned file is present and matches its sha256. Returns the cache root."""
    for path, expected in MANIFEST['files'].items():
        dest = CACHE / path
        if dest.exists() and sha256(dest.read_bytes()) == expected:
            continue
        data = _download(path)
        actual = sha256(data)
        if actual != expected:
            raise SystemExit(f'pinned file {path}: sha256 {actual} != {expected}')
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return CACHE


def path(rel):
    """Absolute path of a pinned file, relative to the agentic-engineering-field-guide folder."""
    return fetch() / PREFIX / rel


class Pinned:
    """The unmodified pinned modules: extract_jobs, report_jobs and check_extraction."""

    def __init__(self):
        root = fetch() / PREFIX
        for p in [root / 'scripts', root / 'data/historical/scripts']:
            if str(p) not in sys.path:
                sys.path.insert(0, str(p))
        import extract_jobs
        import report_jobs
        import check_extraction
        self.extract_jobs = extract_jobs
        self.report_jobs = report_jobs
        self.check_extraction = check_extraction
        self.root = root
        self.schema = json.loads((root / 'data/historical/extracted/schema.json').read_text())


_LOADED = None


def load():
    global _LOADED
    if _LOADED is None:
        _LOADED = Pinned()
    return _LOADED


if __name__ == '__main__':
    print(fetch())
