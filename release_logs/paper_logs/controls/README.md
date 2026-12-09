# controls/ — two supplementary controls (paper §6.2; two rows of Table 8, two points of Figure 12)

Two configurations that the September campaign did not include. They were run afterwards, in November 2026, on the model of
the campaign (Gemini 2.5 Flash), with the same benchmark, knowledge graphs, comparator and post-check loop, through the
options `--seed-only` and `--full-schema-tools` of `eval_exec.py` (runner `scripts/eval/run_paper_campaign.py --parts 3`
and `--parts 4`). Each control covers the full answerable pools of the three tiers in three iterations: 9 runs and 777
question evaluations, 1 554 in all. The controls were run on this one model only; they are not part of the three tracks of
the campaign and were not repeated in the cross-family replication.

| Control | Run labels | Run on | What differs from the agent |
|---|---|---|---|
| Seed without tools | `p3_seedonly_ocg{14,24,32}_iter{1,2,3}` (9) | 15 November 2026 | No tools are declared. The model answers from the seed that the Part 1A agent run of the same tier and iteration received, replayed from that run's log, so no decomposer call is made (the header field `seed_replay` names the source log and its SHA-256). The system prompt is the agent's without its tool workflow. The post-check loop is unchanged. |
| Full schema with tools | `p4_fullschematools_ocg{14,24,32}_iter{1,2,3}` (9) | 17 November 2026 | The schema part of the baseline prompt of the tier stands in the first message where the seed stands. The 18 tools and the post-check loop are unchanged, and no decomposer call is made. Four sentences of the agent's instructions are reworded so that the schema counts as a source beside the tools; each header lists the four pairs under `full_schema_tools_prompt_edits`. |

## seed_only/ and full_schema_tools/

- `runs/` — 9 run logs each, file names `run_<timestamp>_<label>.json`, in the format of `../main_experiment/runs/`. The
  headers add `arm`, the hash of the system prompt and `served_models`, the model version the API reported for every call
  (`gemini-2.5-flash` in all 978 calls of the first control and all 1 683 of the second).
- `seed_only/prompts/` — the system prompt archived with every run (the same text in all nine) and `SHA256SUMS`.
- `full_schema_tools/prompts/` — per run the system prompt (the same text in all nine) and the context that replaced the
  seed (one text per tier), with `SHA256SUMS`. The context is byte for byte the part of the archived baseline prompt of
  the tier (`../main_experiment/baseline_prompts/`) from the line `# Database Schema` on.

In a seed-only log every question carries the replayed seed under `seed`. In a full-schema-with-tools log that field holds
a marker, because the context is the same for every question of a run and is archived once in `prompts/`.

**Tokens per question.** For the seed-only control the paper counts the LLM calls of the control plus the decomposer call
that built the seed, taken from the paired agent run. For the full-schema-with-tools control it counts the LLM calls of the
control, which makes no decomposer call.

## campaign_manifests/

`campaign_seedonly_manifest.json` and `campaign_fst_manifest.json`, the runner manifests of the two controls. `code_commit`
is the commit that was checked out; the two options were added to `eval_exec.py` and to the runner on top of it, and the
prompts of the campaign's own arms are unchanged by them.

## Execution

The first execution of every run is the one reported, with one exception: the first attempt of
`p4_fullschematools_ocg14_iter3` was stopped by the operator after six questions, before a run file was written, and the run
was executed again from the start. A five-question smoke test preceded each control and is not included. No arm of the
September campaign was re-run in November.

## aggregation/ — from the run logs to the numbers of §6.2

Both scripts need Python 3 with `pyyaml` and read only this record: the logs here, `../main_experiment/runs/`,
`../main_experiment/baseline_prompts/`, `../main_experiment/aggregation/seed_recall_v4.json` and
`config/ocg120_benchmark.yaml`. The pass rule, the token split, the paired percentile bootstrap (10 000 resamples over
questions, seed 1) and the McNemar test on majority votes are those of `paper_numbers_v4.py`.

```bash
python seed_only_report.py            # writes seed_only_report.md and seed_only_report.json
python full_schema_tools_report.py    # writes full_schema_tools_report.md and full_schema_tools_report.json
```

Each command reproduces the two files of the same name shipped in this folder.

- `seed_only_report.py` first checks every seed-only answer against its paired agent run (same seed, same model, same
  graph, no tool call). It then reports, per tier, accuracy per iteration with the mean and sample standard deviation,
  the difference to the agent, the baseline and the no-seed agent with 95 % intervals, tokens and LLM calls per question,
  the 49 OCG-14 questions on the three tiers, accuracy by seed completeness, and what the tools recover on incomplete
  seeds.
- `full_schema_tools_report.py` first checks every run against its paired campaign runs (same questions, model and graph
  as the agent run; context identical to the schema part of the baseline prompt; one system prompt; no decomposer call).
  It then reports the same accuracy, difference and token figures, the tool calls per question and by tool, the 49 OCG-14
  questions on the three tiers, and the questions added at OCG-24 and OCG-32.
