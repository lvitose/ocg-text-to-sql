"""
Thin re-export of the DuckDB helpers from eval_exec.py.

Baselines import from this module instead of directly from eval_exec.py to:
  1. Avoid circular imports if a baseline ever needs DuckDB independently.
  2. Give us a clean place to override / wrap the DB calls per baseline if
     that's ever needed (e.g., per-baseline query timeouts).

Currently it's just a pass-through to eval_exec.create_duckdb and
eval_exec.execute_sql — both are reused as-is.
"""

from eval_exec import create_duckdb, execute_sql  # noqa: F401
