# Released run logs

Two groups:

- **`paper_logs/`** — the September 2026 campaign and the two supplementary controls of November 2026. Every number, table
  and figure in the paper comes from these files.
  - `main_experiment/` — paper §5–§6 (Tables 4–9, Figures 6, 8–13): 39 run logs (2 919 question evaluations), the archived
    baseline prompt per run with SHA-256 hashes, knowledge-graph build records, campaign manifests, the aggregation scripts
    and the full failure audit.
  - `controls/` — paper §6.2 (two rows of Table 8, two points of Figure 12): 18 run logs (1 554 question evaluations) of
    the two supplementary controls, seed without tools and full schema with tools, with their archived prompts, the runner
    manifests and the two report scripts.
  - `cross_family/` — paper §8 (Table 10, Figure 14): 24 run logs (gpt-5-mini, Claude Sonnet 5.5 and Gemini 2.5 Pro under the same protocol),
    baseline prompts with hashes, manifests, the aggregation, and the interrupted attempts of one run.
- **`legacy_logs/`** — the first campaign (May–July 2026), superseded and not used for any number in the paper. As §5 of the
  paper explains, the baseline dump of that campaign lacked the column types, join semantics and metric definitions the seed
  carried, so the baseline had less information than the agent; every arm was re-run in September with the corrected dump.
  - `main_experiment_2026_05/` — 24 run logs and the failure classification of that campaign.
  - `cross_family_2026_07/` — 10 run logs (gpt-5-mini and Claude Sonnet 5).

Each run-log JSON holds, per question: the question, the gold SQL variants and their executed results, the system's SQL and
executed result, the comparator verdict and detail, token counts (with the per-call split in the September and November logs), the retry
log of the harness post-check and, for the agent, the complete seed context and tool-call transcript.
`paper_logs/README.md` is the full map of what was run, with what, and where each artefact lives.
