"""Seed builder v4 — the 2026-08-20 retrieval-tournament winner, assembled.

What changed against v3, and why (every number from scripts/seed_bench.py on OCG-120):

  * encoder: Qwen3-Embedding-0.6B with natural-sentence docs replaces minilm+cross-encoder.
    R@25 77.4 vs 71.1 on the live concept path; the reranker is gone because neither
    ms-marco nor bge-reranker-base separates gold from junk on this corpus (AUC ~0.77-0.81,
    uncalibrated) while the bi-encoder alone already ranks better.
  * the ranked section shrinks to the top handful WITH descriptions (hazards ride there),
    because names alone are the format that failed in the wild (the ABS cluster).
  * the Exact Column Names section stays — it IS the structural layer (keys, flags, dates
    arrive as names) — but its trigger changes from "any table with one hit" to the top
    tables by hit concentration, which is what deleted the 49-column tangential-table noise.
    PK/FK tags are added because a bare name says a column exists while the tag says how to
    join it, for ~half a token.
  * the Database Overview leaves the seed entirely: it is a schema constant, so it belongs
    in the CACHED prefix (system prompt), where it costs 0.1x instead of full price per turn.
    eval_conversations appends it there when SEED_VERSION=v4.

Frontier point chosen by Luka: top-12 ranked columns + names+tags for top-4 tables
(bench: 93.0% name-level recall / 82.5% full coverage at ~815 tok of core, against the
current seed's 96.7/92.5 at ~1,512 — the 10-point full gap is any-hit noise coverage the
agent can recover through tools, which the section header now explicitly invites).

Env knobs:
  SEED_V4_TOP_COLUMNS   ranked entries with descriptions (default 12)
  SEED_V4_NAME_TABLES   tables in the names+tags section   (default 4)
  SEED_V4_TOP_METRICS   metric entries                     (default 4)
  SEED_V4_PER_CONCEPT   columns guaranteed per search term (default 2) — set to '' to
                        fall back to the plain global sort, which starves concepts
"""

import os
from concurrent.futures import ThreadPoolExecutor

from rag.seed_v3 import _is_valid_match_token

TOP_COLUMNS = int(os.environ.get('SEED_V4_TOP_COLUMNS', '12'))
NAME_TABLES = int(os.environ.get('SEED_V4_NAME_TABLES', '4'))
TOP_METRICS = int(os.environ.get('SEED_V4_TOP_METRICS', '4'))
#: Columns each search term is guaranteed in the merged ranking. ON by default (Luka,
#: 2026-09-08): cross-term similarity scores are not comparable, so the plain global sort
#: silently drops the one concept that found a table nothing else reaches — measured on
#: conv.104 t19, where 'Swiss franc currency conversion' ranks currency_exchange_rates #1
#: at 0.142 and still loses the merge to a 0.99-scoring term from another concept.
PER_CONCEPT_DEFAULT = '2'


