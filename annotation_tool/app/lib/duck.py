"""DuckDB connection helpers — wrapped for Streamlit caching."""

import os
import time
from typing import Any

import duckdb
import pandas as pd
import streamlit as st


REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DB_PATH = os.path.join(REPO_ROOT, 'data', 'ocg.duckdb')


@st.cache_resource
def get_connection() -> duckdb.DuckDBPyConnection:
    """One read-only DuckDB connection per Streamlit session."""
    if not os.path.exists(DB_PATH):
        st.error(f"DuckDB file not found at {DB_PATH}. Run setup.sh first.")
        st.stop()
    return duckdb.connect(DB_PATH, read_only=True)


def run_sql(sql: str, *, limit: int | None = 100) -> tuple[pd.DataFrame | None, str | None, float]:
    """Execute a SQL query against the DuckDB instance.

    Returns:
        (DataFrame, error_message, elapsed_seconds)
        - On success: (df, None, dt)
        - On failure: (None, error_message, dt)
    """
    if not sql or not sql.strip():
        return None, "Empty SQL", 0.0

    con = get_connection()
    t0 = time.time()
    try:
        rel = con.execute(sql)
        df = rel.fetchdf()
        if limit and len(df) > limit:
            df = df.head(limit)
        return df, None, time.time() - t0
    except Exception as exc:
        return None, str(exc), time.time() - t0


def list_tables() -> list[str]:
    """Return the names of every table in the DuckDB."""
    con = get_connection()
    return [r[0] for r in con.execute("SHOW TABLES").fetchall()]


def get_columns(table: str) -> pd.DataFrame:
    """Return the column metadata for a table as a DataFrame."""
    con = get_connection()
    df = con.execute(f"DESCRIBE {table}").fetchdf()
    return df


def get_sample_rows(table: str, n: int = 5) -> pd.DataFrame:
    """Return the first n rows of a table."""
    con = get_connection()
    return con.execute(f"SELECT * FROM {table} LIMIT {n}").fetchdf()


def count_rows(table: str) -> int:
    """Return the total row count of a table."""
    con = get_connection()
    return con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
