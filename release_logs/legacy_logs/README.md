# legacy_logs/ — the first campaign (May–July 2026), superseded

Kept for the record. No number in the paper comes from these files: the baseline dump used here lacked the column types, join
semantics and metric definitions the seed carried (paper §5), so every arm was re-run in September 2026 with the corrected
dump (`../paper_logs/`). The comparator, the knowledge-graph build and the token accounting also differ from the September
campaign, so these logs are not comparable with the reported ones.

## main_experiment_2026_05/ — 24 run logs

| Files | Track | Tiers × iters | Systems |
|---|---|---|---|
| `run_*_main_p1a_ocg{14,24,32}_v3_iter{1,2,3}.json` (9) | Part 1A — headline accuracy, full answerable pools (49/90/120 q) | 3 × 3 | agent + baseline (one file per run holds both) |
| `run_*_main_p1c_ocg{24,32}_sch14_v3_iter{1,2,3}.json` (6) | Part 1C — scaling control, the 49 OCG-14 questions on larger tiers | 2 × 3 | agent + baseline |
| `run_*_main_p2_ocg{14,24,32}_noseed_iter{1,2,3}.json` (9) | Part 2 — no-seed ablation | 3 × 3 | agent only |

`failure_root_cause_categories.yaml` — the post-panel classification of the 225 Part 1A failures of this campaign (two human
reviewers + five-vote LLM panel). The paper's Table 9 and Figure 13 come from the September audit instead.

## cross_family_2026_07/ — 10 run logs

Same 49 questions and three tiers as Part 1C, one iteration per external family, against the earlier baseline dump.

| Files | Family | Systems |
|---|---|---|
| `run_*_xval_openai_p1c_sch{14,24,32}.json` (3) | gpt-5-mini (OpenAI) | agent + baseline |
| `run_*_xval_sonnet5_p1c_sch{14,24,32}.json` (3) | Claude Sonnet 5 (Anthropic) | agent |
| `run_*_xval_sonnet5_base_sch{14,24,32}.json` (3) | Claude Sonnet 5 (Anthropic) | baseline |
| `run_*_xval_sonnet5_agent_patch32.json` (1) | Claude Sonnet 5 | agent re-run of 7 OCG-32 questions whose first attempt hit an API billing outage |
