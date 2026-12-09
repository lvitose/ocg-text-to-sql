#!/usr/bin/env python3
"""Final root-cause taxonomy for the September-2026 campaign.

Protocol (with --adjudication): every failure carries the majority label of the five-vote panel; every case on
which the panel was not unanimous is adjudicated by the author (adjudicated_category in the adjudication YAML);
an adjudicated label is then applied to every other failure of the same question whose full result set is
identical to that of the adjudicated failure (the `propagations` section of the same YAML, one entry per case
with its source case). Without --adjudication the legacy modes apply: human labels (review YAML) revised by the
panel where >= 3 of 5 votes agree on an alternative, or the bare panel majority flagged as provisional.

Writes: <out>.yaml (release format: meta + failures with final category, panel votes, adjudication/propagation fields)
        <out>.json (counts per system/category/tier, agreement histogram, revisions, propagations) for build_v4.py.
"""
import argparse, json, glob, os, collections, datetime
import yaml

CATS = ['SCHEMA_LINKING_FAIL', 'WRONG_COLUMN', 'VALUE_LITERAL', 'LOGIC_FILTER', 'LOGIC_JOIN', 'LOGIC_AGGREGATION',
        'LOGIC_ARITHMETIC', 'LOGIC_ORDERING', 'SEMANTIC_EQUIVALENT', 'ANNOTATION_NOISE', 'AGENT_CRASH', 'LOGIC_OTHER']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--review', required=True); ap.add_argument('--votes', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--adjudication', help='YAML with adjudicated_category for the non-unanimous cases and a propagations section (protocol: panel majority + author adjudication + propagation to identical-result failures)')
    a = ap.parse_args()
    review = yaml.safe_load(open(a.review)); failures = review['failures']
    adj, prop, adj_meta = {}, {}, {}
    if a.adjudication:
        A = yaml.safe_load(open(a.adjudication)); adj_meta = A.get('meta', {})
        for c in A['cases']:
            if c.get('adjudicated_category'): adj[c['key']] = c['adjudicated_category']
        for p in A.get('propagations') or []:
            assert p['key'] not in adj, f"propagation target {p['key']} is itself adjudicated"
            assert p['source_case'] in adj and adj[p['source_case']] == p['propagated_category'], f"propagation {p['key']}: source {p['source_case']} not adjudicated to {p['propagated_category']}"
            prop[p['key']] = p
    votes = {}
    for pth in glob.glob(os.path.join(a.votes, '*__*.json')):
        v = json.load(open(pth)); votes[v['key']] = v
    hist = collections.Counter(); revisions = []; propagated = []; n_human = 0; final_rows = []
    for f in failures:
        tier = int(str(f['tier']).replace('OCG-', '')); key = f"{f['qid']}__ocg{tier}__{f['system']}__iter{f['iter']}"
        v = votes[key]; cats = [(x['parsed'] or {}).get('category') for x in v['votes']]
        cnt = collections.Counter(c for c in cats if c); top, n = cnt.most_common(1)[0]; hist[n] += 1
        human = f.get('root_cause_category'); provisional = human is None and not a.adjudication
        if human is not None: n_human += 1
        if a.adjudication:                      # protocol 2: panel majority, author adjudication where not unanimous, propagation
            if key in adj:
                final = adj[key]
                if final != top: revisions.append(dict(key=key, panel=top, adjudicated=final, votes=n))
            elif key in prop:
                p = prop[key]; final = p['propagated_category']
                assert p.get('panel_majority', top) == top, f"propagation {key}: recorded panel majority {p.get('panel_majority')} != {top}"
                propagated.append(dict(key=key, panel=top, propagated=final, source_case=p['source_case'], votes=n))
            else:
                final = top
        elif human is None:
            final = top
        elif top != human and n >= 3:
            final = top; revisions.append(dict(key=key, human=human, panel=top, votes=n))
        else:
            final = human
        row = dict(f, panel_votes=cats, panel_majority=top, panel_agreement=n, root_cause_category=final)
        if a.adjudication:                      # release fields of protocol 2 only (no legacy human-label fields)
            row.update(adjudicated_label=adj.get(key), propagated_from=prop.get(key, {}).get('source_case'))
        else:
            row.update(human_label=human, revised_by_panel=(human is not None and final != human), provisional=provisional)
        final_rows.append(row)
    counts = {s: collections.Counter() for s in ('agent', 'baseline')}
    by_tier = collections.defaultdict(collections.Counter)
    noise_by_q = collections.defaultdict(lambda: {'agent': 0, 'baseline': 0})
    for r in final_rows:
        counts[r['system']][r['root_cause_category']] += 1
        by_tier[(r['system'], str(r['tier']).replace('OCG-', ''))][r['root_cause_category']] += 1
        if r['root_cause_category'] == 'ANNOTATION_NOISE': noise_by_q[r['qid']][r['system']] += 1
    noise_q = sorted(noise_by_q)
    n_non_unanimous = sum(v for k, v in hist.items() if k < 5)
    if a.adjudication:
        mode = (f'panel majority + author adjudication of non-unanimous cases ({len(adj)} adjudicated of {n_non_unanimous} non-unanimous, '
                f'{len(adj) - len(revisions)} confirmed, {len(revisions)} changed) + propagation of adjudicated labels to identical-result failures of the same question ({len(propagated)} cases)')
        panel = dict(reviewers=5, model='Claude Opus 5 (five independent sessions, blind to each other)',
                     rule='final label = panel majority; every case without a unanimous vote adjudicated by the author; an adjudicated label applied to every other failure of the same question whose full result set is identical to that of the adjudicated failure',
                     agreement_histogram={str(k): hist[k] for k in sorted(hist, reverse=True)}, adjudications=len(adj), adjudications_changed=len(revisions), propagations=len(propagated))
        human_field = dict(human_adjudications=len(adj), adjudicated_by=adj_meta.get('adjudicated_by'), adjudicated_on=adj_meta.get('adjudicated_on'),
                           consistency_pass_on=adj_meta.get('consistency_pass_on'), propagation_rule=adj_meta.get('propagation_rule'))
    else:
        mode = ('final (human labels revised by panel)' if n_human == len(final_rows) else ('provisional (panel majority)' if n_human == 0 else f'mixed ({n_human} human labels)'))
        panel = dict(reviewers=5, model='Claude Opus 5 (five independent sessions, blind to human labels and to each other)', rule='human label replaced when >= 3 of 5 panel votes agree on one alternative',
                     agreement_histogram={str(k): hist[k] for k in sorted(hist, reverse=True)}, revisions_applied=len(revisions))
        human_field = dict(human_labels_present=n_human)
    meta = dict(description='Root-cause categorisation of every Part 1A failure of the September-2026 campaign (agent with graph-RAG seed vs information-complete full-schema baseline; OCG-14/24/32 x 3 iterations).',
                generated=datetime.datetime.now().isoformat(timespec='seconds'), total_failures=len(final_rows),
                by_system={s: sum(counts[s].values()) for s in counts}, **human_field, mode=mode, panel=panel,
                category_definitions=review['meta']['category_definitions'],
                rollup={s: {'total_failures': sum(counts[s].values()), 'by_category': {c: counts[s][c] for c in CATS}} for s in counts},
                annotation_noise_questions=noise_q)
    out_yaml = dict(meta=meta, failures=[{k: v for k, v in r.items() if k not in ('expected_result', 'actual_result', 'retry_info', 'retry_log')} for r in final_rows])
    with open(a.out + '.yaml', 'w') as fh: yaml.safe_dump(out_yaml, fh, sort_keys=False, allow_unicode=True, width=120)
    js = dict(mode=mode, total=len(final_rows), n_non_unanimous=n_non_unanimous, counts={s: {c: counts[s][c] for c in CATS} for s in counts},
              by_tier={f'{s}/OCG-{t}': {c: by_tier[(s, t)][c] for c in CATS} for (s, t) in sorted(by_tier)},
              agreement_histogram={str(k): hist[k] for k in sorted(hist, reverse=True)}, revisions=revisions, annotation_noise_questions=noise_q,
              annotation_noise_by_question={q: noise_by_q[q] for q in noise_q},
              contested=[r['qid'] + f"/ocg{r['tier']}/{r['system']}/iter{r['iter']}" for r in final_rows if r['panel_agreement'] <= 2])
    if a.adjudication:
        js.update(n_adjudicated=len(adj), n_confirmed=len(adj) - len(revisions), n_changed=len(revisions), n_propagated=len(propagated), propagations=propagated)
    else:
        js.update(n_human=n_human)
    json.dump(js, open(a.out + '.json', 'w'), indent=1)
    print(mode, '| failures', len(final_rows), '| agreement', dict(hist), '| changed', len(revisions), '| propagated', len(propagated))
    for s in counts: print(s, dict(counts[s]))
    print('noise questions:', noise_q)


if __name__ == '__main__':
    main()
