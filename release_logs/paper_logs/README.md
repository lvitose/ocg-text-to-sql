# paper_logs/ — everything the paper reports (September 2026, with two controls of November 2026)

**Common setup.** Runner `scripts/eval/run_paper_campaign.py` of the project repository (each campaign manifest records the
git commit, `code_commit`); benchmark
`config/ocg120_benchmark.yaml` (120 questions; the OCG-14 pool of 49 questions is nested in the OCG-24 pool of 90 and the
OCG-32 pool of 120); three nested schema tiers OCG-14 / OCG-24 / OCG-32; comparator rule set v1.1 (§5 of the paper). Two
systems: the **agent** (graph-RAG seed v3 built by the Gemini decomposer + 18 graph-backed tools, then the post-check loop)
and the **information-complete full-schema baseline** (one call with the full schema dump, then the same post-check loop);
Part 2 adds the **no-seed ablation** (the agent without the retrieval seed). Every LLM call's prompt and output tokens are
recorded per question (`tokens_split`); the agent's decomposer call is recorded separately.

## main_experiment/ — paper §5–§6 (Tables 4–9, Figures 6, 8–13)

Model: Gemini 2.5 Flash for the decomposer, the agent loop and the baseline. Run on 14 September 2026 in a single window.

| Track | Run labels | Tiers × iterations | Question pools | Evaluations |
|---|---|---|---|---|
| Part 1A — headline accuracy | `p1a_agent_ocg{14,24,32}_iter{1,2,3}`, `p1a_bfull_ocg{14,24,32}_iter{1,2,3}` (18 runs) | 3 × 3, both systems | 49 / 90 / 120 | 1 554 |
| Part 1C — scaling control | `p1c_agent_ocg{24,32}_sch14_iter{1,2,3}`, `p1c_bfull_ocg{24,32}_sch14_iter{1,2,3}` (12 runs) | 2 × 3, both systems | the 49 OCG-14 questions on the larger tiers (OCG-14 leg = Part 1A OCG-14) | 588 |
| Part 2 — no-seed ablation | `p2_noseed_ocg{14,24,32}_iter{1,2,3}` (9 runs) | 3 × 3, agent without seed | 49 / 90 / 120 | 777 |

Subfolders: `runs/` (39 logs, file names `run_<timestamp>_<label>.json`), `baseline_prompts/` (the archived full-schema prompt of
every baseline run, 15 files + `SHA256SUMS`), `knowledge_graph/` (`knowledge_graph_14.json`, `knowledge_graph_24.json`, `knowledge_graph_32.json`, `knowledge_graph_build_meta.json`),
`campaign_manifests/` (6 runner manifests: parts, tiers, iterations, workers, commit), `aggregation/`
(`aggregate_p_2026-09-14_final.json`, `aggregate_p_2026-09-14_final.md`, `paper_numbers_v4.json`, `paper_numbers_v4.py`, `seed_nodes_per_question.json`, `seed_nodes_per_question.py`, `seed_recall_v4.json`, `seed_recall_v4.py`, `seed_tokens_v4.json`) and `failure_audit/` (491 files: the five-vote panel prompt, per-failure inputs,
raw answers and votes, the human adjudication and the final taxonomy behind Table 9 and Figure 13). Details and per-file
descriptions in `main_experiment/README.md`.

## controls/ — paper §6.2 (two rows of Table 8, two points of Figure 12)

Two supplementary controls, run after the campaign on its model (Gemini 2.5 Flash) only, on the full answerable pools of the
three tiers in three iterations. They are not among the three tracks above and were not repeated in `cross_family/`.

| Control | Run labels | Run on | Evaluations |
|---|---|---|---|
| Seed without tools | `p3_seedonly_ocg{14,24,32}_iter{1,2,3}` (9 runs): the seeds of the Part 1A agent runs, no tools | 15 November 2026 | 777 |
| Full schema with tools | `p4_fullschematools_ocg{14,24,32}_iter{1,2,3}` (9 runs): the agent with the schema part of the baseline prompt in place of the seed | 17 November 2026 | 777 |

