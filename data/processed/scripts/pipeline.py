#!/usr/bin/env python3
"""Raw Built In snapshot -> normalized input -> jobs-v2 extraction -> validation -> tables.

Extraction, grounding validation, normalization guards and repost dedup are the
unmodified pinned research-dump code (see `pinned.py`). This file only wires the
pinned functions to the local `data/live/` layout and flattens their output.

Subcommands:

- `normalize --snapshot D` - build pinned-format input rows from local raw files (offline)
- `extract --snapshot D` - run the pinned GLM-5.3-Flash extractor (needs the existing Z.ai key)
- `validate --snapshot D` - schema, status, ok-rate and evidence re-grounding checks (offline)
- `report --snapshot D` - flatten, dedup and aggregate (offline)
- `run --snapshot D` - all four steps
- `historical-backfill` - extract the cleaned July-September 2026 archive backfill (needs the Z.ai key)
- `materialize` - rebuild every committed release from its pinned or committed extraction (offline)
- `check` - CI: pinned regressions + rebuild every release and compare byte for byte
"""
import argparse
import collections as C
import copy
import csv
import gzip
import hashlib
import io
import json
import os
import shutil
import statistics
import sys
import tempfile
from pathlib import Path

import pinned

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
LIVE = REPO / 'data/live'
WORK = HERE / 'work'
RELEASES = HERE / 'release'
MIN_OK_RATE = 0.99
DEFAULT_CACHE = os.environ.get('JOBS_EXTRACTOR_CACHE', str(Path.home() / 'tmp/jobs-extractor-cache'))
SKILL_MIN_N = 10
AI_MIN_N = 3
SAMPLE_OK, SAMPLE_ERROR = 18, 2


def need(cond, msg):
    if not cond:
        raise SystemExit('check failed: ' + msg)


# Deterministic writers: gzip mtime=0, sorted rows, "\n" line endings.

def gz_bytes(text):
    buf = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=buf, mtime=0) as g:
        g.write(text.encode())
    return buf.getvalue()


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gz_bytes(text) if path.suffix == '.gz' else text.encode())


def write_csv(path, fields, rows):
    s = io.StringIO()
    w = csv.DictWriter(s, fields, lineterminator='\n', extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
    write_text(path, s.getvalue())


def write_json(path, obj):
    write_text(path, json.dumps(obj, indent=2, ensure_ascii=False) + '\n')


def read_jsonl_gz(path):
    with gzip.open(path, 'rt') as f:
        return [json.loads(x) for x in f]


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pct(n, d):
    return round(100 * n / d, 2) if d else 0.0


# Step 1: normalize

def normalize(snapshot):
    """Pinned `extract_jobs.inputs` on one local snapshot, with the historical input disabled."""
    ej = pinned.load().extract_jobs
    raw_dir = LIVE / 'data_raw' / snapshot
    listing = LIVE / 'data/scrapes' / snapshot / 'all_jobs_dedup.csv'
    need(listing.exists(), f'no listing CSV for {snapshot}: {listing}')
    need(raw_dir.exists(), f'no detail YAML folder for {snapshot}: {raw_dir}')
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / 'data/historical/clean').mkdir(parents=True)
        with gzip.open(root / 'data/historical/clean/vacancies.jsonl.gz', 'wt'):
            pass
        saved = ej.ROOT
        ej.ROOT = root
        try:
            rows = ej.inputs(REPO, snapshots=(snapshot,))
        finally:
            ej.ROOT = saved
    details = sorted(raw_dir.glob('*.yaml'))
    detail_manifest = ''.join(f'{p.name}\t{sha256_file(p)}\n' for p in details)
    manifest = {
        'snapshot_date': snapshot,
        'listing_csv': str(listing.relative_to(REPO)),
        'listing_rows': len(rows),
        'detail_files': len(details),
        'missing_descriptions': sum(not r['extraction_text'] for r in rows),
        'unique_texts': len({r['text_hash'] for r in rows if r['extraction_text']}),
        'listing_csv_sha256': sha256_file(listing),
        'detail_manifest_sha256': hashlib.sha256(detail_manifest.encode()).hexdigest(),
        'detail_manifest_definition': 'sha256 of sorted "<yaml file name>\\t<sha256>\\n" lines',
    }
    return rows, manifest


def cmd_normalize(a):
    rows, manifest = normalize(a.snapshot)
    out = WORK / a.snapshot
    write_text(out / 'normalized.jsonl.gz', ''.join(json.dumps(r, ensure_ascii=False, default=str) + '\n' for r in rows))
    write_json(out / 'input-manifest.json', manifest)
    print(json.dumps(manifest, indent=2))


# Step 2: extract (the only step that calls the model)

def cmd_extract(a):
    p = pinned.load()
    ej = p.extract_jobs
    rows, manifest = normalize(a.snapshot)
    if a.limit:
        keep = []
        for r in sorted(rows, key=lambda r: r['vacancy_id']):
            if r['extraction_text'] and r['text_hash'] not in keep:
                keep.append(r['text_hash'])
            if len(keep) == a.limit:
                break
        rows = [r for r in rows if r['text_hash'] in set(keep)]
    out = WORK / a.snapshot
    root = out / 'pinned-root'
    for d in ['data/historical/clean', 'data/historical/extracted', 'data/live/extracted', 'reports']:
        (root / d).mkdir(parents=True, exist_ok=True)
    with gzip.open(root / 'data/historical/clean/vacancies.jsonl.gz', 'wt'):
        pass
    # Run the pinned main() unchanged; only its output root and input rows are redirected.
    ej.ROOT = root
    ej.inputs = lambda live, snapshots=None: copy.deepcopy(rows)
    code = 1
    for attempt in range(1, a.attempts + 1):
        sys.argv = ['extract_jobs.py', '--live-input', str(REPO), '--cache', a.cache, '--workers', str(a.workers)]
        try:
            ej.main()
            code = 0
        except SystemExit as e:
            code = e.code or 0
        if code == 0:
            break
        print(json.dumps({'attempt': attempt, 'status': 'some hashes failed; cached successes are reused'}), flush=True)
    shutil.copy(root / 'data/live/extracted/vacancies.jsonl.gz', out / 'extracted.jsonl.gz')
    summary = json.loads((root / 'reports/run-summary.json').read_text())
    summary.update(snapshot_date=a.snapshot, limit=a.limit or None, attempts=attempt,
                   finished_with_failed_hashes=code != 0, input=manifest)
    write_json(out / 'run-summary.json', summary)
    write_json(out / 'input-manifest.json', manifest)
    print(json.dumps({k: summary[k] for k in ['rows', 'selected', 'ok', 'failed', 'attempts']}))


