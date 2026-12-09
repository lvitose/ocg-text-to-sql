# SQL Tips for This Database

Schema-specific traps are attached to individual tables and joins — you'll see them when you call `get_table_columns`, `get_table_description`, or `find_join_path`, and again in the seed context for tables already in scope. The tips below are universal SQL/DuckDB rules that apply to every query.

## Fan-out and Join Cardinality

Before writing any JOIN, call `find_join_path` and read its `warning` field. Then apply:

- **one-to-one / many-to-one**: safe to join and aggregate directly.
- **one-to-many**: the "one" side gets duplicated. AVG/SUM/COUNT on "one"-side columns will be inflated. Pre-aggregate the "many" side in a CTE first.
- **many-to-many**: cartesian explosion. Deduplicate one side with `SELECT DISTINCT key1, key2` before joining.

When you JOIN a table that has multiple rows per key, COUNT(*) and SUM() will be inflated. Use COUNT(DISTINCT ...) for the parent table's grain, or pre-aggregate in a subquery/CTE first.

## DuckDB SQL Syntax

For date differences, use direct subtraction: `date1 - date2` returns an integer number of days. You can also use `DATE_DIFF('day', date1, date2)`. Do NOT use JULIANDAY() or TIMESTAMP_DIFF() — they do not exist in DuckDB and will cause an error.

## "How many X have Y?" — Wrap in Subquery

When the question asks "how many X have Y" (e.g., "how many customers bought from 3+ suppliers", "how many shipments had 2+ failed attempts"), you need TWO levels of aggregation:
1. Inner: GROUP BY X, HAVING condition on Y
2. Outer: SELECT COUNT(*) FROM (inner)

Common mistake: doing `SELECT COUNT(DISTINCT x) ... GROUP BY x HAVING ...` returns individual rows, not a single count. Always wrap with `SELECT COUNT(*) FROM (SELECT ... GROUP BY ... HAVING ...) sub`.
