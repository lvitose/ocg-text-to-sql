#!/usr/bin/env bash
# Setup script — installs dependencies in a local venv, copies data, and
# initialises DuckDB. Run once per annotator after cloning the repo.
#
# This tool lives at <repo-root>/annotation_tool/ inside the main
# parent repository, so the source for CSVs and schema YAMLs
# is the parent directory.

set -e

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_REPO="$REPO_ROOT/.."
VENV="$REPO_ROOT/.venv"

echo "==> OCG benchmark annotation tool — setup"
echo "    repo: $REPO_ROOT"
echo

# Ensure local data/schema dirs exist (they are gitignored)
mkdir -p "$REPO_ROOT/data" "$REPO_ROOT/schema"

# 1. Virtual environment
if [ ! -d "$VENV" ]; then
    echo "==> Creating virtualenv at .venv"
    python3 -m venv "$VENV"
fi

# 2. Python dependencies
echo "==> Installing Python dependencies into .venv"
"$VENV/bin/pip" install -q --upgrade pip
"$VENV/bin/pip" install -q -r "$REPO_ROOT/requirements.txt"

# 3. Bootstrap CSV data — generate from scratch if missing
DATA_SRC="$SOURCE_REPO/output"
n_src_csv=$(ls "$DATA_SRC"/*.csv 2>/dev/null | wc -l | tr -d ' ')

if [ "$n_src_csv" -lt 30 ]; then
    echo "==> No CSV data in $DATA_SRC (found $n_src_csv files)"
    echo "    Generating synthetic dataset deterministically..."
    if [ ! -f "$SOURCE_REPO/generate.py" ] || [ ! -f "$SOURCE_REPO/generate_extensions.py" ]; then
        echo "    ERROR: generate.py / generate_extensions.py missing in $SOURCE_REPO"
        echo "    Make sure annotation_tool/ lives inside the parent ocg-text-to-sql repo."
        exit 1
    fi
    (cd "$SOURCE_REPO" && "$VENV/bin/python" generate.py 2>&1 | tail -3)
    (cd "$SOURCE_REPO" && "$VENV/bin/python" generate_extensions.py 2>&1 | tail -3)
fi

echo "==> Copying CSVs from $DATA_SRC"
cp "$DATA_SRC"/*.csv "$REPO_ROOT/data/" 2>/dev/null || true
n_csv=$(ls "$REPO_ROOT/data/"*.csv 2>/dev/null | wc -l | tr -d ' ')
echo "    Copied $n_csv CSV files"

# 4. Copy schema config files
SCHEMA_SRC="$SOURCE_REPO/config"
if [ -d "$SCHEMA_SRC" ]; then
    echo "==> Copying schema config from $SCHEMA_SRC"
    cp "$SCHEMA_SRC/table_descriptions.yaml" "$REPO_ROOT/schema/" 2>/dev/null || true
    cp "$SCHEMA_SRC/relationships.yaml" "$REPO_ROOT/schema/" 2>/dev/null || true
    cp "$SCHEMA_SRC/metrics.yaml" "$REPO_ROOT/schema/" 2>/dev/null || true
fi

# 5. Build the DuckDB database from CSVs
echo "==> Building DuckDB database"
"$VENV/bin/python" "$REPO_ROOT/app/lib/init_db.py"

echo
echo "==> Done."
echo "Run with:"
echo "    cd $REPO_ROOT && .venv/bin/streamlit run app/My_Profile.py"
echo
echo "Or activate the venv first:"
echo "    source .venv/bin/activate"
echo "    streamlit run app/My_Profile.py"
