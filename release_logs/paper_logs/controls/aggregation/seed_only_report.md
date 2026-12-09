# Seed-only ablation (Part 3) — 9 run(s)

## Checks

- 777 seed-only answers compared with their paired agent run: every seed byte-identical, no tool call, same model and graph.
- Model version reported by the API, calls: gemini-2.5-flash: 978

## Accuracy and tokens per tier (full answerable pool)

| Tier | N | iters | Seed-only EX per iter | Seed-only EX | Agent EX | Baseline EX | No-seed EX | Δ vs agent (95 % CI) | b/c (p) | Δ vs baseline (95 % CI) | Δ vs no-seed (95 % CI) | Seed-only tok/q | Agent tok/q | Baseline tok/q | No-seed tok/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OCG-14 | 49 | 1,2,3 | 77.6 / 75.5 / 77.6 | 76.9 ± 1.2 | 88.4 ± 1.2 | 95.2 ± 2.4 | 82.3 ± 3.1 | -11.6 (-19.0, -4.8) | 0/6 (0.031) | -18.4 (-28.6, -8.8) | -5.4 (-13.6, +2.0) | 14.9 k | 25.5 k | 33.3 k | 26.8 k |
| OCG-24 | 90 | 1,2,3 | 80.0 / 78.9 / 84.4 | 81.1 ± 2.9 | 87.4 ± 1.7 | 84.1 ± 2.6 | 80.4 ± 0.6 | -6.3 (-11.5, -1.5) | 0/9 (0.004) | -3.0 (-9.6, +4.1) | +0.7 (-6.3, +8.1) | 12.2 k | 23.5 k | 49.7 k | 27.9 k |
| OCG-32 | 120 | 1,2,3 | 84.2 / 81.7 / 81.7 | 82.5 ± 1.4 | 85.6 ± 2.4 | 85.3 ± 0.5 | 77.2 ± 3.2 | -3.1 (-7.2, +0.8) | 1/7 (0.070) | -2.8 (-8.3, +2.8) | +5.3 (+0.3, +10.6) | 12.1 k | 25.0 k | 67.3 k | 29.3 k |

Δ is the seed-only EX minus the other arm's, on the iterations listed (the agent on the same iterations, so each pair shares its seed). b/c: seed-only passes and the agent fails / the reverse, majority vote. Tokens per question include the decomposer call that built the seed (for the seed-only arm the call recorded in the paired agent run).

## How the answers were produced

| Tier | Arm | LLM calls / question | own tokens / question | decomposer tokens | questions with a post-check rewrite | correct as first written | correct only after a rewrite | empty answers |
|---|---|---|---|---|---|---|---|---|
| OCG-14 | Seed-only | 1.42 | 12.3 k | 2.6 k | 17.7 % | 73.5 % | 3.4 % | 0 |
| OCG-14 | Agent | 2.54 | 22.9 k | 2.6 k | 7.5 % | 84.4 % | 4.1 % | 1 |
| OCG-14 | Baseline | 1.14 | 33.3 k | 0.0 k | 9.5 % | 85.7 % | 9.5 % | 0 |
| OCG-14 | No-seed | 3.29 | 26.8 k | 0.0 k | 15.6 % | 70.7 % | 11.6 % | 0 |
| OCG-24 | Seed-only | 1.24 | 9.5 k | 2.7 k | 10.7 % | 78.1 % | 3.0 % | 0 |
| OCG-24 | Agent | 2.39 | 20.9 k | 2.7 k | 4.1 % | 83.7 % | 3.7 % | 1 |
| OCG-24 | Baseline | 1.09 | 49.7 k | 0.0 k | 8.1 % | 77.0 % | 7.0 % | 0 |
| OCG-24 | No-seed | 3.53 | 27.9 k | 0.0 k | 11.5 % | 71.9 % | 8.5 % | 0 |
| OCG-32 | Seed-only | 1.21 | 9.5 k | 2.6 k | 9.7 % | 79.4 % | 3.1 % | 0 |
| OCG-32 | Agent | 2.47 | 22.4 k | 2.6 k | 8.3 % | 78.9 % | 6.7 % | 5 |
| OCG-32 | Baseline | 1.07 | 67.3 k | 0.0 k | 6.1 % | 80.8 % | 4.4 % | 0 |
| OCG-32 | No-seed | 3.57 | 29.3 k | 0.0 k | 8.9 % | 70.8 % | 6.4 % | 0 |

