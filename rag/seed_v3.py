"""
Aggressive seed context builder (v3).

Starts TIGHT — we can progressively soften the knobs through runs until we
hit the sweet spot between token budget and agent accuracy. Every parameter
below is exposed as a module-level constant AND overridable via env var so
you can run multiple experiments without editing this file.

## Tunable parameters (all softenable without code changes)

| Param                        | v1 default | v3 default (tight) | Soften by             |
|------------------------------|------------|--------------------|------------------------|
| MIN_SCHEMA_SCORE             | 0.30       | 0.50               | lower toward 0.30      |
| POPULAR_VALUES_PER_HIT       | 5          | 2                  | raise toward 5         |
| VALUE_MATCH_MIN_LENGTH       | (none)     | 3                  | lower toward 1         |
| VALUE_MATCH_ALPHA_ONLY       | False      | True               | set False              |
| EXACT_COLS_HIT_ONLY          | False      | True               | set False              |
| INCLUDE_DATABASE_OVERVIEW    | True       | True               | set False (future)     |

## How to soften between runs

```bash
# Run 1 (tightest — default)
python eval_exec.py --seed v3 --agent-only --workers 5 --label v3-tight

# Run 2 (softer cutoff)
SEED_V3_MIN_SCORE=0.40 python eval_exec.py --seed v3 --agent-only --workers 5 --label v3-cutoff-0.40

# Run 3 (more popular values)
SEED_V3_VALUES_PER_HIT=3 python eval_exec.py --seed v3 --agent-only --workers 5 --label v3-values-3

# Run 4 (all columns, not just hits)
SEED_V3_HIT_COLUMNS_ONLY=0 python eval_exec.py --seed v3 --agent-only --workers 5 --label v3-allcols
```

Each run's parameters are logged to `output/runs/run_*.json` under
`run_meta['seed_v3_config']` so we have a complete history of what each
experiment used.

## What v3 trims vs v1

1. **Higher score cutoff** (0.50 vs 0.30) — drops marginal columns
2. **Fewer popular values per hit** (2 vs 5) — less numeric noise in the seed
3. **Token-filtered value matches** — no more "IT"→suppliers.country from "credIT card"
4. **Hit-columns + PK/FK only** — stop dumping all 49 columns of a table when
   the agent only needs 3 of them. Preserves join keys so the agent can still
   plan joins without a tool call.
5. **Metrics in a dedicated section** before columns — visually separate so
   the agent spots them first

Everything else is identical to v1 (decomposition, parallel search, table list).
"""

import os
from concurrent.futures import ThreadPoolExecutor


# ============================================================
# Tunable parameters — env var overrides
# ============================================================

def _env_float(name, default):
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default

def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default

def _env_bool(name, default):
    raw = os.environ.get(name, "1" if default else "0")
    return raw.lower() in ("1", "true", "yes", "on")


MIN_SCHEMA_SCORE       = _env_float("SEED_V3_MIN_SCORE", 0.45)
POPULAR_VALUES_PER_HIT = _env_int("SEED_V3_VALUES_PER_HIT", 2)
VALUE_MATCH_MIN_LENGTH = _env_int("SEED_V3_VALUE_MIN_LEN", 3)
VALUE_MATCH_ALPHA_ONLY = _env_bool("SEED_V3_VALUE_ALPHA", True)
EXACT_COLS_HIT_ONLY    = _env_bool("SEED_V3_HIT_COLUMNS_ONLY", False)  # v3.1: revert — in-scope tables keep all columns
INCLUDE_DATABASE_OVERVIEW = _env_bool("SEED_V3_OVERVIEW", True)

# Cutoff strategy:
#   "fixed"     (default, legacy)  — drop entries below MIN_SCHEMA_SCORE
#   "gap"       (dynamic)          — sort desc, find first gap >= GAP_THRESHOLD
#                                    after min_keep entries, cut there. Always
#                                    keeps at least MIN_KEEP columns.
#   "none"      — no filtering at all (equivalent to MIN_SCHEMA_SCORE=0)
CUTOFF_MODE   = os.environ.get("SEED_V3_CUTOFF_MODE", "fixed").lower()
GAP_THRESHOLD = _env_float("SEED_V3_GAP_THRESHOLD", 0.15)
GAP_MIN_KEEP  = _env_int("SEED_V3_GAP_MIN_KEEP", 3)
GAP_MAX_KEEP  = _env_int("SEED_V3_GAP_MAX_KEEP", 25)

# Experimental seed degradation hooks — used only by the seed-degradation
# experiment (paper/experiments/). All default to 0 (off), so production
# behaviour is unchanged unless these env vars are set.
#
#   SEED_V3_DROP_TOP_COLUMNS=K  -> drop the top-K cross-encoder column hits
#                                  before assembling the seed. Simulates a
#                                  retriever that misses its strongest matches.
#   SEED_V3_DROP_TOP_METRICS=K  -> same, but for metric nodes.
DROP_TOP_COLUMNS = _env_int("SEED_V3_DROP_TOP_COLUMNS", 0)
DROP_TOP_METRICS = _env_int("SEED_V3_DROP_TOP_METRICS", 0)


