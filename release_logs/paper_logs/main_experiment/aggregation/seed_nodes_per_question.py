#!/usr/bin/env python3
"""How many retrieved nodes pass the threshold τ per question (paper §4.3).

Reads the seeds logged in the nine Part 1A agent runs (../runs, 777 seeds) and counts, per seed, the columns listed under
"Relevant Columns" and the metrics listed under "Relevant Metrics": the nodes whose score, after the value-index boost,
is at least τ (Algorithm 1, line 13). Writes seed_nodes_per_question.json.

usage: python seed_nodes_per_question.py [--runs DIR] [--out FILE]
"""
import argparse, glob, json, os, re, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', default=os.path.join(HERE, '..', 'runs'))
    ap.add_argument('--out', default=os.path.join(HERE, 'seed_nodes_per_question.json'))
    a = ap.parse_args()
    cols, mets, terms, min_score, n_runs = [], [], [], 1.0, 0
    for f in sorted(glob.glob(os.path.join(a.runs, 'run_*.json'))):
        d = json.load(open(f))
        if not re.fullmatch(r'p1a_agent_ocg\d+_iter\d', str(d.get('label'))):
            continue
        n_runs += 1
        for r in d['results']:
            s = r['agent'].get('seed') or ''
            m = re.search(r'(?m)^=== Relevant Columns ===\n([\s\S]*?)(?=^=== |\Z)', s)
            rows = re.findall(r'(?m)^\s*([01](?:\.\d+)?)\s+\w+\.\w+ \(', m.group(1) if m else '')
            cols.append(len(rows)); mets.append(s.count('[METRIC]'))
            if rows:
                min_score = min(min_score, min(float(x) for x in rows))
            t = re.search(r'searched (\d+) concepts', s)
            if t:
                terms.append(int(t.group(1)) + 1)          # the concepts plus the question itself
    q = lambda x, p: sorted(x)[int(p * (len(x) - 1))]
    out = dict(runs=n_runs, seeds=len(cols),
               columns=dict(mean=round(st.mean(cols), 1), median=st.median(cols), p10=q(cols, .1), p90=q(cols, .9), min=min(cols), max=max(cols)),
               metrics=dict(mean=round(st.mean(mets), 1), median=st.median(mets), p10=q(mets, .1), p90=q(mets, .9), min=min(mets), max=max(mets)),
               search_terms_mean=round(st.mean(terms), 1), lowest_listed_column_score=min_score)
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