A rewrite is requested by the post-check every system shares: when the query names a column the schema does not have, or fails, or returns nothing, the model is told so (with the nearest existing column name when there is one) and writes the query again, up to five attempts. "Correct as first written" counts the answers that passed with no such request; with no tools, the rest of the seed-only arm's correct answers came through that feedback.


## The same 49 OCG-14 questions on the three tiers

| Arm | OCG-14 | OCG-24 | OCG-32 | token growth 32/14 |
|---|---|---|---|---|
| Seed-only | 76.9 %, 14.9 k | 77.6 %, 14.9 k | 79.6 %, 15.0 k | 1.01 × |
| Agent (full-pool runs) | 88.4 %, 25.5 k | 87.8 %, 25.9 k | 86.4 %, 25.9 k | 1.01 × |
| No-seed | 82.3 %, 26.8 k | 79.6 %, 26.3 k | 80.3 %, 26.8 k | 1.00 × |
| Baseline (full-pool runs) | 95.2 %, 33.3 k | 91.2 %, 50.8 k | 91.2 %, 65.2 k | 1.96 × |

For the agent and the baseline these rows come from their full-pool runs restricted to the 49 questions; the scaling-control runs of the paper (Part 1C) are separate runs of the same questions.

## EX by seed completeness (does the seed hold every gold column)

| Tier | seed complete: n | Seed-only EX | Agent EX | seed incomplete: n | Seed-only EX | Agent EX |
|---|---|---|---|---|---|---|
| OCG-14 | 124 | 83.1 % | 89.5 % | 23 | 43.5 % | 82.6 % |
| OCG-24 | 235 | 86.4 % | 88.5 % | 35 | 45.7 % | 80.0 % |
| OCG-32 | 310 | 88.1 % | 88.7 % | 50 | 48.0 % | 66.0 % |
| pooled | 669 | 86.5 % | 88.8 % | 108 | 46.3 % | 74.1 % |

Completeness is the record of seed_recall_v4 for the paired agent run (same seed).

Of the 108 evaluations that start from an incomplete seed, the seed-only control answers 50 correctly and the agent 80; the agent answers 35 of the 58 that the control misses (60 %), and 5 are correct for the control only.

## Run provenance

- p3_seedonly_ocg14_iter1: run_20261115_135601_p3_seedonly_ocg14_iter1.json | seeds of p1a_agent_ocg14_iter1 | prompt e00c33e05eb8 | KG 33b9951b2978 | 2026-11-15T13:56
- p3_seedonly_ocg14_iter2: run_20261115_141748_p3_seedonly_ocg14_iter2.json | seeds of p1a_agent_ocg14_iter2 | prompt e00c33e05eb8 | KG 33b9951b2978 | 2026-11-15T14:17
- p3_seedonly_ocg14_iter3: run_20261115_143820_p3_seedonly_ocg14_iter3.json | seeds of p1a_agent_ocg14_iter3 | prompt e00c33e05eb8 | KG 33b9951b2978 | 2026-11-15T14:38
- p3_seedonly_ocg24_iter1: run_20261115_140257_p3_seedonly_ocg24_iter1.json | seeds of p1a_agent_ocg24_iter1 | prompt e00c33e05eb8 | KG 44280e1b6fa4 | 2026-11-15T14:02
- p3_seedonly_ocg24_iter2: run_20261115_142510_p3_seedonly_ocg24_iter2.json | seeds of p1a_agent_ocg24_iter2 | prompt e00c33e05eb8 | KG 44280e1b6fa4 | 2026-11-15T14:25
- p3_seedonly_ocg24_iter3: run_20261115_144516_p3_seedonly_ocg24_iter3.json | seeds of p1a_agent_ocg24_iter3 | prompt e00c33e05eb8 | KG 44280e1b6fa4 | 2026-11-15T14:45
- p3_seedonly_ocg32_iter1: run_20261115_141252_p3_seedonly_ocg32_iter1.json | seeds of p1a_agent_ocg32_iter1 | prompt e00c33e05eb8 | KG 0330333acdf1 | 2026-11-15T14:12
- p3_seedonly_ocg32_iter2: run_20261115_143448_p3_seedonly_ocg32_iter2.json | seeds of p1a_agent_ocg32_iter2 | prompt e00c33e05eb8 | KG 0330333acdf1 | 2026-11-15T14:34
- p3_seedonly_ocg32_iter3: run_20261115_145418_p3_seedonly_ocg32_iter3.json | seeds of p1a_agent_ocg32_iter3 | prompt e00c33e05eb8 | KG 0330333acdf1 | 2026-11-15T14:54
