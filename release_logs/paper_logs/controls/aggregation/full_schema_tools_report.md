# Full schema with tools (Part 4): 9 runs

## Checks

- 9 runs, 777 answers, 1683 LLM calls. Same questions, model and knowledge graph as the paired agent run; context byte-identical to the schema part of the prompt of the paired baseline run; one system prompt in every run; one context per tier; no decomposer call.
- Model version reported by the API, calls: gemini-2.5-flash: 1683

## Accuracy per tier (full answerable pool, three iterations)

| Tier | N | Correct per iteration | Full schema + tools EX | Agent EX | Baseline EX | No-seed EX | Seed-only EX |
|---|---|---|---|---|---|---|---|
| OCG-14 | 49 | 44 / 45 / 43 | 89.8 ± 2.0 | 88.4 ± 1.2 | 95.2 ± 2.4 | 82.3 ± 3.1 | 76.9 ± 1.2 |
| OCG-24 | 90 | 82 / 81 / 78 | 89.3 ± 2.3 | 87.4 ± 1.7 | 84.1 ± 2.6 | 80.4 ± 0.6 | 81.1 ± 2.9 |
| OCG-32 | 120 | 100 / 106 / 100 | 85.0 ± 2.9 | 85.6 ± 2.4 | 85.3 ± 0.5 | 77.2 ± 3.2 | 82.5 ± 1.4 |

## Difference to each arm (full schema + tools minus the other arm, percentage points)

| Tier | vs agent (95 % CI) | b/c (p) | vs baseline (95 % CI) | b/c (p) | vs no-seed (95 % CI) | vs seed-only (95 % CI) |
|---|---|---|---|---|---|---|
| OCG-14 | +1.4 (-2.0, +4.8) | 1/0 (1.000) | -5.4 (-11.6, +0.0) | 0/3 (0.250) | +7.5 (+1.4, +14.3) | +12.9 (+5.4, +21.1) |
| OCG-24 | +1.9 (-2.2, +5.9) | 2/2 (1.000) | +5.2 (-0.0, +11.1) | 9/2 (0.065) | +8.9 (+3.7, +14.4) | +8.1 (+3.0, +13.7) |
| OCG-32 | -0.6 (-5.6, +4.4) | 6/7 (1.000) | -0.3 (-4.7, +4.2) | 7/5 (0.774) | +7.8 (+2.8, +12.8) | +2.5 (-3.1, +8.1) |

CI: paired percentile bootstrap over questions (per-question mean pass rate over the three iterations, 10 000 resamples). b/c: full schema + tools passes and the other arm fails / the reverse, majority vote over iterations, exact McNemar.

## Tokens and calls per question

| Tier | Arm | tokens / question | ratio to full schema + tools | LLM calls / question | tool calls / question | questions with no tool call | questions with a post-check rewrite | empty answers |
|---|---|---|---|---|---|---|---|---|
| OCG-14 | Full schema + tools | 77.5 k | 1.00 × | 2.28 | 1.44 | 6.1 % | 6.8 % | 0 |
| OCG-14 | Agent (seed + tools) | 25.5 k | 3.04 × | 2.54 | 3.10 | 2.7 % | 7.5 % | 1 |
| OCG-14 | Baseline (full schema, no tools) | 33.3 k | 2.33 × | 1.14 | 0.00 | 100.0 % | 9.5 % | 0 |
| OCG-14 | No-seed agent | 26.8 k | 2.89 × | 3.29 | 5.11 | 0.0 % | 15.6 % | 0 |
| OCG-14 | Seed only | 14.9 k | 5.20 × | 1.42 | 0.00 | 100.0 % | 17.7 % | 0 |
| OCG-24 | Full schema + tools | 108.0 k | 1.00 × | 2.19 | 1.53 | 13.3 % | 4.1 % | 0 |
| OCG-24 | Agent (seed + tools) | 23.5 k | 4.59 × | 2.39 | 3.03 | 1.5 % | 4.1 % | 1 |
| OCG-24 | Baseline (full schema, no tools) | 49.7 k | 2.17 × | 1.09 | 0.00 | 100.0 % | 8.1 % | 0 |
| OCG-24 | No-seed agent | 27.9 k | 3.87 × | 3.53 | 4.63 | 0.0 % | 11.5 % | 0 |
| OCG-24 | Seed only | 12.2 k | 8.85 × | 1.24 | 0.00 | 100.0 % | 10.7 % | 0 |
| OCG-32 | Full schema + tools | 142.5 k | 1.00 × | 2.10 | 1.44 | 20.0 % | 5.0 % | 0 |
| OCG-32 | Agent (seed + tools) | 25.0 k | 5.69 × | 2.47 | 2.95 | 3.3 % | 8.3 % | 5 |
| OCG-32 | Baseline (full schema, no tools) | 67.3 k | 2.12 × | 1.07 | 0.00 | 100.0 % | 6.1 % | 0 |
| OCG-32 | No-seed agent | 29.3 k | 4.87 × | 3.57 | 5.42 | 0.0 % | 8.9 % | 0 |
| OCG-32 | Seed only | 12.1 k | 11.78 × | 1.21 | 0.00 | 100.0 % | 9.7 % | 0 |