# Step 3: validate

def check_rows(rows, texts=None, dataset='live'):
    """Row invariants of pinned check_extraction.main (its fixed 11,292/7,094 counts and pilot
    files are release-specific and dropped) plus evidence re-grounding against local text."""
    from jsonschema import Draft202012Validator
    p = pinned.load()
    ej = p.extract_jobs
    schema = Draft202012Validator(p.schema)
    fields = {'role', 'seniority', 'skills', 'ai_mentions', 'experience', 'workplace', 'salary', 'language'}
    need(len({r['vacancy_id'] for r in rows}) == len(rows), 'duplicate vacancy_id rows')
    status = C.Counter()
    reasons = C.Counter()
    regrounded = 0
    for x in rows:
        need(x['dataset'] == dataset, f'dataset must be {dataset}')
        need(x['status'] in ['ok', 'missing_description', 'error'], f"status {x['status']}")
        need(set(x['tags']) == {'qa_sdet', 'intern', 'staff', 'non_english'}, 'tags')
        status[x['status']] += 1
        if x['status'] == 'ok':
            schema.validate(x['extracted'])
            need(x['model'] == ej.MODEL and x['prompt_version'] == ej.VERSION, 'model/prompt version')
            need(x['request_id'] and x['usage_attempts'], 'request id and usage')
            need(set(x['extracted']) == fields, 'extracted fields')
            if texts is not None:
                text = texts[x['vacancy_id']]
                need(ej.digest(text) == x['text_hash'], f"text_hash mismatch for {x['vacancy_id']}")
                try:
                    ej.validate(copy.deepcopy(x['extracted']), text)
                except ValueError as e:
                    raise SystemExit(f"evidence not grounded for {x['vacancy_id']}: {e}")
                regrounded += 1
        elif x['status'] == 'error':
            need(x.get('error'), 'error row must record reason')
            reasons[x['error'].split(':')[0] + ': ' + x['error'].split(': ', 1)[-1][:60]] += 1
    attempted = status['ok'] + status['error']
    ok_rate = status['ok'] / attempted if attempted else 0
    need(ok_rate >= MIN_OK_RATE, f'ok rate {ok_rate:.4f} < {MIN_OK_RATE}')
    return {'rows': len(rows), 'status': dict(sorted(status.items())), 'ok_rate_excluding_missing': round(ok_rate, 4),
            'min_ok_rate': MIN_OK_RATE, 'error_reasons': dict(reasons.most_common()),
            'evidence_regrounded_rows': regrounded,
            'evidence_regrounding': 'pinned extract_jobs.validate re-run on every ok row against the '
            + ('text normalized from local raw files' if dataset == 'live' else 'text normalized from the pinned cleaned archive file')
            if texts is not None else 'not run (no local text)'}


def texts_for(snapshots):
    texts = {}
    manifests = {}
    for snap in snapshots:
        rows, manifest = normalize(snap)
        manifests[snap] = manifest
        for r in rows:
            texts[r['vacancy_id']] = r['extraction_text']
    return texts, manifests


def cmd_validate(a):
    out = WORK / a.snapshot
    rows = read_jsonl_gz(out / 'extracted.jsonl.gz')
    p = pinned.load()
    p.check_extraction.fixtures()
    texts, _ = texts_for([a.snapshot])
    result = check_rows(rows, texts)
    result['pinned_regressions'] = 'check_extraction.fixtures passed'
    write_json(out / 'validation.json', result)
    print(json.dumps(result, indent=2))


# Step 4: flatten, dedup, aggregate

VACANCY_FIELDS = [
    'vacancy_id', 'source', 'job_id', 'snapshot_date', 'posted_date', 'original_posted_date', 'canonical_id',
    'canonical_snapshot', 'is_repost', 'title', 'company', 'locations', 'region', 'regions_all', 'remote',
    'employment_type', 'url', 'title_role', 'seniority_title', 'tag_qa_sdet', 'tag_intern', 'tag_staff',
    'tag_non_english', 'description_chars', 'extraction_chars', 'text_hash', 'status', 'error', 'model',
    'prompt_version', 'normalizer_version', 'normalization_notes', 'role', 'seniority', 'language',
    'experience_min_years', 'experience_max_years', 'experience_evidence', 'workplace_mode', 'workplace_evidence',
    'salary_min', 'salary_max', 'salary_currency', 'salary_period', 'salary_evidence', 'skills_n',
    'skills_required_n', 'skills_preferred_n', 'skills_mentioned_n', 'ai_mentions_n', 'ai_any',
    'ai_developer_tool', 'ai_product_work', 'ai_general',
]
DIMENSIONS = ['region', 'posted_month', 'title_role', 'extracted_role', 'seniority', 'workplace']
# Historical archive rows have no snapshot date. They keep their archive provenance instead.
ARCHIVE_FIELDS = ['dataset', 'archive', 'crawl', 'archive_month', 'month_basis', 'first_seen', 'last_seen', 'n_captures']
HISTORICAL_FIELDS = [f for f in VACANCY_FIELDS if f not in ('snapshot_date', 'canonical_snapshot')]
HISTORICAL_FIELDS[1:1] = ARCHIVE_FIELDS
HISTORICAL_FIELDS.insert(HISTORICAL_FIELDS.index('canonical_id') + 1, 'canonical_dataset')
HISTORICAL_DIMENSIONS = ['source', 'archive_month'] + DIMENSIONS
ANALYSIS_DIMENSIONS = ['dataset', 'source'] + DIMENSIONS


def jdump(v):
    return json.dumps(v, ensure_ascii=False)


