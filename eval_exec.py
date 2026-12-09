#!/usr/bin/env python3
"""
Execution-based evaluation: generate SQL, run on DuckDB, compare results.

Usage:
    python3 eval_exec.py                 # Run all questions
    python3 eval_exec.py --limit 5       # Run first 5 questions
    python3 eval_exec.py --agent-only    # Skip baseline
    python3 eval_exec.py --baseline-only # Skip agent
"""

import json
import os
import sys
import re
import time
import argparse
import hashlib
from datetime import datetime

import duckdb
import yaml
import google.generativeai as genai

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from rag import constants
from rag.constants import (AGENT_MODEL, BASELINE_MODEL, MAX_AGENT_RETRIES,
                           NUMERIC_TOLERANCE, PCT_TOLERANCE,
                           SCHEMA_TABLES, SCHEMA_METRICS)

# Resolves to the repo root, or to OCG_DATASET_DIR when set (BIRD etc.).
BASE_DIR = constants.BASE_DIR


# ============================================================================
# Helpers
# ============================================================================

def _clean_sql(sql: str) -> str:
    """Remove backticks."""
    return sql.replace('`', '')


def _kg_build_record(kg_path: str) -> dict | None:
    """Build record of the knowledge graph (value-list policy, builder commit) written by
    build_knowledge_graph.py next to the graph; None when absent."""
    try:
        with open(os.path.join(os.path.dirname(kg_path), 'knowledge_graph_build_meta.json')) as f:
            return json.load(f).get(os.path.basename(kg_path))
    except Exception:
        return None


def _sha256_file(path: str) -> str | None:
    """sha256 of a file (used to pin the exact knowledge graph a run used)."""
    try:
        h = hashlib.sha256()
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 20), b''):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


# ============================================================================
# DuckDB setup
# ============================================================================

# Module-level scoping for scaling runs. main() sets this from --schema-size.
# create_duckdb() uses it as a default when the caller does not supply one.
_CURRENT_SCHEMA_SIZE: int | None = None


def create_duckdb(schema_size: int | None = None) -> duckdb.DuckDBPyConnection:
    """Create DuckDB connection with tables loaded.

    If schema_size (explicit arg or module-level _CURRENT_SCHEMA_SIZE) is set
    to 14/24/32, only tables in SCHEMA_TABLES[size] are loaded — this is what
    enables controlled scaling tests, since otherwise the agent could query
    any table regardless of the --schema-size flag.

    Otherwise, every CSV in output/ is discovered.
    """
    if schema_size is None:
        schema_size = _CURRENT_SCHEMA_SIZE

    con = duckdb.connect()
    output_dir = os.path.join(BASE_DIR, 'output')
    # Skip caches and HTML dashboards — we only want actual table CSVs
    skip_files = {'eval_exec_results.json', 'eval_results.json',
                  'embeddings_cache.json', 'embeddings_cache_openai.json',
                  'knowledge_graph.json', 'knowledge_graph.html',
                  'architecture.html', 'dashboard.html'}

    allowed_tables = set(SCHEMA_TABLES.get(schema_size, [])) if schema_size else None

    for fname in sorted(os.listdir(output_dir)):
        if not fname.endswith('.csv'):
            continue
        if fname in skip_files:
            continue
        table_name = fname[:-4]  # strip .csv
        if allowed_tables is not None and table_name not in allowed_tables:
            continue
        csv_path = os.path.join(output_dir, fname)
        try:
            con.execute(f"CREATE TABLE {table_name} AS SELECT * FROM read_csv_auto('{csv_path}')")
        except Exception:
            pass  # skip malformed CSVs silently; schema YAML is source of truth
    return con


def execute_sql(con, sql: str) -> tuple[list | None, list, str | None]:
    """Execute SQL and return (rows, columns, error). rows is list of tuples, columns is list of names."""
    if not sql or len(sql.strip()) < 10:
        return None, [], "Empty or invalid SQL"
    try:
        rel = con.execute(_clean_sql(sql))
        if rel is None:
            return None, [], "Query returned no result"
        columns = [desc[0] for desc in rel.description] if rel.description else []
        result = rel.fetchall()
        return result, columns, None
    except Exception as e:
        return None, [], str(e)






from rag.comparison import compare_results


def extract_sql(text):
    """Extract SQL from markdown code block."""
    match = re.search(r'```sql\s*(.*?)\s*```', text, re.DOTALL)
    return match.group(1).strip() if match else text.strip()


# ============================================================================
# Baseline
# ============================================================================


# SCHEMA_TABLES, SCHEMA_METRICS imported from rag.constants


def load_full_schema(schema_size: int | None = None, info_level: str = 'legacy',
                     values_cap: int = 20, include_stats: bool = False,
                     graph_path: str | None = None, values_complete_below: int = 0) -> str:
    """Load full schema for vanilla baseline prompt.

    Args:
        schema_size: 14, 24, or 32 to filter tables to that schema version.
                     None = include all tables (default, backwards compatible).
        info_level:  'legacy' (default) reproduces the released dump byte-for-byte:
                     table + column descriptions, top-5 popular values, JOIN lines,
                     and metrics as `name = calculation` ONLY.
                     'full' renders everything the knowledge graph holds for the
                     tier (every node and edge property, full metric definitions
                     with description / filters / notes / columns) so the baseline
                     is an information superset of the agent's seed and tools.
        values_cap:  'full' only — popular values listed per column (0 = all stored).
        include_stats: 'full' only — append per-column CSV statistics (the same
                     derived numbers the agent's get_column_details tool computes).
        graph_path:  'full' only — knowledge graph file to render (defaults to
                     output/knowledge_graph.json; pass the tier graph the agent uses).
        values_complete_below: 'full' only — columns with fewer stored values than
                     this are listed completely regardless of values_cap (0 = off).
                     51 mirrors the KG builder's own all-values threshold (≤ 50).
    """
    if info_level == 'full':
        return _load_full_info_schema(schema_size, values_cap=values_cap,
                                      include_stats=include_stats, graph_path=graph_path,
                                      values_complete_below=values_complete_below)
    if info_level != 'legacy':
        raise ValueError(f"unknown info_level {info_level!r} (expected 'legacy' or 'full')")
    with open(constants.config_path('table_descriptions.yaml')) as f:
        desc = yaml.safe_load(f)
    with open(constants.config_path('relationships.yaml')) as f:
        rels = yaml.safe_load(f)
    with open(constants.config_path('metrics.yaml')) as f:
        metrics = yaml.safe_load(f)
    with open(constants.config_path('project.md')) as f:
        project = f.read()
    with open(constants.config_path('tips.md')) as f:
        tips = f.read()
    # sql_principles.md is shared with the agent's system prompt — same
    # quality checks, same DuckDB syntax rules, same output format. The
    # agent additionally has tool-specific workflow in instructions.md;
    # the vanilla baseline does not, since it has no tools to apply it to.
    with open(constants.config_path('sql_principles.md')) as f:
        sql_principles = f.read()

    # Load knowledge graph for popular values (the full graph as released; fall back to
    # the tier graph the agent uses when a dataset dir ships only tier graphs).
    import json as _json
    kg_file = os.path.join(BASE_DIR, 'output', 'knowledge_graph.json')
    if not os.path.exists(kg_file) and graph_path and os.path.exists(graph_path):
        kg_file = graph_path
    with open(kg_file) as f:
        graph = _json.load(f)
    popular_values = {}
    for node in graph['nodes']:
        if node['type'] == 'column' and node.get('popular_values'):
            popular_values[(node['table'], node['name'])] = node['popular_values']

    # Filter tables and metrics by schema size
    allowed_tables = set(SCHEMA_TABLES.get(schema_size, [])) if schema_size else None
    allowed_metrics = set(SCHEMA_METRICS.get(schema_size, [])) if schema_size else None

    ctx = project + '\n\n' + tips + '\n\n' + sql_principles + '\n\n# Database Schema\n\n'
    for tn, info in desc.items():
        if allowed_tables and tn not in allowed_tables:
            continue
        ri = rels.get(tn, {})
        ctx += f'## {tn}\n{info["description"]}\nGrain: {ri.get("grain","")}\nColumns:\n'
        for col, cd in info.get('columns', {}).items():
            vals = popular_values.get((tn, col), [])
            vals_str = f' | Values: {", ".join(str(v) for v in vals[:5])}' if vals else ''
            ctx += f'  - {col}: {cd}{vals_str}\n'
        for r in ri.get('relationships', []):
            target_table = r.get('target', '')
            if allowed_tables and target_table not in allowed_tables:
                continue
            j = r.get('join', {})
            ctx += f'  JOIN: {tn}.{j.get("source","")} = {r["target"]}.{j.get("target","")} [{r.get("semantic_label","")}, {r.get("cardinality","")}, {r.get("join_type","")}]\n'
        ctx += '\n'
    ctx += '# Metrics\n'
    for n, m in metrics.items():
        if allowed_metrics and n not in allowed_metrics:
            continue
        ctx += f'  {n} = {m["calculation"]}\n'
    return ctx


def _fmt_popular_values(vals, cap: int, n_distinct: int | None = None) -> str:
    """Render a column's stored popular values (most frequent first) for the 'full' dump.

    The label states honestly whether the list is the column's complete value domain
    ("all N distinct") or a most-frequent prefix, using the true distinct count from
    the CSV when available (the KG stores all values for low-cardinality columns, up
    to 500 for categorical lookups and only 5 for high-cardinality numeric columns).
    """
    if not vals:
        return ''
    stored = len(vals)
    shown = stored if (cap <= 0 or stored <= cap) else cap
    body = ', '.join(str(v) for v in vals[:shown])
    if n_distinct is not None and stored >= n_distinct:
        if shown >= stored:
            return f' | Values (all {n_distinct} distinct): {body}'
        return f' | Values ({shown} of {n_distinct} distinct, most frequent first): {body} (+{n_distinct - shown} more)'
    total = n_distinct if n_distinct is not None else stored
    if shown >= stored:
        return f' | Values ({shown} most frequent of {total} distinct): {body}'
    return f' | Values ({shown} most frequent of {total} distinct): {body} (+{total - shown} more)'


def _distinct_counts_for(table_names) -> dict:
    """True distinct-value count per column from the CSVs (one DuckDB scan per table),
    keyed by (table, column). Used to label popular-value lists as complete or partial."""
    out = {}
    try:
        con = duckdb.connect()
        for tn in table_names:
            fname = constants.TABLE_CSV_MAP.get(tn, f'{tn}.csv')
            path = os.path.join(BASE_DIR, 'output', fname)
            if not os.path.exists(path):
                continue
            cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_csv_auto('{path}')").fetchall()]
            if not cols:
                continue
            expr = ', '.join(f'COUNT(DISTINCT "{c}")' for c in cols)
            row = con.execute(f"SELECT {expr} FROM read_csv_auto('{path}')").fetchone()
            for c, v in zip(cols, row):
                out[(tn, c)] = int(v)
    except Exception as e:  # labelling must never break the run
        print(f"WARN: distinct counts unavailable ({type(e).__name__}: {str(e)[:80]})")
    return out


def _column_stats_for(table_names) -> dict:
    """Per-column CSV statistics, computed the same way the agent's get_column_details
    tool does (first 50 000 rows): distinct count, null count, min / max / mean for
    numeric columns. Keyed by (table, column)."""
    import pandas as pd
    out = {}
    for tn in table_names:
        fname = constants.TABLE_CSV_MAP.get(tn, f'{tn}.csv')
        path = os.path.join(BASE_DIR, 'output', fname)
        if not os.path.exists(path):
            continue
        df = pd.read_csv(path, nrows=50000, low_memory=False)
        for c in df.columns:
            s = df[c]
            nn = s.dropna()
            d = {'distinct': int(nn.nunique()), 'nulls': int(s.isna().sum())}
            if str(s.dtype) in ('float64', 'int64'):
                d.update({'min': float(nn.min()), 'max': float(nn.max()), 'mean': round(float(nn.mean()), 2)})
            out[(tn, c)] = d
    return out