def build_seed_context(question, tools, prev_texts=None, concepts=None, ledger=None):
    # `concepts` / `ledger` overrides: an external orchestrator (the LangGraph
    # build) that already ran the decomposer passes its outputs in, so the ONE
    # seed implementation serves both stacks. Defaults keep every existing
    # caller byte-identical.
    from rag.decomposer import decompose_question

    if concepts is None:
        if os.environ.get('GEMINI_API_KEY'):
            if prev_texts:
                # conversational decomposer lives on the building-agents branch only
                from rag.decomposer import decompose_conversation
                concepts = decompose_conversation(prev_texts, question)
            else:
                concepts = decompose_question(question)
        else:
            concepts = [question]

    search_terms = concepts + [question]

    def search_one(term):
        return tools.search_schema(term, top_k=25), tools.match_values(term)

    with ThreadPoolExecutor(max_workers=len(search_terms)) as pool:
        results = list(pool.map(search_one, search_terms))

    # MAX aggregation across concept searches — RRF was tried and measurably loses
    # (72.2 vs 77.4 R@25): a precisely-hit concept's strong score is signal, not noise.
    column_scores, metric_scores, value_matches = {}, {}, {}
    for hits, vals in results:
        for h in hits:
            if h['type'] == 'column':
                cur = column_scores.get(h['column'])
                if cur is None or h['score'] > cur['score']:
                    column_scores[h['column']] = h
            elif h['type'] == 'metric':
                cur = metric_scores.get(h['metric'])
                if cur is None or h['score'] > cur['score']:
                    metric_scores[h['metric']] = h
        for v in vals:
            if not _is_valid_match_token((v.get('matched_value') or '').strip()):
                continue
            cur = value_matches.get(v['column'])
            if cur is None or v['score'] > cur['score']:
                value_matches[v['column']] = v

    columns_ranked = sorted(column_scores.values(), key=lambda x: -x['score'])

    # SEED_V4_PER_CONCEPT=1: guarantee every search term at least its single best
    # column BEFORE filling the rest by global score. Cross-query similarity
    # scores are not comparable (a short term like 'store' peaks ~0.45 while
    # richer terms flood 0.55+), so the plain global sort can starve a concept
    # entirely — measured: the exact-name hit for concept 'store' ranked #1 for
    # its own term and 114/130 after the merge (conv.103 t04/t12 failure root).
    _per_concept = os.environ.get('SEED_V4_PER_CONCEPT', PER_CONCEPT_DEFAULT)
    if _per_concept:
        k_min = max(1, int(_per_concept))      # '1' = top-1 per term, '2' = top-2, ...
        guaranteed, seen = [], set()
        for hits, _vals in results:
            taken = 0
            for h in hits:
                if h['type'] == 'column':
                    if h['column'] not in seen:
                        guaranteed.append(column_scores[h['column']])
                        seen.add(h['column'])
                    taken += 1                 # a term's slot counts even on overlap
                    if taken >= k_min:
                        break
        rest = [c for c in columns_ranked if c['column'] not in seen]
        columns_ranked = sorted(guaranteed, key=lambda x: -x['score']) + rest
    metrics_ranked = sorted(metric_scores.values(), key=lambda x: -x['score'])[:TOP_METRICS]

    # Tables by hit concentration: first appearance walking DOWN the full ranking,
    # not "any table with a hit" — that any-hit trigger is what used to pull a
    # 49-column table into the seed off one tangential match.
    tables_in_rank_order = []
    for c in columns_ranked:
        t = c['column'].split('.', 1)[0]
        if t not in tables_in_rank_order:
            tables_in_rank_order.append(t)
    name_tables = tables_in_rank_order[:NAME_TABLES]

    seed = ''

    # ── Metrics (kept from v3: the metric section alone carries +14pt and its notes
    #    carry curated hazards like the ABS/negative-returns warning) ──
    if metrics_ranked:
        seed += f"=== Relevant Metrics (searched {len(concepts)} concepts: {concepts}) ===\n"
        for m in metrics_ranked:
            seed += f"  {m['score']}  [METRIC] {m['metric']} = {m['calculation']}\n"
            seed += f"         {m['description'][:100]}\n"
            if m.get('filters') and str(m['filters']).lower() != 'none':
                seed += f"         filter: {m['filters']}\n"
            if m.get('notes'):
                seed += f"         note: {m['notes'][:120]}\n"
            cols_used = ', '.join(m.get('columns_used', []))
            if cols_used:
                seed += f"         uses: {cols_used}\n"

    # ── Ranked columns, few but WITH descriptions — this is where hazard sentences
    #    reach the agent, and names-without-descriptions is the format that failed ──
    if columns_ranked:
        seed += "\n=== Relevant Columns ===\n"
        for c in columns_ranked[:TOP_COLUMNS]:
            pk = ' PK' if c.get('is_primary_key') else ''
            fk = f" FK→{c['fk_target']}" if c.get('fk_target') else ''
            seed += (f"  {c['score']}  {c['column']} ({c['data_type']}{pk}{fk})"
                     f" — {c['description'][:80]}\n")
            popular = c.get('popular_values') or []
            if popular:
                seed += f"         values: {', '.join(str(v) for v in popular[:2])}\n"

    # ── Names + join tags per top table: the structural layer. Keys, flags and dates
    #    arrive here as names (that is enough for them); PK/FK tags say how to join. ──
    if name_tables:
        seed += "\n=== Column names per table (verified) ===\n"
        for t in name_tables:
            entries = []
            for node in tools._table_columns.get(t, []):
                tag = ''
                if node.get('is_primary_key'):
                    tag = '[PK]'
                elif node.get('fk_target'):
                    tag = f"[FK→{node['fk_target']}]"
                elif node.get('is_foreign_key'):
                    tag = '[FK]'
                entries.append(f"{node['name']}{tag}")
            seed += f"  {t}: {', '.join(entries)}\n"
        verify_tool = 'describe_tables' if os.environ.get('TOOLSET') == 'v2' else 'get_table_columns'
        seed += ("  Other tables and columns exist — see the table directory in the system "
                 "context. Use only column names you can see here or have verified with "
                 f"{verify_tool}.\n")

    # ── Join map over the SAME top tables (SEED_V4_JOIN_MAP=0 disables) ──
    # Measured need: join_path was the #2 tool (62 calls on OCG-120, ~every 2nd question),
    # and 40/62 asked for chains whose edges the seed's FK tags already implied — the model
    # calls the tool because assembling a TREE from scattered tags is work. So the seed now
    # assembles it at build time, mechanically, for exactly the tables the names section
    # already selected. Fan-out warnings ride inline so they arrive BEFORE the first SQL.
    if len(name_tables) >= 2 and os.environ.get('SEED_V4_JOIN_MAP', '1') == '1':
        from rag.tools_v2 import join_path as _join_tree
        connected, lines, loose = [name_tables[0]], [], []
        for t in name_tables[1:]:
            trial = _join_tree(tools, connected + [t])
            if isinstance(trial, dict) and not trial.get('error'):
                connected.append(t)
            else:
                loose.append(t)
        if len(connected) >= 2:
            tree = _join_tree(tools, connected)
            if isinstance(tree, dict) and tree.get('joins'):
                seed += "\n=== Join map (top tables) ===\n"
                for j in tree['joins']:
                    card = j.get('cardinality', '?')
                    warn = ('  ⚠ rows can multiply — aggregate before joining or COUNT(DISTINCT)'
                            if card in ('one-to-many', 'many-to-many') else '')
                    seed += f"  {j['join']}  [{card}]{warn}\n"
                for t in loose:
                    seed += f"  {t}: no direct relationship to the tables above — check join_path before joining it\n"

    # ── Value matches (token-filtered, as in v3) ──
    if value_matches:
        seed += "\n=== Value Matches ===\n"
        for v in value_matches.values():
            seed += f"  \"{v['matched_value']}\" → {v['column']} — {v['description'][:60]}\n"

    # ── Constraint ledger (SEED_LEDGER=1, conversational turns only) ──
    # The single biggest repeat offender across every arm is a constraint from an earlier
    # turn that the model silently keeps after the conversation dropped it, or silently
    # loses while it is still in force (conv.104 t12 fired in 2 of 3 v4 runs, B 3/3).
    # Restating the constraint in the question fixed the class 3/3 when tried by hand;
    # this is that restatement, produced by the same decomposer call that already ran.
    # Last section on purpose: closest to the question, where recency weighting helps.
    if prev_texts and os.environ.get('SEED_LEDGER', '') == '1':
        if ledger is None:
            from rag.decomposer import last_ledger
            ledger = last_ledger()
        if ledger['active'] or ledger['dropped']:
            seed += "\n=== Conversation state (constraint ledger) ===\n"
            if ledger['active']:
                seed += "  STILL IN FORCE — apply these unless the current question changes them:\n"
                for item in ledger['active']:
                    seed += f"    - {item}\n"
            if ledger['dropped']:
                seed += "  NO LONGER ACTIVE — do NOT apply these:\n"
                for item in ledger['dropped']:
                    seed += f"    - {item}\n"

    return seed
