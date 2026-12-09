"""
Seed context builder — v1 (legacy baseline, NOT the default).

Activated with `eval_exec.py --seed v1`. Kept as an ablation endpoint
to demonstrate the contribution of v3's score-based cutoffs and value
cleanup. The current default is v3 (see rag/seed_v3.py).

Pipeline:
  Decompose question into concepts → parallel embedding search +
  value matching → format flat text seed for the agent.
"""

import os
from concurrent.futures import ThreadPoolExecutor

MIN_SCHEMA_SCORE = 0.30


def build_seed_context(question, tools):
    """Run automatic tools and format seed context with decomposed search."""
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

    seed = "=== Database Overview ===\n"
    seed += f"{len(tables)} tables available:\n"
    for t in tables:
        seed += f"  {t['name']} ({t['column_count']} cols, grain: {t['grain']}) — {t['description'][:70]}\n"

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

    if values:
        seed += "\n=== Value Matches ===\n"
        for v in values:
            seed += f"  \"{v['matched_value']}\" → {v['column']} — {v['description'][:60]}\n"

    mentioned_tables = set()
    for c in columns:
        mentioned_tables.add(c['column'].split('.')[0])
    for m in metrics:
        for col_ref in m.get('columns_used', []):
            mentioned_tables.add(col_ref.split('.')[0])

    if mentioned_tables:
        seed += "\n=== Exact Column Names (use ONLY these) ===\n"
        for tname in sorted(mentioned_tables):
            # _skip_annotations=True: seed builder emits its own annotation block below.
            cols_list = tools.get_table_columns(tname, compact=True, _skip_annotations=True)
            if isinstance(cols_list, list):
                col_names = [c['name'] for c in cols_list]
                seed += f"  {tname}: {', '.join(col_names)}\n"

    # Schema-trap annotations (gated by ANNOTATIONS_MODE=on env var).
    # Emits per-table warnings for tables in scope, plus cross-table join
    # warnings if multiple in-scope tables share one. Deduped by string.
    from rag.annotations import (
        annotations_enabled,
        TABLE_ANNOTATIONS,
        JOIN_ANNOTATIONS,
    )
    if annotations_enabled() and mentioned_tables:
        emitted_notes = set()
        table_lines = []
        for tname in sorted(mentioned_tables):
            for note in TABLE_ANNOTATIONS.get(tname, []):
                if note in emitted_notes:
                    continue
                emitted_notes.add(note)
                table_lines.append(f"  [{tname}] {note}")

        join_lines = []
        sorted_tables = sorted(mentioned_tables)
        for i, ta in enumerate(sorted_tables):
            for tb in sorted_tables[i + 1:]:
                note = JOIN_ANNOTATIONS.get(frozenset({ta, tb}))
                if note:
                    join_lines.append(f"  [{ta} + {tb}] {note}")

        if table_lines or join_lines:
            seed += "\n=== Schema Trap Warnings (read carefully) ===\n"
            for line in table_lines:
                seed += f"{line}\n"
            for line in join_lines:
                seed += f"{line}\n"

    return seed