def _load_full_info_schema(schema_size: int | None, values_cap: int = 20,
                           include_stats: bool = False, graph_path: str | None = None,
                           values_complete_below: int = 0) -> str:
    """Information-complete vanilla-baseline context (info_level='full').

    Renders EVERYTHING the knowledge graph holds for the active tier, untruncated:
      * tables   — description, grain, primary key, domain
      * columns  — data type, PK / FK (with target), description, stored popular
                   values (up to `values_cap`; columns with fewer stored values are
                   listed completely), optional CSV statistics
      * joins    — every JOINS_TO edge with semantic label, reverse label,
                   cardinality, join type and the edge's natural-language description
      * metrics  — formula, description, filters, notes, columns used, filter
                   columns, tables (the seed's [METRIC] block, untruncated)
    The shared prompt blocks (project.md, tips.md, sql_principles.md) and the section
    order are identical to the legacy dump; only the information content changes.
    """
    from collections import defaultdict
    with open(constants.config_path('table_descriptions.yaml')) as f:
        desc = yaml.safe_load(f)
    with open(constants.config_path('metrics.yaml')) as f:
        metrics_yaml = yaml.safe_load(f)
    with open(constants.config_path('project.md')) as f:
        project = f.read()
    with open(constants.config_path('tips.md')) as f:
        tips = f.read()
    with open(constants.config_path('sql_principles.md')) as f:
        sql_principles = f.read()
    if graph_path is None:
        graph_path = os.path.join(BASE_DIR, 'output', 'knowledge_graph.json')
    with open(graph_path) as f:
        graph = json.load(f)

    allowed_tables = set(SCHEMA_TABLES.get(schema_size, [])) if schema_size else None
    allowed_metrics = set(SCHEMA_METRICS.get(schema_size, [])) if schema_size else None

    nodes, edges = graph['nodes'], graph['edges']
    tnode = {n['name']: n for n in nodes if n['type'] == 'table'
             and (allowed_tables is None or n['name'] in allowed_tables)}
    # Same table order as the legacy dump (table_descriptions.yaml order), KG content.
    table_order = [tn for tn in desc if tn in tnode] + [tn for tn in tnode if tn not in desc]
    cols_by_table = defaultdict(list)
    for n in nodes:
        if n['type'] == 'column' and n.get('table') in tnode:
            cols_by_table[n['table']].append(n)
    joins_by_table = defaultdict(list)
    for e in edges:
        if e.get('type') == 'JOINS_TO':
            s = e['source'].replace('column:', '', 1)
            t = e['target'].replace('column:', '', 1)
            st, tt = s.split('.', 1)[0], t.split('.', 1)[0]
            if st in tnode and tt in tnode:
                joins_by_table[st].append((s, t, e))
    calc_cols, filt_cols = defaultdict(list), defaultdict(list)
    for e in edges:
        if e['source'].startswith('metric:') and e.get('type') in ('CALCULATED_FROM', 'FILTERED_BY'):
            bucket = calc_cols if e['type'] == 'CALCULATED_FROM' else filt_cols
            bucket[e['source'][len('metric:'):]].append(e['target'].replace('column:', '', 1))
    metric_nodes = [n for n in nodes if n['type'] == 'metric'
                    and (allowed_metrics is None or n['name'] in allowed_metrics)]
    stats = _column_stats_for(table_order) if include_stats else {}
    distinct = _distinct_counts_for(table_order)

    ctx = project + '\n\n' + tips + '\n\n' + sql_principles + '\n\n# Database Schema\n\n'
    ctx += (f'Complete documentation of all {len(table_order)} tables: every column with its data '
            'type, key status, description and most frequent values; every join with its '
            'cardinality and meaning.\n\n')
    for tn in table_order:
        t = tnode[tn]
        ctx += f"## {tn}\n{t.get('description', '')}\nGrain: {t.get('grain', '')}\n"
        pk = t.get('primary_key') or []
        if pk:
            ctx += f"Primary key: {', '.join(pk)}\n"
        if t.get('domain'):
            ctx += f"Domain: {t['domain']}\n"
        ctx += 'Columns:\n'
        for c in cols_by_table[tn]:
            flags = [c.get('data_type', '')]
            if c.get('is_primary_key'):
                flags.append('PK')
            if c.get('is_foreign_key'):
                flags.append(f"FK → {c['fk_target']}" if c.get('fk_target') else 'FK')
            line = f"  - {c['name']} ({', '.join(x for x in flags if x)}): {c.get('description', '')}"
            pv = c.get('popular_values') or []
            cap = 0 if (values_complete_below and len(pv) < values_complete_below) else values_cap
            line += _fmt_popular_values(pv, cap, distinct.get((tn, c['name'])))
            st = stats.get((tn, c['name']))
            if st:
                line += ' | Stats: ' + ', '.join(f'{k}={v}' for k, v in st.items())
            ctx += line + '\n'
        js = joins_by_table.get(tn, [])
        if js:
            ctx += 'Relationships:\n'
            for s, t_, e in js:
                ctx += (f"  JOIN: {s} = {t_} [{e.get('semantic_label', '')} / reverse: "
                        f"{e.get('reverse_label', '')}, {e.get('cardinality', '')}, {e.get('join_type', '')}]")
                if e.get('description'):
                    ctx += f" — {e['description']}"
                ctx += '\n'
        ctx += '\n'

    ctx += '# Metrics\n'
    ctx += ('Business metrics defined for this database. Each entry gives the formula, the business '
            'description, the required filter conditions, notes / caveats, and the columns and tables '
            'it uses.\n')
    for m in metric_nodes:
        name = m['name']
        y = metrics_yaml.get(name, {})
        ctx += f"  [METRIC] {name} = {m.get('calculation', '')}\n"
        ctx += f"         description: {m.get('description', '')}\n"
        filt = m.get('filters') or y.get('filters')
        if filt and str(filt).strip().lower() != 'none':
            ctx += f"         filter: {filt}\n"
        notes = m.get('notes') or y.get('notes')
        if notes:
            ctx += f"         note: {notes}\n"
        uses = list(dict.fromkeys(list(m.get('columns') or []) + calc_cols.get(name, [])))
        if uses:
            ctx += f"         uses: {', '.join(uses)}\n"
        if filt_cols.get(name):
            ctx += f"         filtered by: {', '.join(filt_cols[name])}\n"
        tabs = y.get('tables') or sorted({c.split('.', 1)[0] for c in uses if '.' in c})
        if tabs:
            ctx += f"         tables: {', '.join(tabs)}\n"
    return ctx


# Seed-only / seed-replay arms only (set in main): record which model version the API reports for every
# call, so a run on a deprecated model id shows it if the provider serves another model. Off by default,
# so every other run keeps the token split it always had.
_RECORD_SERVED_MODEL = False


def _merge_served(into: dict, src: dict) -> None:
    """Add src's per-model call counts (if any) to into."""
    for _mv, _n in ((src or {}).get('served_models') or {}).items():
        into.setdefault('served_models', {})
        into['served_models'][_mv] = into['served_models'].get(_mv, 0) + _n


def _new_token_split() -> dict:
    """Accumulator for prompt / output / thinking tokens across the LLM calls of one question."""
    return {'calls': 0, 'prompt': 0, 'output': 0, 'thoughts': 0, 'thoughts_reported': False, 'total': 0}


def _acc_usage(split: dict, response) -> int:
    """Add one response's usage_metadata to `split`; return its total_token_count.

    prompt = prompt_token_count, output = candidates_token_count, thoughts =
    thoughts_token_count when the SDK exposes it (otherwise total - prompt - output
    is the unattributed remainder, recorded as `unattributed` when the split is
    finalised). Set TOKEN_DEBUG=1 to print the raw usage_metadata of the first call.
    """
    um = getattr(response, 'usage_metadata', None)
    if not um:
        return 0
    p = getattr(um, 'prompt_token_count', 0) or 0
    c = getattr(um, 'candidates_token_count', 0) or 0
    t = getattr(um, 'total_token_count', 0) or 0
    th = getattr(um, 'thoughts_token_count', None)
    split['calls'] += 1
    split['prompt'] += p
    split['output'] += c
    split['total'] += t
    if _RECORD_SERVED_MODEL:
        _mv = str(getattr(response, 'model_version', '') or '') or '(not reported)'
        _served = split.setdefault('served_models', {})
        _served[_mv] = _served.get(_mv, 0) + 1
    if th is not None:
        split['thoughts'] += th or 0
        split['thoughts_reported'] = True
    if os.environ.get('TOKEN_DEBUG') and not getattr(_acc_usage, '_printed', False):
        print(f"[usage_metadata] {str(um)!r}"[:400])
        _acc_usage._printed = True
    return t


def _finalise_split(split: dict) -> dict:
    """Add the derived remainder so prompt + output + thoughts + unattributed == total."""
    split = dict(split)
    split['unattributed'] = split['total'] - split['prompt'] - split['output'] - (split['thoughts'] if split['thoughts_reported'] else 0)
    return split


def _baseline_system_prompt(full_schema: str) -> str:
    """Vanilla baseline system prompt.

    The full_schema string already contains: project.md + tips.md +
    sql_principles.md (the same shared blocks the agent gets) + the full
    schema dump. We only add a one-line role intro here and let the
    output-format rule come from sql_principles.md, so this prompt and
    the agent's prompt share every shared block byte-for-byte.
    """
    return f"""You are a DuckDB SQL expert. Given a natural language question, write a SQL query that answers it.

{full_schema}"""


def run_baseline(question: str, full_schema: str) -> tuple[str, float, int]:
    """Single-shot vanilla baseline. Use run_baseline_with_retry for the retry loop."""
    model = genai.GenerativeModel(BASELINE_MODEL, system_instruction=_baseline_system_prompt(full_schema))
    t0 = time.time()
    response = model.generate_content(f"Question: {question}")
    elapsed = time.time() - t0
    text = response.text if response.text else ''
    tokens = 0
    if hasattr(response, 'usage_metadata') and response.usage_metadata:
        tokens = getattr(response.usage_metadata, 'total_token_count', 0) or 0
    return extract_sql(text), elapsed, tokens


