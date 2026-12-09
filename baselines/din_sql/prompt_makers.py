"""
Prompt-construction helpers adapted from DIN-SQL.

Source:  https://github.com/MohammadrezaPourreza/Few-shot-NL2SQL-with-prompting
File:    DIN-SQL.py
Lines:
  hard_prompt_maker            452-462
  medium_prompt_maker          462-470
  easy_prompt_maker            471-477
  classification_prompt_maker  478-489
  schema_linking_prompt_maker  490-495
  debuger                      555-571  (note: function name has a typo in the
                                         original — we preserve it as-is for
                                         authenticity)

These functions wrap the verbatim prompt strings from `prompts.py` with the
per-question inputs (question text, schema, schema_links, sub_questions).

Adaptations vs original — documented per function:

1. `database` parameter is now a PRE-BUILT SCHEMA STRING (output of
   `baselines/adapters/schema_adapter.build_din_sql_schema_text()`) instead of
   a Spider `db_id` that gets passed to `find_fields_MYSQL_like(db_id)`. This
   eliminates the Spider tables.json lookup machinery.

2. The "college_2" pre-context (an additional Spider database's schema that
   the original prepends as an anchor in 4 of 5 stages) is OMITTED. Rationale:
   it's a Spider-specific artifact unrelated to our OCG schema and would
   require shipping Spider data inside this repo. This is a documented
   deviation from the paper. The few-shot examples embedded in the prompt
   strings themselves (which ARE the paper's in-context learning content) are
   preserved unchanged.

3. `find_foreign_keys_MYSQL_like(database)` calls are omitted because our
   schema_text already contains the `Foreign_keys = [...]` line appended by
   the schema adapter.

4. The string concatenation and spacing follow the original exactly, so the
   final assembled prompt that reaches the LLM differs from the upstream only
   by: (a) the missing college_2 chunk, (b) schema text is OCG instead of
   Spider, (c) no changes in between. Everything else is byte-identical.

Citation:
Pourreza, M. & Rafiei, D. (2023). DIN-SQL: Decomposed In-Context Learning of
Text-to-SQL with Self-Correction. NeurIPS 2023.
arXiv: 2304.11015
"""

from baselines.din_sql.prompts import (
    schema_linking_prompt,
    classification_prompt,
    easy_prompt,
    medium_prompt,
    hard_prompt,
)


def schema_linking_prompt_maker(test_sample_text, database):
    """Stage 1: schema linking.

    Original: DIN-SQL.py line 490.
    Only difference: `database` is already the full schema text (OCG YAML →
    "Table T, columns = [...]\\nForeign_keys = [...]") instead of a Spider db_id.
    """
    instruction = "# Find the schema_links for generating SQL queries for each question based on the database schema and Foreign keys.\n"
    fields = database  # original: find_fields_MYSQL_like(database)
    # `fields` already ends with "Foreign_keys = [...]\n" from our schema adapter,
    # so the original's separate `foreign_keys = ...` append is unnecessary.
    prompt = instruction + schema_linking_prompt + fields + 'Q: "' + test_sample_text + """"\nA: Let's think step by step."""
    return prompt


def classification_prompt_maker(test_sample_text, database, schema_links):
    """Stage 2: classify as EASY / NON-NESTED / NESTED.

    Original: DIN-SQL.py line 478.
    `college_2` pre-context omitted (see module docstring).
    """
    instruction = "# For the given question, classify it as EASY, NON-NESTED, or NESTED based on nested queries and JOIN.\n"
    instruction += "\nif need nested queries: predict NESTED\n"
    instruction += "elif need JOIN and don't need nested queries: predict NON-NESTED\n"
    instruction += "elif don't need JOIN and don't need nested queries: predict EASY\n\n"
    fields = database  # includes Foreign_keys already
    fields += "\n"
    prompt = instruction + fields + classification_prompt + 'Q: "' + test_sample_text + '\nschema_links: ' + schema_links + "\nA: Let's think step by step."
    return prompt


def easy_prompt_maker(test_sample_text, database, schema_links):
    """Stage 3a: SQL generation for EASY questions.

    Original: DIN-SQL.py line 471.
    """
    instruction = "# Use the the schema links to generate the SQL queries for each of the questions.\n"
    fields = database
    fields += "\n"
    prompt = instruction + fields + easy_prompt + 'Q: "' + test_sample_text + '\nSchema_links: ' + schema_links + '\nSQL:'
    return prompt


def medium_prompt_maker(test_sample_text, database, schema_links):
    """Stage 3b: SQL generation for NON-NESTED questions.

    Original: DIN-SQL.py line 462.
    """
    instruction = "# Use the the schema links and Intermediate_representation to generate the SQL queries for each of the questions.\n"
    fields = database
    fields += "\n"
    prompt = instruction + fields + medium_prompt + 'Q: "' + test_sample_text + '\nSchema_links: ' + schema_links + "\nA: Let's think step by step."
    return prompt


def hard_prompt_maker(test_sample_text, database, schema_links, sub_questions):
    """Stage 3c: SQL generation for NESTED questions.

    Original: DIN-SQL.py line 452.
    """
    instruction = "# Use the intermediate representation and the schema links to generate the SQL queries for each of the questions.\n"
    fields = database
    stepping = f'''\nA: Let's think step by step. "{test_sample_text}" can be solved by knowing the answer to the following sub-question "{sub_questions}".'''
    fields += "\n"
    prompt = instruction + fields + hard_prompt + 'Q: "' + test_sample_text + '"' + '\nschema_links: ' + schema_links + stepping + '\nThe SQL query for the sub-question"'
    return prompt


def debuger(test_sample_text, database, sql):
    """Stage 4: self-correction on SQL error.

    Original: DIN-SQL.py line 555.
    Note: the function name has a typo ('debuger' instead of 'debugger') in the
    original — we preserve it for authenticity. The prompt refers to SQLite but
    we execute on DuckDB; since DIN-SQL's corrections are syntactic advice
    ('add DISTINCT', 'fix JOIN'), the SQL-dialect difference is minor in
    practice and documented here as a deviation.
    """
    instruction = """#### For the given question, use the provided tables, columns, foreign keys, and primary keys to fix the given SQLite SQL QUERY for any issues. If there are any problems, fix them. If there are no issues, return the SQLite SQL QUERY as is.
#### Use the following instructions for fixing the SQL QUERY:
1) Use the database values that are explicitly mentioned in the question.
2) Pay attention to the columns that are used for the JOIN by using the Foreign_keys.
3) Use DESC and DISTINCT when needed.
4) Pay attention to the columns that are used for the GROUP BY statement.
5) Pay attention to the columns that are used for the SELECT statement.
6) Only change the GROUP BY clause when necessary (Avoid redundant columns in GROUP BY).
7) Use GROUP BY on one column only.

"""
    fields = database  # schema text already contains Foreign_keys; Primary_keys not in our schema adapter
    prompt = instruction + fields + '#### Question: ' + test_sample_text + '\n#### SQLite SQL QUERY\n' + sql + '\n#### SQLite FIXED SQL QUERY\nSELECT'
    return prompt