def _apply_cutoff(items_sorted_desc):
    """Given a list of dicts with 'score', return filtered list per CUTOFF_MODE.

    items_sorted_desc must already be sorted by score descending.
    """
    if not items_sorted_desc:
        return items_sorted_desc

    if CUTOFF_MODE == "none":
        return items_sorted_desc

    if CUTOFF_MODE == "gap":
        # Find first gap >= GAP_THRESHOLD starting from index GAP_MIN_KEEP-1.
        # Cut at that position. Always keep at least GAP_MIN_KEEP, cap GAP_MAX_KEEP.
        scores = [it["score"] for it in items_sorted_desc]
        n = len(scores)
        if n <= GAP_MIN_KEEP:
            return items_sorted_desc[:GAP_MAX_KEEP]
        cut_at = min(n, GAP_MAX_KEEP)
        for i in range(GAP_MIN_KEEP - 1, min(n - 1, GAP_MAX_KEEP)):
            if scores[i] - scores[i + 1] >= GAP_THRESHOLD:
                cut_at = i + 1
                break
        return items_sorted_desc[:cut_at]

    # Default: fixed threshold
    return [it for it in items_sorted_desc if it["score"] >= MIN_SCHEMA_SCORE]


def get_v3_config() -> dict:
    """Return the current v3 parameter snapshot — used by eval_exec.py for
    run_meta logging so every run knows what settings it used."""
    return {
        "min_schema_score":       MIN_SCHEMA_SCORE,
        "popular_values_per_hit": POPULAR_VALUES_PER_HIT,
        "value_match_min_length": VALUE_MATCH_MIN_LENGTH,
        "value_match_alpha_only": VALUE_MATCH_ALPHA_ONLY,
        "exact_cols_hit_only":    EXACT_COLS_HIT_ONLY,
        "include_db_overview":    INCLUDE_DATABASE_OVERVIEW,
        "cutoff_mode":            CUTOFF_MODE,
        "gap_threshold":          GAP_THRESHOLD,
        "gap_min_keep":           GAP_MIN_KEEP,
        "gap_max_keep":           GAP_MAX_KEEP,
        "exact_cols_section":     _env_bool("SEED_V3_EXACT_COLS_SECTION", True),
    }


# ============================================================
# Value-match token filtering
# ============================================================

def _is_valid_match_token(token: str) -> bool:
    """Reject value matches where the source token is:
      - shorter than MIN_LEN (rejects "IT", "AR", "fr")
      - numeric only (rejects "2024", "100")
    Alpha-only mode would over-filter (drops `credit_card`, `E-commerce`),
    so we treat underscore/hyphen/space as valid separators.
    """
    if not token or len(token) < VALUE_MATCH_MIN_LENGTH:
        return False
    if VALUE_MATCH_ALPHA_ONLY:
        # Allow letters + standard separators (underscore, hyphen, space)
        cleaned = token.replace("_", "").replace("-", "").replace(" ", "")
        if not cleaned.isalpha():
            return False
    return True


# ============================================================
# Main builder
# ============================================================

