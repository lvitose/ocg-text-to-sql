"""TOOLSET v2 — five declarations in place of eighteen, shaped by 768 logged calls.

The evidence (conv.104, every seed variant): validate_sql was 40-50% of all calls,
get_table_columns and find_join_path ~20% each — and both fired in REPEATED single-target
calls (get_table_columns x2-3 for different tables, find_join_path x2 for pairs), because
the v1 tools accept one table / one pair at a time. Twelve of the eighteen tools were never
called once, yet their declarations cost ~1,500 of 2,327 tokens and widen the choice space
the model wanders in (arm E's exploration loops).

v2 therefore: multi-target arguments where the repeats were measured, one multiplex where
six near-dead search tools overlapped, and two graph-backed checks the v1 tools never did —
fan-out warnings from edge cardinality, and join-key verification against known
relationships. Everything here is mechanical: no LLM anywhere in this module.

Selection is env-gated: TOOLSET=v2 switches declarations (agent.py) and dispatch
(harness); default stays v1, byte-identical.
"""

import difflib
import json
import re

TOOL_DECLARATIONS_V2 = [
    {
        "name": "describe_tables",
        "description": (
            "Full description of one or MORE tables in a single call: grain, every column "
            "with type, [PK]/[FK→target] tags, description and example values. Ask for all "
            "tables you need at once instead of one call per table."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "tables": {"type": "array", "items": {"type": "string"},
                           "description": "Table names to describe (1-6)."},
                "like": {"type": "string",
                         "description": "Optional regex; only columns whose name matches are returned."},
            },
            "required": ["tables"],
        },
    },
    {
        "name": "join_path",
        "description": (
            "Join tree connecting ALL listed tables (2 or more) in one call: ready JOIN ... ON "
            "clauses, cardinality per hop, and a fan-out warning wherever a one-to-many hop can "
            "duplicate rows (aggregate first or COUNT(DISTINCT))."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "tables": {"type": "array", "items": {"type": "string"},
                           "description": "All tables the query touches."},
            },
            "required": ["tables"],
        },
    },
    {
        "name": "sql",
        "description": (
            "Validate or execute SQL. mode='validate' (default): checks every table.column "
            "against the schema with did-you-mean suggestions, and verifies each JOIN uses a "
            "known relationship key. mode='execute': validates first (errors are returned "
            "instead of running), then executes and returns rows."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "sql": {"type": "string", "description": "The SQL query."},
                "mode": {"type": "string", "enum": ["validate", "execute"],
                         "description": "Default validate."},
            },
            "required": ["sql"],
        },
    },
    {
        "name": "values",
        "description": (
            "Data lookups; pass exactly ONE of: column ('table.column') for its distinct "
            "values with counts; search (a literal, e.g. 'Electronics') to find which columns "
            "contain that value; pattern (a regex, e.g. 'GROUP-[0-9a-f]+') to find values "
            "matching a shape; sample_table for example rows."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "column": {"type": "string", "description": "table.column for distinct values."},
                "search": {"type": "string", "description": "Exact value to locate across columns."},
                "pattern": {"type": "string", "description": "Regex over indexed values."},
                "sample_table": {"type": "string", "description": "Table to fetch sample rows from."},
                "limit": {"type": "integer", "description": "Max results (default 20)."},
            },
        },
    },
    {
        "name": "search",
        "description": (
            "Schema search when the seed is not enough. query = semantic search; pattern = "
            "deterministic regex over names and descriptions. kind: 'schema' (columns+metrics, "
            "default), 'tables', or 'metrics' (kind='metrics' with no query lists every metric "
            "with its formula)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Semantic search text."},
                "pattern": {"type": "string", "description": "Regex over names/descriptions."},
                "kind": {"type": "string", "enum": ["schema", "tables", "metrics"]},
                "top_k": {"type": "integer", "description": "Max results (default 10)."},
            },
        },
    },
]


# ---------------------------------------------------------------------------- helpers

def _all_columns(tools):
    """{'table.column': node} over the whole graph."""
    out = {}
    for t, nodes in tools._table_columns.items():
        for n in nodes:
            out[f"{t}.{n['name']}"] = n
    return out


def _tag(node):
    if node.get('is_primary_key'):
        return '[PK]'
    if node.get('fk_target'):
        return f"[FK→{node['fk_target']}]"
    if node.get('is_foreign_key'):
        return '[FK]'
    return ''