Subfolders: `seed_only/` and `full_schema_tools/` (each with `runs/`, 9 logs, and `prompts/`, the archived prompts with
`SHA256SUMS`), `campaign_manifests/` (2) and `aggregation/` (`seed_only_report.py`, `full_schema_tools_report.py` and their
outputs). Details in `controls/README.md`.

## cross_family/ — paper §8 (Table 10, Figure 14)

Same 49 OCG-14 questions on the three tiers, same information-complete dump, byte-identical baseline prompts (hashes equal
to the Gemini prompts'), same seed construction (Gemini decomposer over the same knowledge graph) and tools, same post-check
loop; only the model behind the agent loop and the baseline changes. Run on 16 and 28 September (gpt-5-mini) and
29 September 2026 (Claude Sonnet 5.5); Gemini 2.5 Pro, a second model of the pipeline's own family, was added on 5 October 2026.

| Family (model id) | System | Run labels | Iterations |
|---|---|---|---|
| gpt-5-mini (`gpt-5-mini`) | agent | `xval2_openai_p1a_agent_ocg14_iter{1,2,3}`, `xval2_openai_p1c_agent_ocg{24,32}_sch14_iter{1,2,3}` (9) | 3 |
| gpt-5-mini | baseline | `xval2_openai_p1a_bfull_ocg14_iter1`, `xval2_openai_p1c_bfull_ocg{24,32}_sch14_iter1` (3) | 1 |
| Claude Sonnet 5.5 (`claude-sonnet-5-5`) | agent | `xval2_claude_p1a_agent_ocg14_iter1`, `xval2_claude_p1c_agent_ocg{24,32}_sch14_iter1` (3) | 1 |
| Claude Sonnet 5.5 | baseline | `xval2_claude_p1a_bfull_ocg14_iter1`, `xval2_claude_p1c_bfull_ocg{24,32}_sch14_iter1` (3) | 1 |
| Gemini 2.5 Pro (`gemini-2.5-pro`) | agent | `xval2_gemini25pro_p1a_agent_ocg14_iter1`, `xval2_gemini25pro_p1c_agent_ocg{24,32}_sch14_iter1` (3) | 1 |
| Gemini 2.5 Pro | baseline | `xval2_gemini25pro_p1a_bfull_ocg14_iter1`, `xval2_gemini25pro_p1c_bfull_ocg{24,32}_sch14_iter1` (3) | 1 |

Subfolders: `runs/` (24 logs), `baseline_prompts/` (9 + `SHA256SUMS`), `campaign_manifests/` (11), `aggregation/`
(`aggregate_xval2.py` and its output `xval2_numbers.json`, the source of Table 10 and Figure 14; the Gemini reference row is
computed from `../main_experiment/runs/`), `failed_attempts/` (the three interrupted attempts of the Claude OCG-32 baseline
run and the runner's stdout). Details in `cross_family/README.md`.

## Execution policy

The first execution of every run is the one reported. The single exception is documented in `cross_family/README.md`: the
Claude OCG-32 baseline run was interrupted by an exhausted API account balance after 15 questions, the runner's two automatic
re-attempts were refused from the first request, and the run was executed again from scratch once the balance was restored;
the interrupted files are kept in `failed_attempts/` and are not aggregated. One-question smoke tests preceded each
external-family campaign and are not included. In `controls/`, the first attempt of one run was stopped by the operator
before it wrote a run file and the run was executed again from the start (`controls/README.md`).

## Reproducing the numbers

- Tables 4–9 and Figures 6, 8–13: the scripts in `main_experiment/aggregation/` over `main_experiment/runs/` (and the failure
  audit in `main_experiment/failure_audit/` for Table 9 and Figure 13).
- The two control rows of Table 8, the two control points of Figure 12 and the two closing paragraphs of §6.2:
  `controls/aggregation/seed_only_report.py` and `controls/aggregation/full_schema_tools_report.py` over `controls/` and
  `main_experiment/` (their defaults when run from that folder).
- Table 10 and Figure 14: `cross_family/aggregation/aggregate_xval2.py` over `cross_family/runs/` and `main_experiment/runs/`
  (its defaults when run from that folder).