def flat(r, audit):
    d = r.get('extracted') or {}
    ok = r['status'] == 'ok'
    skills = d.get('skills', [])
    ai = d.get('ai_mentions', [])
    exp = d.get('experience') or {}
    work = d.get('workplace') or {}
    sal = d.get('salary') or {}
    contexts = {x['context'] for x in ai}
    rj = pinned.load().report_jobs
    return {
        'vacancy_id': r['vacancy_id'], 'source': r['source'], 'job_id': r['job_id'], 'snapshot_date': r.get('snapshot_date', ''),
        'dataset': r['dataset'], 'archive': r.get('archive', ''), 'crawl': r.get('crawl', ''),
        'archive_month': r.get('month', ''), 'month_basis': r.get('month_basis', ''), 'first_seen': r.get('first_seen', ''),
        'last_seen': r.get('last_seen', ''), 'n_captures': r.get('n_captures', ''),
        'posted_date': r['posted_date'], 'original_posted_date': audit['original_posted_date'] or '',
        'canonical_id': audit['canonical_id'], 'canonical_snapshot': audit['canonical_dataset'].removeprefix('live:'),
        'canonical_dataset': audit['canonical_dataset'],
        'is_repost': audit['is_repost'], 'title': r['title'], 'company': r['company'], 'locations': jdump(r['locations']),
        'region': r['region'], 'regions_all': jdump(r['regions_all']), 'remote': r.get('remote'),
        'employment_type': r.get('employment_type', ''), 'url': r['url'], 'title_role': rj.six_role(r),
        'seniority_title': r['seniority_title'], 'tag_qa_sdet': r['tags']['qa_sdet'], 'tag_intern': r['tags']['intern'],
        'tag_staff': r['tags']['staff'], 'tag_non_english': r['tags']['non_english'],
        'description_chars': r['description_chars'], 'extraction_chars': r['extraction_chars'], 'text_hash': r['text_hash'],
        'status': r['status'], 'error': r.get('error', ''), 'model': r.get('model', ''),
        'prompt_version': r.get('prompt_version', ''), 'normalizer_version': r.get('normalizer_version', ''),
        'normalization_notes': jdump(r.get('normalization_notes', [])) if ok else '',
        'role': d.get('role', ''), 'seniority': d.get('seniority', ''), 'language': d.get('language', ''),
        'experience_min_years': exp.get('min_years'), 'experience_max_years': exp.get('max_years'),
        'experience_evidence': exp.get('evidence'), 'workplace_mode': work.get('mode', ''),
        'workplace_evidence': work.get('evidence'), 'salary_min': sal.get('min'), 'salary_max': sal.get('max'),
        'salary_currency': sal.get('currency'), 'salary_period': sal.get('period', ''),
        'salary_evidence': sal.get('evidence'), 'skills_n': len(skills) if ok else '',
        'skills_required_n': sum(x['requirement'] == 'required' for x in skills) if ok else '',
        'skills_preferred_n': sum(x['requirement'] == 'preferred' for x in skills) if ok else '',
        'skills_mentioned_n': sum(x['requirement'] == 'mentioned' for x in skills) if ok else '',
        'ai_mentions_n': len(ai) if ok else '', 'ai_any': bool(ai) if ok else '',
        'ai_developer_tool': 'developer_tool' in contexts if ok else '',
        'ai_product_work': 'product_work' in contexts if ok else '',
        'ai_general': 'general' in contexts if ok else '',
    }


def prior_rows(exclude):
    """Committed release rows (pinned field subset) used to flag reposts of earlier cohorts.

    Includes the historical archive releases, so a new snapshot is linked to archived postings too."""
    rows = []
    for path in sorted(RELEASES.glob('*/vacancies.csv.gz')):
        with gzip.open(path, 'rt') as f:
            for r in csv.DictReader(f):
                if r.get('snapshot_date') in exclude:
                    continue
                dataset = r['dataset'] if 'dataset' in r else 'live:' + r['snapshot_date']
                rows.append({'dataset': dataset, 'vacancy_id': r['vacancy_id'], 'source': r['source'],
                             'job_id': r['job_id'], 'url': r['url'], 'company': r['company'], 'title': r['title'],
                             'locations': json.loads(r['locations']), 'posted_date': r['posted_date']})
    return rows


def dim_value(r, dim):
    d = r.get('extracted') or {}
    ok = r['status'] == 'ok'
    if dim == 'region':
        return r['region']
    if dim == 'source':
        return r['source']
    if dim == 'archive_month':
        return r['month']
    if dim == 'dataset':
        return r['dataset']
    if dim == 'posted_month':
        return (r['original_posted_date'] or 'undated')[:7]
    if dim == 'title_role':
        return pinned.load().report_jobs.six_role(r)
    if dim == 'extracted_role':
        return d['role'] if ok else 'not_extracted'
    if dim == 'seniority':
        if r.get('seniority_title', 'unknown') != 'unknown':
            return r['seniority_title']
        return d['seniority'] if ok else 'not_extracted'
    if dim == 'workplace':
        return d['workplace']['mode'] if ok else 'not_extracted'


def share_row(st, **key):
    n = st['extracted_n']
    years = key.pop('_years', None)
    row = dict(key, vacancies_n=st['n'], extracted_n=n, missing_or_error_n=st['missing_n'],
               ai_any_n=st['ai_any_n'], ai_any_pct=pct(st['ai_any_n'], n),
               ai_developer_tool_n=st['ai_developer_tool_n'], ai_developer_tool_pct=pct(st['ai_developer_tool_n'], n),
               experience_known_n=st['experience_known_n'], salary_known_n=st['salary_known_n'])
    if years is not None:
        row['experience_min_years_median'] = round(float(statistics.median(years)), 2) if years else ''
    return row


def dataset_key(r):
    """Dedup key of a row's source dataset. `historical` sorts first, as in pinned report_jobs."""
    return 'historical' if r['dataset'] == 'historical' else 'live:' + r['snapshot_date']


COHORT_TYPES = {'snapshot': ('snapshot_rows', 'snapshot_date'), 'archive_month': ('archive_month_rows', 'month'),
                'dataset': ('dataset_rows', 'dataset')}


