#!/usr/bin/env python3
"""Report of the full-schema-with-tools control (paper §6.2, "Full schema with tools"): the agent with the baseline's
schema dump in place of the seed, against the agent, the full-schema baseline, the no-seed agent and the seed-only control.

Reads the campaign logs (../../main_experiment/runs), the seed-only logs (../seed_only/runs) and the logs of this control
(../full_schema_tools/runs: p4_fullschematools), checks each run against its paired campaign runs and writes a markdown
report + JSON. The pass rule, the token split, the paired bootstrap and the McNemar test are those of seed_only_report.py
in this folder (= paper_numbers_v4.py).

usage: python full_schema_tools_report.py [--out report.md]      (defaults: the folders of this record, output full_schema_tools_report.md/.json here)
"""
import argparse, hashlib, json, os, re, statistics as st, sys
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..', '..'))   # the folder that holds config/ and release_logs/
sys.path.insert(0, HERE)
from seed_only_report import passed, split, mean, mcnemar, boot_ci, load, TIERS

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--questions', default=os.path.join(ROOT, 'config', 'ocg120_benchmark.yaml'))
    ap.add_argument('--runs', default=os.path.join(HERE, '..', '..', 'main_experiment', 'runs'), help='campaign logs')
    ap.add_argument('--baseline-prompts', default=os.path.join(HERE, '..', '..', 'main_experiment', 'baseline_prompts'))
    ap.add_argument('--seedonly-runs', default=os.path.join(HERE, '..', 'seed_only', 'runs'))
    ap.add_argument('--control-runs', default=os.path.join(HERE, '..', 'full_schema_tools', 'runs'))
    ap.add_argument('--control-prompts', default=os.path.join(HERE, '..', 'full_schema_tools', 'prompts'))
    ap.add_argument('--out', default=os.path.join(HERE, 'full_schema_tools_report.md'))
    a = ap.parse_args()
    camp = load(a.runs, re.compile(r'^(?:p1a|p2)_(?P<system>agent|bfull|noseed)_ocg(?P<tier>\d+)_iter(?P<iter>\d)$'))
    so = load(a.seedonly_runs, re.compile(r'^p3_(?P<system>seedonly)_ocg(?P<tier>\d+)_iter(?P<iter>\d)$'))
    fst = load(a.control_runs, re.compile(r'^p4_(?P<system>fullschematools)_ocg(?P<tier>\d+)_iter(?P<iter>\d)$'))
    runs = {**camp, **so, **fst}
    import yaml
    questions = {q['id']: q for q in yaml.safe_load(open(a.questions))['questions']}
    t14 = {q for q, v in questions.items() if int(v.get('min_schema_size', 14)) == 14}
    key = {'agent': 'agent', 'noseed': 'agent', 'seedonly': 'agent', 'fullschematools': 'agent', 'bfull': 'baseline'}
    names = {'fullschematools': 'Full schema + tools', 'agent': 'Agent (seed + tools)', 'bfull': 'Baseline (full schema, no tools)', 'noseed': 'No-seed agent', 'seedonly': 'Seed only'}
    L = [f"# Full schema with tools (Part 4): {len(fst)} runs", '']; report = {'tiers': {}, 'fixed49': {}, 'checks': {}}

    # ---- checks
    problems, served, n_ans, n_calls_all = [], Counter(), 0, 0; sp_sha = set()
    for (_, tier, it), d in sorted(fst.items()):
        if d.get('arm') != 'full_schema_tools': problems.append(f"{d['label']}: header arm is {d.get('arm')!r}")
        sm = d.get('served_models') or {}; served.update(sm)
        for mv in sm:
            if not re.fullmatch(re.escape(str(d.get('agent_model'))) + r'(-\d+)?', str(mv)): problems.append(f"{d['label']}: calls answered by {mv!r}")
        n_calls = sum(((r['agent'].get('tokens_split') or {}).get('calls', 0)) for r in d['results']); n_calls_all += n_calls
        if sum(sm.values()) != n_calls: problems.append(f"{d['label']}: served-model counts cover {sum(sm.values())} calls, the token split {n_calls}")
        ag, bf = camp.get(('agent', tier, it)), camp.get(('bfull', tier, it))
        if ag is None or bf is None: problems.append(f"{d['label']}: campaign agent or baseline run missing"); continue
        if d.get('knowledge_graph_sha256') != ag.get('knowledge_graph_sha256'): problems.append(f"{d['label']}: knowledge graph differs from the agent run")
        if d.get('agent_model') != ag.get('agent_model'): problems.append(f"{d['label']}: model differs from the agent run")
        # the context must be, byte for byte, the schema part of the prompt the paired baseline run archived
        bp = open(os.path.join(a.baseline_prompts, os.path.basename(bf['_path'])[:-5] + '_baseline_prompt.txt')).read()
        if hashlib.sha256(bp.encode()).hexdigest() != bf.get('baseline_prompt_sha256'): problems.append(f"{bf['label']}: archived baseline prompt does not match its header hash")
        if bp[bp.index('# Database Schema'):] != open(os.path.join(a.control_prompts, os.path.basename(d['_path'])[:-5] + '_fullschematools_context.txt')).read(): problems.append(f"{d['label']}: context differs from the schema part of the baseline prompt")
        if {r['id'] for r in d['results']} != {r['id'] for r in ag['results']}: problems.append(f"{d['label']}: question set differs from the agent run")
        sp_sha.add(d.get('full_schema_tools_system_prompt_sha256'))
        ctx_path = os.path.join(a.control_prompts, os.path.basename(d['_path'])[:-5] + '_fullschematools_context.txt')
        if hashlib.sha256(open(ctx_path, 'rb').read()).hexdigest() != d.get('full_schema_tools_context_sha256'): problems.append(f"{d['label']}: archived context file does not match the header hash")
        for r in d['results']:
            n_ans += 1; x = r['agent']
            if ((x.get('tokens_split') or {}).get('decomposer') or {}).get('total'): problems.append(f"{d['label']} {r['id']}: a decomposer call was recorded")
            if not str(x.get('seed', '')).startswith('[full schema context'): problems.append(f"{d['label']} {r['id']}: context marker missing")
    for tier in TIERS:
        shas = {d.get('full_schema_tools_context_sha256') for (_, t, i), d in fst.items() if t == tier}
        if len(shas) > 1: problems.append(f"OCG-{tier}: the context differs between iterations")
    if len(sp_sha) != 1: problems.append(f"system prompt differs between runs: {sp_sha}")
    report['checks'] = {'answers': n_ans, 'calls': n_calls_all, 'served_models': dict(served), 'system_prompt_sha256': sorted(sp_sha), 'problems': problems}
    L += ['## Checks', '', f"- {len(fst)} runs, {n_ans} answers, {n_calls_all} LLM calls. " + ('Same questions, model and knowledge graph as the paired agent run; context byte-identical to the schema part of the prompt of the paired baseline run; one system prompt in every run; one context per tier; no decomposer call.' if not problems else f"{len(problems)} PROBLEM(S):")]
    L += [f"  - {p}" for p in problems[:30]]
    L += ['- Model version reported by the API, calls: ' + ', '.join(f"{k}: {v}" for k, v in sorted(served.items())), '']

    def cell(system, tier, ids=None):
        ds_ = [runs[(system, tier, i)] for i in (1, 2, 3) if (system, tier, i) in runs]
        if not ds_: return None
        k = key[system]; pq = defaultdict(list); per_iter = []; toks = []; n = 0; rew = 0; emp = 0; tools = Counter(); n_tools = 0; no_tool = 0; ok_first = 0
        for d in ds_:
            rs = [r for r in d['results'] if ids is None or r['id'] in ids]
            per_iter.append(100 * mean([passed(r[k]) for r in rs]))
            for r in rs:
                n += 1; x = r[k]; pq[r['id']].append(passed(x)); toks.append(split(x)); tl = x.get('tool_log') or []
                rewritten = any(c.get('name') == 'post_check' for c in tl) if k == 'agent' else (len(x.get('retry_log') or []) > 1)
                rew += rewritten; ok_first += passed(x) and not rewritten
                emp += any(c.get('name') == '_all_retries_failed' for c in tl) if k == 'agent' else (not (x.get('sql') or '').strip())
                real = [c.get('name') for c in tl if not c.get('forced') and not str(c.get('name', '')).startswith('_') and c.get('name') != 'post_check']
                tools.update(real); n_tools += len(real); no_tool += not real
        return dict(pq=dict(pq), per_iter=[round(x, 1) for x in per_iter], passes=[sum(passed(r[k]) for r in d['results'] if ids is None or r['id'] in ids) for d in ds_],
                    ex=mean(per_iter), sd=(st.stdev(per_iter) if len(per_iter) > 1 else 0.0), n_q=len(pq), iters=len(ds_),
                    tok_all=mean([t['all'] for t in toks]), tok_own=mean([t['own'] for t in toks]), calls=mean([t['calls'] for t in toks]),
                    rewrites_pct=100 * rew / n, ok_first_pct=100 * ok_first / n, empties=emp, tools_per_q=n_tools / n, no_tool_pct=100 * no_tool / n, tools=dict(tools.most_common()))
    f_ex = lambda c: f"{c['ex']:.1f} ± {c['sd']:.1f}" if c else '—'
    f_ci = lambda c: f"{c['diff']:+.1f} ({c['lo']:+.1f}, {c['hi']:+.1f})" if c else '—'
    f_mc = lambda m: f"{m['b']}/{m['c']} ({m['p']:.3f})" if m else '—'
    others = ('agent', 'bfull', 'noseed', 'seedonly')
    L += ['## Accuracy per tier (full answerable pool, three iterations)', '', '| Tier | N | Correct per iteration | Full schema + tools EX | Agent EX | Baseline EX | No-seed EX | Seed-only EX |', '|---|---|---|---|---|---|---|---|']
    C = {}
    for tier in TIERS:
        C[tier] = {s: cell(s, tier) for s in ('fullschematools',) + others}; F = C[tier]['fullschematools']
        L.append(f"| OCG-{tier} | {F['n_q']} | {' / '.join(map(str, F['passes']))} | {f_ex(F)} | " + ' | '.join(f_ex(C[tier][s]) for s in others) + ' |')
    L += ['', '## Difference to each arm (full schema + tools minus the other arm, percentage points)', '', '| Tier | vs agent (95 % CI) | b/c (p) | vs baseline (95 % CI) | b/c (p) | vs no-seed (95 % CI) | vs seed-only (95 % CI) |', '|---|---|---|---|---|---|---|']
    for tier in TIERS:
        F = C[tier]['fullschematools']; ci = {s: boot_ci(F['pq'], C[tier][s]['pq']) for s in others}; mc = {s: mcnemar(F['pq'], C[tier][s]['pq']) for s in ('agent', 'bfull')}
        L.append(f"| OCG-{tier} | {f_ci(ci['agent'])} | {f_mc(mc['agent'])} | {f_ci(ci['bfull'])} | {f_mc(mc['bfull'])} | {f_ci(ci['noseed'])} | {f_ci(ci['seedonly'])} |")
        report['tiers'][f'OCG-{tier}'] = {**{s: {k: v for k, v in C[tier][s].items() if k != 'pq'} for s in C[tier]}, 'ci': ci, 'mcnemar': mc}
    L += ['', 'CI: paired percentile bootstrap over questions (per-question mean pass rate over the three iterations, 10 000 resamples). '
          'b/c: full schema + tools passes and the other arm fails / the reverse, majority vote over iterations, exact McNemar.', '']
    L += ['## Tokens and calls per question', '', '| Tier | Arm | tokens / question | ratio to full schema + tools | LLM calls / question | tool calls / question | questions with no tool call | questions with a post-check rewrite | empty answers |', '|---|---|---|---|---|---|---|---|---|']
    for tier in TIERS:
        F = C[tier]['fullschematools']
        for s in ('fullschematools',) + others:
            c = C[tier][s]
            L.append(f"| OCG-{tier} | {names[s]} | {c['tok_all'] / 1000:.1f} k | {F['tok_all'] / c['tok_all']:.2f} × | {c['calls']:.2f} | {c['tools_per_q']:.2f} | {c['no_tool_pct']:.1f} % | {c['rewrites_pct']:.1f} % | {c['empties']} |")
    L += ['', 'Tokens per question are every LLM call of the arm, plus the decomposer call that built the seed for the agent and the seed-only arm. '
          'Tool calls exclude the post-check and forced calls.', '']
    L += ['## Tools the full schema + tools arm called', '', '| Tier | ' + 'tool: calls over three iterations |', '|---|---|']
    for tier in TIERS: L.append(f"| OCG-{tier} | " + ', '.join(f"{k}: {v}" for k, v in C[tier]['fullschematools']['tools'].items()) + ' |')
    L += ['', '## The same 49 OCG-14 questions on the three tiers', '', '| Arm | OCG-14 | OCG-24 | OCG-32 | token growth 32/14 |', '|---|---|---|---|---|']
    for s in ('fullschematools',) + others:
        v = {t: cell(s, t, t14) for t in TIERS}
        report['fixed49'][s] = {str(t): {'ex': round(v[t]['ex'], 1), 'tokens': round(v[t]['tok_all'])} for t in TIERS}
        L.append(f"| {names[s]} | " + ' | '.join(f"{v[t]['ex']:.1f} %, {v[t]['tok_all'] / 1000:.1f} k" for t in TIERS) + f" | {v[32]['tok_all'] / v[14]['tok_all']:.2f} × |")
    L += ['', 'Rows of the agent and the baseline come from their full-pool runs restricted to the 49 questions.', '']
    F49 = {t: cell('fullschematools', t, t14) for t in TIERS}
    L += ['Difference on the 49 questions, full schema + tools minus the arm (95 % CI):', '', '| Tier | vs agent | vs baseline |', '|---|---|---|']
    for t in TIERS: L.append(f"| OCG-{t} | {f_ci(boot_ci(F49[t]['pq'], cell('agent', t, t14)['pq']))} | {f_ci(boot_ci(F49[t]['pq'], cell('bfull', t, t14)['pq']))} |")
    L += ['', '## New questions at each tier (not in the 49)', '', '| Tier | N | Full schema + tools EX | Agent EX | Baseline EX | vs agent (95 % CI) | vs baseline (95 % CI) |', '|---|---|---|---|---|---|---|']
    for t in (24, 32):
        ids = {q for q, v in questions.items() if int(v.get('min_schema_size', 14)) <= t} - t14
        Fn, An, Bn = cell('fullschematools', t, ids), cell('agent', t, ids), cell('bfull', t, ids)
        L.append(f"| OCG-{t} | {Fn['n_q']} | {f_ex(Fn)} | {f_ex(An)} | {f_ex(Bn)} | {f_ci(boot_ci(Fn['pq'], An['pq']))} | {f_ci(boot_ci(Fn['pq'], Bn['pq']))} |")
    txt = '\n'.join(L) + '\n'
    open(a.out, 'w').write(txt); json.dump(report, open(a.out[:-3] + '.json', 'w'), indent=1)
    print(txt); print(f"saved {a.out} (+ .json)")

if __name__ == '__main__':
    main()
