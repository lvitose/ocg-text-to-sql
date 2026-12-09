#!/usr/bin/env python3
"""Load the OCG database into one DuckDB file.

    python scripts/benchmark/load_database.py --schema-size 32 --out ocg32.duckdb

Reads the CSV files in database/ and creates one table per file. With --schema-size
14 or 24 only the tables of that tier are loaded.
"""
import argparse, os, sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)

import duckdb

from rag.constants import SCHEMA_TABLES


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--schema-size', type=int, choices=[14, 24, 32], default=32)
    ap.add_argument('--database', default=os.path.join(REPO, 'database'))
    ap.add_argument('--out', default=None, help='DuckDB file to write (default ocg<size>.duckdb)')
    args = ap.parse_args()
    out = args.out or f'ocg{args.schema_size}.duckdb'
    if os.path.exists(out):
        sys.exit(f'{out} exists; remove it or choose another --out')
    con = duckdb.connect(out)
    rows = 0
    for table in SCHEMA_TABLES[args.schema_size]:
        path = os.path.join(args.database, table + '.csv')
        con.execute(f"CREATE TABLE {table} AS SELECT * FROM read_csv_auto('{path}')")
        rows += con.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
    con.close()
    print(f'{out}: {len(SCHEMA_TABLES[args.schema_size])} tables, {rows} rows')


if __name__ == '__main__':
    main()
