"""Infer the minimum schema tier required by a SQL query.

Used by the question editor to validate the annotator's chosen tier against
the actual tables referenced in the SQL — and as a hint when no tier is
selected yet.
"""

import re
from typing import Optional

import sqlglot
import sqlglot.expressions as exp

from app.lib.schema import (
    SCHEMA_TABLES,
    EXTENSION_24_ONLY,
    EXTENSION_32_ONLY,
)


KNOWN_TABLES = set(SCHEMA_TABLES[32])


def extract_tables(sql: str) -> set[str]:
    """Best-effort extraction of base table names referenced in a SQL query.

    Uses sqlglot AST when possible; falls back to a regex scan for resilience
    against partial / invalid SQL the annotator might still want to inspect.
    """
    try:
        parsed = sqlglot.parse_one(sql, dialect='duckdb')
        if parsed is None:
            return _regex_extract(sql)
        return _ast_extract(parsed)
    except Exception:
        return _regex_extract(sql)


def _ast_extract(parsed: exp.Expression) -> set[str]:
    found = set()
    for table_node in parsed.find_all(exp.Table):
        name = table_node.name
        if name and name in KNOWN_TABLES:
            found.add(name)
    return found


_TABLE_RE = re.compile(
    r'\b(' + '|'.join(re.escape(t) for t in sorted(KNOWN_TABLES, key=len, reverse=True)) + r')\b',
    flags=re.IGNORECASE,
)


def _regex_extract(sql: str) -> set[str]:
    found = set()
    for m in _TABLE_RE.finditer(sql or ''):
        token = m.group(1).lower()
        if token in KNOWN_TABLES:
            found.add(token)
    return found


def infer_tier(sql: str) -> Optional[int]:
    """Return the smallest tier that contains every table referenced in `sql`.

    Returns None if no known tables are referenced.
    """
    tables = extract_tables(sql)
    if not tables:
        return None
    if any(t in EXTENSION_32_ONLY for t in tables):
        return 32
    if any(t in EXTENSION_24_ONLY for t in tables):
        return 24
    return 14


def validate_tier(declared: int, sql: str) -> tuple[bool, str]:
    """Compare the annotator's declared tier against the SQL-inferred tier.

    Returns:
        (ok, message)
        - ok=True if declared >= inferred (declared is at least as inclusive)
        - ok=False if declared is strictly smaller (would not run on declared tier)
    """
    inferred = infer_tier(sql)
    if inferred is None:
        return True, "No known tables found in SQL — unable to infer tier."
    if declared >= inferred:
        if declared > inferred:
            return True, (
                f"Declared OCG-{declared}, but tables only require OCG-{inferred}. "
                f"Question would also run on the smaller tier."
            )
        return True, f"Declared OCG-{declared}, matches inferred tier."
    return False, (
        f"Declared OCG-{declared} but SQL references tables that need OCG-{inferred}. "
        f"This question cannot run on OCG-{declared}."
    )