def run_baseline_with_retry(question: str, full_schema: str, tools, local_con) -> tuple[str, float, int, list]:
    """Vanilla baseline with up to MAX_POST_CHECK_ATTEMPTS validation+execution retries.

    Mirrors the agent's post-check loop: every retry re-injects the full schema and the
    original question alongside the error so the model can rewrite the entire SQL with
    fresh access to column names. Each attempt re-validates and re-executes the LATEST
    SQL — retries that introduce fresh hallucinations get caught instead of passing
    through silently.

    Returns:
        (sql, total_elapsed, total_tokens, retry_log, token_split)
        retry_log is a list of {attempt, validate_errors, execute_error, issue} dicts.
        token_split breaks total_tokens into prompt / output / thoughts per question.
    """
    MAX_POST_CHECK_ATTEMPTS = 5
    sys_prompt = _baseline_system_prompt(full_schema)
    model = genai.GenerativeModel(BASELINE_MODEL, system_instruction=sys_prompt)

    total_elapsed = 0.0
    total_tokens = 0
    split = _new_token_split()
    retry_log: list = []

    # Initial attempt
    t0 = time.time()
    response = model.generate_content(f"Question: {question}")
    total_elapsed += time.time() - t0
    total_tokens += _acc_usage(split, response)
    text = response.text if response.text else ''
    sql = _clean_sql(extract_sql(text))

    for attempt in range(MAX_POST_CHECK_ATTEMPTS):
        if not sql or len(sql) <= 10:
            retry_log.append({"attempt": attempt + 1, "issue": "empty SQL", "exhausted": True})
            break

        feedback = None

        # Step 1: schema validation against the KG
        validation = tools.validate_sql(sql)
        had_errors = not validation.get("valid", True)
        log_entry: dict = {"attempt": attempt + 1, "validate_errors": had_errors}
        if had_errors:
            err_lines = []
            for err in validation["errors"]:
                line = f"- {err.get('error', 'Unknown error')}"
                if err.get('did_you_mean'):
                    line += f" — use {err['did_you_mean'][0]} instead"
                elif err.get('suggestion'):
                    line += f" — {err['suggestion']}"
                err_lines.append(line)
            feedback = "Schema validation errors:\n" + "\n".join(err_lines)

        # Step 2: execution sanity check
        if not feedback:
            try:
                result, cols, err = execute_sql(local_con, sql)
                if err:
                    feedback = f"SQL execution error: {err}"
                elif result is not None and len(result) == 0:
                    feedback = ("Query returned 0 rows. Check your date filters, join conditions, "
                                "or WHERE clauses — they may be too restrictive.")
                elif result is not None and len(result) > 0:
                    all_null_or_zero = True
                    for row in result[:20]:
                        for val in row:
                            if val is not None:
                                try:
                                    if float(val) != 0:
                                        all_null_or_zero = False
                                        break
                                except (ValueError, TypeError):
                                    all_null_or_zero = False
                                    break
                        if not all_null_or_zero:
                            break
                    if all_null_or_zero:
                        sample = str(result[:3])
                        feedback = (f"Query returned {len(result)} rows but all values are NULL or 0: {sample}. "
                                    "This is likely wrong. Check your joins and filters.")
            except Exception as e:
                feedback = f"Execution failure: {type(e).__name__}: {str(e)[:120]}"

        # Success: passed both checks
        if not feedback:
            log_entry["issue"] = None
            retry_log.append(log_entry)
            break

        log_entry["issue"] = feedback[:120]

        # Last attempt — exhausted
        if attempt == MAX_POST_CHECK_ATTEMPTS - 1:
            log_entry["exhausted"] = True
            retry_log.append(log_entry)
            break

        retry_log.append(log_entry)

        # Send a fresh retry. Gemini generate_content is stateless — re-inject full
        # schema + question + error so the model has everything it needs to rewrite.
        retry_user_message = (
            f"Question: {question}\n\n"
            f"Your previous SQL attempt failed (attempt {attempt + 1} of {MAX_POST_CHECK_ATTEMPTS}).\n\n"
            "=== PREVIOUS SQL ===\n"
            f"```sql\n{sql}\n```\n\n"
            "=== ERROR ===\n"
            f"{feedback}\n\n"
            "Rewrite the ENTIRE SQL query using ONLY column names that appear in the schema "
            "(provided in the system instruction above). Do not invent columns. Return the "
            "corrected SQL in a ```sql ... ``` block."
        )
        try:
            t0 = time.time()
            response = model.generate_content(retry_user_message)
            total_elapsed += time.time() - t0
            total_tokens += _acc_usage(split, response)
            text = response.text if response.text else ''
            sql_fixed = _clean_sql(extract_sql(text))
            if sql_fixed and len(sql_fixed) > 10:
                sql = sql_fixed
            else:
                retry_log.append({"attempt": attempt + 1, "issue": "retry produced empty SQL", "exhausted": True})
                break
        except Exception as e:
            retry_log.append({"attempt": attempt + 1, "issue": f"retry exception: {type(e).__name__}", "exhausted": True})
            break

    return sql, total_elapsed, total_tokens, retry_log, _finalise_split(split)


