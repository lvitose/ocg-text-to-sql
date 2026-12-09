#!/usr/bin/env python3
"""Aggregate a paper re-run campaign into the numbers the paper reports.

Reads <dataset>/output/runs/run_*_<label>.json produced by run_paper_campaign.py (or the
run logs in the directory given with --runs, e.g. release_logs/paper_logs/main_experiment/runs)
and writes a markdown report + JSON with, per part / system / tier:
  * EX accuracy per iteration, mean ± sd, majority-vote accuracy
  * McNemar exact test (majority votes) agent vs each baseline / no-seed, with b/c
  * tokens: total, prompt, output, unattributed (thinking), decomposer; latency;
    attempts (baseline retries, agent post-check rewrites); tool calls
  * strict exact-value multiset EX (re-executed in DuckDB, all gold variants)
  * Part 1C growth factors (OCG-32 / OCG-14 tokens on the same questions)

usage: OCG_DATASET_DIR=<dataset> python scripts/eval/aggregate_paper_campaign.py \
           --dataset <dataset> [--runs <dir>] [--prefix p] [--out report.md] [--no-strict]
"""
import argparse
import collections
import glob
import json
import math
import os
import re
import statistics
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)

LABEL_RE = re.compile(r'^(?P<pre>smoke_)?(?P<part>p1a|p1c|p2)_(?P<system>agentv4|agent|bfull|blegacy|noseed)_ocg(?P<tier>\d+)(?P<sch>_sch14)?_iter(?P<iter>\d+)$')
SYS_NAME = {'agent': 'Agent (seed v3 + tools v1)', 'agentv4': 'Agent v4 (qwen3 seed + tools v2)',
            'bfull': 'Baseline full-info', 'blegacy': 'Baseline legacy dump', 'noseed': 'Agent no-seed'}


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p-value from discordant counts."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def mean(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else float('nan')


def sd(xs):
    xs = [x for x in xs if x is not None]
    return statistics.stdev(xs) if len(xs) > 1 else 0.0


