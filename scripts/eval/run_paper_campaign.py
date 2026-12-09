#!/usr/bin/env python3
"""Paper re-run campaign runner (resumable queue over eval_exec.py).

Runs the full experiment matrix of the paper against an isolated dataset
directory (OCG_DATASET_DIR) so nothing in the repo's own output/ is touched:

  Part 1A  main results      3 tiers x ITER  x {agent, baseline-full, baseline-legacy}
  Part 1C  scaling control   the OCG-14-answerable questions re-run at 24 and 32
                             x ITER x {agent, baseline-full, baseline-legacy}
  Part 2   no-seed ablation  3 tiers x ITER  x agent --no-seed
  Part 3   seed-only ablation (opt-in: --parts 3)  3 tiers x ITER x the seeded pipeline without tools,
                             answering from the seeds the Part 1A agent run of the same tier and
                             iteration received (--seed-replay); archived in output/runs_seedonly/
  Part 4   full schema with tools (opt-in: --parts 4)  3 tiers x ITER x the agent with the baseline's schema dump
                             in place of the seed (--full-schema-tools); archived in output/runs_fullschematools/

Every run is one eval_exec.py process. A run is skipped when a complete run
file with its label already exists in <dataset>/output/runs/, so the campaign
can be interrupted and resumed. Failed runs are retried with backoff. Progress
is written to <dataset>/output/campaign_<name>.log and a manifest JSON.

usage:
  set -a; source .env; set +a
  python scripts/eval/run_paper_campaign.py --dataset /path/to/ocg-paper-rerun \
      --name paper_rerun --iters 3 --workers 4
  python scripts/eval/run_paper_campaign.py --dataset ... --name smoke --smoke 10
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time
from datetime import datetime

import yaml

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = sys.executable
TIERS = (14, 24, 32)
QUESTIONS_FILE = 'config/ocg120_benchmark.yaml'   # resolved inside the dataset dir

FULL_BASELINE_ARGS = ['--baseline-info', 'full', '--baseline-values-cap', '5',
                      '--baseline-values-complete-below', '51']
LEGACY_BASELINE_ARGS = ['--baseline-info', 'legacy']

SYSTEMS = {
    'agent':   ['--agent-only'],
    'bfull':   ['--baseline-only'] + FULL_BASELINE_ARGS,
    'blegacy': ['--baseline-only'] + LEGACY_BASELINE_ARGS,
    'noseed':  ['--agent-only', '--no-seed'],
    # the seed without the tools: the agent's prompt cut before its tool workflow, no tool declarations (Part 3)
    'seedonly': ['--agent-only', '--seed-only'],
    # the whole schema with the tools: the agent with the baseline's schema dump in place of the seed (Part 4)
    'fullschematools': ['--agent-only', '--full-schema-tools'] + FULL_BASELINE_ARGS,
    # the building-agents "v7" configuration: seed v4 + qwen3/natural encoder, no reranker, tools v2
    'agentv4': ['--agent-only', '--seed', 'v4', '--embedding', 'qwen3', '--doc-style', 'natural',
                '--no-reranker', '--toolset', 'v2'],
}
DEFAULT_SYSTEMS = ('agent', 'bfull', 'blegacy')
SEEDONLY_SUBDIR = 'runs_seedonly'   # Part 3 is archived apart: output/runs/ stays exactly the published campaign logs
FULLSCHEMATOOLS_SUBDIR = 'runs_fullschematools'   # Part 4, archived apart for the same reason


def load_questions(dataset):
    with open(os.path.join(dataset, QUESTIONS_FILE)) as f:
        return yaml.safe_load(f)['questions']


def build_matrix(questions, iters, smoke=0, parts=('1a', '1c', '2'), tiers=TIERS, systems=DEFAULT_SYSTEMS,
                 label_prefix='', extra_args=()):
    runs = _build_matrix(questions, iters, smoke, parts, tiers, systems, label_prefix)
    for r in runs:
        if label_prefix and not r['label'].startswith('smoke_'):
            r['label'] = label_prefix + r['label']
        r['args'] = list(r['args']) + list(extra_args)
    return runs


def _build_matrix(questions, iters, smoke=0, parts=('1a', '1c', '2'), tiers=TIERS, systems=DEFAULT_SYSTEMS, label_prefix=''):
    """Return the ordered list of runs: dicts with label, args, expected question count."""
    tier14_ids = [q['id'] for q in questions if int(q.get('min_schema_size', 14)) == 14]
    TIERS_ = tuple(tiers)
    runs = []
    if smoke and label_prefix:   # cross-family smoke: Part 1C shape only (first N OCG-14 questions on every tier, both systems)
        ids = tier14_ids[:smoke]
        for tier in TIERS_:
            for sysname in systems:
                runs.append({'label': f'smoke_{label_prefix}p1c_{sysname}_ocg{tier}_sch14_iter1', 'part': '1c',
                             'system': sysname, 'tier': tier, 'iter': 1, 'expected': len(ids),
                             'args': SYSTEMS[sysname] + ['--schema-size', str(tier), '--question', ','.join(ids)]})
        return runs
    if smoke and tuple(parts) == ('3',):   # seed-only smoke: the first N questions at OCG-32 on the seeds of p1a_agent_ocg32_iter1
        ids = [q['id'] for q in questions][:smoke]
        return [{'label': 'smoke_p3_seedonly_ocg32_iter1', 'part': '3', 'system': 'seedonly', 'tier': 32, 'iter': 1,
                 'expected': len(ids), 'subdir': SEEDONLY_SUBDIR,
                 'replay_label': 'p1a_agent_ocg32_iter1', 'replay_expected': len(questions),
                 'args': SYSTEMS['seedonly'] + ['--schema-size', '32', '--question', ','.join(ids)]}]
    if smoke and tuple(parts) == ('4',):   # full-schema-with-tools smoke: the first N questions at OCG-32
        ids = [q['id'] for q in questions][:smoke]
        return [{'label': 'smoke_p4_fullschematools_ocg32_iter1', 'part': '4', 'system': 'fullschematools', 'tier': 32,
                 'iter': 1, 'expected': len(ids), 'subdir': FULLSCHEMATOOLS_SUBDIR,
                 'args': SYSTEMS['fullschematools'] + ['--schema-size', '32', '--question', ','.join(ids)]}]
    if smoke:
        ids = [q['id'] for q in questions][:smoke]
        qarg = ['--question', ','.join(ids)]
        for sysname in systems:
            runs.append({'label': f'smoke_p1a_{sysname}_ocg32_iter1', 'part': '1a', 'system': sysname,
                         'tier': 32, 'iter': 1, 'expected': len(ids),
                         'args': SYSTEMS[sysname] + ['--schema-size', '32'] + qarg})
        c_ids = tier14_ids[:min(5, smoke)]
        runs.append({'label': 'smoke_p1c_agent_ocg24_sch14_iter1', 'part': '1c', 'system': 'agent',
                     'tier': 24, 'iter': 1, 'expected': len(c_ids),
                     'args': SYSTEMS['agent'] + ['--schema-size', '24', '--question', ','.join(c_ids)]})
        runs.append({'label': 'smoke_p2_noseed_ocg14_iter1', 'part': '2', 'system': 'noseed',
                     'tier': 14, 'iter': 1, 'expected': len([q for q in questions[:smoke]
                                                             if int(q.get('min_schema_size', 14)) <= 14]),
                     'args': SYSTEMS['noseed'] + ['--schema-size', '14', '--question', ','.join(ids)]})
        return runs
    for it in range(1, iters + 1):
        if '1a' in parts:
            for tier in TIERS_:
                n_expected = len([q for q in questions if int(q.get('min_schema_size', 14)) <= tier])
                for sysname in systems:
                    runs.append({'label': f'p1a_{sysname}_ocg{tier}_iter{it}', 'part': '1a',
                                 'system': sysname, 'tier': tier, 'iter': it, 'expected': n_expected,
                                 'args': SYSTEMS[sysname] + ['--schema-size', str(tier)]})
        if '1c' in parts:
            for tier in [t for t in (24, 32) if t in TIERS_]:
                for sysname in systems:
                    runs.append({'label': f'p1c_{sysname}_ocg{tier}_sch14_iter{it}', 'part': '1c',
                                 'system': sysname, 'tier': tier, 'iter': it, 'expected': len(tier14_ids),
                                 'args': SYSTEMS[sysname] + ['--schema-size', str(tier),
                                                             '--question', ','.join(tier14_ids)]})
        if '2' in parts:
            for tier in TIERS_:
                n_expected = len([q for q in questions if int(q.get('min_schema_size', 14)) <= tier])
                runs.append({'label': f'p2_noseed_ocg{tier}_iter{it}', 'part': '2', 'system': 'noseed',
                             'tier': tier, 'iter': it, 'expected': n_expected,
                             'args': SYSTEMS['noseed'] + ['--schema-size', str(tier)]})
        if '3' in parts:
            for tier in TIERS_:
                n_expected = len([q for q in questions if int(q.get('min_schema_size', 14)) <= tier])
                runs.append({'label': f'p3_seedonly_ocg{tier}_iter{it}', 'part': '3', 'system': 'seedonly',
                             'tier': tier, 'iter': it, 'expected': n_expected, 'subdir': SEEDONLY_SUBDIR,
                             'replay_label': f'p1a_agent_ocg{tier}_iter{it}', 'replay_expected': n_expected,
                             'args': SYSTEMS['seedonly'] + ['--schema-size', str(tier)]})
        if '4' in parts:
            for tier in TIERS_:
                n_expected = len([q for q in questions if int(q.get('min_schema_size', 14)) <= tier])
                runs.append({'label': f'p4_fullschematools_ocg{tier}_iter{it}', 'part': '4', 'system': 'fullschematools',
                             'tier': tier, 'iter': it, 'expected': n_expected, 'subdir': FULLSCHEMATOOLS_SUBDIR,
                             'args': SYSTEMS['fullschematools'] + ['--schema-size', str(tier)]})
    return runs


def existing_run(dataset, label, expected, subdir='runs'):
    """Path of a complete run file for this label, else None."""
    for p in sorted(glob.glob(os.path.join(dataset, 'output', subdir, f'run_*_{label}.json'))):
        try:
            with open(p) as f:
                d = json.load(f)
        except Exception:
            continue
        if d.get('label') == label and d.get('question_count') == expected:
            # A run counts as complete only if no question failed for infrastructure
            # reasons (crash, or every agent attempt failed — API outage / sleep).
            # Only a harness crash (exception outside the model loop) makes a run incomplete.
            # A question whose every attempt came back empty (Gemini returns no parts, e.g. on
            # a malformed function call) is a recorded failure of the system, exactly as the
            # May runs counted AGENT_CRASH; re-running whole runs until one is "clean" would
            # bias the result upward.
            infra = sum(1 for r in d.get('results', []) for k in ('agent', 'baseline')
                        if k in r and str(r[k].get('detail', '')).startswith('Crash'))
            if infra == 0:
                return p
    return None


def git_head():
    try:
        return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip()
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dataset', required=True, help='Isolated dataset dir (config/ + output/), used as OCG_DATASET_DIR')
    ap.add_argument('--name', default='paper_rerun')
    ap.add_argument('--iters', type=int, default=3)
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--parts', default='1a,1c,2', help='comma list of parts to run: 1a,1c,2 (default) and the opt-in 3 = seed-only ablation')
    ap.add_argument('--tiers', default='14,24,32', help='comma list of schema tiers to run (default all)')
    ap.add_argument('--systems', default=','.join(DEFAULT_SYSTEMS),
                    help=f"comma list of systems for Part 1A/1C and smoke (default {','.join(DEFAULT_SYSTEMS)}; "
                         f"also available: agentv4 = seed v4 + qwen3 + tools v2)")
    ap.add_argument('--smoke', type=int, default=0, help='N>0: smoke test on the first N questions, one iteration')
    ap.add_argument('--retries', type=int, default=2)
    ap.add_argument('--family', choices=['gemini', 'openai', 'claude'], default='gemini',
                    help='model family for both systems; openai/claude use the protocol-parity adapters and label runs xval2_<family>_*')
    ap.add_argument('--model', default=None, help='model id for --family openai/claude (default gpt-5-mini / claude-sonnet-5); '
                                                  'with --family gemini, another Gemini model for both systems (e.g. gemini-2.5-pro), labelled xval2_<slug>_*')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    label_prefix, extra_args, model = '', [], None
    if args.family == 'openai':
        if not os.environ.get('OPENAI_API_KEY'): print('OPENAI_API_KEY not set (source .env first)'); sys.exit(1)
        model = args.model or 'gpt-5-mini'; label_prefix, extra_args = 'xval2_openai_', ['--openai-model', model]
    elif args.family == 'claude':
        if not os.environ.get('ANTHROPIC_API_KEY'): print('ANTHROPIC_API_KEY not set (source .env first)'); sys.exit(1)
        model = args.model or 'claude-sonnet-5'; label_prefix, extra_args = 'xval2_claude_', ['--claude-model', model]
    elif args.model:
        # another Gemini model behind both systems (the decomposer keeps its own fixed model, rag/decomposer.py);
        # runs are labelled xval2_<model slug>_* so they never collide with the main-campaign Gemini runs
        model = args.model
        label_prefix = 'xval2_' + model.replace('gemini-', 'gemini').replace('.', '').replace('-', '') + '_'
        extra_args = ['--model', model]
        os.environ['AGENT_MODEL'] = os.environ['BASELINE_MODEL'] = model   # rag/constants.py reads both at import

    if '3' in args.parts.split(',') and label_prefix:
        print('Part 3 (seed-only) replays the seeds of the Gemini campaign: run it with the default family and model'); sys.exit(1)
    if '4' in args.parts.split(',') and label_prefix:
        print('Part 4 (full schema with tools) is implemented for the Gemini agent path: run it with the default family and model'); sys.exit(1)
    dataset = os.path.abspath(args.dataset)
    if not os.environ.get('GEMINI_API_KEY'):
        print('GEMINI_API_KEY not set (source .env first)'); sys.exit(1)
    questions = load_questions(dataset)
    systems = tuple(s.strip() for s in args.systems.split(',') if s.strip())
    unknown = [s for s in systems if s not in SYSTEMS]
    if unknown:
        print(f'unknown systems: {unknown} (known: {sorted(SYSTEMS)})'); sys.exit(1)
    runs = build_matrix(questions, args.iters, smoke=args.smoke, parts=tuple(args.parts.split(',')),
                        tiers=tuple(int(t) for t in args.tiers.split(',')), systems=systems,
                        label_prefix=label_prefix, extra_args=extra_args)

    log_path = os.path.join(dataset, 'output', f'campaign_{args.name}.log')
    manifest_path = os.path.join(dataset, 'output', f'campaign_{args.name}_manifest.json')
    manifest = {'name': args.name, 'dataset': dataset, 'code_commit': git_head(), 'started': datetime.now().isoformat(),
                'iters': args.iters, 'workers': args.workers, 'family': args.family, 'model': model, 'runs': []}
    if os.path.exists(manifest_path):
        try:
            manifest = json.load(open(manifest_path))
            manifest['resumed'] = datetime.now().isoformat()
        except Exception:
            pass
    done_labels = {r['label']: r for r in manifest.get('runs', [])}

    def log(msg):
        line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        with open(log_path, 'a') as f:
            f.write(line + '\n')

    log(f"campaign {args.name}: {len(runs)} runs, dataset={dataset}, commit={manifest.get('code_commit')}")
    # TOKENIZERS_PARALLELISM=false: the HF Rust tokenizer is not fork/thread safe; with
    # several eval workers it otherwise raises "Already borrowed" mid-question.
    env = dict(os.environ, OCG_DATASET_DIR=dataset, PYTHONUNBUFFERED='1',
               TOKENIZERS_PARALLELISM='false', HF_HUB_OFFLINE='1')
    t_campaign = time.time()
    for i, run in enumerate(runs, 1):
        label = run['label']
        subdir = run.get('subdir', 'runs')
        os.makedirs(os.path.join(dataset, 'output', subdir), exist_ok=True)
        prior = existing_run(dataset, label, run['expected'], subdir)
        if prior:
            log(f"[{i}/{len(runs)}] skip {label} (complete: {os.path.basename(prior)})")
            if label not in done_labels:
                manifest['runs'].append({'label': label, 'status': 'skipped-existing', 'path': prior})
            continue
        run_args = list(run['args'])
        if run.get('replay_label'):   # Part 3: the seeds come from the campaign's agent run of the same tier and iteration
            source = existing_run(dataset, run['replay_label'], run['replay_expected'])
            if not source:
                log(f"[{i}/{len(runs)}] SKIP {label}: no complete run {run['replay_label']} to take the seeds from")
                manifest['runs'] = [r for r in manifest['runs'] if r['label'] != label] + [
                    {'label': label, 'status': 'missing-replay-source', 'replay_label': run['replay_label']}]
                continue
            run_args += ['--seed-replay', source]
        if subdir != 'runs':
            run_args += ['--runs-dir', subdir]
        cmd = [PY, os.path.join(REPO, 'eval_exec.py'), '--questions-file', QUESTIONS_FILE,
               '--seed', 'v3', '--workers', str(args.workers), '--label', label] + run_args
        if sys.platform == 'darwin' and os.path.exists('/usr/bin/caffeinate'):
            cmd = ['/usr/bin/caffeinate', '-i'] + cmd   # keep the Mac from idle-sleeping mid-run
        if args.dry_run:
            log(f"[{i}/{len(runs)}] DRY {label}: {' '.join(cmd[2:])}")
            continue
        status, path, attempt = 'failed', None, 0
        for attempt in range(1, args.retries + 2):
            log(f"[{i}/{len(runs)}] start {label} (attempt {attempt}): {' '.join(run_args)}")
            t0 = time.time()
            with open(os.path.join(dataset, 'output', subdir, f'{label}.stdout.log'), 'a') as out:
                rc = subprocess.call(cmd, cwd=REPO, env=env, stdout=out, stderr=subprocess.STDOUT)
            path = existing_run(dataset, label, run['expected'], subdir)
            if rc == 0 and path:
                summary = json.load(open(path)).get('summary', {})
                log(f"    done {label} in {(time.time()-t0)/60:.1f} min rc={rc}: "
                    + '; '.join(f"{k}: {v.get('accuracy')}% acc, {v.get('avg_tokens')} tok/q" for k, v in summary.items()))
                status = 'ok'
                break
            log(f"    FAILED {label} rc={rc} complete_file={bool(path)}; retrying" if attempt <= args.retries
                else f"    FAILED {label} rc={rc}; giving up")
            time.sleep(min(60 * attempt, 180))
        entry = {'label': label, 'part': run['part'], 'system': run['system'], 'tier': run['tier'],
                 'iter': run['iter'], 'status': status, 'attempts': attempt, 'path': path,
                 'finished': datetime.now().isoformat()}
        manifest['runs'] = [r for r in manifest['runs'] if r['label'] != label] + [entry]
        with open(manifest_path, 'w') as f:
            json.dump(manifest, f, indent=2)
    log(f"campaign {args.name} finished in {(time.time()-t_campaign)/60:.1f} min; manifest {manifest_path}")


if __name__ == '__main__':
    main()