def _alias_map(sql, tools):
    """alias(lower) -> real table, mirroring validate_sql's parser."""
    known = {t.lower(): t for t in tools.tables}
    aliases = {}
    for m in re.finditer(r'\b(?:FROM|JOIN)\s+(?:`[^`]+`\.)?(\w+)(?:\s+(?:AS\s+)?(\w+))?',
                         sql, re.IGNORECASE):
        table, alias = m.group(1), m.group(2)
        real = known.get(table.lower())
        if real:
            aliases[real.lower()] = real
            if alias and alias.upper() not in ('ON', 'USING', 'WHERE', 'LEFT', 'RIGHT',
                                               'INNER', 'OUTER', 'JOIN', 'GROUP', 'ORDER'):
                aliases[alias.lower()] = real
    return aliases


def _edge_between(tools, t1, t2):
    return tools._join_details.get((t1, t2)) or tools._join_details.get((t2, t1))


# ---------------------------------------------------------------------------- tools

def describe_tables(tools, tables, like=None):
    if not tables:
        return {"error": "Pass at least one table name."}
    rx = None
    if like:
        try:
            rx = re.compile(like, re.IGNORECASE)
        except re.error as exc:
            return {"error": f"Bad regex {like!r}: {exc}"}
    out, known = [], list(tools.tables.keys())
    for t in tables[:6]:
        if t not in tools.tables:
            close = difflib.get_close_matches(t, known, n=3, cutoff=0.5)
            out.append({"table": t, "error": f"not found; did you mean: {', '.join(close) or '?'}"})
            continue
        meta = tools.tables[t]
        cols = []
        for n in tools._table_columns.get(t, []):
            if rx and not rx.search(n['name']):
                continue
            vals = n.get('popular_values') or []
            entry = f"{n['name']} ({n.get('data_type', '?')}){_tag(n)} — {(n.get('description') or '')[:110]}"
            if vals:
                entry += f" | values: {', '.join(str(v) for v in vals[:3])}"
            cols.append(entry)
        out.append({"table": t, "grain": meta.get('grain', ''),
                    "description": (meta.get('description') or '')[:220],
                    "columns": cols})
    return {"tables": out}


def join_path(tools, tables):
    tables = [t for t in dict.fromkeys(tables or [])]
    if len(tables) < 2:
        return {"error": "Pass at least two table names."}
    for t in tables:
        if t not in tools.tables:
            close = difflib.get_close_matches(t, list(tools.tables), n=3, cutoff=0.5)
            return {"error": f"Table '{t}' not found; did you mean: {', '.join(close) or '?'}"}

    # Greedy tree: connect each next table to the closest table already in the tree via the
    # existing pairwise BFS. Approximate Steiner, exact enough on a 32-table FK graph.
    in_tree = [tables[0]]
    hops = []          # (t1, t2) pairs actually traversed, in order
    for target in tables[1:]:
        if target in in_tree:
            continue
        best = None
        for anchor in in_tree:
            res = tools.find_join_path(anchor, target)
            path = res.get('path') if isinstance(res, dict) else None
            if path and (best is None or len(path) < len(best)):
                best = path
        if not best:
            return {"error": f"No join path connects '{target}' to {in_tree}. "
                             f"Check the table directory for an intermediate table."}
        for a, b in zip(best, best[1:]):
            if (a, b) not in hops and (b, a) not in hops:
                hops.append((a, b))
            if b not in in_tree:
                in_tree.append(b)

    joins, warnings = [], []
    for a, b in hops:
        edge = _edge_between(tools, a, b) or {}
        cond = ''
        for fk in tools._fk_edges:
            src = fk['source'].replace('column:', '')
            tgt = fk['target'].replace('column:', '')
            st, sc = src.split('.', 1)
            tt, tc = tgt.split('.', 1)
            if {st, tt} == {a, b}:
                cond = f"{src} = {tgt}"
                break
        card = edge.get('cardinality', '?')
        joins.append({"join": f"JOIN {b} ON {cond}" if cond else f"JOIN {b} ON <see describe_tables>",
                      "cardinality": card,
                      "label": edge.get('semantic_label', '')})
        # many-to-one is the safe lookup direction; only the directions that can
        # actually multiply result rows deserve an alarm, or the warning becomes noise.
        if str(card) in ('one-to-many', 'many-to-many'):
            warnings.append(f"{a} → {b} is {card}: rows can multiply — aggregate before "
                            f"joining or use COUNT(DISTINCT) / pre-aggregated CTEs.")
    return {"tables_connected": in_tree, "joins": joins, "fan_out_warnings": warnings}


