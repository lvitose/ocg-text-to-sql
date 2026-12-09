# main_experiment/ — the September 2026 campaign (paper §5–§6, Tables 4–9, Figures 6, 8–13)

All numbers in §6 of the paper come from these files. The runs were made with the code of the project repository; the
runner is `scripts/eval/run_paper_campaign.py`, and each campaign manifest records the git commit that was checked out
(`code_commit`). The benchmark the runner reads is `config/ocg120_benchmark.yaml` (the same 120 questions and gold SQL as
`annotation_tool/questions/all_questions.yaml` of the repository, which additionally carries authorship and review
metadata).

## runs/ — 39 run logs (2 919 question evaluations)

| Files | Track | Tiers × iters | Systems |
|---|---|---|---|
| `run_*_p1a_agent_ocg{14,24,32}_iter{1,2,3}.json`, `run_*_p1a_bfull_ocg{14,24,32}_iter{1,2,3}.json` (18) | Part 1A — headline accuracy, full answerable pools (49 / 90 / 120 questions) | 3 × 3 | agent + information-complete full-schema baseline |
| `run_*_p1c_agent_ocg{24,32}_sch14_iter{1,2,3}.json`, `run_*_p1c_bfull_ocg{24,32}_sch14_iter{1,2,3}.json` (12) | Part 1C — scaling control, the 49 OCG-14 questions re-run on the larger tiers | 2 × 3 | agent + baseline |
| `run_*_p2_noseed_ocg{14,24,32}_iter{1,2,3}.json` (9) | Part 2 — no-seed ablation | 3 × 3 | agent without the retrieval seed |

Each JSON holds, per question: the question, gold SQL variants and their executed results, the system's SQL and
executed result, the comparator verdict and detail, the token split of every LLM call (prompt / output, decomposer call
separately for the agent), the retry log of the harness post-check and, for the agent, the complete seed context and
tool-call transcript. The first execution of every run is reported; no run was re-executed to obtain the published numbers.

## baseline_prompts/ — the full-schema baseline prompt per run, with SHA-256 hashes

One archived prompt per baseline run (identical across iterations of a tier); `SHA256SUMS` lists the hashes quoted in §5.

## knowledge_graph/ — the three tier graphs used by both systems

`knowledge_graph_{14,24,32}.json` and `knowledge_graph_build_meta.json` (builder commit, build time, SHA-256, popular-value policy).

## campaign_manifests/ — runner manifests (model, temperature, seeds, dataset directory, git commit) for the reported campaigns

## aggregation/ — from run logs to paper numbers

**Comparator rule set.** The run logs carry the verdict of the comparator in force at run time (rule set v1, which also
accepted an unordered result containing every gold row plus additional rows). The paper applies rule set v1.1, in which row
counts must match; `paper_numbers_v4.py` applies it at aggregation (`passed()`), and `rag/comparison.py` now defaults to it
(`allow_superset_rows=False`). The two rule sets differ on exactly one of the 2 919 evaluations
(`p2_noseed_ocg32_iter3`, question marko.030, a no-seed run); no agent or baseline verdict changes. `paper_numbers_v4.json`
records the affected evaluation under `superset_rows_excluded`, the seed-effect summary of §6.2 under `seed_effect_extras` (simultaneous intervals, error reduction, iteration ranges, pooled estimate), the paired percentile-bootstrap intervals of the accuracy
differences under `ci_p1a` and `ci_seed_vs_noseed` (10 000 resamples over questions, seed 1), and majority-vote accuracies
per cell under `ex_majority`.

Files (every output in this folder covers the 39 runs in `runs/` and nothing else):

- `paper_numbers_v4.py` reads `../runs/` and `config/ocg120_benchmark.yaml` and writes `paper_numbers_v4.json`: per-cell EX
  and σ, token means, McNemar b/c/p with Holm, per-difficulty / per-author / per-min-schema splits, growth factors.
  `python paper_numbers_v4.py out.json` reproduces the shipped file.
- `aggregate_p_2026-09-14_final.json` and `.md`: the output of `scripts/eval/aggregate_paper_campaign.py` for these runs
  (execution of 14 September 2026) and the source of the strict exact-value figures of Table 5. The re-score executes every
  gold and system SQL again, so it returns these figures only on the database instance the campaign ran on (the CSV files
  in `database/` of the data record), not on a newly generated one:
  `OCG_DATASET_DIR=<dataset> python scripts/eval/aggregate_paper_campaign.py --dataset <dataset> --runs release_logs/paper_logs/main_experiment/runs --prefix p`,
  where `<dataset>` holds the repository's `config/` and those CSV files in `output/`.
  One question is not repeatable under the strict criterion: the gold query of marko.015 splits tied values into quartiles,
  so its result depends on the order in which the engine returns the ties. Across re-executions on the campaign instance
  the strict OCG-32 means of Part 1A range from 78.3 to 78.9 (agent) and from 68.6 to 69.2 (baseline); every other figure
  in the file is the same in each re-execution.
- `seed_recall_v4.py` and `seed_recall_v4.json`: table-qualified seed recall of the gold columns (§6.3). The script reads
  the run logs from `../runs/`, the graphs from `../knowledge_graph/` (checked against the hash in each log) and the table
  headers from the CSV files (`database/` of the data record; elsewhere the `output/` folder of the dataset directory given
  with `OCG_DATASET_DIR`): `python seed_recall_v4.py --out <dir>` (needs `sqlglot`).
- `seed_tokens_v4.json`: sizes of the seed (per tier, for one iteration and for all three) and of the three baseline
  prompts, measured with the provider tokenizer.
- `seed_nodes_per_question.py` and `seed_nodes_per_question.json`: the number of columns and metrics that pass the
  retrieval threshold per question (§4.3), counted in the seeds of the nine Part 1A agent logs:
  `python seed_nodes_per_question.py` reproduces the shipped file (added in version 1.1.0 of the data record).

## failure_audit/ — the §6.3 taxonomy of all 206 Part 1A failures

`failures_sep2026_review.yaml` (the 206 failures with question, gold and system SQL, comparator detail, seed coverage and
tool calls), `panel_prompt.md` (the instruction given to each of the five independent Claude Opus 5 sessions,
provider-default decoding, 14 September 2026), `panel_batches/` (the 14 batches of inputs), `panel_rounds/` (the raw
answers of the five rounds), `panel_votes/` (the five votes per failure; `_aggregate.json` there is the panel-stage summary of
14 September, whose `human` field is a placeholder from that stage and is null throughout), `failures_sep2026_adjudication.yaml`
(the 38 non-unanimous cases with the author's adjudication of 29 September 2026 and the consistency pass of 30 September:
`adjudicated_category` and `adjudication_status` for every case; 22 panel majorities confirmed and 16 revised; the `propagations` section lists the 11 failures that received the adjudicated label of an
identical-result failure of the same question, with the source case and the rule in `meta.propagation_rule`),
`taxonomy_sep2026.yaml/json` (final label per failure with `adjudicated_label` / `propagated_from` where applicable, counts,
agreement histogram, per-question annotation-noise counts). Scripts: `scripts/eval/extract_failures.py`, `failure_panel.py`,
`taxonomy_v4.py` (`--adjudication` applies the adjudications and the propagations).