def build_seed_context(question, tools):
    """v3 seed — tight cutoffs, hit-columns-only, dedicated metrics section."""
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
            # v3: token filter — v['matched_value'] is the cell content;
            # source token is not returned by tools.match_values so we use
            # the matched_value itself as the proxy for "was this a real word".
            token = (v.get('matched_value') or '').strip()
            if not _is_valid_match_token(token):
                continue
            key = v['column']
            if key not in value_matches or v['score'] > value_matches[key]['score']:
                value_matches[key] = v

    # Boost columns that had a literal value match. Reasoning: if the question
    # contains a string ('converted', 'rejected', ...) that matches a popular
    # value of column C, the agent almost certainly needs to filter on C —
    # raise C's rank so it shows up among the top results, even when the
    # cross-encoder ranks the column's text description lower than other
    # tangentially-related columns. Configurable via SEED_V3_VALUE_BOOST.
    value_boost = _env_float("SEED_V3_VALUE_BOOST", 0.20)
    if value_boost > 0:
        for matched_col_key in value_matches.keys():
            # value_matches keys come from tools.match_values; columns_scores keys
            # come from search_schema. Both use the same "table.column" format.
            if matched_col_key in column_scores:
                column_scores[matched_col_key] = dict(column_scores[matched_col_key])
                column_scores[matched_col_key]['score'] = min(
                    1.0, column_scores[matched_col_key]['score'] + value_boost
                )
                column_scores[matched_col_key]['_value_boosted'] = True
            else:
                # Column wasn't in the schema-search results — promote it on its own.
                # Build a placeholder hit record from the matched column's metadata.
                vm = value_matches[matched_col_key]
                column_scores[matched_col_key] = {
                    'column': matched_col_key,
                    'description': vm.get('column_description', '')[:200],
                    'data_type': vm.get('column_type', 'STRING'),
                    'is_primary_key': False,
                    'fk_target': None,
                    'popular_values': [vm.get('matched_value')],
                    'score': value_boost,
                    'type': 'column',
                    '_value_boosted_only': True,
                }

    # Apply cutoff (fixed threshold / gap-based dynamic / none)
    columns_sorted = sorted(column_scores.values(), key=lambda x: -x['score'])
    metrics_sorted = sorted(metric_scores.values(), key=lambda x: -x['score'])
    # Experimental: drop the top-K hits before cutoff to simulate retrieval
    # failure on the strongest matches. Off (=0) by default. See module-level
    # SEED_V3_DROP_TOP_COLUMNS / SEED_V3_DROP_TOP_METRICS env vars.
    if DROP_TOP_COLUMNS > 0 and len(columns_sorted) > DROP_TOP_COLUMNS:
        columns_sorted = columns_sorted[DROP_TOP_COLUMNS:]
    if DROP_TOP_METRICS > 0 and len(metrics_sorted) > DROP_TOP_METRICS:
        metrics_sorted = metrics_sorted[DROP_TOP_METRICS:]
    columns = _apply_cutoff(columns_sorted)
    metrics = _apply_cutoff(metrics_sorted)
    values = list(value_matches.values())
    tables = tools.list_all_tables()

    # ── Section 1: Database Overview ──
    seed = ""
    if INCLUDE_DATABASE_OVERVIEW:
        seed += "=== Database Overview ===\n"
        seed += f"{len(tables)} tables available:\n"
        for t in tables:
            seed += f"  {t['name']} ({t['column_count']} cols, grain: {t['grain']}) — {t['description'][:70]}\n"

    # ── Section 2: Metrics (separated from columns) ──
    if metrics:
        seed += f"\n=== Relevant Metrics (searched {len(concepts)} concepts: {concepts}) ===\n"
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

    # ── Section 3: Relevant Columns ──
    if columns:
        seed += "\n=== Relevant Columns ===\n"
        for c in columns:
            fk = f" FK→{c['fk_target']}" if c.get('fk_target') else ""
            pk = " PK" if c.get('is_primary_key') else ""
            seed += f"  {c['score']}  {c['column']} ({c['data_type']}{pk}{fk}) — {c['description'][:80]}\n"
            # v3: fewer popular values
            popular = c.get('popular_values') or []
            if popular and POPULAR_VALUES_PER_HIT > 0:
                shown = popular[:POPULAR_VALUES_PER_HIT]
                seed += f"         values: {', '.join(str(v) for v in shown)}\n"

    # ── Section 4: Value Matches (token-filtered) ──
    if values:
        seed += "\n=== Value Matches ===\n"
        for v in values:
            seed += f"  \"{v['matched_value']}\" → {v['column']} — {v['description'][:60]}\n"

    # ── Section 5: Exact Column Names (hit-columns + PK/FK) ──
    # Env-gated for A/B testing. Default on (legacy). Set SEED_V3_EXACT_COLS_SECTION=0
    # to drop this section and let the agent call get_table_columns on demand.
    if _env_bool("SEED_V3_EXACT_COLS_SECTION", True):  # keep on by default
        # Collect which columns actually passed the cutoff, per table
        hit_columns_per_table = {}  # {table_name: set(column_name)}
        for c in columns:
            tname, cname = c['column'].split('.', 1)
            hit_columns_per_table.setdefault(tname, set()).add(cname)
        for m in metrics:
            for col_ref in m.get('columns_used', []):
                if '.' in col_ref:
                    tname, cname = col_ref.split('.', 1)
                    hit_columns_per_table.setdefault(tname, set()).add(cname)

        mentioned_tables = sorted(hit_columns_per_table.keys())

        if mentioned_tables:
            seed += "\n=== Exact Column Names (hit columns + PK/FK) ===\n"
            for tname in mentioned_tables:
                cols_list = tools.get_table_columns(tname, compact=True, _skip_annotations=True)
                if not isinstance(cols_list, list):
                    continue

                if EXACT_COLS_HIT_ONLY:
                    # Keep only: hit columns + any PK/FK column
                    hits = hit_columns_per_table[tname]
                    kept = []
                    for col in cols_list:
                        is_hit = col['name'] in hits
                        is_pk = col.get('pk', False)
                        is_fk = col.get('fk') is not None
                        if is_hit or is_pk or is_fk:
                            kept.append(col['name'])
                    # Deterministic order: hits first (in original sort), then PK/FK
                    hit_names = [n for n in kept if n in hits]
                    other_names = [n for n in kept if n not in hits]
                    col_names = hit_names + other_names
                else:
                    col_names = [c['name'] for c in cols_list]

                seed += f"  {tname}: {', '.join(col_names)}\n"

    return seed