def build(rows, out, name, provenance, validation, prior=(), fields=VACANCY_FIELDS, dimensions=DIMENSIONS,
          cohort='snapshot', tables=True, extra=None):
    """Write the flattened tables, aggregates, sample and REPORT.md for one cohort of rows.

    `tables=False` writes aggregates and a dedup link table only (for a combination of releases
    whose row tables are already committed). `extra(unique, audit, agg)` adds release-specific
    aggregates and returns a dict merged into summary.json.
    """
    rj = pinned.load().report_jobs
    keyed = [dict(r, dataset=dataset_key(r)) for r in rows]
    canonical, audit = rj.dedup(list(prior) + keyed)
    amap = {(a['dataset'], a['vacancy_id']): a for a in audit}
    current = {(r['dataset'], r['vacancy_id']) for r in keyed}
    unique = sorted((c for c in canonical if (c['dataset'], c['vacancy_id']) in current), key=lambda r: r['vacancy_id'])
    # (dataset, vacancy_id) equals the former (snapshot_date, vacancy_id) order for live rows.
    order = sorted(keyed, key=lambda r: (r['dataset'], r['vacancy_id']))
    out.mkdir(parents=True, exist_ok=True)
    cohort_col = 'snapshot_date' if fields is VACANCY_FIELDS else 'dataset'

    skill_rows, ai_rows = [], []
    for r in order:
        for x in (r.get('extracted') or {}).get('skills', []):
            skill_rows.append({'vacancy_id': r['vacancy_id'], cohort_col: r.get(cohort_col, ''), 'name': x['name'],
                               'name_norm': rj.norm(x['name']), 'requirement': x['requirement'], 'evidence': x['evidence']})
        for x in (r.get('extracted') or {}).get('ai_mentions', []):
            groups = [g for g, pred in rj.TOOL_GROUPS if pred({rj.norm(x['name'])})]
            ai_rows.append({'vacancy_id': r['vacancy_id'], cohort_col: r.get(cohort_col, ''), 'name': x['name'],
                            'name_norm': rj.norm(x['name']), 'context': x['context'], 'tool_groups': jdump(groups),
                            'evidence': x['evidence']})
    if tables:
        write_csv(out / 'vacancies.csv.gz', fields, [flat(r, amap[(r['dataset'], r['vacancy_id'])]) for r in order])
        write_csv(out / 'skills.csv.gz', list(skill_rows[0]) if skill_rows else ['vacancy_id'], skill_rows)
        write_csv(out / 'ai_mentions.csv.gz', list(ai_rows[0]) if ai_rows else ['vacancy_id'], ai_rows)
    else:
        links = sorted((a for a in audit if (a['dataset'], a['vacancy_id']) in current),
                       key=lambda a: (a['dataset'], a['vacancy_id']))
        write_csv(out / 'links.csv.gz', ['dataset', 'vacancy_id', 'posted_date', 'canonical_dataset', 'canonical_id',
                                         'original_posted_date', 'is_repost'], links)

    agg = out / 'aggregates'

    def years(subset):
        return [r['extracted']['experience']['min_years'] for r in subset
                if r['status'] == 'ok' and r['extracted']['experience']['min_years'] is not None]

    cohort_type, cohort_key = COHORT_TYPES[cohort]
    cohorts = []
    for value in sorted({r[cohort_key] for r in keyed}):
        subset = [r for r in keyed if r[cohort_key] == value]
        cohorts.append(share_row(rj.stats(subset), cohort_type=cohort_type, cohort=value, _years=years(subset)))
    cohorts.append(share_row(rj.stats(unique), cohort_type='unique_vacancies', cohort='all', _years=years(unique)))
    write_csv(agg / 'cohorts.csv', list(cohorts[0]), cohorts)

    breakdown = []
    for dim in dimensions:
        groups = C.defaultdict(list)
        for r in unique:
            groups[dim_value(r, dim)].append(r)
        for value, subset in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            breakdown.append(share_row(rj.stats(subset), dimension=dim, value=value))
    write_csv(agg / 'breakdowns.csv', list(breakdown[0]), breakdown)

    valid = [r for r in unique if r['status'] == 'ok']
    den = len(valid)
    skill_n = C.defaultdict(C.Counter)
    for r in valid:
        seen = {}
        for x in r['extracted']['skills']:
            seen.setdefault(rj.norm(x['name']), set()).add(x['requirement'])
        for k, levels in seen.items():
            skill_n[k]['any'] += 1
            for level in levels:
                skill_n[k][level] += 1
    skills = [{'skill': k, 'vacancies_n': v['any'], 'share_pct': pct(v['any'], den), 'required_n': v['required'],
               'preferred_n': v['preferred'], 'mentioned_n': v['mentioned'], 'denominator': den}
              for k, v in skill_n.items() if v['any'] >= SKILL_MIN_N]
    skills.sort(key=lambda x: (-x['vacancies_n'], x['skill']))
    write_csv(agg / 'skills.csv', ['skill', 'vacancies_n', 'share_pct', 'required_n', 'preferred_n', 'mentioned_n', 'denominator'], skills)

    ai_n = C.defaultdict(C.Counter)
    for r in valid:
        seen = {}
        for x in r['extracted']['ai_mentions']:
            seen.setdefault(rj.norm(x['name']), set()).add(x['context'])
        for k, contexts in seen.items():
            ai_n[k]['any'] += 1
            for c in contexts:
                ai_n[k][c] += 1
    ai = [{'name': k, 'vacancies_n': v['any'], 'share_pct': pct(v['any'], den), 'developer_tool_n': v['developer_tool'],
           'product_work_n': v['product_work'], 'general_n': v['general'], 'denominator': den}
          for k, v in ai_n.items() if v['any'] >= AI_MIN_N]
    ai.sort(key=lambda x: (-x['vacancies_n'], x['name']))
    write_csv(agg / 'ai_mentions.csv', ['name', 'vacancies_n', 'share_pct', 'developer_tool_n', 'product_work_n', 'general_n', 'denominator'], ai)

    any_ctx = rj.tool_group_counts(unique)
    dev_ctx = rj.tool_group_counts(unique, dev_only=True)
    tools = [{'tool_group': g, 'any_context_n': any_ctx[g], 'any_context_pct': pct(any_ctx[g], den),
              'developer_tool_n': dev_ctx[g], 'developer_tool_pct': pct(dev_ctx[g], den), 'denominator': den}
             for g, _ in rj.TOOL_GROUPS]
    write_csv(agg / 'ai_tool_groups.csv', list(tools[0]), tools)

    pay = C.defaultdict(lambda: ([], []))
    for r in valid:
        s = r['extracted']['salary']
        if s['min'] is None and s['max'] is None:
            continue
        key = (s['currency'] or 'unconfirmed', s['period'])
        if s['min'] is not None:
            pay[key][0].append(s['min'])
        if s['max'] is not None:
            pay[key][1].append(s['max'])

    def median(values, key):
        # No medians across unconfirmed currencies or unknown periods.
        if not values or key[0] == 'unconfirmed' or key[1] == 'unknown':
            return ''
        return round(float(statistics.median(values)), 2)

    pay_rows = [{'currency': k[0], 'period': k[1], 'disclosed_n': max(len(lo), len(hi)),
                 'median_min': median(lo, k), 'median_max': median(hi, k), 'denominator': den}
                for k, (lo, hi) in sorted(pay.items(), key=lambda kv: (-max(len(kv[1][0]), len(kv[1][1])), kv[0]))]
    write_csv(agg / 'salary.csv', ['currency', 'period', 'disclosed_n', 'median_min', 'median_max', 'denominator'], pay_rows)

    ok_rows = sorted((r for r in rows if r['status'] == 'ok'), key=lambda r: r['text_hash'])
    err_rows = sorted((r for r in rows if r['status'] != 'ok'), key=lambda r: r['text_hash'])
    sample = ok_rows[:SAMPLE_OK] + err_rows[:SAMPLE_ERROR]
    if tables:
        write_text(out / 'sample.jsonl', ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n' for r in sample))

    summary = {
        'name': name,
        'provenance': provenance,
        'validation': validation,
        'counts': {
            'rows': len(rows),
            'unique_vacancies': len(unique),
            'repost_rows_in_cohort': sum(amap[(r['dataset'], r['vacancy_id'])]['is_repost'] for r in keyed),
            'prior_rows_used_for_dedup': len(prior),
            **({'rows_by_dataset': dict(sorted(C.Counter(r['dataset'] for r in keyed).items()))} if cohort == 'dataset' else {}),
            'skill_mentions': len(skill_rows),
            'ai_mentions': len(ai_rows),
            'undated_unique_vacancies': sum(not r['original_posted_date'] for r in unique),
        },
        'thresholds': {'skills_min_vacancies': SKILL_MIN_N, 'ai_mentions_min_vacancies': AI_MIN_N},
    }
    if extra:
        summary.update(extra(unique, audit, agg))
    files = sorted(p for p in out.rglob('*') if p.is_file() and p.name not in ('summary.json', 'REPORT.md'))
    summary['files'] = {str(p.relative_to(out)): sha256_file(p) for p in files}
    write_json(out / 'summary.json', summary)
    write_text(out / 'REPORT.md', report_md(name, summary, cohorts, tools, skills, ai, breakdown, dimensions))
    return summary


COHORT_LABELS = {'snapshot_rows': '{} rows', 'archive_month_rows': '{} archive month', 'dataset_rows': '{} rows'}


def report_md(name, summary, cohorts, tools, skills, ai, breakdown, dimensions=DIMENSIONS):
    c = summary['counts']
    u = cohorts[-1]
    lines = [f'# {name}', '',
             'Generated by `scripts/pipeline.py`. Do not edit by hand. See the [processed data README](../../README.md) for field definitions and caveats.', '',
             '## Counts', '',
             f"- Input rows: {c['rows']:,}",
             f"- Unique vacancies after repost linking: {c['unique_vacancies']:,}",
             f"- Successful extractions among unique vacancies: {u['extracted_n']:,} (missing or failed: {u['missing_or_error_n']})",
             f"- Skill mentions: {c['skill_mentions']:,}; AI mentions: {c['ai_mentions']:,}", '',
             '## Cohorts', '',
             '| cohort | vacancies | extracted | any AI % | AI developer tool % |', '|---|---:|---:|---:|---:|']
    for r in cohorts:
        label = COHORT_LABELS[r['cohort_type']].format(r['cohort']) if r['cohort_type'] != 'unique_vacancies' else 'unique vacancies'
        lines.append(f"| {label} | {r['vacancies_n']:,} | {r['extracted_n']:,} | {r['ai_any_pct']} | {r['ai_developer_tool_pct']} |")
    lines += ['', '## AI development tools', '', 'Share of extracted unique vacancies. The developer tool column only counts mentions the model classified as tools used to build software.', '',
              '| tool group | any context % | developer tool % |', '|---|---:|---:|']
    lines += [f"| {t['tool_group']} | {t['any_context_pct']} | {t['developer_tool_pct']} |" for t in tools]
    lines += ['', '## Top skills', '', '| skill | vacancies | % | required | preferred | mentioned |', '|---|---:|---:|---:|---:|---:|']
    lines += [f"| {s['skill']} | {s['vacancies_n']} | {s['share_pct']} | {s['required_n']} | {s['preferred_n']} | {s['mentioned_n']} |" for s in skills[:15]]
    lines += ['', '## Top AI mentions', '', '| name | vacancies | % | developer tool | product work | general |', '|---|---:|---:|---:|---:|---:|']
    lines += [f"| {s['name']} | {s['vacancies_n']} | {s['share_pct']} | {s['developer_tool_n']} | {s['product_work_n']} | {s['general_n']} |" for s in ai[:15]]
    lines += ['', '## Title roles', '', '| title role | vacancies | any AI % | AI developer tool % |', '|---|---:|---:|---:|']
    lines += [f"| {b['value']} | {b['vacancies_n']} | {b['ai_any_pct']} | {b['ai_developer_tool_pct']} |" for b in breakdown if b['dimension'] == 'title_role']
    windows = summary.get('windows')
    if windows:
        lines += ['', '## Publication windows', '',
                  'Unique vacancies by original publication date, as in the pinned `report_jobs` windows.', '',
                  '| window | dates | vacancies | extracted | reposts removed | any AI % | AI developer tool % |',
                  '|---|---|---:|---:|---:|---:|---:|']
        lines += [f"| {w['window']} | {w['start']} to {w['end']} | {w['vacancies_n']:,} | {w['extracted_n']:,} | "
                  f"{w['reposts_removed_original_window']} | {w['ai_any_pct']} | {w['ai_developer_tool_pct']} |" for w in windows]
        lines += ['', 'Per title role and per AI tool group: `aggregates/windows.csv` and `aggregates/windows_tool_groups.csv`.']
    if summary.get('backfill_sensitivity'):
        b = summary['backfill_sensitivity']
        lines += ['', '## July to September 2026 backfill', '',
                  f"The backfill release is not part of this analysis input. Adding its {b['rows']:,} rows gives "
                  f"{b['unique_vacancies']:,} unique vacancies. Window shares with the backfill added:", '',
                  '| window | vacancies | any AI % | AI developer tool % |', '|---|---:|---:|---:|']
        lines += [f"| {w['window']} | {w['vacancies_n']:,} | {w['ai_any_pct']} | {w['ai_developer_tool_pct']} |" for w in b['windows']]
    names = {'region': 'region', 'posted_month': 'publication month', 'title_role': 'title role', 'extracted_role': 'extracted role',
             'seniority': 'seniority', 'workplace': 'workplace', 'source': 'source', 'archive_month': 'archive month', 'dataset': 'dataset'}
    listed = [names[d] for d in dimensions if d != 'title_role']
    lines += ['', f"Full breakdowns by {', '.join(listed[:-1])} and {listed[-1]} are in `aggregates/breakdowns.csv`.", '']
    return '\n'.join(lines)


def release_provenance(manifests):
    m = pinned.MANIFEST
    rel = m['release']
    return {
        'extraction_source': f"https://github.com/{m['repo']}/blob/{m['commit']}/{rel['extraction']}",
        'pinned_repo': m['repo'], 'pinned_commit': m['commit'],
        'pinned_extraction_sha256': m['files'][rel['extraction']],
        'model': 'glm-5.3-flash', 'prompt_version': 'jobs-v2', 'normalizer_version': 'conservative-v1',
        'raw_input_commits': rel['snapshots'],
        'raw_inputs': manifests,
    }


def cmd_report(a):
    out = WORK / a.snapshot
    rows = read_jsonl_gz(out / 'extracted.jsonl.gz')
    validation = json.loads((out / 'validation.json').read_text())
    run = json.loads((out / 'run-summary.json').read_text())
    smoke = bool(run.get('limit'))
    if a.publish:
        need(not smoke, 'a --limit smoke run cannot be published as a release')
        need(not run.get('finished_with_failed_hashes') or validation['ok_rate_excluding_missing'] >= MIN_OK_RATE, 'ok rate')
    name = f'jobs-v2-builtin-live-{a.snapshot}' + ('-smoke' if smoke else '')
    dest = RELEASES / name if a.publish else out / 'report'
    provenance = {'pinned_repo': pinned.MANIFEST['repo'], 'pinned_commit': pinned.COMMIT, 'model': run['model'],
                  'prompt_version': 'jobs-v2', 'normalizer_version': 'conservative-v1', 'run_summary': run}
    summary = build(rows, dest, name, provenance, validation, prior_rows({a.snapshot}))
    print(json.dumps({'written': str(dest), **summary['counts']}, indent=2))


def cmd_run(a):
    cmd_extract(a)
    cmd_validate(a)
    cmd_report(a)


# Release

LIVE_RELEASE = pinned.MANIFEST['release']
HIST = pinned.MANIFEST['historical']
BACKFILL_DIR = RELEASES / HIST['backfill']['name']
BACKFILL_EXTRACTION = 'extraction.jsonl.gz'


def live_release_rows():
    return read_jsonl_gz(pinned.path(LIVE_RELEASE['extraction'].removeprefix(pinned.PREFIX + '/')))


def frozen_rows():
    return read_jsonl_gz(pinned.path(HIST['frozen']['extraction'].removeprefix(pinned.PREFIX + '/')))


def historical_inputs(spec):
    """Pinned `extract_jobs.inputs` on a cleaned archive file in data/historical (live input disabled)."""
    ej = pinned.load().extract_jobs
    clean = REPO / spec['repo_path']
    need(clean.exists(), f'missing cleaned archive file {clean}')
    need(sha256_file(clean) == spec['sha256'], f"{spec['repo_path']}: sha256 differs from pinned.json")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / 'data/historical/clean').mkdir(parents=True)
        (root / 'data/historical/clean/vacancies.jsonl.gz').symlink_to(clean)
        saved = ej.ROOT
        ej.ROOT = root
        try:
            rows = ej.inputs(REPO / 'nonexistent', snapshots=())
        finally:
            ej.ROOT = saved
    commit, path = spec['upstream'].split(':', 1)
    manifest = {'repo_path': spec['repo_path'], 'sha256': spec['sha256'],
                'upstream': f"https://github.com/{pinned.MANIFEST['repo']}/blob/{commit}/{path}", 'rows': len(rows),
                'missing_descriptions': sum(not r['extraction_text'] for r in rows),
                'unique_texts': len({r['text_hash'] for r in rows if r['extraction_text']})}
    return rows, manifest


