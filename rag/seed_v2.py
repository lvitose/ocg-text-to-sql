"""
Seed context builder — v2 (intermediate, NOT the default).

Activated with `eval_exec.py --seed v2`. Kept as an ablation endpoint
between v1 and v3. The current default is v3 (see rag/seed_v3.py).

Adds to v1: join paths between matched tables with ON conditions,
upfront cardinality warnings, CTE suggestions for fan-out joins,
and intermediate-table auto-discovery.
"""

import os
from concurrent.futures import ThreadPoolExecutor

MIN_SCHEMA_SCORE = 0.30


def build_seed_context(question, tools):
    """Build seed context with query plan: search results + join paths + warnings."""
    from rag.decomposer import decompose_question

    if os.environ.get("GEMINI_API_KEY"):
        concepts = decompose_question(question)
    else:
        concepts = [question]

    search_terms = concepts + [question]

    def search_one(term):
        hits = tools.search_schema(term, top_k=7)
        vals = tools.match_values(term)
        return hits, vals

    with ThreadPoolExecutor(max_workers=len(search_terms)) as executor:
        results = list(executor.map(search_one, search_terms))

    column_scores = {}
    metric_scores = {}
    value_matches = {}

    for hits, vals in results:
        for h in hits:
            if h['type'] == 'column':
                key = h['column']
                if key not in column_scores or h['score'] > column_scores[key]['score']:
                    column_scores[key] = h
            elif h['type'] == 'metric':
                key = h['metric']
                if key not in metric_scores or h['score'] > metric_scores[key]['score']:
                    metric_scores[key] = h
        for v in vals:
            key = v['column']
            if key not in value_matches or v['score'] > value_matches[key]['score']:
                value_matches[key] = v

    columns = [
        c for c in sorted(column_scores.values(), key=lambda x: -x['score'])
        if c['score'] >= MIN_SCHEMA_SCORE
    ]
    metrics = [
        m for m in sorted(metric_scores.values(), key=lambda x: -x['score'])
        if m['score'] >= MIN_SCHEMA_SCORE
    ]
    values = list(value_matches.values())
    tables = tools.list_all_tables()

    # ── Section 1: Database Overview ──
    seed = "=== Database Overview ===\n"
    seed += f"{len(tables)} tables available:\n"
    for t in tables:
        seed += f"  {t['name']} ({t['column_count']} cols, grain: {t['grain']}) — {t['description'][:70]}\n"

    # ── Section 2: Relevant Columns & Metrics ──
    seed += f"\n=== Relevant Columns & Metrics (searched {len(concepts)} concepts: {concepts}) ===\n"

    for m in metrics:
        cols_str = ', '.join(m.get('columns_used', []))
        seed += f"  {m['score']}  [METRIC] {m['metric']} = {m['calculation']}\n"
        seed += f"         {m['description'][:100]}\n"
        if m.get('filters') and m['filters'].lower() != 'none':
            seed += f"         filter: {m['filters']}\n"
        if m.get('notes'):
            seed += f"         note: {m['notes'][:120]}\n"
        if cols_str:
            seed += f"         uses: {cols_str}\n"

    for c in columns:
        fk = f" FK→{c['fk_target']}" if c.get('fk_target') else ""
        pk = " PK" if c.get('is_primary_key') else ""
        seed += f"  {c['score']}  {c['column']} ({c['data_type']}{pk}{fk}) — {c['description'][:80]}\n"
        if c['popular_values']:
            seed += f"         values: {', '.join(str(v) for v in c['popular_values'][:5])}\n"

    # ── Section 3: Value Matches ──
    if values:
        seed += "\n=== Value Matches ===\n"
        for v in values:
            seed += f"  \"{v['matched_value']}\" → {v['column']} — {v['description'][:60]}\n"

    # ── Section 4: Exact Column Names ──
    mentioned_tables = set()
    for c in columns:
        mentioned_tables.add(c['column'].split('.')[0])
    for m in metrics:
        for col_ref in m.get('columns_used', []):
            mentioned_tables.add(col_ref.split('.')[0])

    if mentioned_tables:
        seed += "\n=== Exact Column Names (use ONLY these) ===\n"
        for tname in sorted(mentioned_tables):
            cols_list = tools.get_table_columns(tname, compact=True)
            if isinstance(cols_list, list):
                col_names = [c['name'] for c in cols_list]
                seed += f"  {tname}: {', '.join(col_names)}\n"

    # ── Section 5: Query Plan (NEW in v2) ──
    plan = tools.suggest_query_plan(question, top_k=12)
    plan_tables = plan.get('tables', {})
    plan_joins = plan.get('joins', [])
    plan_cte = plan.get('cte_suggestions', [])

    # Add intermediate tables to exact column names (agent needs their columns too)
    for tname, tinfo in plan_tables.items():
        if tinfo.get('role') == 'intermediate (join bridge)' and tname not in mentioned_tables:
            mentioned_tables.add(tname)
            cols_list = tools.get_table_columns(tname, compact=True)
            if isinstance(cols_list, list):
                col_names = [c['name'] for c in cols_list]
                seed += f"  {tname}: {', '.join(col_names)}  [bridge table]\n"

    if plan_joins:
        seed += "\n=== Join Plan ===\n"
        for j in plan_joins:
            path_str = ' -> '.join(j['path'])
            seed += f"  {j['from']} to {j['to']}:  {path_str}  ({j['hops']} hop{'s' if j['hops'] > 1 else ''})\n"
            for cond in j['conditions']:
                card = f"  [{cond['cardinality']}, {cond['type']}]" if cond.get('cardinality') else ""
                seed += f"    ON {cond['on']}{card}\n"
                if cond.get('warning'):
                    seed += f"    !! WARNING: {cond['warning']}\n"

    if plan_cte:
        seed += "\n=== CTE Suggestions ===\n"
        for s in plan_cte:
            seed += f"  - {s}\n"
        seed += "  (Pre-aggregate the 'many' side in a CTE before joining to avoid inflated counts/sums)\n"

    return seed
