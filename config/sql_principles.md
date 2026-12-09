# SQL principles

## DuckDB syntax

- Tables are loaded directly — do NOT use any dataset prefix.
- For date differences, use direct subtraction (`date1 - date2` returns
  integer days) or `DATE_DIFF('day', date1, date2)`. Do NOT use
  `JULIANDAY()` or `TIMESTAMP_DIFF()` — they do not exist in DuckDB.
- For date parts, use `EXTRACT(YEAR | MONTH | DAY FROM col)` or
  `strftime('%Y-%m', col)`. Do NOT use `SUBSTR`, `SUBSTRING`, or `LEFT`
  on DATE / TIMESTAMP types.

## Quality checks before returning SQL

Before emitting the final SQL block, verify:

- **Coverage**: did you cover every concept mentioned in the question?
- **Column reality**: every `table.column` you reference must exist
  verbatim in the schema. Do not guess or invent column names.
- **Join validity**: every join you write must use real foreign-key
  columns and respect cardinality (one-to-many joins inflate sums and
  counts unless you pre-aggregate the many-side first).
- **Filter consistency**: when computing a ratio, the numerator and
  denominator must filter from the same row set.

## Output format

Return ONLY the SQL query wrapped in ` ```sql ... ``` ` at the end.
You may think before it; the final answer is a single SQL block.