def backfill_inputs():
    """Rows of the pinned (later) cleaned file that the frozen November 15 extraction did not cover."""
    rows, manifest = historical_inputs(HIST['backfill']['input'])
    frozen = {r['vacancy_id'] for r in frozen_rows()}
    new = [r for r in rows if r['vacancy_id'] not in frozen]
    manifest.update(rows_in_clean_file=manifest.pop('rows'), rows_already_in_frozen_extraction=len(rows) - len(new),
                    backfill_rows=len(new), backfill_unique_texts=len({r['text_hash'] for r in new if r['extraction_text']}),
                    backfill_archive_months=dict(sorted(C.Counter(r['month'] for r in new).items())))
    return new, manifest


def provenance(extraction, extraction_sha256, inputs, **more):
    return {'extraction_source': extraction, 'pinned_repo': pinned.MANIFEST['repo'], 'pinned_commit': pinned.COMMIT,
            'extraction_sha256': extraction_sha256, 'model': 'glm-5.3-flash', 'prompt_version': 'jobs-v2',
            'normalizer_version': 'conservative-v1', 'inputs': inputs, **more}


def materialize_live(dest):
    rows = live_release_rows()
    need(sorted({r['snapshot_date'] for r in rows}) == sorted(LIVE_RELEASE['snapshots']), 'release snapshots')
    texts, manifests = texts_for(sorted(LIVE_RELEASE['snapshots']))
    need(set(texts) == {r['vacancy_id'] for r in rows}, 'local raw rows differ from the pinned release rows')
    validation = check_rows(rows, texts)
    pinned.load().check_extraction.fixtures()
    validation['pinned_regressions'] = 'check_extraction.fixtures passed'
    return build(rows, dest, LIVE_RELEASE['name'], release_provenance(manifests), validation)