def load_runs(runs_dir, prefix):
    runs = {}
    for p in sorted(glob.glob(os.path.join(runs_dir, 'run_*.json'))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        m = LABEL_RE.match(d.get('label') or '')
        if not m or (prefix and not (d['label'].startswith(prefix))):
            continue
        key = (m['part'], m['system'], int(m['tier']), int(m['iter']))
        mode = 'baseline' if m['system'] in ('bfull', 'blegacy') else 'agent'
        recs = {}
        for r in d['results']:
            rec = r.get(mode)
            if rec is None:
                continue
            split = rec.get('tokens_split') or {}
            attempts = (len(rec.get('retry_log') or []) if mode == 'baseline'
                        else 1 + sum(1 for c in (rec.get('tool_log') or []) if c.get('name') == 'post_check'))
            recs[r['id']] = {
                'pass': bool(rec.get('pass')), 'sql': rec.get('sql') or '', 'tokens': rec.get('tokens', 0),
                'prompt': split.get('prompt'), 'output': split.get('output'), 'unattributed': split.get('unattributed'),
                'decomposer': (split.get('decomposer') or {}).get('total') if split.get('decomposer') else None,
                'time': rec.get('time', 0), 'tools': rec.get('tools', 0) if mode == 'agent' else None,
                'attempts': attempts, 'expected_sql': r.get('expected_sql'),
            }
        runs[key] = {'path': p, 'records': recs, 'meta': {k: d.get(k) for k in
                     ('baseline_info_level', 'baseline_values_cap', 'baseline_values_complete_below',
                      'baseline_prompt_sha256', 'knowledge_graph_sha256', 'agent_model', 'baseline_model')}}
    return runs


def strict_rescore(runs, questions, dataset):
    """Exact-value multiset EX, re-executed against the tier DuckDB, any gold variant."""
    os.environ.setdefault('OCG_DATASET_DIR', dataset)
    from eval_exec import create_duckdb, execute_sql
    def num(v):
        try:
            if isinstance(v, bool):
                return None
            return float(v)
        except Exception:
            return None
    def exact(a, b):
        if a is None or b is None:
            return a is None and b is None
        na, nb = num(a), num(b)
        if na is not None and nb is not None:
            return math.isclose(na, nb, rel_tol=1e-9, abs_tol=1e-9)
        return str(a).strip() == str(b).strip()
    def mseq(exp, gen):
        if len(exp) != len(gen):
            return False
        used = [False] * len(gen)
        for e in exp:
            hit = False
            for i, g in enumerate(gen):
                if not used[i] and len(e) == len(g) and all(exact(x, y) for x, y in zip(e, g)):
                    used[i] = True; hit = True; break
            if not hit:
                return False
        return True
    cons, gold = {}, {}
    out = {}
    for key, run in runs.items():
        tier = key[2]
        if tier not in cons:
            cons[tier] = create_duckdb(schema_size=tier)
        con = cons[tier]
        for qid, rec in run['records'].items():
            if (tier, qid) not in gold:
                gold[(tier, qid)] = [r for s in questions[qid]['expected_sql'] for r in [execute_sql(con, s)[0]] if r is not None]
            gen = execute_sql(con, rec['sql'])[0] if rec['sql'].strip() else None
            rec['strict'] = bool(gen is not None and any(mseq(g, gen) for g in gold[(tier, qid)]))
        out[key] = sum(r['strict'] for r in run['records'].values()) / max(1, len(run['records']))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dataset', required=True)
    ap.add_argument('--runs', default=None, help='directory with the run logs (default: <dataset>/output/runs)')
    ap.add_argument('--prefix', default='', help="label prefix filter, e.g. 'smoke_' or 'p'")
    ap.add_argument('--out', default=None)
    ap.add_argument('--no-strict', action='store_true')
    args = ap.parse_args()
    dataset = os.path.abspath(args.dataset)
    import yaml
    questions = {q['id']: q for q in yaml.safe_load(open(os.path.join(dataset, 'config', 'ocg120_benchmark.yaml')))['questions']}
    runs = load_runs(os.path.abspath(args.runs) if args.runs else os.path.join(dataset, 'output', 'runs'), args.prefix)
    if not runs:
        print('no runs found'); return
    strict = {} if args.no_strict else strict_rescore(runs, questions, dataset)

    # group by (part, system, tier) -> iterations
    groups = collections.defaultdict(dict)
    for (part, system, tier, it), run in runs.items():
        groups[(part, system, tier)][it] = run
    lines = [f"# Campaign aggregate — {len(runs)} runs" + (f" (labels starting with '{args.prefix}')" if args.prefix else ''), '']
    report = {'groups': {}, 'mcnemar': [], 'growth': {}}

    def majority(g):
        iters = sorted(g)
        qids = set.intersection(*[set(g[i]['records']) for i in iters]) if iters else set()
        need = len(iters) / 2
        return {q: sum(g[i]['records'][q]['pass'] for i in iters) > need for q in qids}, qids

    lines += ['## Accuracy and cost per part / system / tier', '',
              '| Part | System | Tier | Iters | EX per iter | EX mean ± sd | EX majority | strict EX | tok/q | prompt | output | thinking* | decomp | s/q | attempts | tools |',
              '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for (part, system, tier), g in sorted(groups.items()):
        iters = sorted(g)
        accs = [100 * sum(r['pass'] for r in g[i]['records'].values()) / len(g[i]['records']) for i in iters]
        mv, qids = majority(g)
        recs = [r for i in iters for r in g[i]['records'].values()]
        st = [100 * strict[(part, system, tier, i)] for i in iters if (part, system, tier, i) in strict]
        row = {
            'iters': len(iters), 'n_q': len(qids), 'acc_per_iter': [round(a, 1) for a in accs],
            'acc_mean': round(mean(accs), 1), 'acc_sd': round(sd(accs), 1),
            'acc_majority': round(100 * sum(mv.values()) / max(1, len(mv)), 1),
            'strict_mean': round(mean(st), 1) if st else None,
            'tokens': round(mean([r['tokens'] for r in recs])), 'prompt': round(mean([r['prompt'] for r in recs])) if any(r['prompt'] is not None for r in recs) else None,
            'output': round(mean([r['output'] for r in recs])) if any(r['output'] is not None for r in recs) else None,
            'unattributed': round(mean([r['unattributed'] for r in recs])) if any(r['unattributed'] is not None for r in recs) else None,
            'decomposer': round(mean([r['decomposer'] for r in recs])) if any(r['decomposer'] is not None for r in recs) else None,
            'time': round(mean([r['time'] for r in recs]), 1), 'attempts': round(mean([r['attempts'] for r in recs]), 2),
            'tools': round(mean([r['tools'] for r in recs]), 1) if any(r['tools'] is not None for r in recs) else None,
            'meta': g[iters[0]]['meta'],
        }
        report['groups'][f'{part}/{system}/{tier}'] = row
        f = lambda v: '' if v is None else v
        lines.append(f"| {part} | {SYS_NAME[system]} | OCG-{tier} | {row['iters']} | {'/'.join(str(a) for a in row['acc_per_iter'])} | "
                     f"{row['acc_mean']} ± {row['acc_sd']} | {row['acc_majority']} | {f(row['strict_mean'])} | {row['tokens']:,} | "
                     f"{f(row['prompt'])} | {f(row['output'])} | {f(row['unattributed'])} | {f(row['decomposer'])} | {row['time']} | {row['attempts']} | {f(row['tools'])} |")
    lines += ['', '*thinking = total − prompt − output (SDK 0.8.6 does not expose thoughts_token_count separately).', '']

    lines += ['## McNemar (majority vote over iterations, exact two-sided)', '',
              '| Part | Tier | Comparison | A pass / B fail (b) | A fail / B pass (c) | p |', '|---|---|---|---|---|---|']
    for (part, system, tier), g in sorted(groups.items()):
        if system != 'agent':
            continue
        mv_a, _ = majority(g)
        for other in ('bfull', 'blegacy', 'noseed', 'agentv4'):
            og = groups.get((part, other, tier))
            if not og:
                continue
            mv_b, _ = majority(og)
            common = sorted(set(mv_a) & set(mv_b))
            b = sum(1 for q in common if mv_a[q] and not mv_b[q])
            c = sum(1 for q in common if not mv_a[q] and mv_b[q])
            p = mcnemar_exact(b, c)
            report['mcnemar'].append({'part': part, 'tier': tier, 'a': 'agent', 'b': other, 'b_count': b, 'c_count': c, 'p': p, 'n': len(common)})
            lines.append(f"| {part} | OCG-{tier} | agent vs {SYS_NAME[other]} (n={len(common)}) | {b} | {c} | {p:.3f} |")

    # Part 1C growth: tokens on the tier-14 questions across tiers
    t14 = {q for q, v in questions.items() if int(v.get('min_schema_size', 14)) == 14}
    lines += ['', '## Part 1C — same OCG-14 questions across tiers (tokens/q, EX)', '',
              '| System | OCG-14 | OCG-24 | OCG-32 | growth 32/14 |', '|---|---|---|---|---|']
    for system in ('agent', 'bfull', 'blegacy'):
        vals = {}
        for tier in (14, 24, 32):
            g = groups.get(('p1c', system, tier)) or (groups.get(('p1a', system, 14)) if tier == 14 else None)
            if not g:
                continue
            recs = [r for i in g for q, r in g[i]['records'].items() if q in t14]
            if recs:
                vals[tier] = (round(mean([r['tokens'] for r in recs])), round(100 * mean([r['pass'] for r in recs]), 1))
        if vals:
            growth = round(vals[32][0] / vals[14][0], 2) if 14 in vals and 32 in vals else ''
            report['growth'][system] = {'tokens': {t: v[0] for t, v in vals.items()}, 'ex': {t: v[1] for t, v in vals.items()}, 'growth_32_14': growth}
            lines.append(f"| {SYS_NAME[system]} | " + ' | '.join(f"{vals[t][0]:,} tok, {vals[t][1]}%" if t in vals else '' for t in (14, 24, 32)) + f" | {growth} |")

    lines += ['', '## Run provenance', '']
    for (part, system, tier, it), run in sorted(runs.items()):
        m = run['meta']
        lines.append(f"- {part} {system} OCG-{tier} iter{it}: {os.path.basename(run['path'])}"
                     + (f" | baseline {m['baseline_info_level']} cap={m['baseline_values_cap']} complete<{m['baseline_values_complete_below']} prompt {str(m['baseline_prompt_sha256'])[:12]}" if m.get('baseline_info_level') else '')
                     + f" | KG {str(m['knowledge_graph_sha256'])[:12]}")
    text = '\n'.join(lines)
    out = args.out or os.path.join(dataset, 'output', f"aggregate_{args.prefix or 'all'}.md")
    open(out, 'w').write(text)
    json.dump(report, open(out[:-3] + '.json', 'w'), indent=2)
    print(text)
    print(f"\nsaved {out} (+ .json)")


if __name__ == '__main__':
    main()
