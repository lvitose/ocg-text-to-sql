#!/usr/bin/env python3
"""Report of the seed-only control (paper §6.2, "Seed without tools"): the seeded pipeline without tools against the
agent, the full-schema baseline and the no-seed agent of the September campaign.

Reads the campaign logs (../../main_experiment/runs: p1a_agent, p1a_bfull, p2_noseed) and the seed-only logs
(../seed_only/runs: p3_seedonly), checks that every seed-only question answered from the very seed
its paired agent run received, and writes a markdown report + JSON with, per tier:
  * EX per iteration, mean ± sample sd; paired percentile-bootstrap 95 % CI of the difference to each other
    arm (per-question mean pass rate over iterations, 10 000 resamples) and exact McNemar on majority votes
  * tokens per question = the arm's own LLM calls + the decomposer call that built the seed
  * LLM calls and post-check rewrites per question, empty answers
  * the fixed 49 OCG-14 questions across the three tiers (EX, tokens, growth 32/14)
  * EX by seed completeness (does the seed hold every gold column), when seed_recall_v4.json is at hand
The pass rule, the token split, the bootstrap and the McNemar test are those of paper_numbers_v4.py.

usage: python seed_only_report.py [--out report.md]      (defaults: the folders of this record, output seed_only_report.md/.json here)
"""
import argparse, glob, json, os, random, re, statistics as st
from collections import defaultdict
from math import comb

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..', '..'))   # the folder that holds config/ and release_logs/
TIERS = (14, 24, 32)
SUPERSET_PREFIX = 'All expected rows found (generated has'   # comparator rule set v1 superset-rows verdict; not accepted in v1.1


def passed(rec):
    ok = bool(rec['pass'])
    return False if ok and str(rec.get('detail') or '').startswith(SUPERSET_PREFIX) else ok


def split(rec):
    s = rec.get('tokens_split') or {}; dec = s.get('decomposer') or {}
    own = s.get('total', rec.get('tokens', 0)); dtot = dec.get('total', 0)
    return dict(own=own, decomp=dtot, all=own + dtot, calls=s.get('calls', 0))


def mean(x): return sum(x) / len(x) if x else 0.0


def mcnemar(a, b):
    ids = sorted(set(a) & set(b)); bb = cc = 0
    for q in ids:
        pa = sum(a[q]) > len(a[q]) / 2; pb = sum(b[q]) > len(b[q]) / 2
        if pa and not pb: bb += 1
        if pb and not pa: cc += 1
    n = bb + cc
    p = 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(bb, cc) + 1)) / 2 ** n)
    return dict(n=len(ids), b=bb, c=cc, p=round(p, 3))


def boot_ci(a, b, seed=1, B=10000):
    ids = sorted(set(a) & set(b)); diffs = [mean(a[q]) - mean(b[q]) for q in ids]; rnd = random.Random(seed)
    boots = sorted(100 * mean(rnd.choices(diffs, k=len(diffs))) for _ in range(B))
    return dict(n=len(ids), diff=round(100 * mean(diffs), 1), lo=round(boots[int(0.025 * B)], 1), hi=round(boots[int(0.975 * B) - 1], 1))