def regrounded(rows, inputs, dataset='historical'):
    texts = {r['vacancy_id']: r['extraction_text'] for r in inputs}
    need(set(texts) == {r['vacancy_id'] for r in rows}, 'extraction rows differ from the cleaned input rows')
    return check_rows(rows, texts, dataset=dataset)


def materialize_frozen(dest):
    spec = HIST['frozen']
    rows = frozen_rows()
    inputs, manifest = historical_inputs(spec['input'])
    validation = regrounded(rows, inputs)
    src = f"https://github.com/{pinned.MANIFEST['repo']}/blob/{pinned.COMMIT}/{spec['extraction']}"
    prov = provenance(src, pinned.MANIFEST['files'][spec['extraction']], manifest,
                      cleaning='research-dump data/historical/scripts/clean_raw.py at the input commit; see its QUALITY_REPORT.md')
    return build(rows, dest, spec['name'], prov, validation, fields=HISTORICAL_FIELDS,
                 dimensions=HISTORICAL_DIMENSIONS, cohort='archive_month')


def materialize_backfill(dest):
    source = BACKFILL_DIR / BACKFILL_EXTRACTION
    need(source.exists(), f'no committed backfill extraction at {source}')
    rows = read_jsonl_gz(source)
    inputs, manifest = backfill_inputs()
    validation = regrounded(rows, inputs)
    run = json.loads((BACKFILL_DIR / 'run-summary.json').read_text())
    if dest.resolve() != BACKFILL_DIR.resolve():
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, dest / BACKFILL_EXTRACTION)
        shutil.copy(BACKFILL_DIR / 'run-summary.json', dest / 'run-summary.json')
    prov = provenance(f"release/{HIST['backfill']['name']}/{BACKFILL_EXTRACTION} (this repository)",
                      sha256_file(source), manifest, run_summary='run-summary.json')
    return build(rows, dest, HIST['backfill']['name'], prov, validation, fields=HISTORICAL_FIELDS,
                 dimensions=HISTORICAL_DIMENSIONS, cohort='archive_month')


