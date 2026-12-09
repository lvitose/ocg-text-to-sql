#!/usr/bin/env python3
"""Repair a campaign run file in place: re-run only the questions that failed for
infrastructure reasons (agent crash, or every agent attempt returned an empty response)
and splice the fresh records into the run JSON. Far cheaper than re-running a 120-question
run because one question hit an API hiccup.

usage:
  OCG_DATASET_DIR=<dataset> python scripts/eval/repair_run.py <run.json> [--workers 2] [--dry-run]

The run's own metadata (label, schema size, seed, toolset, embedding, baseline settings)
is used to rebuild the exact eval_exec.py invocation. The original file is kept as
<run>.before_repair.json; the repaired record carries "repaired": true and the summary is
recomputed.
"""
import argparse, glob, json, os, re, shutil, subprocess, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SYSTEM_ARGS = {
    'agent':   ['--agent-only'],
    'agentv4': ['--agent-only', '--seed', 'v4', '--embedding', 'qwen3', '--doc-style', 'natural', '--no-reranker', '--toolset', 'v2'],
    'noseed':  ['--agent-only', '--no-seed'],
    'bfull':   ['--baseline-only', '--baseline-info', 'full', '--baseline-values-cap', '5', '--baseline-values-complete-below', '51'],
    'blegacy': ['--baseline-only', '--baseline-info', 'legacy'],
}
LABEL_RE = re.compile(r'^(?:smoke_)?(p1a|p1c|p2)_(agentv4|agent|bfull|blegacy|noseed)_ocg(\d+)(?:_sch14)?_iter(\d+)$')


def infra_failed(rec):
    return (str(rec.get('detail', '')).startswith('Crash')
            or any(c.get('name') == '_all_retries_failed' for c in (rec.get('tool_log') or [])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('run_json')
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    dataset = os.environ.get('OCG_DATASET_DIR')
    if not dataset:
        print('set OCG_DATASET_DIR'); sys.exit(1)
    d = json.load(open(args.run_json))
    m = LABEL_RE.match(d['label'])
    if not m:
        print(f"label {d['label']!r} not recognised"); sys.exit(1)
    part, system, tier, it = m.groups()
    mode = 'baseline' if system in ('bfull', 'blegacy') else 'agent'
    bad = [r['id'] for r in d['results'] if mode in r and infra_failed(r[mode])]
    print(f"{os.path.basename(args.run_json)}: {len(bad)} infra-failed question(s): {bad}")
    if not bad or args.dry_run:
        return
    label = f"repair_{d['label']}"
    cmd = [sys.executable, os.path.join(REPO, 'eval_exec.py'), '--questions-file', d.get('questions_file') or 'config/ocg120_benchmark.yaml',
           '--seed', d.get('seed_version') or 'v3', '--workers', str(args.workers), '--label', label,
           '--schema-size', tier, '--question', ','.join(bad)] + SYSTEM_ARGS[system]
    env = dict(os.environ, OCG_DATASET_DIR=dataset, PYTHONUNBUFFERED='1', TOKENIZERS_PARALLELISM='false', HF_HUB_OFFLINE='1')
    print('running:', ' '.join(cmd[2:]))
    rc = subprocess.call(cmd, cwd=REPO, env=env)
    files = sorted(glob.glob(os.path.join(dataset, 'output', 'runs', f'run_*_{label}.json')))
    if rc != 0 or not files:
        print('repair run failed'); sys.exit(2)
    rep = json.load(open(files[-1]))
    fresh = {r['id']: r for r in rep['results']}
    still_bad = [q for q, r in fresh.items() if infra_failed(r[mode])]
    if still_bad:
        print(f"still infra-failed after repair: {still_bad} — not splicing those")
    shutil.copy(args.run_json, args.run_json[:-5] + '.before_repair.json')
    n = 0
    for i, r in enumerate(d['results']):
        q = r['id']
        if q in fresh and q not in still_bad:
            new = fresh[q]; new[mode]['repaired'] = True
            d['results'][i] = new; n += 1
    # recompute summary for this mode
    entries = [r[mode] for r in d['results'] if mode in r]
    s = d['summary'].get(mode, {})
    passed = sum(1 for e in entries if e.get('pass'))
    s.update({'accuracy': round(100 * passed / len(entries), 1), 'passed': passed, 'total': len(entries),
              'avg_tokens': round(sum(e.get('tokens', 0) for e in entries) / len(entries)),
              'avg_time': round(sum(e.get('time', 0) for e in entries) / len(entries), 2)})
    d['summary'][mode] = s
    d['repaired_questions'] = sorted(set(d.get('repaired_questions', [])) | set(q for q in fresh if q not in still_bad))
    json.dump(d, open(args.run_json, 'w'), indent=2, default=str)
    os.remove(files[-1])
    print(f"spliced {n} question(s) into {os.path.basename(args.run_json)}; summary: {s['accuracy']}% ({passed}/{len(entries)}), {s['avg_tokens']} tok/q")


if __name__ == '__main__':
    main()
