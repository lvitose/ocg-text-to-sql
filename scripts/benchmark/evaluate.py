#!/usr/bin/env python3
"""Score a set of SQL answers on OCG-120.

    python scripts/benchmark/evaluate.py --predictions my_answers.json --schema-size 32

The predictions file maps question ids to SQL (JSON or YAML), either as an object
{"luka.001": "SELECT ...", ...} or as a list of {"id": ..., "sql": ...}. With
--schema-size N only the tables of that tier are loaded and only the questions
answerable on it are scored (49, 90 and 120 questions for 14, 24 and 32). A question
without an answer counts as wrong.

Each answer is executed on DuckDB and its result compared with the result of every
gold variant by the comparator of the paper (rag/comparison.py): 1 % numeric tolerance,
percentage and ratio forms of the same value treated as equal, row order checked only
for questions marked `ordered`, row counts required to match. A match with any gold
variant is a pass.

    --predictions gold     scores the first gold variant of every question, as a check of the setup
    --run-log FILE         scores the SQL stored in a released run log instead of a predictions file
"""
import argparse, json, os, sys
from collections import defaultdict

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)

import duckdb
import yaml

from rag.comparison import compare_results
from rag.constants import SCHEMA_TABLES


def load_database(database_dir, schema_size):
    con = duckdb.connect()
    for table in SCHEMA_TABLES[schema_size]:
        path = os.path.join(database_dir, table + '.csv')
        if not os.path.exists(path):
            sys.exit(f'missing table file: {path}')
        con.execute(f"CREATE TABLE {table} AS SELECT * FROM read_csv_auto('{path}')")
    return con


def run(con, sql):
    if not sql or len(sql.strip()) < 10:
        return None, 'empty SQL'
    try:
        return con.execute(sql.replace('`', '')).fetchall(), None
    except Exception as e:
        return None, str(e).splitlines()[0]


def load_predictions(path):
    with open(path, encoding='utf-8') as f:
        data = json.load(f) if path.endswith('.json') else yaml.safe_load(f)
    if isinstance(data, dict):
        return {str(k): v for k, v in data.items()}
    return {str(r['id']): r.get('sql') for r in data}


def predictions_from_run_log(path):
    with open(path, encoding='utf-8') as f:
        log = json.load(f)
    preds = {}
    for r in log['results']:
        system = r.get('agent') or r.get('baseline') or {}
        preds[str(r['id'])] = system.get('sql')
    return preds


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--predictions', help="JSON or YAML file with the answers, or the word 'gold'")
    ap.add_argument('--run-log', help='a released run log to score instead of a predictions file')
    ap.add_argument('--schema-size', type=int, choices=[14, 24, 32], default=32)
    ap.add_argument('--questions', default=os.path.join(REPO, 'config', 'ocg120_benchmark.yaml'))
    ap.add_argument('--database', default=os.path.join(REPO, 'database'))
    ap.add_argument('--out', help='write the per-question report to this JSON file')
    args = ap.parse_args()
    if bool(args.predictions) == bool(args.run_log):
        ap.error('give exactly one of --predictions and --run-log')

    with open(args.questions, encoding='utf-8') as f:
        questions = yaml.safe_load(f)['questions']
    questions = [q for q in questions if q.get('min_schema_size', 32) <= args.schema_size]

    if args.run_log:
        preds = predictions_from_run_log(args.run_log)
    elif args.predictions == 'gold':
        preds = {q['id']: q['expected_sql'][0] for q in questions}
    else:
        preds = load_predictions(args.predictions)

    con = load_database(args.database, args.schema_size)
    report, by_difficulty = [], defaultdict(lambda: [0, 0])
    for q in questions:
        gold = [run(con, sql)[0] for sql in q['expected_sql']]
        gold = [g for g in gold if g is not None]
        if not gold:
            sys.exit(f"gold SQL of {q['id']} does not run on this database")
        answer, error = run(con, preds.get(q['id']))
        passed, detail = False, error or ''
        if answer is not None:
            for g in gold:
                passed, detail, _ = compare_results(g, answer, ordered=bool(q.get('ordered', False)))
                if passed:
                    break
        by_difficulty[q['difficulty']][0] += int(passed)
        by_difficulty[q['difficulty']][1] += 1
        report.append({'id': q['id'], 'difficulty': q['difficulty'], 'pass': bool(passed), 'detail': detail})

    n, ok = len(report), sum(r['pass'] for r in report)
    print(f'OCG-{args.schema_size}: {ok}/{n} correct, execution accuracy {100 * ok / n:.1f} %')
    for d in ('easy', 'hard', 'very_hard'):
        if d in by_difficulty:
            a, b = by_difficulty[d]
            print(f'  {d:<10} {a}/{b}')
    failed = [r['id'] for r in report if not r['pass']]
    if failed:
        print('failed: ' + ', '.join(failed))
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as f:
            json.dump({'schema_size': args.schema_size, 'questions': n, 'correct': ok,
                       'execution_accuracy': round(100 * ok / n, 2), 'results': report}, f, indent=1)


if __name__ == '__main__':
    main()
