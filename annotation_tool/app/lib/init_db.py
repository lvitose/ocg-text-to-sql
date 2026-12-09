"""Build the DuckDB database from CSV files in data/.

Run once during setup. Reads every *.csv in data/ and creates a table per file
named after the file. The resulting data/ocg.duckdb is what the Streamlit app
connects to for live SQL execution.
"""

import glob
import os
import sys

import duckdb


REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DATA_DIR = os.path.join(REPO_ROOT, 'data')
DB_PATH = os.path.join(DATA_DIR, 'ocg.duckdb')


def main():
    csv_files = sorted(glob.glob(os.path.join(DATA_DIR, '*.csv')))
    if not csv_files:
        print(f"No CSVs found in {DATA_DIR}", file=sys.stderr)
        sys.exit(1)

    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    con = duckdb.connect(DB_PATH)
    n_loaded = 0
    for csv_path in csv_files:
        table_name = os.path.basename(csv_path)[:-4]
        try:
            con.execute(
                f"CREATE TABLE {table_name} AS SELECT * FROM read_csv_auto('{csv_path}')"
            )
            n_loaded += 1
        except Exception as exc:
            print(f"  Skipping {table_name}: {exc}", file=sys.stderr)
    con.close()
    print(f"Built DuckDB at {DB_PATH} with {n_loaded} tables")


if __name__ == '__main__':
    main()