def load(runs_dir, pattern):
    """{(system, tier, iter): run dict} for the run logs whose label matches `pattern` exactly (latest file wins)."""
    out = {}
    for p in sorted(glob.glob(os.path.join(runs_dir, 'run_*.json'))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        m = pattern.match(str(d.get('label') or ''))
        if m:
            d['_path'] = p; out[(m['system'], int(m['tier']), int(m['iter']))] = d
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--questions', default=os.path.join(ROOT, 'config', 'ocg120_benchmark.yaml'))
    ap.add_argument('--runs', default=os.path.join(HERE, '..', '..', 'main_experiment', 'runs'), help='campaign logs')
    ap.add_argument('--seedonly-runs', default=os.path.join(HERE, '..', 'seed_only', 'runs'), help='seed-only logs')
    ap.add_argument('--prefix', default='', help='label prefix of the seed-only runs, if any')
    ap.add_argument('--recall', default=os.path.join(HERE, '..', '..', 'main_experiment', 'aggregation', 'seed_recall_v4.json'))
    ap.add_argument('--out', default=os.path.join(HERE, 'seed_only_report.md'))
    a = ap.parse_args()
    camp = load(a.runs, re.compile(r'^(?:p1a|p2)_(?P<system>agent|bfull|noseed)_ocg(?P<tier>\d+)_iter(?P<iter>\d)$'))
    so = load(a.seedonly_runs, re.compile('^' + re.escape(a.prefix) + r'p3_(?P<system>seedonly)_ocg(?P<tier>\d+)_iter(?P<iter>\d)$'))
    if not so:
        print('no seed-only runs found'); return
    import yaml
    questions = {q['id']: q for q in yaml.safe_load(open(a.questions))['questions']}
    t14 = {q for q, v in questions.items() if int(v.get('min_schema_size', 14)) == 14}
    recall = {}
    if a.recall and os.path.exists(a.recall):
        recall = {(r['tier'], r['iter'], r['id']): bool(r['complete']) for r in json.load(open(a.recall))['records']}
    key = {'agent': 'agent', 'noseed': 'agent', 'seedonly': 'agent', 'bfull': 'baseline'}
    L = [f"# Seed-only ablation (Part 3) — {len(so)} run(s)" + (f", label prefix '{a.prefix}'" if a.prefix else ''), '']
    report = {'tiers': {}, 'checks': {}, 'fixed49': {}}

    # ---- checks: the arm, the model, the graph and, question by question, the seed
    problems, n_seed, served = [], 0, {}
    for (_, tier, it), d in sorted(so.items()):
        # the model version the API reported for every call (recorded by the harness for this arm)
        sm = d.get('served_models')
        if not sm:
            problems.append(f"{d['label']}: the served model version was not recorded")
        for mv, n in (sm or {}).items():
            served[mv] = served.get(mv, 0) + n
            if not re.fullmatch(re.escape(str(d.get('agent_model'))) + r'(-\d+)?', str(mv)):
                problems.append(f"{d['label']}: {n} call(s) answered by {mv!r}, requested {d.get('agent_model')!r}")
        n_calls = sum(((r['agent'].get('tokens_split') or {}).get('calls', 0)) for r in d['results'])
        if sm and sum(sm.values()) != n_calls:
            problems.append(f"{d['label']}: served-model counts cover {sum(sm.values())} calls, the token split {n_calls}")
        ag = camp.get(('agent', tier, it))
        if d.get('arm') != 'seed_only': problems.append(f"{d['label']}: header arm is {d.get('arm')!r}")
        if ag is None: problems.append(f"{d['label']}: no campaign agent run of tier {tier}, iteration {it}"); continue
        if (d.get('seed_replay') or {}).get('label') != ag['label']: problems.append(f"{d['label']}: seeds replayed from {(d.get('seed_replay') or {}).get('label')!r}, not {ag['label']!r}")
        if d.get('knowledge_graph_sha256') != ag.get('knowledge_graph_sha256'): problems.append(f"{d['label']}: knowledge graph differs from the agent run")
        if d.get('agent_model') != ag.get('agent_model'): problems.append(f"{d['label']}: model {d.get('agent_model')} against the agent's {ag.get('agent_model')}")
        seeds = {r['id']: r['agent'].get('seed') for r in ag['results']}
        for r in d['results']:
            n_seed += 1
            if r['agent'].get('seed') != seeds.get(r['id']): problems.append(f"{d['label']} {r['id']}: seed differs from the agent run's")
            real = [c for c in (r['agent'].get('tool_log') or []) if not c.get('forced') and not str(c.get('name', '')).startswith('_')]
            if real or r['agent'].get('rounds'): problems.append(f"{d['label']} {r['id']}: tool activity in a seed-only run")
    report['checks'] = {'seeds_compared': n_seed, 'served_models': served, 'problems': problems}
    L += ['## Checks', '', f"- {n_seed} seed-only answers compared with their paired agent run: " + ('every seed byte-identical, no tool call, same model and graph.' if not problems else f"{len(problems)} PROBLEM(S):")]
    L += [f"  - {p}" for p in problems[:20]]
    L += [f"- Model version reported by the API, calls: " + (', '.join(f"{k}: {v}" for k, v in sorted(served.items())) or 'not recorded'), '']

    # ---- per tier
    L += ['## Accuracy and tokens per tier (full answerable pool)', '',
          '| Tier | N | iters | Seed-only EX per iter | Seed-only EX | Agent EX | Baseline EX | No-seed EX | Δ vs agent (95 % CI) | b/c (p) | Δ vs baseline (95 % CI) | Δ vs no-seed (95 % CI) | Seed-only tok/q | Agent tok/q | Baseline tok/q | No-seed tok/q |',
          '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for tier in TIERS:
        its = sorted(i for (_, t, i) in so if t == tier)
        if not its: continue
        ids_so = {i: {r['id'] for r in so[('seedonly', tier, i)]['results']} for i in its}
        def cell(system, runs):
            # every arm on the questions the seed-only run of the same iteration answered (all of them in a full run)
            ds_ = [dict(runs[(system, tier, i)], results=[r for r in runs[(system, tier, i)]['results'] if r['id'] in ids_so[i]])
                   for i in its if (system, tier, i) in runs]
            ds_ = [d for d in ds_ if d['results']]
            if not ds_: return None
            k = key[system]; pq = defaultdict(list); per_iter = []; toks = []; calls = []; rew = 0; emp = 0; n = 0; ok_first = 0; ok_rew = 0
            for d in ds_:
                per_iter.append(100 * mean([passed(r[k]) for r in d['results']]))
                for r in d['results']:
                    n += 1; pq[r['id']].append(passed(r[k])); s = split(r[k]); toks.append(s); calls.append(s['calls'])
                    tl = r[k].get('tool_log') or []
                    rewritten = any(c.get('name') == 'post_check' for c in tl) if k == 'agent' else (len(r[k].get('retry_log') or []) > 1)
                    rew += rewritten
                    # correct as first written (the post-check found nothing to send back) / correct only after a rewrite
                    ok_first += passed(r[k]) and not rewritten; ok_rew += passed(r[k]) and rewritten
                    emp += any(c.get('name') == '_all_retries_failed' for c in tl) if k == 'agent' else (not (r[k].get('sql') or '').strip())
            return dict(pq=dict(pq), per_iter=[round(x, 1) for x in per_iter], ex=mean(per_iter), sd=(st.stdev(per_iter) if len(per_iter) > 1 else 0.0),
                        tok_all=mean([t['all'] for t in toks]), tok_own=mean([t['own'] for t in toks]), tok_dec=mean([t['decomp'] for t in toks]),
                        calls=mean(calls), rewrites_pct=100 * rew / n, empties=emp, n_q=len(ds_[0]['results']), iters=len(ds_),
                        ok_first_pct=100 * ok_first / n, ok_rewritten_pct=100 * ok_rew / n)
        S = cell('seedonly', so); A = cell('agent', camp); Bf = cell('bfull', camp); NS = cell('noseed', camp)
        def d_ci(other): return boot_ci(S['pq'], other['pq']) if other else None
        ca, cb, cn = d_ci(A), d_ci(Bf), d_ci(NS); mc = mcnemar(S['pq'], A['pq']) if A else None
        f_ex = lambda c: f"{c['ex']:.1f} ± {c['sd']:.1f}" if c else '—'
        f_ci = lambda c: f"{c['diff']:+.1f} ({c['lo']:+.1f}, {c['hi']:+.1f})" if c else '—'
        f_tk = lambda c: f"{c['tok_all'] / 1000:.1f} k" if c else '—'
        L.append(f"| OCG-{tier} | {S['n_q']} | {','.join(map(str, its))} | {' / '.join(map(str, S['per_iter']))} | {f_ex(S)} | {f_ex(A)} | {f_ex(Bf)} | {f_ex(NS)} | {f_ci(ca)} | "
                 + (f"{mc['b']}/{mc['c']} ({mc['p']:.3f})" if mc else '—') + f" | {f_ci(cb)} | {f_ci(cn)} | {f_tk(S)} | {f_tk(A)} | {f_tk(Bf)} | {f_tk(NS)} |")
        report['tiers'][f'OCG-{tier}'] = {'iters': its, 'seedonly': {k: v for k, v in S.items() if k != 'pq'}, 'agent': {k: v for k, v in (A or {}).items() if k != 'pq'},
                                          'bfull': {k: v for k, v in (Bf or {}).items() if k != 'pq'}, 'noseed': {k: v for k, v in (NS or {}).items() if k != 'pq'},
                                          'ci_vs_agent': ca, 'mcnemar_vs_agent': mc, 'ci_vs_bfull': cb, 'ci_vs_noseed': cn}
    L += ['', 'Δ is the seed-only EX minus the other arm\'s, on the iterations listed (the agent on the same iterations, so each pair shares its seed). '
          'b/c: seed-only passes and the agent fails / the reverse, majority vote. Tokens per question include the decomposer call that built the seed '
          '(for the seed-only arm the call recorded in the paired agent run).', '']

    L += ['## How the answers were produced', '', '| Tier | Arm | LLM calls / question | own tokens / question | decomposer tokens | questions with a post-check rewrite | correct as first written | correct only after a rewrite | empty answers |', '|---|---|---|---|---|---|---|---|---|']
    for tier in TIERS:
        row = report['tiers'].get(f'OCG-{tier}')
        if not row: continue
        for name, c in (('Seed-only', row['seedonly']), ('Agent', row['agent']), ('Baseline', row['bfull']), ('No-seed', row['noseed'])):
            if c: L.append(f"| OCG-{tier} | {name} | {c['calls']:.2f} | {c['tok_own'] / 1000:.1f} k | {c['tok_dec'] / 1000:.1f} k | {c['rewrites_pct']:.1f} % | {c['ok_first_pct']:.1f} % | {c['ok_rewritten_pct']:.1f} % | {c['empties']} |")
    L += ['', 'A rewrite is requested by the post-check every system shares: when the query names a column the schema does not have, or fails, or returns nothing, '
          'the model is told so (with the nearest existing column name when there is one) and writes the query again, up to five attempts. '
          '"Correct as first written" counts the answers that passed with no such request; with no tools, the rest of the seed-only arm\'s correct answers came through that feedback.', '']

    # ---- fixed 49 questions across tiers
    L += ['', '## The same 49 OCG-14 questions on the three tiers', '', '| Arm | OCG-14 | OCG-24 | OCG-32 | token growth 32/14 |', '|---|---|---|---|---|']
    for system, runs, name in (('seedonly', so, 'Seed-only'), ('agent', camp, 'Agent (full-pool runs)'), ('noseed', camp, 'No-seed'), ('bfull', camp, 'Baseline (full-pool runs)')):
        vals = {}
        for tier in TIERS:
            its = sorted(i for (_, t, i) in so if t == tier)
            answered = {i: {r['id'] for r in so[('seedonly', tier, i)]['results']} for i in its}   # same questions for every arm
            recs = [r[key[system]] for i in its if (system, tier, i) in runs for r in runs[(system, tier, i)]['results'] if r['id'] in t14 and r['id'] in answered[i]]
            if recs: vals[tier] = (100 * mean([passed(r) for r in recs]), mean([split(r)['all'] for r in recs]))
        if vals:
            growth = f"{vals[32][1] / vals[14][1]:.2f} ×" if 14 in vals and 32 in vals else '—'
            report['fixed49'][system] = {str(t): {'ex': round(v[0], 1), 'tokens': round(v[1])} for t, v in vals.items()}
            L.append(f"| {name} | " + ' | '.join(f"{vals[t][0]:.1f} %, {vals[t][1] / 1000:.1f} k" if t in vals else '—' for t in TIERS) + f" | {growth} |")
    L += ['', 'For the agent and the baseline these rows come from their full-pool runs restricted to the 49 questions; the scaling-control runs of the paper (Part 1C) are separate runs of the same questions.', '']

    # ---- seed completeness
    if recall:
        L += ['## EX by seed completeness (does the seed hold every gold column)', '', '| Tier | seed complete: n | Seed-only EX | Agent EX | seed incomplete: n | Seed-only EX | Agent EX |', '|---|---|---|---|---|---|---|']
        pool = {True: [[], []], False: [[], []]}
        for tier in TIERS:
            by = {True: [[], []], False: [[], []]}
            for (_, t, it), d in so.items():
                ag = camp.get(('agent', t, it))
                if t != tier or ag is None: continue
                apass = {r['id']: passed(r['agent']) for r in ag['results']}
                for r in d['results']:
                    c = recall.get((tier, it, r['id']))
                    if c is None: continue
                    by[c][0].append(passed(r['agent'])); by[c][1].append(apass[r['id']]); pool[c][0].append(passed(r['agent'])); pool[c][1].append(apass[r['id']])
            if by[True][0] or by[False][0]:
                L.append(f"| OCG-{tier} | {len(by[True][0])} | {100 * mean(by[True][0]):.1f} % | {100 * mean(by[True][1]):.1f} % | {len(by[False][0])} | {100 * mean(by[False][0]):.1f} % | {100 * mean(by[False][1]):.1f} % |")
        L.append(f"| pooled | {len(pool[True][0])} | {100 * mean(pool[True][0]):.1f} % | {100 * mean(pool[True][1]):.1f} % | {len(pool[False][0])} | {100 * mean(pool[False][0]):.1f} % | {100 * mean(pool[False][1]):.1f} % |")
        report['by_seed_completeness'] = {str(c): {'n': len(pool[c][0]), 'seedonly_ex': round(100 * mean(pool[c][0]), 1), 'agent_ex': round(100 * mean(pool[c][1]), 1)} for c in (True, False)}
        L += ['', 'Completeness is the record of seed_recall_v4 for the paired agent run (same seed).', '']
        # what the tools recover on incomplete seeds (the counts quoted in §6.2)
        inc_so, inc_ag = pool[False]
        missed = [i for i, ok in enumerate(inc_so) if not ok]
        rec = dict(incomplete=len(inc_so), seedonly_correct=sum(inc_so), agent_correct=sum(inc_ag), seedonly_missed=len(missed),
                   agent_correct_of_missed=sum(inc_ag[i] for i in missed), seedonly_only=sum(1 for i, ok in enumerate(inc_so) if ok and not inc_ag[i]))
        report['tool_recovery_on_incomplete_seeds'] = rec
        L += [f"Of the {rec['incomplete']} evaluations that start from an incomplete seed, the seed-only control answers {rec['seedonly_correct']} correctly and the agent {rec['agent_correct']}; "
              f"the agent answers {rec['agent_correct_of_missed']} of the {rec['seedonly_missed']} that the control misses "
              f"({100 * rec['agent_correct_of_missed'] / max(1, rec['seedonly_missed']):.0f} %), and {rec['seedonly_only']} are correct for the control only.", '']

    L += ['## Run provenance', ''] + [f"- {d['label']}: {os.path.basename(d['_path'])} | seeds of {(d.get('seed_replay') or {}).get('label')} | prompt {str(d.get('seed_only_system_prompt_sha256'))[:12]} | KG {str(d.get('knowledge_graph_sha256'))[:12]} | {d.get('timestamp', '')[:16]}" for _, d in sorted(so.items())]
    text = '\n'.join(L)
    out = a.out
    open(out, 'w').write(text + '\n'); json.dump(report, open(out[:-3] + '.json', 'w'), indent=1)
    print(text); print(f"\nsaved {out} (+ .json)")


if __name__ == '__main__':
    main()
