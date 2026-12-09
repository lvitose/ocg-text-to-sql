#!/usr/bin/env python3
"""Extract every Part 1A failure of a campaign into (a) a human review YAML (same layout as the May-2026
failure_root_cause_categories.yaml, labels empty) and (b) a JSONL with full context for the LLM panel.

Usage: extract_failures.py --runs <dir> --kg-dir <dir> --csv-dir <dir> --may-yaml <first-campaign yaml>
                           --out-yaml <review.yaml> --out-jsonl <panel_input.jsonl>
"""
import argparse, glob, json, os, re, importlib.util, sys
import yaml

LAB = re.compile(r'p1a_(agent|bfull)_ocg(\d+)_iter(\d)')


def load_recall_module(path):
    spec = importlib.util.spec_from_file_location('seed_recall_v4', path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', required=True); ap.add_argument('--kg-dir', required=True); ap.add_argument('--csv-dir', required=True)
    ap.add_argument('--may-yaml', required=True); ap.add_argument('--out-yaml', required=True); ap.add_argument('--out-jsonl', required=True)
    ap.add_argument('--recall-module', default=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                    'release_logs', 'paper_logs', 'main_experiment', 'aggregation', 'seed_recall_v4.py'))
    a = ap.parse_args()
    rec = load_recall_module(a.recall_module)
    may = yaml.safe_load(open(a.may_yaml))
    definitions = may['meta']['category_definitions']
    schemas = {}
    for t in (14, 24, 32):
        tables, cols = rec.load_kg(os.path.join(a.kg_dir, f'knowledge_graph_{t}.json'))
        schema, _, _ = rec.physical_schema(tables, cols, a.csv_dir)
        schemas[t] = (tables, schema)
    failures = []
    for f in sorted(glob.glob(os.path.join(a.runs, 'run_*_p1a_*_iter*.json'))):
        if 'smoke' in f: continue
        if 'xval' in os.path.basename(f): continue   # cross-family runs are not part of the Part 1A taxonomy
        m = LAB.search(os.path.basename(f))
        if not m: continue
        system, tier, it = m.group(1), int(m.group(2)), int(m.group(3))
        k = 'baseline' if system == 'bfull' else 'agent'
        d = json.load(open(f))
        for r in d['results']:
            x = r[k]
            if x['pass']: continue
            entry = dict(tier=f'OCG-{tier}', system='agent' if system == 'agent' else 'baseline', iter=it, qid=r['id'], difficulty=r['difficulty'],
                         question=r['question'], expected_sql=r['expected_sql'], actual_sql=x.get('sql') or '',
                         mismatch_detail=x.get('detail'), expected_result=r.get('expected_result'), actual_result=x.get('result'),
                         run_file=os.path.basename(f))
            if k == 'agent':
                tl = x.get('tool_log') or []
                entry['tool_calls'] = [f"{c.get('name')}({json.dumps(c.get('args'), default=str) if c.get('args') is not None else ''})" + (' [forced by harness]' if c.get('forced') else '') + (f" [issue: {c.get('issue')}]" if c.get('issue') else '')
                                       for c in tl if not str(c.get('name', '')).startswith('_')]
                entry['retry_info'] = [c for c in tl if str(c.get('name', '')).startswith('_')]
                entry['seed'] = x.get('seed') or ''
                tables, schema = schemas[tier]
                try:
                    pairs, _ = rec.gold_column_pairs(r['expected_sql'], schema, tables)
                    seed = rec.SeedIndex(entry['seed'])
                    entry['gold_columns_missing_from_seed'] = sorted(f"{t}.{c}" for t, c in pairs if not seed.covers(t, c))
                except Exception as e:
                    entry['gold_columns_missing_from_seed'] = f'n/a ({type(e).__name__})'
            else:
                entry['retry_log'] = x.get('retry_log')
            failures.append(entry)
    order = {'agent': 0, 'baseline': 1}
    failures.sort(key=lambda e: (int(e['tier'][4:]), order[e['system']], e['iter'], e['qid']))
    # (a) review yaml: no seed / result blobs beyond first rows
    def trim(res, n=5):
        if not res: return None
        return dict(columns=res.get('columns'), rows=(res.get('rows') or [])[:n], total_rows=res.get('total_rows'))
    review = dict(meta=dict(
        description='Root-cause categorisation of every Part 1A failure of the September-2026 campaign (agent with graph-RAG seed vs information-complete full-schema baseline; OCG-14/24/32 x 3 iterations). Human reviewers fill root_cause_category (one code), optional root_cause_subtype and human_comment; the LLM panel votes are stored separately (panel_votes/) and never overwrite this file.',
        campaign='2026-09 re-run, gemini-2.5-flash, seed v3, information-complete baseline dump', code_commit='3193475',
        total_failures=len(failures), by_system={s: sum(1 for e in failures if e['system'] == s) for s in ('agent', 'baseline')},
        category_definitions=definitions,
        review_instructions='Read question, gold SQL and system SQL; use mismatch_detail and the first result rows. For the agent, gold_columns_missing_from_seed lists gold (table.column) pairs absent from the seed text; check tool_calls to see whether the agent surfaced them. Enter exactly one category code; leave root_cause_subtype/human_comment free-text.'),
        failures=[{k: (trim(v) if k in ('expected_result', 'actual_result') else v) for k, v in e.items() if k not in ('seed',)} | dict(root_cause_category=None, root_cause_subtype=None, human_comment=None) for e in failures])
    with open(a.out_yaml, 'w') as fh:
        yaml.safe_dump(review, fh, sort_keys=False, allow_unicode=True, width=120)
    with open(a.out_jsonl, 'w') as fh:
        for e in failures:
            e2 = dict(e); e2['tier'] = int(e['tier'][4:]); e2['expected_result'] = trim(e.get('expected_result'), 8); e2['actual_result'] = trim(e.get('actual_result'), 8)
            fh.write(json.dumps(e2, default=str) + '\n')
    print(f"{len(failures)} failures -> {a.out_yaml} and {a.out_jsonl}")
    import collections
    print('by tier/system:', sorted(collections.Counter((e['tier'], e['system']) for e in failures).items()))
    miss = [e for e in failures if e['system'] == 'agent' and e.get('gold_columns_missing_from_seed')]
    print('agent failures with gold columns missing from seed:', len(miss), 'of', sum(1 for e in failures if e['system'] == 'agent'))


if __name__ == '__main__':
    main()