def window_tables(rows_unique, audit, agg=None):
    """Pinned report_jobs.WINDOWS on unique vacancies by original publication date."""
    rj = pinned.load().report_jobs
    totals, by_role, tools = [], [], []
    for w, (lo, hi) in rj.WINDOWS.items():
        subset = [r for r in rows_unique if r['original_posted_date'] and lo <= r['original_posted_date'] <= hi]
        st = rj.stats(subset)
        n = st['extracted_n']
        removed = sum(a['is_repost'] for a in audit if a['original_posted_date'] and lo <= a['original_posted_date'] <= hi)
        totals.append({'window': w, 'start': lo, 'end': hi, 'vacancies_n': st['n'], 'extracted_n': n,
                       'reposts_removed_original_window': removed, 'ai_any_n': st['ai_any_n'], 'ai_any_pct': pct(st['ai_any_n'], n),
                       'ai_developer_tool_n': st['ai_developer_tool_n'], 'ai_developer_tool_pct': pct(st['ai_developer_tool_n'], n)})
        for role in rj.SIX_ROLES + ['other']:
            rsub = [r for r in subset if rj.six_role(r) == role]
            rs = rj.stats(rsub)
            d = rs['extracted_n']
            by_role.append({'window': w, 'title_role': role, 'vacancies_n': rs['n'], 'extracted_n': d,
                            'ai_any_n': rs['ai_any_n'], 'ai_any_pct': pct(rs['ai_any_n'], d),
                            'ai_developer_tool_n': rs['ai_developer_tool_n'], 'ai_developer_tool_pct': pct(rs['ai_developer_tool_n'], d)})
        any_ctx = rj.tool_group_counts(subset)
        dev_ctx = rj.tool_group_counts(subset, dev_only=True)
        tools += [{'window': w, 'tool_group': g, 'any_context_n': any_ctx[g], 'any_context_pct': pct(any_ctx[g], n),
                   'developer_tool_n': dev_ctx[g], 'developer_tool_pct': pct(dev_ctx[g], n), 'denominator': n}
                  for g, _ in rj.TOOL_GROUPS]
    if agg is not None:
        write_csv(agg / 'windows.csv', list(by_role[0]), [dict(t, title_role='all') for t in totals] + by_role)
        write_csv(agg / 'windows_tool_groups.csv', list(tools[0]), tools)
    return totals


def materialize_analysis(dest):
    """Frozen historical + live release: the input of the published job-market analysis."""
    rj = pinned.load().report_jobs
    hist, live = frozen_rows(), live_release_rows()
    rows = hist + live
    summaries = {}
    for name in [HIST['frozen']['name'], LIVE_RELEASE['name']] + ([HIST['backfill']['name']] if (BACKFILL_DIR / 'summary.json').exists() else []):
        summ = json.loads((RELEASES / name / 'summary.json').read_text())
        summaries[name] = {'rows': summ['counts']['rows'], 'summary_sha256': sha256_file(RELEASES / name / 'summary.json')}

    def extra(unique, audit, agg):
        out = {'windows': window_tables(unique, audit, agg)}
        if (BACKFILL_DIR / BACKFILL_EXTRACTION).exists():
            backfill = read_jsonl_gz(BACKFILL_DIR / BACKFILL_EXTRACTION)
            keyed = [dict(r, dataset=dataset_key(r)) for r in rows + backfill]
            canonical, audit2 = rj.dedup(keyed)
            out['backfill_sensitivity'] = {'release': HIST['backfill']['name'], 'rows': len(backfill),
                                           'unique_vacancies': len(canonical), 'windows': window_tables(canonical, audit2)}
        return out

    validation = {'component_releases': summaries,
                  'note': 'rows are validated and re-grounded in their component releases; this release only links and aggregates them'}
    prov = {'pinned_repo': pinned.MANIFEST['repo'], 'pinned_commit': pinned.COMMIT,
            'components': [HIST['frozen']['name'], LIVE_RELEASE['name']],
            'dedup': 'pinned report_jobs.dedup across both components (job ID, normalized URL, company+title+locations)',
            'windows': 'pinned report_jobs.WINDOWS on original_posted_date'}
    return build(rows, dest, HIST['analysis']['name'], prov, validation, dimensions=ANALYSIS_DIMENSIONS,
                 cohort='dataset', tables=False, extra=extra)


