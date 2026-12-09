#!/usr/bin/env python3
"""Layout-agnostic ('lenient') execution-match re-score: a generated result passes if the multiset of all gold
cell values (any gold variant) is contained in the multiset of all generated cell values, using the benchmark
comparator's own cell-level rules (numeric tolerances, date normalisation, substring rule, equivalences) but
ignoring column order, row order, extra columns and wide-vs-long layout. Upper bound companion to the strict re-score.

Lenient = comparator pass OR containment (so lenient >= EX by construction). SQL is re-executed single-threaded (SET threads TO 1) so that
tie-dependent results (quantile/NTILE boundaries, ORDER BY ties) are reproducible across executions.
Usage: OCG_DATASET_DIR=<dataset> lenient_rescore.py --runs <dir> --questions <yaml> --out <json>
"""
import argparse, glob, json, os, re, statistics as st, sys
import yaml
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from eval_exec import create_duckdb, execute_sql
from rag.comparison import _values_match

LAB = re.compile(r'(p1a|p1c|p2)_(agent|bfull|blegacy|noseed|agentv4)_ocg(\d+)(?:_sch14)?_iter(\d)$')


def cells(rows):
    return [v for r in rows for v in r]


def lenient_match(exp_rows, gen_rows):
    if exp_rows is None or gen_rows is None: return False
    if len(exp_rows) == 0: return len(gen_rows) == 0  # an empty gold result only matches an empty generated one
    gen = cells(gen_rows); used = [False] * len(gen)
    for e in cells(exp_rows):
        hit = False
        for i, g in enumerate(gen):
            if not used[i] and _values_match(e, g):
                used[i] = True; hit = True; break
        if not hit: return False
    return True


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--runs', required=True); ap.add_argument('--questions', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--systems', default='agent,bfull,noseed'); a = ap.parse_args()
    qs = yaml.safe_load(open(a.questions)); qs = qs['questions'] if isinstance(qs, dict) else qs
    variants = {q['id']: (q['expected_sql'] if isinstance(q['expected_sql'], list) else [q['expected_sql']]) for q in qs}
    cons, gold = {}, {}; out = {}; perq = {}; empty_gold = set(); systems = set(a.systems.split(','))
    for f in sorted(glob.glob(os.path.join(a.runs, 'run_*.json'))):
        if 'smoke' in f: continue
        d = json.load(open(f)); m = LAB.search(d['label'])
        if not m or m.group(2) not in systems: continue
        part, sysn, tier, it = m.group(1), m.group(2), int(m.group(3)), int(m.group(4)); k = 'baseline' if sysn == 'bfull' else 'agent'
        if tier not in cons:
            cons[tier] = create_duckdb(schema_size=tier); cons[tier].execute('SET threads TO 1')  # single-threaded: deterministic tie order on re-execution
        con = cons[tier]; passes = []; ex = []
        for r in d['results']:
            key = (tier, r['id'])
            if key not in gold:
                gold[key] = [res for s in variants[r['id']] for res in [execute_sql(con, s)[0]] if res is not None]
                if any(len(g) == 0 for g in gold[key]): empty_gold.add(key)
            sql = (r[k].get('sql') or '').strip()
            gen = execute_sql(con, sql)[0] if sql else None
            ok = bool(r[k]['pass']) or (gen is not None and any(lenient_match(g, gen) for g in gold[key]))
            passes.append(ok); ex.append(bool(r[k]['pass'])); perq.setdefault(f'{part}/{sysn}/OCG-{tier}', {}).setdefault(r['id'], {})[it] = dict(ex=bool(r[k]['pass']), lenient=ok)
        out.setdefault(f'{part}/{sysn}/OCG-{tier}', {})[it] = dict(lenient=100 * sum(passes) / len(passes), ex=100 * sum(ex) / len(ex), n=len(passes))
        print(f"{d['label']}: EX {100*sum(ex)/len(ex):.1f}  lenient {100*sum(passes)/len(passes):.1f}", flush=True)
    # majority-vote McNemar (exact binomial, two-sided) under both criteria, Holm over the tiers of each comparison
    from scipy.stats import binomtest
    mm = {}
    tiers = sorted({int(k.rsplit('OCG-', 1)[1]) for k in perq})
    for name, okey in (('agent_vs_bfull', 'p1a/bfull/OCG-{t}'), ('agent_vs_noseed', 'p2/noseed/OCG-{t}')):
        for crit in ('ex', 'lenient'):
            ps = {}
            for t in tiers:
                ag, o = perq.get(f'p1a/agent/OCG-{t}'), perq.get(okey.format(t=t))
                if not ag or not o: continue
                maj = lambda d, q: sum(d[q][i][crit] for i in d[q]) > len(d[q]) / 2
                B = sum(1 for q in ag if maj(ag, q) and not maj(o, q)); Cc = sum(1 for q in ag if maj(o, q) and not maj(ag, q))
                pv = float(binomtest(B, B + Cc, 0.5).pvalue) if B + Cc else 1.0
                mm[f'OCG-{t}/{name}/{crit}'] = dict(b=B, c=Cc, p=round(pv, 4)); ps[t] = pv
            order = sorted(ps, key=ps.get); prev = 0.0; adj = {}
            for i, t in enumerate(order): prev = max(prev, min(1.0, ps[t] * (len(ps) - i))); adj[t] = round(prev, 4)
            mm[f'holm_{crit}/{name}'] = {f'OCG-{t}': adj[t] for t in ps}
    print('empty gold results:', sorted(empty_gold), file=sys.stderr)
    summary = {key: dict(lenient_mean=round(st.mean(v['lenient'] for v in its.values()), 1), ex_mean=round(st.mean(v['ex'] for v in its.values()), 1), iters={str(i): its[i] for i in sorted(its)}) for key, its in out.items()}
    json.dump(dict(definition='a run result passes if it passed the benchmark comparator, or if the multiset of all cell values of any gold result is contained in the multiset of the generated cell values under the comparator cell rules (numeric tolerances, date normalisation, string equivalences); column order, row order, extra columns and layout are ignored', cells=summary, mcnemar_majority=mm, empty_gold_results=sorted(f'OCG-{t}/{q}' for t, q in empty_gold), per_question={key: {q: {str(i): v[i] for i in sorted(v)} for q, v in qs_.items()} for key, qs_ in perq.items()}), open(a.out, 'w'), indent=1)
    for key, v in sorted(summary.items()): print(key, 'EX', v['ex_mean'], 'lenient', v['lenient_mean'])


if __name__ == '__main__':
    main()
