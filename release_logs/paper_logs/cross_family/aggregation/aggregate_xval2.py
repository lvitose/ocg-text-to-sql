#!/usr/bin/env python3
"""Cross-family replication (Table 10 / Figure 14 of the paper): aggregate the xval2_<family>_* run logs
(openai = gpt-5-mini, claude = Claude Sonnet 5.5, gemini25pro = Gemini 2.5 Pro, a second model of the Gemini family)
(Part 1C shape: the 49 OCG-14 questions on tiers 14/24/32, agent + information-complete baseline) together with
the Gemini reference from the September campaign (p1a OCG-14, p1c OCG-24/32; mean over iterations).

Agent tokens are the agent loop only (without the decomposer call, which is a Gemini call for every family), so
that the three families are counted the same way; baseline tokens are the single call (plus post-check retries).
Growth = OCG-32 over OCG-14 from unrounded means; break-even = crossing of straight lines fitted through the three
tiers of each system.

Usage: aggregate_xval2.py [--runs DIR [DIR ...]] [--out JSON] [--include-smoke]
Run logs are read from the directories given with --runs. Default: the layout of the released logs when this script
sits in it (../runs and ../../main_experiment/runs), else <dataset>/output/runs ($OCG_DATASET_DIR).
"""
import argparse, glob, json, os, re, statistics as st
LAB = re.compile(r'^(?:xval2_(?P<fam>openai|claude|gemini25pro)_)?(?P<part>p1a|p1c)_(?P<sys>agent|bfull)_ocg(?P<tier>\d+)(?:_sch14)?_iter(?P<it>\d)$')
def loop_tokens(rec, sysn):
    s = rec.get('tokens_split') or {}
    return s.get('total', rec['tokens']) if sysn == 'agent' else rec['tokens']
def fit_line(xs, ys):
    n = len(xs); mx, my = sum(xs) / n, sum(ys) / n
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs); return my - b * mx, b
HERE = os.path.dirname(os.path.abspath(__file__))
def default_runs():
    rel = [os.path.join(HERE, '..', 'runs'), os.path.join(HERE, '..', '..', 'main_experiment', 'runs')]
    if all(os.path.isdir(p) for p in rel): return rel
    return [os.path.join(os.environ.get('OCG_DATASET_DIR') or os.path.expanduser('~/ocg-paper-rerun'), 'output', 'runs')]
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--runs', nargs='+', default=default_runs(), help='one or more directories with run logs')
    ap.add_argument('--out', default=None); ap.add_argument('--include-smoke', action='store_true'); a = ap.parse_args()
    cells = {}   # (family, sys, tier) -> list of per-iteration dicts
    for f in sorted((f for d_ in a.runs for f in glob.glob(os.path.join(d_, 'run_*.json'))), key=os.path.basename):
        d = json.load(open(f)); lab = d['label']
        if lab.startswith('smoke_'):
            if not a.include_smoke or not lab.startswith('smoke_xval2_'): continue   # smoke files only for a dry test of the xval2 families
            lab = lab[len('smoke_'):]
        m = LAB.match(lab)
        if not m: continue
        fam = m.group('fam') or 'gemini'; sysn = m.group('sys'); tier = int(m.group('tier'))
        if fam == 'gemini' and not ((m.group('part') == 'p1a' and tier == 14) or (m.group('part') == 'p1c' and tier in (24, 32))): continue
        k = 'baseline' if sysn == 'bfull' else 'agent'; res = d['results']
        ids = {r['id'] for r in res}
        cells.setdefault((fam, sysn, tier), []).append(dict(
            n=len(res), ex=100 * sum(1 for r in res if r[k]['pass']) / len(res),
            tok=st.mean(loop_tokens(r[k], k) for r in res), ids=ids,
            calls=st.mean((r[k].get('tokens_split') or {}).get('calls', 0) for r in res), tools=st.mean(r[k].get('tools', 0) or 0 for r in res), model=d['agent_model'] if k == 'agent' else d['baseline_model'], file=os.path.basename(f)))
    fams = sorted({fam for fam, _, _ in cells}, key=lambda x: {'gemini': 0, 'openai': 1, 'claude': 2, 'gemini25pro': 3}[x])
    out = {}
    for fam in fams:
        row = {}
        for sysn in ('agent', 'bfull'):
            tiers = {t: cells.get((fam, sysn, t), []) for t in (14, 24, 32)}
            if not all(tiers.values()): row[sysn] = dict(incomplete={t: len(v) for t, v in tiers.items()}); continue
            tok = {t: st.mean(v['tok'] for v in its) for t, its in tiers.items()}; ex = {t: st.mean(v['ex'] for v in its) for t, its in tiers.items()}
            a0, b0 = fit_line([14, 24, 32], [tok[14], tok[24], tok[32]])
            row[sysn] = dict(tokens=tok, ex=ex, growth=tok[32] / tok[14], iters={t: len(v) for t, v in tiers.items()}, n={t: tiers[t][0]['n'] for t in tiers},
                             calls={t: st.mean(v['calls'] for v in its) for t, its in tiers.items()}, tools={t: st.mean(v['tools'] for v in its) for t, its in tiers.items()},
                             model=tiers[32][0]['model'], line=dict(intercept=a0, slope=b0), files={t: [v['file'] for v in its] for t, its in tiers.items()})
        if all('tokens' in row[s] for s in ('agent', 'bfull')):
            (ia, ba), (ib, bb) = (row['agent']['line']['intercept'], row['agent']['line']['slope']), (row['bfull']['line']['intercept'], row['bfull']['line']['slope'])
            row['break_even_tables'] = (ia - ib) / (bb - ba) if bb != ba else None
        out[fam] = row
    for fam, row in out.items():
        print(f"== {fam}")
        for sysn in ('agent', 'bfull'):
            r = row[sysn]
            if 'tokens' in r: print(f"   {sysn:6s} model={r['model']} n={r['n']} iters={r['iters']} tok 14/24/32 = {r['tokens'][14]/1000:.1f}k / {r['tokens'][24]/1000:.1f}k / {r['tokens'][32]/1000:.1f}k  growth {r['growth']:.2f}x  EX {r['ex'][14]:.1f} / {r['ex'][24]:.1f} / {r['ex'][32]:.1f}")
            else: print(f"   {sysn:6s} incomplete: {r['incomplete']}")
        if row.get('break_even_tables') is not None: print(f"   break-even ≈ {row['break_even_tables']:.1f} tables")
    if a.out: json.dump(out, open(a.out, 'w'), indent=1); print('written', a.out)
if __name__ == '__main__': main()