def sql_tool(tools, sql, mode='validate'):
    base = tools.validate_sql(sql)
    errors = list(base.get('errors') or [])

    # did-you-mean for unknown columns: rerun the same reference scan and suggest.
    all_cols = _all_columns(tools)
    aliases = _alias_map(sql, tools)
    suggestions = []
    for m in re.finditer(r'\b(\w+)\.(\w+)\b', sql):
        qual, col = m.group(1).lower(), m.group(2)
        table = aliases.get(qual)
        if not table:
            continue
        names = {n['name'] for n in tools._table_columns.get(table, [])}
        if col not in names and not col.isdigit():
            close = difflib.get_close_matches(col, sorted(names), n=2, cutoff=0.6)
            hint = f"{table}.{col} does not exist"
            if close:
                hint += f" — did you mean {', '.join(close)}?"
            other = [c for c in all_cols if c.endswith('.' + col)]
            if not close and other:
                hint += f" — column exists on: {', '.join(other[:3])}"
            if hint not in suggestions:
                suggestions.append(hint)

    # join-key check: every ON a.x = b.y should match a known relationship between the
    # two tables; a join on the wrong key (reviews on sku instead of group_id) is the
    # documented trap class nothing used to catch before execution.
    join_warnings = []
    for m in re.finditer(r'\bON\s+(\w+)\.(\w+)\s*=\s*(\w+)\.(\w+)', sql, re.IGNORECASE):
        ta, ca, tb, cb = (aliases.get(m.group(1).lower()), m.group(2),
                          aliases.get(m.group(3).lower()), m.group(4))
        if not ta or not tb or ta == tb:
            continue
        known = []
        for fk in tools._fk_edges:
            src = fk['source'].replace('column:', '')
            tgt = fk['target'].replace('column:', '')
            st, sc = src.split('.', 1)
            tt, tc = tgt.split('.', 1)
            if {st, tt} == {ta, tb}:
                known.append((f'{st}.{sc}', f'{tt}.{tc}'))
        if known and not any({f'{ta}.{ca}', f'{tb}.{cb}'} == {k[0], k[1]} for k in known):
            seen = set()
            uniq = [k for k in known if frozenset(k) not in seen and not seen.add(frozenset(k))]
            pretty = ' / '.join(f'{a} = {b}' for a, b in uniq[:2])
            join_warnings.append(f"JOIN {ta}↔{tb} on {ca}={cb} does not match the known "
                                 f"relationship: {pretty}")

    result = {"valid": not errors and not suggestions,
              "errors": errors + suggestions,
              "join_warnings": join_warnings}
    if mode != 'execute':
        return result
    if result['errors']:
        result['executed'] = False
        result['note'] = 'Fix validation errors first; nothing was executed.'
        return result
    run = tools.execute_sql(sql)
    run['join_warnings'] = join_warnings
    return run


def values_tool(tools, column=None, search=None, pattern=None, sample_table=None, limit=20):
    given = [x for x in (column, search, pattern, sample_table) if x]
    if len(given) != 1:
        return {"error": "Pass exactly one of: column, search, pattern, sample_table."}
    limit = int(limit or 20)
    if column:
        if '.' not in column:
            return {"error": "column must be 'table.column'"}
        t, c = column.split('.', 1)
        return tools.get_distinct_values(t, c, limit)
    if search:
        return tools.search_columns_by_value(search)
    if sample_table:
        return tools.get_sample_rows(sample_table, min(limit, 5))
    try:
        rx = re.compile(pattern)
    except re.error as exc:
        return {"error": f"Bad regex {pattern!r}: {exc}"}
    index = getattr(getattr(tools, 'value_index', None), '_backend', None)
    index = getattr(index, 'index', None)
    matches = []
    if isinstance(index, dict):
        for key, entries in index.items():
            for node_id, original in entries:
                if rx.search(str(original)):
                    matches.append({"value": original,
                                    "column": node_id.replace('column:', '')})
                    break
            if len(matches) >= limit:
                break
    else:   # fallback: popular values straight off the graph
        for t, nodes in tools._table_columns.items():
            for n in nodes:
                for v in n.get('popular_values') or []:
                    if rx.search(str(v)):
                        matches.append({"value": v, "column": f"{t}.{n['name']}"})
                        break
            if len(matches) >= limit:
                break
    return {"pattern": pattern, "matches": matches[:limit]}