Tokens per question are every LLM call of the arm, plus the decomposer call that built the seed for the agent and the seed-only arm. Tool calls exclude the post-check and forced calls.

## Tools the full schema + tools arm called

| Tier | tool: calls over three iterations |
|---|---|
| OCG-14 | validate_sql: 98, get_table_columns: 52, get_distinct_values: 23, find_join_path: 17, get_column_details: 10, suggest_query_plan: 8, search_columns_by_value: 2, explore: 1, get_sample_rows: 1 |
| OCG-24 | validate_sql: 175, get_table_columns: 134, find_join_path: 39, get_distinct_values: 35, get_column_details: 14, suggest_query_plan: 5, execute_sql: 5, list_all_tables: 4, search_columns_by_value: 1, get_sample_rows: 1 |
| OCG-32 | validate_sql: 205, get_table_columns: 188, get_distinct_values: 56, find_join_path: 44, get_column_details: 18, suggest_query_plan: 5, execute_sql: 2, get_sample_rows: 1 |

## The same 49 OCG-14 questions on the three tiers

| Arm | OCG-14 | OCG-24 | OCG-32 | token growth 32/14 |
|---|---|---|---|---|
| Full schema + tools | 89.8 %, 77.5 k | 90.5 %, 108.9 k | 90.5 %, 141.5 k | 1.83 × |
| Agent (seed + tools) | 88.4 %, 25.5 k | 87.8 %, 25.9 k | 86.4 %, 25.9 k | 1.01 × |
| Baseline (full schema, no tools) | 95.2 %, 33.3 k | 91.2 %, 50.8 k | 91.2 %, 65.2 k | 1.96 × |
| No-seed agent | 82.3 %, 26.8 k | 79.6 %, 26.3 k | 80.3 %, 26.8 k | 1.00 × |
| Seed only | 76.9 %, 14.9 k | 77.6 %, 14.9 k | 79.6 %, 15.0 k | 1.01 × |

Rows of the agent and the baseline come from their full-pool runs restricted to the 49 questions.

Difference on the 49 questions, full schema + tools minus the arm (95 % CI):

| Tier | vs agent | vs baseline |
|---|---|---|
| OCG-14 | +1.4 (-2.0, +4.8) | -5.4 (-11.6, +0.0) |
| OCG-24 | +2.7 (-2.7, +8.2) | -0.7 (-6.8, +5.4) |
| OCG-32 | +4.1 (+0.0, +8.8) | -0.7 (-6.8, +6.1) |

## New questions at each tier (not in the 49)

| Tier | N | Full schema + tools EX | Agent EX | Baseline EX | vs agent (95 % CI) | vs baseline (95 % CI) |
|---|---|---|---|---|---|---|
| OCG-24 | 41 | 87.8 ± 2.4 | 87.0 ± 3.7 | 75.6 ± 2.4 | +0.8 (-4.1, +6.5) | +12.2 (+4.1, +22.0) |
| OCG-32 | 71 | 81.2 ± 2.9 | 85.0 ± 1.6 | 81.2 ± 0.8 | -3.8 (-11.7, +3.8) | -0.0 (-6.1, +5.6) |