def run_local_baseline(question: str, full_schema: str, model_name: str = "qwen2.5-coder:7b-instruct") -> tuple[str, float, int]:
    """Run vanilla baseline on a local Ollama model."""
    import urllib.request
    system_prompt = f"""You are a DuckDB SQL expert. Write SQL to answer the question.
Tables are loaded directly — do NOT use any dataset prefix.
For date differences use direct subtraction (date1 - date2) or DATE_DIFF. Do NOT use JULIANDAY or TIMESTAMP_DIFF.

{full_schema}

Return ONLY SQL in a ```sql ``` block."""

    payload = json.dumps({
        "model": model_name,
        "system": system_prompt,
        "prompt": f"Question: {question}",
        "stream": False,
        "options": {"temperature": 0, "num_ctx": 32768},
    }).encode()

    req = urllib.request.Request(
        "http://localhost:11434/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=300) as resp:
        result = json.loads(resp.read())
    elapsed = time.time() - t0

    text = result.get("response", "")
    # Ollama reports token counts
    tokens = result.get("prompt_eval_count", 0) + result.get("eval_count", 0)
    return extract_sql(text), elapsed, tokens


# ============================================================================
# Agent
# ============================================================================

from rag.embeddings import EmbeddingIndex
from rag.value_index import ValueIndex
from rag.tools import AgentTools
from agent import (build_seed_context, build_system_prompt, TOOL_DECLARATIONS,
                    build_graph_system_prompt, GRAPH_TOOL_DECLARATIONS)
from rag.dispatcher import dispatch_tool, dispatch_graph_tool
from rag.constants import MAX_TOOL_ROUNDS



# MAX_AGENT_RETRIES imported from rag.constants


def _run_agent_once(question, tools, seed, system_prompt, tool_declarations=None, tool_dispatcher=None):
    """Single agent attempt. Returns (sql, tool_calls, elapsed, total_tokens, tool_log, rounds)."""
    if tool_declarations is None:
        from agent import active_tool_declarations
        tool_declarations = active_tool_declarations()   # honours TOOLSET=v2 (--toolset v2)
    if tool_dispatcher is None:
        if os.environ.get('TOOLSET', 'v1') == 'v2':
            from rag.tools_v2 import dispatch_tool_v2
            tool_dispatcher = dispatch_tool_v2
        else:
            tool_dispatcher = dispatch_tool
    # Seed-only arm (--seed-only): an explicitly EMPTY declaration list means no tools are offered,
    # so the model is built without the `tools` argument. Every other caller passes None (resolved
    # above) or a non-empty list and gets exactly the request it always got.
    _model_kwargs = {} if tool_declarations == [] else {'tools': [{"function_declarations": tool_declarations}]}
    model = genai.GenerativeModel(AGENT_MODEL, system_instruction=system_prompt, **_model_kwargs)

    t0 = time.time()
    chat = model.start_chat()
    response = chat.send_message(f"Question: {question}\n\n{seed}")

    tool_calls = 0
    total_tokens = 0
    split = _new_token_split()  # prompt / output / thoughts breakdown of total_tokens
    tool_log = []  # track each tool call: name, args keys, success
    rounds = 0     # count chat round-trips

    # Track tokens from first response
    total_tokens += _acc_usage(split, response)

    for _ in range(MAX_TOOL_ROUNDS):
        fn_calls = [p.function_call for p in response.parts if hasattr(p, 'function_call') and p.function_call]
        if not fn_calls:
            break

        rounds += 1
        parts = []
        for fc in fn_calls:
            tool_calls += 1
            args = dict(fc.args) if fc.args else {}
            try:
                result = tool_dispatcher(fc.name, args, tools)
                tool_log.append({"name": fc.name, "args": dict(args), "error": None, "round": rounds})
            except Exception as e:
                result = {"error": str(e)}
                tool_log.append({"name": fc.name, "args": dict(args), "error": str(e)[:80], "round": rounds})
            parts.append(genai.protos.Part(
                function_response=genai.protos.FunctionResponse(
                    name=fc.name, response={"result": json.dumps(result, default=str)}
                )
            ))

        try:
            response = chat.send_message(genai.protos.Content(parts=parts))
            total_tokens += _acc_usage(split, response)
        except Exception as e:
            try:
                response = chat.send_message(f"Error: {e}. Try again and write the SQL.")
                total_tokens += _acc_usage(split, response)
            except Exception:  # recovery failed, exit tool loop
                break

    text = ''.join(p.text for p in response.parts if hasattr(p, 'text') and p.text)
    sql = extract_sql(text)
    sql = _clean_sql(sql)
    if not sql:
        # Diagnose empty responses: Gemini returns no parts e.g. on MALFORMED_FUNCTION_CALL,
        # SAFETY or RECITATION; record the finish reason so the failure class is auditable.
        try:
            cand = response.candidates[0] if response.candidates else None
            reason = str(getattr(cand, 'finish_reason', None)) if cand else 'no-candidates'
            block = str(getattr(getattr(response, 'prompt_feedback', None), 'block_reason', '') or '')
            tool_log.append({"name": "_empty_response", "finish_reason": reason, "block_reason": block,
                             "rounds": rounds, "tool_calls": tool_calls})
        except Exception:
            pass

    # Forced post-check loop: validate schema + execute SQL, retry up to MAX_POST_CHECK_ATTEMPTS
    # times if either step fails. Each iteration re-validates the LATEST SQL so retries that
    # introduce fresh hallucinations get caught instead of silently passing through.
    MAX_POST_CHECK_ATTEMPTS = 5
    if sql and len(sql) > 10:
        for attempt in range(MAX_POST_CHECK_ATTEMPTS):
            feedback = None

            # Step 1: Schema validation. On the first attempt we skip this if the agent
            # already called validate_sql itself (avoid double-counting); on retries we
            # always re-validate because the SQL is new.
            skip_validate = (attempt == 0 and any(c["name"] == "validate_sql" for c in tool_log))
            if not skip_validate:
                validation = tools.validate_sql(sql)
                tool_calls += 1
                had_errors = not validation.get("valid", True)
                tool_log.append({
                    "name": "validate_sql", "forced": True, "attempt": attempt + 1,
                    "found_errors": had_errors,
                    "errors": validation.get("errors", []) if had_errors else [],
                })
                if had_errors:
                    err_lines = []
                    for err in validation["errors"]:
                        line = f"- {err.get('error', 'Unknown error')}"
                        if err.get('did_you_mean'):
                            line += f" — use {err['did_you_mean'][0]} instead"
                        elif err.get('suggestion'):
                            line += f" — {err['suggestion']}"
                        err_lines.append(line)
                    feedback = "Schema validation errors:\n" + "\n".join(err_lines)

            # Step 2: Execute SQL and check result (only if schema was OK)
            if not feedback:
                try:
                    verify_con = create_duckdb()
                    result, cols, err = execute_sql(verify_con, sql)
                    if err:
                        feedback = f"SQL execution error: {err}"
                    elif result is not None and len(result) == 0:
                        feedback = ("Query returned 0 rows. Check your date filters, join conditions, "
                                    "or WHERE clauses — they may be too restrictive.")
                    elif result is not None and len(result) > 0:
                        # Check if all numeric values are NULL or 0
                        all_null_or_zero = True
                        for row in result[:20]:
                            for val in row:
                                if val is not None:
                                    try:
                                        if float(val) != 0:
                                            all_null_or_zero = False
                                            break
                                    except (ValueError, TypeError):
                                        all_null_or_zero = False
                                        break
                            if not all_null_or_zero:
                                break
                        if all_null_or_zero:
                            sample = str(result[:3])
                            feedback = (f"Query returned {len(result)} rows but all values are NULL or 0: {sample}. "
                                        "This is likely wrong. Check your joins and filters.")
                except Exception:
                    pass

            # Success: SQL passed both validation and execution sanity check
            if not feedback:
                break

            # Last attempt: record the unresolved issue and stop (don't ask for another retry)
            if attempt == MAX_POST_CHECK_ATTEMPTS - 1:
                tool_log.append({
                    "name": "post_check", "forced": True, "attempt": attempt + 1,
                    "issue": feedback[:120], "exhausted": True,
                })
                break

            # Otherwise: ask the agent to rewrite. Re-inject the question + seed so the
            # corrected SQL is grounded in the same schema context, not just the last
            # error message (chat history is diluted by prior tool calls by this point).
            tool_log.append({
                "name": "post_check", "forced": True, "attempt": attempt + 1,
                "issue": feedback[:120],
            })
            try:
                retry_message = (
                    f"Your previous SQL attempt failed (attempt {attempt + 1} of "
                    f"{MAX_POST_CHECK_ATTEMPTS}). Here is the full context again so you can "
                    "rewrite using only real columns from the schema below.\n\n"
                    "=== ORIGINAL QUESTION ===\n"
                    f"{question}\n\n"
                    "=== SCHEMA CONTEXT (seed) ===\n"
                    f"{seed}\n\n"
                    "=== ERROR FROM YOUR PREVIOUS SQL ===\n"
                    f"{feedback}\n\n"
                    "Rewrite the ENTIRE SQL query. Use ONLY column names that appear in the schema "
                    "above — do not invent columns. If unsure which column to use, check the 'Exact "
                    "Column Names' section of the schema. "
                    "Return the corrected SQL in a ```sql ... ``` code block."
                )
                response = chat.send_message(retry_message)
                total_tokens += _acc_usage(split, response)

                # Run the SAME tool-call loop as the main agent path. The agent can
                # legitimately want to inspect schema again before rewriting; only
                # treat the response as final when it stops calling tools.
                for _ in range(MAX_TOOL_ROUNDS):
                    fn_calls = [p.function_call for p in response.parts
                                if hasattr(p, 'function_call') and p.function_call]
                    if not fn_calls:
                        break
                    rounds += 1
                    parts = []
                    for fc in fn_calls:
                        tool_calls += 1
                        args = dict(fc.args) if fc.args else {}
                        try:
                            result = tool_dispatcher(fc.name, args, tools)
                            tool_log.append({"name": fc.name, "args": dict(args),
                                             "error": None, "round": rounds, "retry_attempt": attempt + 1})
                        except Exception as e:
                            result = {"error": str(e)}
                            tool_log.append({"name": fc.name, "args": dict(args),
                                             "error": str(e)[:80], "round": rounds, "retry_attempt": attempt + 1})
                        parts.append(genai.protos.Part(
                            function_response=genai.protos.FunctionResponse(
                                name=fc.name, response={"result": json.dumps(result, default=str)}
                            )
                        ))
                    try:
                        response = chat.send_message(genai.protos.Content(parts=parts))
                        total_tokens += _acc_usage(split, response)
                    except Exception as e:
                        try:
                            response = chat.send_message(f"Error: {e}. Now write the corrected SQL in a ```sql ``` block.")
                            total_tokens += _acc_usage(split, response)
                        except Exception:
                            break

                fixed = ''.join(p.text for p in response.parts if hasattr(p, 'text') and p.text)
                sql_fixed = extract_sql(fixed)
                if sql_fixed and len(sql_fixed) > 10:
                    sql = _clean_sql(sql_fixed)
                else:
                    # Retry produced no usable SQL — record and stop
                    tool_log.append({
                        "name": "post_check", "forced": True, "attempt": attempt + 1,
                        "issue": "retry produced empty SQL", "exhausted": True,
                    })
                    break
            except Exception as e:
                tool_log.append({
                    "name": "post_check", "forced": True, "attempt": attempt + 1,
                    "issue": f"retry exception: {type(e).__name__}", "exhausted": True,
                })
                break

    elapsed = time.time() - t0
    return sql, elapsed, tool_calls, total_tokens, tool_log, rounds, _finalise_split(split)


def _run_with_retries(question, tools, seed, system_prompt, tool_declarations=None, tool_dispatcher=None):
    """Run agent with retry on crash/empty SQL. Works for both standard and graph agent."""
    errors = []
    last_tool_log = []
    total_elapsed = 0
    # Tokens spent on attempts that produced no SQL are charged to the question, exactly
    # as the vanilla baseline's retry loop accumulates its own retries. (The released code
    # counted only the successful attempt; the review flagged that asymmetry.)
    wasted_tokens, wasted_split = 0, _new_token_split()
    wasted_split['unattributed'] = 0

    for attempt in range(MAX_AGENT_RETRIES):
        try:
            sql, elapsed, tool_calls, tokens, tool_log, rounds, split = _run_agent_once(
                question, tools, seed, system_prompt,
                tool_declarations=tool_declarations,
                tool_dispatcher=tool_dispatcher)
            total_elapsed += elapsed
            if sql and len(sql) > 10:
                if errors:
                    tool_log.insert(0, {"name": "_retry_info", "attempts": attempt + 1,
                                        "prior_errors": [e[:120] for e in errors],
                                        "retry_tokens": wasted_tokens})
                    tokens += wasted_tokens
                    for k in ('calls', 'prompt', 'output', 'thoughts', 'total'):
                        split[k] += wasted_split[k]
                    split['unattributed'] += wasted_split['unattributed']
                    _merge_served(split, wasted_split)
                    split['retry_tokens'] = wasted_tokens
                return sql, total_elapsed, tool_calls, tokens, tool_log, rounds, split
            errors.append(f"Attempt {attempt+1}: Empty SQL (tools={tool_calls}, rounds={rounds})")
            last_tool_log = tool_log
            wasted_tokens += tokens
            for k in ('calls', 'prompt', 'output', 'thoughts', 'total', 'unattributed'):
                wasted_split[k] += split.get(k, 0)
            _merge_served(wasted_split, split)
        except Exception as e:
            err_type = type(e).__name__
            err_msg = str(e)[:200]
            errors.append(f"Attempt {attempt+1}: {err_type}: {err_msg}")

        # Exponential backoff with jitter: ~2s, ~4s plus 0..2s random jitter.
        # Jitter is essential when multiple workers retry at the same instant
        # against a rate-limited API; without it concurrent workers hammer the
        # API in lockstep and retries fail for the same reason as the first
        # attempt.
        if attempt < MAX_AGENT_RETRIES - 1:
            import random
            backoff = (2 ** (attempt + 1)) + random.uniform(0, 2.0)
            time.sleep(backoff)

    error_log = [{"name": "_all_retries_failed", "attempts": MAX_AGENT_RETRIES,
                  "errors": [e[:150] for e in errors], "retry_tokens": wasted_tokens}] + last_tool_log
    wasted_split['retry_tokens'] = wasted_tokens
    return '', total_elapsed, 0, wasted_tokens, error_log, 0, wasted_split


def _seed_with_decomposer_usage(question, tools, no_seed=False):
    """Build the seed and capture the decomposer's own LLM usage.

    The decomposer (rag/decomposer.py) makes one extra LLM call per question that
    the agent's token total never included. It is recorded here separately so the
    run log carries the complete per-question accounting.
    """
    from rag import decomposer as _decomposer
    _decomposer.reset_usage()
    seed = "" if no_seed else build_seed_context(question, tools)
    return seed, _decomposer.get_usage()


def _seed_only_system_prompt() -> str:
    """System prompt of the seed-only arm (--seed-only): the agent's own prompt cut before its tool workflow.

    = the agent's role line + project.md + tips.md + sql_principles.md, byte for byte as the agent
    receives them. The '## How to work' block (the tool-calling workflow and its rules) is dropped
    and nothing is added: the seed reaches the model in the user message exactly as for the agent.
    """
    head, sep, _tail = build_system_prompt().partition('## How to work')
    if not sep:
        raise RuntimeError("agent system prompt has no '## How to work' section: cannot derive the seed-only prompt")
    return head.rstrip()


def _no_tools_dispatcher(name, args, tools):
    """Dispatcher of the seed-only arm: no tool exists, so any call is an error and is logged as one."""
    raise RuntimeError(f"seed-only arm: tool '{name}' is not available")


# Full-schema-with-tools arm (--full-schema-tools). The agent's tool workflow ('## How to work') holds four
# sentences that presuppose a seed or admit tool results as the only source of names. With the whole schema
# in the first message they would be false, and three of them would force tool calls for names the model
# already has. Exactly these four are replaced (old, new); every other byte of the agent's system prompt stays.
_FULL_SCHEMA_TOOLS_EDITS = (
    ("1. Write the SQL using the verbatim column names returned by the tools.",
     "1. Write the SQL using the verbatim column names from the schema or returned by the tools."),
    ("- Never guess column or table names — every reference must come from a tool result.",
     "- Never guess column or table names — every reference must come from the schema that arrives with the "
     "question or from a tool result."),
    ("- Call `find_join_path` for every table pair you join.",
     "- Check the join keys of every table pair you join, in the schema or with `find_join_path`."),
    ("- The seed context that arrives with the question lists the most relevant candidates; treat it as the "
     "starting set you batch tool calls against.",
     "- The schema that arrives with the question lists every table and column; use tools for what it does "
     "not show, such as stored values."),
)
# Stored per question in place of the context itself (the same text for every question of a run; it is
# archived once beside the run file and its sha256 is in the run header).
_FULL_SCHEMA_TOOLS_SEED_MARKER = '[full schema context: identical for every question; see full_schema_tools_context_sha256]'


def _full_schema_tools_system_prompt() -> str:
    """System prompt of the full-schema-with-tools arm: the agent's own prompt with the four edits above."""
    prompt = build_system_prompt()
    for old, new in _FULL_SCHEMA_TOOLS_EDITS:
        if prompt.count(old) != 1:
            raise RuntimeError(f"agent system prompt holds {prompt.count(old)} occurrence(s) of {old!r}: "
                               "cannot derive the full-schema-with-tools prompt")
        prompt = prompt.replace(old, new)
    return prompt


def _full_schema_tools_context(full_schema: str) -> str:
    """Context of the full-schema-with-tools arm: the schema part of the vanilla baseline's dump, byte for byte.

    load_full_schema() returns project.md + tips.md + sql_principles.md + the schema dump. The agent's system
    prompt already carries those three shared blocks, so only the part from '# Database Schema' on is used:
    it stands in the first message where the agent's seed stands.
    """
    marker = '\n\n# Database Schema\n\n'
    head, sep, tail = full_schema.partition(marker)
    if not sep:
        raise RuntimeError("the baseline dump has no '# Database Schema' section")
    agent_prompt = build_system_prompt()
    if head not in agent_prompt:
        raise RuntimeError("the shared blocks of the baseline dump are not the ones in the agent's system prompt")
    return '# Database Schema\n\n' + tail


def run_agent_exec(question: str, tools, no_seed: bool = False, seed_only: bool = False, seed_replay=None,
                   full_schema_context: str | None = None):
    """Run standard agent with retry.

    Returns (sql, time, tool_calls, tokens, tool_log, rounds, seed, token_split).
    `tokens` keeps its original definition (sum of total_token_count over the agent
    loop's calls); token_split adds the prompt / output / thoughts breakdown and, under
    'decomposer', the seed-time decomposer call.

    seed_replay (--seed-replay): a (seed text, decomposer usage) pair recorded for this question
    in an earlier agent run; the seed is then not rebuilt and no decomposer call is made
    (token_split['decomposer'] carries the recorded usage, marked 'decomposer_replayed').
    seed_only (--seed-only): the same seed, the same first message and the same post-check loop,
    but the system prompt without the tool workflow and no tool declarations.
    full_schema_context (--full-schema-tools): the agent with the whole schema in place of the seed:
    no seed is built (no decomposer call), the context stands where the seed stands, the tools and the
    post-check loop are the agent's, and the system prompt differs in the four listed sentences.
    """
    if full_schema_context is not None:
        from rag import decomposer as _decomposer
        _decomposer.reset_usage()
        dec_usage = _decomposer.get_usage()   # zero: this arm makes no decomposer call
        sql, elapsed, tool_calls, tokens, tool_log, rounds, split = _run_with_retries(
            question, tools, full_schema_context, _full_schema_tools_system_prompt())
        split['decomposer'] = dec_usage
        return sql, elapsed, tool_calls, tokens, tool_log, rounds, _FULL_SCHEMA_TOOLS_SEED_MARKER, split
    if seed_replay is not None:
        seed, dec_usage = seed_replay
    else:
        seed, dec_usage = _seed_with_decomposer_usage(question, tools, no_seed)
    if seed_only:
        sql, elapsed, tool_calls, tokens, tool_log, rounds, split = _run_with_retries(
            question, tools, seed, _seed_only_system_prompt(),
            tool_declarations=[], tool_dispatcher=_no_tools_dispatcher)
    else:
        system_prompt = build_system_prompt()
        sql, elapsed, tool_calls, tokens, tool_log, rounds, split = _run_with_retries(
            question, tools, seed, system_prompt)
    split['decomposer'] = dec_usage
    if seed_replay is not None:
        split['decomposer_replayed'] = True
    return sql, elapsed, tool_calls, tokens, tool_log, rounds, seed, split


def run_graph_agent_exec(question: str, tools):
    """Run graph agent with retry. Returns (sql, time, tool_calls, tokens, tool_log, rounds, seed, token_split)."""
    seed, dec_usage = _seed_with_decomposer_usage(question, tools)
    system_prompt = build_graph_system_prompt()
    sql, elapsed, tool_calls, tokens, tool_log, rounds, split = _run_with_retries(
        question, tools, seed, system_prompt,
        tool_declarations=GRAPH_TOOL_DECLARATIONS,
        tool_dispatcher=dispatch_graph_tool)
    split['decomposer'] = dec_usage
    return sql, elapsed, tool_calls, tokens, tool_log, rounds, seed, split


# ============================================================================
# Main
# ============================================================================

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=None)
    parser.add_argument('--agent-only', action='store_true')
    parser.add_argument('--baseline-only', action='store_true')
    parser.add_argument('--embedding', choices=['minilm', 'openai', 'qwen3'], default='minilm',
                        help='Embedding backend: minilm (free, local; released setup), openai (paid), '
                             'qwen3 (Qwen3-Embedding-0.6B, local; the building-agents/v4 seed encoder)')
    parser.add_argument('--doc-style', choices=['pipe', 'natural'], default='pipe',
                        help="Column document rendering for the embedding index: 'pipe' (released) or "
                             "'natural' sentences (what the v4 seed was tuned with). Sets SEED_DOC_STYLE.")
    parser.add_argument('--toolset', choices=['v1', 'v2'], default='v1',
                        help="Agent tool surface: v1 = the 18 released tools (default), v2 = the five consolidated "
                             "tools of rag/tools_v2.py (describe_tables, join_path, sql, values, search) used by the "
                             "building-agents v7 stack. Sets TOOLSET.")
    parser.add_argument('--label', type=str, default=None, help='Label for this run (used in filename and dashboard)')
    parser.add_argument('--question', type=str, default=None, help='Run only specific question IDs. Comma-separated list or ranges, e.g. "25,55,74" or "70-85" or "25,55,70-75"')
    parser.add_argument('--graph-agent', action='store_true', help='Use graph agent (4 tools: explore, search, validate, execute) instead of standard agent')
    parser.add_argument('--model', type=str, default=None, help='Override model for both agent and baseline (e.g. gemini-2.5-pro)')
    parser.add_argument('--no-seed', action='store_true', help='Run agent without seed context (tools only, no pre-search)')
    parser.add_argument('--seed-only', action='store_true',
                        help="Seed-only arm: the seeded pipeline WITHOUT tools. The model gets the agent's system prompt cut "
                             "before its tool workflow, the same seed in the same first message, no tool declarations, and "
                             "the same post-check loop. Implies --agent-only; results are stored under 'agent'.")
    parser.add_argument('--seed-replay', type=str, default=None,
                        help="Path of an earlier agent run log of the same tier and knowledge graph: each question's seed "
                             "(and the usage of the decomposer call that produced it) is taken from that log instead of "
                             "being rebuilt, so this run answers from exactly the seeds that run received.")
    parser.add_argument('--full-schema-tools', action='store_true',
                        help="Full-schema-with-tools arm: the agent with the whole schema in place of the seed. The first "
                             "message carries the schema part of the vanilla baseline's dump (built from the "
                             "--baseline-* options) where the seed stands; no seed is built; tools and post-check loop "
                             "are the agent's; four sentences of the tool workflow are reworded (see "
                             "_FULL_SCHEMA_TOOLS_EDITS). Implies --agent-only; results are stored under 'agent'.")
    parser.add_argument('--runs-dir', type=str, default='runs',
                        help="Sub-directory of <dataset>/output/ in which this run is archived (default 'runs'). The seed-only "
                             "arm is archived apart, so that output/runs/ keeps exactly the published campaign logs.")
    parser.add_argument('--seed', choices=['v1', 'v2', 'v3', 'v4'], default='v3',
                        help='Seed context version: v1 (original baseline), v2 (with query plan), v3 (default, the '
                             'released paper setup), or v4 (the building-agents "v7" seed: intended with '
                             '--embedding qwen3 --doc-style natural --no-reranker, optionally --toolset v2)')
    parser.add_argument('--annotations', action='store_true', help='Enable schema-trap annotations on tables/joins (uses tips_minimal.md instead of tips.md)')
    parser.add_argument('--no-reranker', action='store_true', help='Disable cross-encoder re-ranking. Default is ON: bi-encoder retrieves top 50, cross-encoder re-ranks. Use this flag for the A1 ablation.')
    parser.add_argument('--system', choices=['ocg-agent', 'din-sql'], default=None,
                        help='Run a specific Text-to-SQL system on the benchmark. When set, overrides --agent-only / --baseline-only and runs only that system. Default (None) runs the existing agent+baseline dispatch.')
    parser.add_argument('--workers', type=int, default=None,
                        help='Number of parallel workers for per-question evaluation. Default 3. Increase for faster baseline runs (DIN-SQL/C3-SQL scale well to 8-10). LLM rate limits are the ceiling.')
    parser.add_argument('--schema-size', type=int, choices=[14, 24, 32], default=None,
                        help='Filter vanilla schema to this many tables (14, 24, or 32). Simulates running on a smaller schema. Default: all tables.')
    parser.add_argument('--local-model', type=str, default=None,
                        help='Use a local Ollama model for vanilla baseline instead of Gemini. E.g. --local-model qwen2.5-coder:7b-instruct')
    parser.add_argument('--openai-model', type=str, default=None,
                        help='Use an OpenAI model for both agent and vanilla (requires OPENAI_API_KEY). E.g. --openai-model gpt-4o-mini')
    parser.add_argument('--claude-model', type=str, default=None,
                        help='Use an Anthropic Claude model for both agent and vanilla (requires ANTHROPIC_API_KEY). E.g. --claude-model claude-haiku-4-5')
    parser.add_argument('--questions-file', type=str, default=None,
                        help='Path to an alternate questions YAML file. Defaults to config/eval_questions.yaml.')
    parser.add_argument('--baseline-info', choices=['legacy', 'full'], default='legacy',
                        help="Vanilla-baseline context. 'legacy' (default) = the released dump: table/column "
                             "descriptions, top-5 popular values, JOIN lines, metrics as `name = formula` only. "
                             "'full' = information-complete dump: every knowledge-graph node and edge property "
                             "(column types, PK/FK, join semantics + descriptions) and full metric definitions "
                             "(description, filters, notes, columns), popular values up to --baseline-values-cap.")
    parser.add_argument('--baseline-values-cap', type=int, default=20,
                        help="'full' mode only: popular values listed per column (0 = all stored values). "
                             "Columns with fewer stored values are listed completely. Default 20.")
    parser.add_argument('--baseline-values-complete-below', type=int, default=0,
                        help="'full' mode only: list ALL stored values for columns that store fewer than N "
                             "values, regardless of --baseline-values-cap (0 = off). 51 mirrors the KG "
                             "builder's own all-values threshold, i.e. every categorical column with ≤ 50 "
                             "distinct values (brands, suppliers, statuses, …) is shown completely.")
    parser.add_argument('--baseline-stats', action='store_true',
                        help="'full' mode only: also append per-column CSV statistics (distinct / null counts, "
                             "min / max / mean) — the derived numbers the agent's get_column_details tool computes.")
    args = parser.parse_args()

    # --system ocg-agent is an alias for --agent-only (run existing OCG agent only).
    # --system din-sql triggers the new DIN-SQL dispatch branch in eval_one().
    if args.system == 'ocg-agent':
        args.agent_only = True
        args.system = None  # fall through to existing agent dispatch

    if args.seed_only or args.seed_replay:
        if args.no_seed:
            print("--seed-only / --seed-replay need a seed: do not combine with --no-seed"); sys.exit(1)
        if args.openai_model or args.claude_model or args.local_model or args.graph_agent or args.system:
            print("--seed-only / --seed-replay are implemented for the Gemini agent path only"); sys.exit(1)
        if args.baseline_only:
            print("--seed-only / --seed-replay concern the agent path: do not combine with --baseline-only"); sys.exit(1)
    if args.seed_only:
        args.agent_only = True
    if args.full_schema_tools:
        if args.no_seed or args.seed_only or args.seed_replay:
            print("--full-schema-tools replaces the seed with the whole schema: do not combine with --no-seed / --seed-only / --seed-replay"); sys.exit(1)
        if args.openai_model or args.claude_model or args.local_model or args.graph_agent or args.system:
            print("--full-schema-tools is implemented for the Gemini agent path only"); sys.exit(1)
        if args.baseline_only:
            print("--full-schema-tools concerns the agent path: do not combine with --baseline-only"); sys.exit(1)
        args.agent_only = True
    global _RECORD_SERVED_MODEL
    _RECORD_SERVED_MODEL = bool(args.seed_only or args.seed_replay or args.full_schema_tools)

    # Override model if specified
    global AGENT_MODEL, BASELINE_MODEL
    if args.model:
        AGENT_MODEL = args.model
        BASELINE_MODEL = args.model

    # Override seed version
    import agent as _agent_module
    _agent_module.SEED_VERSION = args.seed
    # Embedding document style and tool surface are read from the environment by
    # rag/embeddings.py, agent.py and the agent loop — set them before any index is built.
    if args.doc_style == 'natural':
        os.environ['SEED_DOC_STYLE'] = 'natural'
    os.environ['TOOLSET'] = args.toolset

    # Toggle schema-trap annotations (read by rag/annotations.py + agent.py)
    if args.annotations:
        os.environ["ANNOTATIONS_MODE"] = "on"

    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        print("Set GEMINI_API_KEY"); sys.exit(1)
    genai.configure(api_key=api_key)

    # Load questions
    questions_path = args.questions_file or constants.config_path('eval_questions.yaml')
    if not os.path.isabs(questions_path):
        # allow relative paths from the user's CWD as well as the repo
        if not os.path.exists(questions_path):
            questions_path = os.path.join(BASE_DIR, questions_path)
    with open(questions_path) as f:
        questions = yaml.safe_load(f)['questions']
    print(f"[eval] loaded {len(questions)} questions from {questions_path}")

    if args.question:
        wanted_ids = set()
        for part in args.question.split(','):
            part = part.strip()
            try:
                if '-' in part:
                    start, end = part.split('-')
                    wanted_ids.update(range(int(start), int(end) + 1))
                else:
                    wanted_ids.add(int(part))
            except ValueError:
                # string IDs (e.g. 'luka.001' from the paper benchmark)
                wanted_ids.add(part)
        questions = [q for q in questions if q['id'] in wanted_ids]
        missing = wanted_ids - {q['id'] for q in questions}
        if missing:
            print(f"Warning: question IDs not found: {sorted(missing)}")
        if not questions:
            print("No matching questions found"); sys.exit(1)
    elif args.limit:
        questions = questions[:args.limit]

    # Filter questions by schema size — only keep questions answerable at this schema tier.
    # Each question in eval_questions.yaml carries a `min_schema_size` tag (14|24|32).
    if args.schema_size is not None:
        before = len(questions)
        questions = [q for q in questions if q.get('min_schema_size', 32) <= args.schema_size]
        print(f"Filtered questions by schema size {args.schema_size}: {before} -> {len(questions)}")

    # Scope every downstream create_duckdb() call (including those inside worker
    # threads and inside _run_agent_once.verify_con) to this schema size.
    global _CURRENT_SCHEMA_SIZE
    _CURRENT_SCHEMA_SIZE = args.schema_size

    print(f"Questions: {len(questions)}")
    _agent_shown = args.openai_model or args.claude_model or AGENT_MODEL
    _baseline_shown = args.openai_model or args.claude_model or args.local_model or BASELINE_MODEL
    print(f"Models: agent={_agent_shown}, baseline={_baseline_shown}, embedding={args.embedding}, seed={args.seed}")

    # Setup DuckDB — only tables in the requested schema slice are loaded.
    con = create_duckdb(schema_size=args.schema_size)
    print(f"DuckDB loaded (schema_size={args.schema_size or 'full'})")

    # Setup KG + tools — needed by the agent AND by the vanilla retry loop
    # (validate_sql is called against the KG to catch hallucinated columns).
    # The baseline-only mode skips the embedding/reranker setup since the loop
    # only needs validate_sql, which is graph-backed and not embedding-backed.
    if args.schema_size is not None:
        kg_path = os.path.join(BASE_DIR, 'output', f'knowledge_graph_{args.schema_size}.json')
        cache_suffix = (f"_{args.embedding}" if args.embedding != 'minilm' else '') + ('_natural' if args.doc_style == 'natural' else '')
        cache = os.path.join(BASE_DIR, 'output', f'embeddings_cache_{args.schema_size}{cache_suffix}.json')
        if not os.path.exists(kg_path):
            print(f"WARN: {kg_path} missing — falling back to full knowledge_graph.json")
            kg_path = os.path.join(BASE_DIR, 'output', 'knowledge_graph.json')
            cache = os.path.join(BASE_DIR, 'output', f'embeddings_cache{cache_suffix}.json')
    else:
        kg_path = os.path.join(BASE_DIR, 'output', 'knowledge_graph.json')
        cache_suffix = (f"_{args.embedding}" if args.embedding != 'minilm' else '') + ('_natural' if args.doc_style == 'natural' else '')
        cache = os.path.join(BASE_DIR, 'output', f'embeddings_cache{cache_suffix}.json')

    with open(kg_path) as f:
        graph = json.load(f)
    print(f"Knowledge graph: {kg_path}  ({len(graph['nodes'])} nodes)")

    # --seed-replay: the seeds of an earlier agent run of this tier, checked before anything is spent.
    seed_replay, _replay_meta = None, None
    if args.seed_replay:
        with open(args.seed_replay) as f:
            _rep = json.load(f)
        _problems = []
        if _rep.get('schema_size') != args.schema_size:
            _problems.append(f"schema size {_rep.get('schema_size')} in the log, {args.schema_size} requested")
        if _rep.get('knowledge_graph_sha256') != _sha256_file(kg_path):
            _problems.append("the log was produced on a different knowledge graph (sha256 differs)")
        if _rep.get('seed_version') != args.seed:
            _problems.append(f"seed version {_rep.get('seed_version')} in the log, {args.seed} requested")
        _by_id = {r['id']: r for r in _rep.get('results', []) if isinstance(r.get('agent'), dict)}
        _no_seed = [q['id'] for q in questions if not ((_by_id.get(q['id']) or {}).get('agent') or {}).get('seed')]
        if _no_seed:
            _problems.append(f"{len(_no_seed)} selected question(s) have no seed in the log, e.g. {_no_seed[:5]}")
        _text = [q['id'] for q in questions if q['id'] in _by_id and _by_id[q['id']].get('question') != q['question']]
        if _text:
            _problems.append(f"{len(_text)} question text(s) differ from the log, e.g. {_text[:5]}")
        if _problems:
            print(f"[seed-replay] cannot use {args.seed_replay}:"); [print('  - ' + p) for p in _problems]; sys.exit(1)
        seed_replay = {qid: (r['agent']['seed'], (r['agent'].get('tokens_split') or {}).get('decomposer'))
                       for qid, r in _by_id.items()}
        _replay_meta = {'path': os.path.abspath(args.seed_replay), 'sha256': _sha256_file(args.seed_replay),
                        'label': _rep.get('label'), 'timestamp': _rep.get('timestamp')}
        print(f"[seed-replay] seeds of {len(questions)} question(s) from run '{_rep.get('label')}' ({args.seed_replay})")
        if _rep.get('agent_model') != AGENT_MODEL:
            print(f"[seed-replay] WARNING: that run's agent model was {_rep.get('agent_model')}, this run uses {AGENT_MODEL} "
                  "(the seed does not depend on the agent model, but the two runs are then not the same system)")

    # The seed-only arm on replayed seeds neither retrieves nor calls tools: like the baseline-only
    # mode it needs validate_sql alone, which is graph-backed (no embedding index is loaded or written).
    _validation_only = args.baseline_only or (args.seed_only and seed_replay is not None)
    if not _validation_only:
        reranker_on = not args.no_reranker
        emb = EmbeddingIndex(backend=args.embedding, reranker=reranker_on)
        if os.path.exists(cache):
            emb.load(cache, graph['nodes'])
        else:
            emb.build(graph['nodes'])
            emb.save(cache)
        val = ValueIndex()
        val.build(graph['nodes'])
        tools = AgentTools(graph_path=kg_path, embedding_index=emb, value_index=val)
        if args.seed == 'v4':
            # v4: the table directory is a schema constant -> system prompt, not the
            # per-question seed (same wiring as the building-agents eval_conversations).
            lines = [f"{t['name']} ({t['column_count']} cols, grain: {t['grain']}) — "
                     f"{t['description'][:70]}" for t in tools.list_all_tables()]
            dir_path = os.path.join(BASE_DIR, 'output', f"table_directory_v4_{args.schema_size or 'full'}.txt")
            with open(dir_path, 'w') as fh:
                fh.write('\n'.join(lines))
            os.environ['OCG_TABLE_DIRECTORY_FILE'] = dir_path
            print(f"[v4] table directory ({len(lines)} tables) -> system prompt")
        print(f"Agent tools ready (seed {args.seed}, toolset {args.toolset}, embedding {args.embedding}/{args.doc_style})")
    else:
        # Baseline-only: validate_sql needs only the graph, no embeddings.
        tools = AgentTools(graph_path=kg_path)
        print("Validation-only tools ready (baseline retry loop)" if args.baseline_only
              else "Validation-only tools ready (seed-only arm on replayed seeds: no retrieval, no tools)")
    if args.seed_only:
        print(f"ARM: seed-only (no tools); system prompt {len(_seed_only_system_prompt()):,} chars, "
              f"sha256 {hashlib.sha256(_seed_only_system_prompt().encode('utf-8')).hexdigest()[:12]}")

    # Full-schema-with-tools arm: the schema part of the baseline's dump, built once, the same for every question.
    fst_context, fst_prompt = None, None
    if args.full_schema_tools:
        fst_context = _full_schema_tools_context(load_full_schema(
            schema_size=args.schema_size, info_level=args.baseline_info, values_cap=args.baseline_values_cap,
            include_stats=args.baseline_stats, graph_path=kg_path,
            values_complete_below=args.baseline_values_complete_below))
        fst_prompt = _full_schema_tools_system_prompt()
        print(f"ARM: full schema with tools; context ({args.baseline_info}) {len(fst_context):,} chars, sha256 "
              f"{hashlib.sha256(fst_context.encode('utf-8')).hexdigest()[:12]}; system prompt {len(fst_prompt):,} chars, "
              f"sha256 {hashlib.sha256(fst_prompt.encode('utf-8')).hexdigest()[:12]}")

    # Setup baseline
    baseline_prompt_text, baseline_prompt_sha = None, None
    if not args.agent_only:
        full_schema = load_full_schema(schema_size=args.schema_size, info_level=args.baseline_info,
                                       values_cap=args.baseline_values_cap,
                                       include_stats=args.baseline_stats, graph_path=kg_path,
                                       values_complete_below=args.baseline_values_complete_below)
        baseline_prompt_text = _baseline_system_prompt(full_schema)
        baseline_prompt_sha = hashlib.sha256(baseline_prompt_text.encode('utf-8')).hexdigest()
        print(f"Baseline schema ({args.baseline_info}): ~{len(full_schema)//4:,} tokens "
              f"(4 chars/token estimate); system prompt sha256 {baseline_prompt_sha[:12]}")

    print()

    MAX_RESULT_ROWS = 20

    def _snapshot_result(rows, columns, max_rows=MAX_RESULT_ROWS):
        """Serialize query result for JSON storage. Caps rows to avoid bloat."""
        if rows is None:
            return None
        capped = rows[:max_rows]
        serialized = [[str(v) if v is not None else None for v in row] for row in capped]
        return {'columns': columns, 'rows': serialized, 'total_rows': len(rows), 'truncated': len(rows) > max_rows}

    # --- Parallel evaluation ---
    from concurrent.futures import ThreadPoolExecutor, as_completed

    WORKERS = args.workers if args.workers else 3

    def eval_one(q):
        """Evaluate one question (baseline + agent). Thread-safe with own DuckDB."""
        local_con = create_duckdb()
        qid = q['id']
        question = q['question']
        expected_results = []
        first_expected_snapshot = None
        for exp_sql in q['expected_sql']:
            exp_r, exp_cols, _ = execute_sql(local_con, exp_sql)
            if exp_r is not None:
                expected_results.append(exp_r)
                if first_expected_snapshot is None:
                    first_expected_snapshot = _snapshot_result(exp_r, exp_cols)

        # Per-question matching options. Currently supports `ordered: true`
        # to enforce positional row matching (for ranking/TOP-N questions).
        ordered_match = bool(q.get('ordered', False))

        entry = {'id': qid, 'question': question, 'difficulty': q['difficulty'],
                 'expected_sql': q['expected_sql'][0]}
        if first_expected_snapshot:
            entry['expected_result'] = first_expected_snapshot

        def compare_against_variants(gen_result, expected_results):
            """Compare generated result against all expected variants, return best.

            Returns (strict_match: bool, detail: str, soft_score: float).
            Soft score is max across all variants.
            """
            if gen_result is None:
                return False, "Generated SQL failed", 0.0
            best_soft = 0.0
            best_detail = ""
            for exp_r in expected_results:
                match, detail, soft = compare_results(exp_r, gen_result, ordered=ordered_match)
                if match:
                    return True, detail, 1.0
                if soft > best_soft:
                    best_soft = soft
                    best_detail = detail
            # Return best soft detail across variants
            return False, best_detail or detail, best_soft

        # DIN-SQL baseline system mode — short-circuits baseline/agent/graph_agent.
        # Triggered by `--system din-sql`. Lazy imports so a missing/broken
        # baselines/ directory cannot affect existing runs.
        if args.system == "din-sql":
            try:
                from baselines.din_sql.din_sql import generate_sql as din_generate
                from baselines.adapters.schema_adapter import build_din_sql_schema_text
                schema_text = build_din_sql_schema_text()
                result = din_generate(question, schema_text, local_con, model=AGENT_MODEL)

                d_sql = result.get('sql', '')
                d_time = result.get('time', 0)
                d_tokens = result.get('tokens', 0)
                d_tool_log = result.get('tool_log', [])
                d_rounds = result.get('rounds', 0)

                if result.get('error'):
                    entry['din_sql'] = {
                        'sql': d_sql, 'pass': False, 'time': d_time,
                        'tools': d_rounds, 'tokens': d_tokens,
                        'detail': f"Pipeline error: {result['error'][:80]}",
                        'tool_log': d_tool_log, 'rounds': d_rounds,
                    }
                else:
                    d_result, d_cols, d_error = execute_sql(local_con, d_sql)
                    if d_error:
                        entry['din_sql'] = {
                            'sql': d_sql, 'pass': False, 'soft': 0.0, 'time': d_time,
                            'tools': d_rounds, 'tokens': d_tokens,
                            'detail': f"SQL error: {d_error[:80]}",
                            'tool_log': d_tool_log, 'rounds': d_rounds,
                        }
                    else:
                        d_match, d_detail, d_soft = compare_against_variants(d_result, expected_results)
                        entry['din_sql'] = {
                            'sql': d_sql, 'pass': d_match, 'soft': d_soft, 'time': d_time,
                            'tools': d_rounds, 'tokens': d_tokens,
                            'detail': d_detail,
                            'result': _snapshot_result(d_result, d_cols),
                            'tool_log': d_tool_log, 'rounds': d_rounds,
                        }
            except Exception as e:
                entry['din_sql'] = {
                    'sql': '', 'pass': False, 'soft': 0.0, 'time': 0, 'tools': 0, 'tokens': 0,
                    'detail': f"Crash: {str(e)[:60]}", 'tool_log': [], 'rounds': 0,
                }
            return entry  # short-circuit: don't run baseline/agent/graph_agent

        # Baseline
        if not args.agent_only:
            try:
                b_retry_log: list = []
                b_split = None
                if args.openai_model:
                    from baselines.openai.agent import run_openai_baseline
                    b_sql, b_time, b_tokens, b_retry_log, b_split = run_openai_baseline(
                        question, full_schema, args.openai_model, tools, local_con)
                elif args.claude_model:
                    from baselines.claude.agent import run_claude_baseline
                    b_sql, b_time, b_tokens, b_retry_log, b_split = run_claude_baseline(
                        question, full_schema, args.claude_model, tools, local_con)
                elif args.local_model:
                    b_sql, b_time, b_tokens = run_local_baseline(question, full_schema, args.local_model)
                else:
                    # Default Gemini baseline goes through the retry loop. The loop
                    # already runs validate_sql and execute_sql internally; here we
                    # just execute one final time for the comparison snapshot.
                    b_sql, b_time, b_tokens, b_retry_log, b_split = run_baseline_with_retry(
                        question, full_schema, tools, local_con
                    )
                b_result, b_cols, b_error = execute_sql(local_con, b_sql)
                if b_error:
                    b_match, b_detail = False, f"SQL error: {b_error[:80]}"
                    entry['baseline'] = {'sql': b_sql, 'pass': False, 'soft': 0.0, 'time': b_time, 'tokens': b_tokens,
                                         'tokens_split': b_split,
                                         'detail': b_detail, 'retry_log': b_retry_log}
                else:
                    b_match, b_detail, b_soft = compare_against_variants(b_result, expected_results)
                    entry['baseline'] = {'sql': b_sql, 'pass': b_match, 'soft': b_soft, 'time': b_time, 'tokens': b_tokens,
                                         'tokens_split': b_split,
                                         'detail': b_detail, 'result': _snapshot_result(b_result, b_cols),
                                         'retry_log': b_retry_log}
            except Exception as e:
                b_match, b_sql, b_time, b_tokens, b_detail = False, '', 0, 0, f"Crash: {str(e)[:60]}"
                entry['baseline'] = {'sql': b_sql, 'pass': False, 'soft': 0.0, 'time': b_time, 'tokens': b_tokens, 'detail': b_detail}

        # Agent
        if not args.baseline_only:
            try:
                a_seed = ''
                a_split = None
                if args.openai_model:
                    from baselines.openai.agent import run_openai_agent
                    r = run_openai_agent(question, tools, model=args.openai_model)
                    a_sql, a_time, a_tools, a_tokens = r["sql"], r["elapsed"], r["tool_calls"], r["tokens"]
                    a_tool_log, a_rounds = r["tool_log"], r["rounds"]
                    a_seed = r.get("seed", '')
                    a_split = r.get("tokens_split")
                elif args.claude_model:
                    from baselines.claude.agent import run_claude_agent
                    r = run_claude_agent(question, tools, model=args.claude_model)
                    a_sql, a_time, a_tools, a_tokens = r["sql"], r["elapsed"], r["tool_calls"], r["tokens"]
                    a_tool_log, a_rounds = r["tool_log"], r["rounds"]
                    a_seed = r.get("seed", '')
                    a_split = r.get("tokens_split")
                else:
                    a_sql, a_time, a_tools, a_tokens, a_tool_log, a_rounds, a_seed, a_split = run_agent_exec(
                        question, tools, no_seed=args.no_seed, seed_only=args.seed_only,
                        seed_replay=(seed_replay[qid] if seed_replay is not None else None),
                        full_schema_context=fst_context)
                a_result, a_cols, a_error = execute_sql(local_con, a_sql)
                if a_error:
                    a_match, a_detail = False, f"SQL error: {a_error[:80]}"
                    entry['agent'] = {'sql': a_sql, 'pass': False, 'soft': 0.0, 'time': a_time, 'tools': a_tools, 'tokens': a_tokens, 'detail': a_detail,
                                      'tokens_split': a_split,
                                      'tool_log': a_tool_log, 'rounds': a_rounds, 'seed': a_seed}
                else:
                    a_match, a_detail, a_soft = compare_against_variants(a_result, expected_results)
                    entry['agent'] = {'sql': a_sql, 'pass': a_match, 'soft': a_soft, 'time': a_time, 'tools': a_tools, 'tokens': a_tokens, 'detail': a_detail,
                                      'tokens_split': a_split,
                                      'result': _snapshot_result(a_result, a_cols), 'tool_log': a_tool_log, 'rounds': a_rounds, 'seed': a_seed}
            except Exception as e:
                a_match, a_sql, a_time, a_tools, a_tokens, a_detail = False, '', 0, 0, 0, f"Crash: {str(e)[:60]}"
                entry['agent'] = {'sql': a_sql, 'pass': False, 'soft': 0.0, 'time': a_time, 'tools': a_tools, 'tokens': a_tokens, 'detail': a_detail,
                                  'tool_log': [], 'rounds': 0, 'seed': ''}

        # Graph Agent
        if args.graph_agent:
            try:
                g_sql, g_time, g_tools, g_tokens, g_tool_log, g_rounds, g_seed, g_split = run_graph_agent_exec(question, tools)
                g_result, g_cols, g_error = execute_sql(local_con, g_sql)
                if g_error:
                    g_match, g_detail = False, f"SQL error: {g_error[:80]}"
                    entry['graph_agent'] = {'sql': g_sql, 'pass': False, 'soft': 0.0, 'time': g_time, 'tools': g_tools, 'tokens': g_tokens, 'detail': g_detail,
                                            'tokens_split': g_split,
                                            'tool_log': g_tool_log, 'rounds': g_rounds, 'seed': g_seed}
                else:
                    g_match, g_detail, g_soft = compare_against_variants(g_result, expected_results)
                    entry['graph_agent'] = {'sql': g_sql, 'pass': g_match, 'soft': g_soft, 'time': g_time, 'tools': g_tools, 'tokens': g_tokens, 'detail': g_detail,
                                            'tokens_split': g_split,
                                            'result': _snapshot_result(g_result, g_cols), 'tool_log': g_tool_log, 'rounds': g_rounds, 'seed': g_seed}
            except Exception as e:
                entry['graph_agent'] = {'sql': '', 'pass': False, 'soft': 0.0, 'time': 0, 'tools': 0, 'tokens': 0,
                                        'detail': f"Crash: {str(e)[:60]}", 'tool_log': [], 'rounds': 0}

        return entry

    results = [None] * len(questions)
    completed = 0

    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        future_map = {executor.submit(eval_one, q): i for i, q in enumerate(questions)}
        for future in as_completed(future_map):
            idx = future_map[future]
            q = questions[idx]
            try:
                entry = future.result()
                results[idx] = entry
            except Exception as e:
                results[idx] = {'id': q['id'], 'question': q['question'], 'difficulty': q['difficulty'],
                               'baseline': {'pass': False, 'detail': str(e)}, 'agent': {'pass': False, 'detail': str(e)}}

            completed += 1
            qid = q['id']
            b_status = ''
            a_status = ''
            r = results[idx]
            if 'baseline' in r:
                b_status = f"  Baseline: {'PASS' if r['baseline']['pass'] else 'FAIL'} ({r['baseline'].get('time',0):.1f}s) {r['baseline'].get('detail','')}"
            if 'agent' in r:
                tool_names = [c['name'] for c in r['agent'].get('tool_log', [])]
                tool_summary = ', '.join(f"{n}:{tool_names.count(n)}" for n in dict.fromkeys(tool_names)) if tool_names else 'none'
                a_status = f"  Agent: {'PASS' if r['agent']['pass'] else 'FAIL'} ({r['agent'].get('time',0):.1f}s, {r['agent'].get('tools',0)} tools: {tool_summary}) {r['agent'].get('detail','')}"
            g_status = ''
            if 'graph_agent' in r:
                gt = r['graph_agent']
                gt_tools = [c['name'] for c in gt.get('tool_log', [])]
                gt_summary = ', '.join(f"{n}:{gt_tools.count(n)}" for n in dict.fromkeys(gt_tools)) if gt_tools else 'none'
                g_status = f"  Graph:  {'PASS' if gt['pass'] else 'FAIL'} ({gt.get('time',0):.1f}s, {gt.get('tools',0)} tools: {gt_summary}) {gt.get('detail','')}"
            print(f"[{completed}/{len(questions)}] Q{qid}: {q['question'][:55]}...")
            if b_status: print(b_status)
            if a_status: print(a_status)
            if g_status: print(g_status)
            print()

    # Summary
    print("=" * 70)
    print("EXECUTION ACCURACY")
    print("=" * 70)

    for name, key in [("Baseline", "baseline"), ("Agent", "agent"), ("Graph Agent", "graph_agent")]:
        entries = [r for r in results if key in r]
        if not entries:
            continue
        passed = sum(1 for r in entries if r[key]['pass'])
        total = len(entries)
        avg_time = sum(r[key]['time'] for r in entries) / total
        total_tokens = sum(r[key].get('tokens', 0) for r in entries)
        avg_tokens = total_tokens / total if total else 0
        soft_sum = sum(r[key].get('soft', 1.0 if r[key]['pass'] else 0.0) for r in entries)
        soft_acc = soft_sum / total * 100 if total else 0
        _shown_model = args.openai_model or args.claude_model or args.local_model or (BASELINE_MODEL if key == 'baseline' else AGENT_MODEL)
        print(f"\n{name} ({_shown_model}):")
        print(f"  Execution accuracy: {passed}/{total} ({passed/total*100:.0f}%)")
        print(f"  Soft accuracy: {soft_acc:.1f}% (partial credit)")
        print(f"  Avg time: {avg_time:.1f}s")
        print(f"  Total tokens: {total_tokens:,}")
        print(f"  Avg tokens/question: {avg_tokens:,.0f}")
        if key == 'agent':
            avg_tools = sum(r[key].get('tools', 0) for r in entries) / total
            avg_rounds = sum(r[key].get('rounds', 0) for r in entries) / total
            tools_per_round = avg_tools / avg_rounds if avg_rounds > 0 else 0
            print(f"  Avg tool calls: {avg_tools:.1f}")
            print(f"  Avg rounds: {avg_rounds:.1f} ({tools_per_round:.1f} tools/round)")

            # Round distribution
            round_counts = {}
            for r in entries:
                rd = r[key].get('rounds', 0)
                round_counts[rd] = round_counts.get(rd, 0) + 1
            print(f"  Round distribution: {', '.join(f'{k}r:{v}q' for k,v in sorted(round_counts.items()))}")

            # Tool usage breakdown
            tool_freq = {}
            tool_pass = {}  # track pass rate per tool
            questions_using = {}
            for r in entries:
                log = r[key].get('tool_log', [])
                seen = set()
                for call in log:
                    name = call['name']
                    tool_freq[name] = tool_freq.get(name, 0) + 1
                    if name not in seen:
                        questions_using[name] = questions_using.get(name, 0) + 1
                        seen.add(name)
                # track pass/fail per tool used
                for name in seen:
                    if name not in tool_pass:
                        tool_pass[name] = {'pass': 0, 'fail': 0}
                    if r[key]['pass']:
                        tool_pass[name]['pass'] += 1
                    else:
                        tool_pass[name]['fail'] += 1

            if tool_freq:
                print(f"\n  Tool usage breakdown:")
                print(f"  {'Tool':<30s} {'Calls':>6s} {'Questions':>10s} {'Pass%':>7s}")
                print(f"  {'-'*55}")
                for name in sorted(tool_freq, key=tool_freq.get, reverse=True):
                    q_count = questions_using.get(name, 0)
                    tp = tool_pass.get(name, {'pass': 0, 'fail': 0})
                    pct = round(100 * tp['pass'] / (tp['pass'] + tp['fail'])) if (tp['pass'] + tp['fail']) > 0 else 0
                    print(f"  {name:<30s} {tool_freq[name]:>6d} {q_count:>10d} {pct:>6d}%")

        # By difficulty
        for diff in ['easy', 'hard', 'very_hard']:
            d_entries = [r for r in entries if r['difficulty'] == diff]
            if d_entries:
                d_pass = sum(1 for r in d_entries if r[key]['pass'])
                print(f"  {diff}: {d_pass}/{len(d_entries)}")

    # Save latest (backwards-compatible)
    out_path = os.path.join(BASE_DIR, 'output', 'eval_exec_results.json')
    with open(out_path, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nSaved to {out_path}")

    # Archive run with metadata
    runs_dir = os.path.join(BASE_DIR, 'output', args.runs_dir)
    os.makedirs(runs_dir, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    modes_run = []
    if args.system == "din-sql":
        modes_run = ['din_sql']  # override: only the baseline system runs
    else:
        if not args.agent_only:
            modes_run.append('baseline')
        if not args.baseline_only:
            modes_run.append('agent')
        if args.graph_agent:
            modes_run.append('graph_agent')

    summary = {}
    for key in modes_run:
        entries = [r for r in results if key in r]
        if entries:
            passed = sum(1 for r in entries if r[key]['pass'])
            soft_sum = sum(r[key].get('soft', 1.0 if r[key]['pass'] else 0.0) for r in entries)
            summary[key] = {
                'accuracy': round(passed / len(entries) * 100, 1),
                'soft_accuracy': round(soft_sum / len(entries) * 100, 1),
                'passed': passed,
                'total': len(entries),
                'avg_time': round(sum(r[key].get('time', 0) for r in entries) / len(entries), 2),
                'avg_tokens': round(sum(r[key].get('tokens', 0) for r in entries) / len(entries)),
            }
            # Prompt / output / thoughts breakdown (present for Gemini runs on this branch).
            splits = [r[key].get('tokens_split') for r in entries if r[key].get('tokens_split')]
            if splits:
                n_s = len(splits)
                summary[key]['avg_prompt_tokens'] = round(sum(s['prompt'] for s in splits) / n_s)
                summary[key]['avg_output_tokens'] = round(sum(s['output'] for s in splits) / n_s)
                summary[key]['avg_thoughts_tokens'] = (round(sum(s['thoughts'] for s in splits) / n_s)
                                                       if all(s.get('thoughts_reported') for s in splits) else None)
                summary[key]['avg_unattributed_tokens'] = round(sum(s.get('unattributed', 0) for s in splits) / n_s)
                dec = [s['decomposer'] for s in splits if s.get('decomposer')]
                if dec:
                    summary[key]['avg_decomposer_tokens'] = round(sum(d.get('total', 0) for d in dec) / len(dec))
            if key == 'agent':
                summary[key]['avg_tools'] = round(sum(r[key].get('tools', 0) for r in entries) / len(entries), 1)
                # Aggregate tool usage for run metadata
                tool_freq = {}
                for r in entries:
                    for call in r[key].get('tool_log', []):
                        name = call['name']
                        tool_freq[name] = tool_freq.get(name, 0) + 1
                summary[key]['tool_usage'] = tool_freq

    label = args.label if hasattr(args, 'label') and args.label else None
    tag = f"_{label}" if label else ""
    run_filename = f"run_{ts}{tag}.json"
    # Capture seed v3 configuration if in use, so each run records what knobs it used
    seed_v3_config = None
    if args.seed == 'v3':
        try:
            from rag.seed_v3 import get_v3_config
            seed_v3_config = get_v3_config()
        except Exception:
            seed_v3_config = None

    run_meta = {
        'timestamp': datetime.now().isoformat(),
        'label': label or ts,
        'agent_model': args.openai_model or args.claude_model or AGENT_MODEL,
        'baseline_model': args.openai_model or args.claude_model or args.local_model or BASELINE_MODEL,
        'embedding': args.embedding,
        'seed_version': args.seed,
        'seed_v3_config': seed_v3_config,
        'seed_v4_config': ({'top_columns': os.environ.get('SEED_V4_TOP_COLUMNS', '12'),
                            'name_tables': os.environ.get('SEED_V4_NAME_TABLES', '4'),
                            'top_metrics': os.environ.get('SEED_V4_TOP_METRICS', '4'),
                            'per_concept': os.environ.get('SEED_V4_PER_CONCEPT', '2'),
                            'join_map': os.environ.get('SEED_V4_JOIN_MAP', '1'),
                            'table_directory_file': os.environ.get('OCG_TABLE_DIRECTORY_FILE')}
                           if args.seed == 'v4' else None),
        'toolset': args.toolset,
        'embedding_doc_style': args.doc_style,
        'annotations_mode': args.annotations,
        'reranker': not args.no_reranker,
        'reranker_norm': os.environ.get('RERANKER_NORM', 'sigmoid').lower(),
        'decomposer_version': os.environ.get('DECOMPOSER_VERSION', 'v1').lower(),
        'value_index_mode': os.environ.get('VALUE_INDEX_MODE', 'exact').lower(),
        'schema_size': args.schema_size,
        'system': args.system,
        'questions_file': questions_path,
        'knowledge_graph_path': kg_path,
        'knowledge_graph_sha256': _sha256_file(kg_path),
        'knowledge_graph_build': _kg_build_record(kg_path),
        'baseline_info_level': (args.baseline_info if not args.agent_only else None),
        'baseline_values_cap': (args.baseline_values_cap
                                if (not args.agent_only and args.baseline_info == 'full') else None),
        'baseline_values_complete_below': (args.baseline_values_complete_below
                                           if (not args.agent_only and args.baseline_info == 'full') else None),
        'baseline_stats': (bool(args.baseline_stats)
                           if (not args.agent_only and args.baseline_info == 'full') else None),
        'baseline_prompt_sha256': baseline_prompt_sha,
        'baseline_prompt_chars': (len(baseline_prompt_text) if baseline_prompt_text else None),
        'question_count': len(results),
        'modes': modes_run,
        'summary': summary,
        'results': results,
    }
    seed_only_prompt_text = None
    if args.seed_only or args.seed_replay:
        # Recorded only for these opt-in arms; every other run keeps the header it always had.
        _extra = {'arm': 'seed_only' if args.seed_only else 'agent_on_replayed_seeds', 'seed_only': bool(args.seed_only),
                  'seed_replay': _replay_meta}
        if args.seed_only:
            seed_only_prompt_text = _seed_only_system_prompt()
            _extra['seed_only_system_prompt_sha256'] = hashlib.sha256(seed_only_prompt_text.encode('utf-8')).hexdigest()
            _extra['seed_only_system_prompt_chars'] = len(seed_only_prompt_text)
        # Model version the API reported, counted over every call of every question (requested id: agent_model).
        _served_all = {}
        for _r in results:
            _merge_served(_served_all, (_r.get('agent') or {}).get('tokens_split') or {})
        _extra['served_models'] = _served_all.get('served_models', {})
        print(f"Served model version(s) reported by the API (calls): {_extra['served_models']} | requested: {AGENT_MODEL}")
        _tail = {k: run_meta.pop(k) for k in ('question_count', 'modes', 'summary', 'results')}
        run_meta.update(_extra); run_meta.update(_tail)
    if args.full_schema_tools:
        # Recorded only for this opt-in arm; every other run keeps the header it always had.
        _extra = {'arm': 'full_schema_tools',
                  'full_schema_tools_system_prompt_sha256': hashlib.sha256(fst_prompt.encode('utf-8')).hexdigest(),
                  'full_schema_tools_system_prompt_chars': len(fst_prompt),
                  'full_schema_tools_prompt_edits': [{'agent': o, 'this_arm': n} for o, n in _FULL_SCHEMA_TOOLS_EDITS],
                  'full_schema_tools_context_sha256': hashlib.sha256(fst_context.encode('utf-8')).hexdigest(),
                  'full_schema_tools_context_chars': len(fst_context),
                  'full_schema_tools_context_args': {'info_level': args.baseline_info,
                                                     'values_cap': args.baseline_values_cap,
                                                     'values_complete_below': args.baseline_values_complete_below,
                                                     'stats': bool(args.baseline_stats)}}
        _served_all = {}
        for _r in results:
            _merge_served(_served_all, (_r.get('agent') or {}).get('tokens_split') or {})
        _extra['served_models'] = _served_all.get('served_models', {})
        print(f"Served model version(s) reported by the API (calls): {_extra['served_models']} | requested: {AGENT_MODEL}")
        _tail = {k: run_meta.pop(k) for k in ('question_count', 'modes', 'summary', 'results')}
        run_meta.update(_extra); run_meta.update(_tail)
    run_path = os.path.join(runs_dir, run_filename)
    with open(run_path, 'w') as f:
        json.dump(run_meta, f, indent=2, default=str)
    print(f"Run archived to {run_path}")
    if args.full_schema_tools:
        # The exact system prompt and first-message context this arm received, for audit.
        with open(run_path[:-len('.json')] + '_fullschematools_system_prompt.txt', 'w') as f:
            f.write(fst_prompt)
        with open(run_path[:-len('.json')] + '_fullschematools_context.txt', 'w') as f:
            f.write(fst_context)
    if seed_only_prompt_text:
        # The exact system prompt the seed-only arm received, for audit.
        with open(run_path[:-len('.json')] + '_seedonly_system_prompt.txt', 'w') as f:
            f.write(seed_only_prompt_text)
    if baseline_prompt_text:
        # The exact system prompt the vanilla baseline received, for audit.
        prompt_path = run_path[:-len('.json')] + '_baseline_prompt.txt'
        with open(prompt_path, 'w') as f:
            f.write(baseline_prompt_text)
        print(f"Baseline system prompt archived to {prompt_path}")


if __name__ == '__main__':
    main()