def search_tool(tools, query=None, pattern=None, kind='schema', top_k=10):
    top_k = int(top_k or 10)
    if kind == 'metrics' and not query and not pattern:
        return tools.list_all_metrics()
    if pattern:
        try:
            rx = re.compile(pattern, re.IGNORECASE)
        except re.error as exc:
            return {"error": f"Bad regex {pattern!r}: {exc}"}
        hits = []
        if kind in ('schema', 'tables'):
            for t, meta in tools.tables.items():
                if rx.search(t) or rx.search(meta.get('description') or ''):
                    hits.append({"type": "table", "table": t,
                                 "description": (meta.get('description') or '')[:90]})
        if kind == 'schema':
            for t, nodes in tools._table_columns.items():
                for n in nodes:
                    if rx.search(n['name']) or rx.search(n.get('description') or ''):
                        hits.append({"type": "column",
                                     "column": f"{t}.{n['name']}{_tag(n)}",
                                     "description": (n.get('description') or '')[:90]})
        return {"pattern": pattern, "hits": hits[:top_k],
                "truncated": len(hits) > top_k}
    if not query:
        return {"error": "Pass query (semantic) or pattern (regex)."}
    if kind == 'tables':
        return tools.search_tables_by_topic(query)
    if kind == 'metrics':
        return tools.get_metric_definition(query)
    return tools.search_schema(query, top_k=top_k)


def _plain(v):
    """Deep-convert protobuf composites (ListValue/Struct/Value) to plain Python.

    The v1 tools only ever took scalars, which dict(fc.args) converts fine; ARRAY
    parameters arrive as protobuf composites and broke every describe_tables call in the
    first valid v2 run (21/21 errors: 'list' object has no attribute 'WhichOneof').
    Dispatch therefore normalises everything before any tool code sees it.
    """
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    if hasattr(v, 'WhichOneof'):   # protobuf Value
        kind = v.WhichOneof('kind')
        if kind == 'list_value':
            return [_plain(x) for x in v.list_value.values]
        if kind == 'struct_value':
            return {k: _plain(x) for k, x in v.struct_value.fields.items()}
        if kind is None:
            return None
        val = getattr(v, kind)
        return _plain(val) if not isinstance(val, (str, int, float, bool)) else val
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if hasattr(v, 'items'):
        return {k: _plain(x) for k, x in v.items()}
    if hasattr(v, '__iter__') and not isinstance(v, (str, bytes)):
        return [_plain(x) for x in v]
    return str(v)


def dispatch_tool_v2(tool_name, args, tools):
    args = {k: _plain(v) for k, v in (args or {}).items()}
    DISPATCH = {
        'describe_tables': lambda: describe_tables(tools, args.get('tables') or [],
                                                   like=args.get('like')),
        'join_path': lambda: join_path(tools, args.get('tables') or []),
        'sql': lambda: sql_tool(tools, args['sql'], mode=args.get('mode', 'validate')),
        'values': lambda: values_tool(tools, column=args.get('column'),
                                      search=args.get('search'), pattern=args.get('pattern'),
                                      sample_table=args.get('sample_table'),
                                      limit=args.get('limit', 20)),
        'search': lambda: search_tool(tools, query=args.get('query'),
                                      pattern=args.get('pattern'),
                                      kind=args.get('kind', 'schema'),
                                      top_k=args.get('top_k', 10)),
        # v1 names the model may still emit out of habit — route instead of failing.
        'validate_sql': lambda: sql_tool(tools, args['sql'], mode='validate'),
        'execute_sql': lambda: sql_tool(tools, args['sql'], mode='execute'),
        'get_table_columns': lambda: describe_tables(tools, [args['table_name']],
                                                     like=args.get('like')),
        'find_join_path': lambda: join_path(tools, [args['table_a'], args['table_b']]),
        'sample_table': lambda: values_tool(tools, sample_table=args.get('sample_table')
                                            or args.get('table_name') or args.get('table'),
                                            limit=args.get('limit', 3)),
        'get_sample_rows': lambda: values_tool(tools, sample_table=args.get('table_name'),
                                               limit=args.get('limit', 3)),
        'get_distinct_values': lambda: values_tool(
            tools, column=f"{args['table_name']}.{args['column_name']}",
            limit=args.get('limit', 20)),
    }
    fn = DISPATCH.get(tool_name)
    if fn is None:
        return {'error': f"Unknown tool: {tool_name}. Available: describe_tables, "
                         f"join_path, sql, values, search."}
    return fn()