# Built in dependency order: the analysis release reads the component summaries.
MATERIALIZERS = [(LIVE_RELEASE['name'], materialize_live), (HIST['frozen']['name'], materialize_frozen),
                 (HIST['backfill']['name'], materialize_backfill), (HIST['analysis']['name'], materialize_analysis)]


def cmd_materialize(a):
    for name, fn in MATERIALIZERS:
        if fn is materialize_backfill and not (BACKFILL_DIR / BACKFILL_EXTRACTION).exists():
            print(json.dumps({'skipped': name, 'reason': 'no committed backfill extraction; run historical-backfill --publish'}))
            continue
        dest = RELEASES / name
        summary = fn(dest)
        print(json.dumps({'written': str(dest.relative_to(REPO)), **summary['counts']}), flush=True)


def cmd_historical_backfill(a):
    """Extract the backfill rows with the pinned extractor, then validate and optionally publish."""
    ej = pinned.load().extract_jobs
    rows, manifest = backfill_inputs()
    if a.limit:
        rows = sorted((r for r in rows if r['extraction_text']), key=lambda r: r['vacancy_id'])[:a.limit]
    out = WORK / 'historical-backfill'
    root = out / 'pinned-root'
    for d in ['data/historical/clean', 'data/historical/extracted', 'data/live/extracted', 'reports']:
        (root / d).mkdir(parents=True, exist_ok=True)
    with gzip.open(root / 'data/historical/clean/vacancies.jsonl.gz', 'wt'):
        pass
    ej.ROOT = root
    ej.inputs = lambda live, snapshots=None: copy.deepcopy(rows)
    code = 1
    for attempt in range(1, a.attempts + 1):
        sys.argv = ['extract_jobs.py', '--live-input', str(REPO), '--cache', a.cache, '--workers', str(a.workers)]
        try:
            ej.main()
            code = 0
        except SystemExit as e:
            code = e.code or 0
        if code == 0:
            break
        print(json.dumps({'attempt': attempt, 'status': 'some hashes failed; cached successes are reused'}), flush=True)
    extracted = read_jsonl_gz(root / 'data/historical/extracted/vacancies.jsonl.gz')
    summary = json.loads((root / 'reports/run-summary.json').read_text())
    summary.update(limit=a.limit or None, attempts=attempt, finished_with_failed_hashes=code != 0, input=manifest)
    validation = check_rows(extracted, {r['vacancy_id']: r['extraction_text'] for r in rows}, dataset='historical')
    write_json(out / 'run-summary.json', summary)
    write_json(out / 'validation.json', validation)
    shutil.copy(root / 'data/historical/extracted/vacancies.jsonl.gz', out / 'extracted.jsonl.gz')
    print(json.dumps({k: summary[k] for k in ['rows', 'selected', 'ok', 'failed', 'attempts']}))
    if a.publish:
        need(not a.limit, 'a --limit smoke run cannot be published as a release')
        BACKFILL_DIR.mkdir(parents=True, exist_ok=True)
        # Sorted, mtime-free copy so the committed extraction is deterministic.
        text = ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n' for r in sorted(extracted, key=lambda r: r['vacancy_id']))
        write_text(BACKFILL_DIR / BACKFILL_EXTRACTION, text)
        run = {k: v for k, v in summary.items() if k != 'input'}
        run['input'] = {k: v for k, v in manifest.items()}
        write_json(BACKFILL_DIR / 'run-summary.json', run)
        materialize_backfill(BACKFILL_DIR)
        materialize_analysis(RELEASES / HIST['analysis']['name'])
        print(json.dumps({'published': str(BACKFILL_DIR.relative_to(REPO))}))


def cmd_check(a):
    p = pinned.load()
    p.check_extraction.fixtures()
    p.check_extraction.report_smoke()
    results = {}
    for name, fn in MATERIALIZERS:
        committed = RELEASES / name
        if not committed.exists():
            need(fn is materialize_backfill, f'release {name} is missing')
            results[name] = 'not published'
            continue
        with tempfile.TemporaryDirectory() as tmp:
            fresh = Path(tmp) / 'release'
            fn(fresh)
            want = sorted(str(x.relative_to(committed)) for x in committed.rglob('*') if x.is_file())
            got = sorted(str(x.relative_to(fresh)) for x in fresh.rglob('*') if x.is_file())
            need(want == got, f'{name}: release file set differs: {sorted(set(want) ^ set(got))}')
            diff = [f for f in want if (committed / f).read_bytes() != (fresh / f).read_bytes()]
            need(not diff, f'{name}: committed release differs from a fresh rebuild: {diff}')
        results[name] = f'byte-identical ({len(want)} files)'
        print(json.dumps({name: results[name]}), flush=True)
    print(json.dumps({'pinned_sha256': 'verified', 'pinned_regressions': 'fixtures and report_smoke passed', 'releases': results}))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name, fn in [('normalize', cmd_normalize), ('extract', cmd_extract), ('validate', cmd_validate),
                     ('report', cmd_report), ('run', cmd_run)]:
        s = sub.add_parser(name)
        s.add_argument('--snapshot', required=True, help='YYYY-MM-DD folder under data/live/data_raw')
        if name in ('extract', 'run'):
            s.add_argument('--limit', type=int, default=0, help='bounded smoke: only the first N unique texts')
            s.add_argument('--workers', type=int, default=8)
            s.add_argument('--attempts', type=int, default=5, help='reruns; cached successes are reused')
            s.add_argument('--cache', default=DEFAULT_CACHE)
        if name in ('report', 'run'):
            s.add_argument('--publish', action='store_true', help='write to release/ instead of work/')
        s.set_defaults(fn=fn)
    s = sub.add_parser('historical-backfill')
    s.add_argument('--limit', type=int, default=0, help='bounded smoke: only the first N rows')
    s.add_argument('--workers', type=int, default=8)
    s.add_argument('--attempts', type=int, default=5, help='reruns; cached successes are reused')
    s.add_argument('--cache', default=DEFAULT_CACHE)
    s.add_argument('--publish', action='store_true', help='commit the extraction into release/ and rebuild')
    s.set_defaults(fn=cmd_historical_backfill)
    sub.add_parser('materialize').set_defaults(fn=cmd_materialize)
    sub.add_parser('check').set_defaults(fn=cmd_check)
    a = ap.parse_args()
    a.fn(a)


if __name__ == '__main__':
    main()
