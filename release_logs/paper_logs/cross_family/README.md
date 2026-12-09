# cross_family/ — cross-family replication (paper §8, Table 10, Figure 14)

gpt-5-mini (OpenAI) and Claude Sonnet 5.5 (Anthropic), each for both systems, under the protocol of §5: the 49 OCG-14 questions on
tiers 14 / 24 / 32, the information-complete baseline dump, byte-identical baseline prompts, the same seed construction and tools,
the same post-check loop. Runs made on 16, 28 and 29 September 2026 with
`scripts/eval/run_paper_campaign.py --family openai|claude --model ...` (adapters `baselines/openai/agent.py`,
`baselines/claude/agent.py`). Gemini 2.5 Pro, a second model of the pipeline's own (Gemini) family, was run the same way on
5 October 2026 with `--family gemini --model gemini-2.5-pro` (the native Gemini path of `eval_exec.py`; the decomposer stays
Gemini 2.5 Flash, as for every other model).

| Files | Family | System | Iterations |
|---|---|---|---|
| `run_*_xval2_openai_p1a_agent_ocg14_iter{1,2,3}.json`, `run_*_xval2_openai_p1c_agent_ocg{24,32}_sch14_iter{1,2,3}.json` (9) | gpt-5-mini | agent (graph-RAG seed + 18 tools) | 3 |
| `run_*_xval2_openai_p1a_bfull_ocg14_iter1.json`, `run_*_xval2_openai_p1c_bfull_ocg{24,32}_sch14_iter1.json` (3) | gpt-5-mini | information-complete full-schema baseline | 1 |
| `run_*_xval2_claude_p1a_agent_ocg14_iter1.json`, `run_*_xval2_claude_p1c_agent_ocg{24,32}_sch14_iter1.json` (3) | Claude Sonnet 5.5 | agent | 1 |
| `run_*_xval2_claude_p1a_bfull_ocg14_iter1.json`, `run_*_xval2_claude_p1c_bfull_ocg{24,32}_sch14_iter1.json` (3) | Claude Sonnet 5.5 | baseline | 1 |
| `run_*_xval2_gemini25pro_p1a_agent_ocg14_iter1.json`, `run_*_xval2_gemini25pro_p1c_agent_ocg{24,32}_sch14_iter1.json` (3) | Gemini 2.5 Pro | agent | 1 |
| `run_*_xval2_gemini25pro_p1a_bfull_ocg14_iter1.json`, `run_*_xval2_gemini25pro_p1c_bfull_ocg{24,32}_sch14_iter1.json` (3) | Gemini 2.5 Pro | baseline | 1 |

The seed is built per run by the same Gemini decomposer over the same knowledge graph as in the Gemini runs (the decomposer
samples, so the seed text varies from run to run exactly as it does between Gemini iterations; its call is recorded under
`tokens_split.decomposer` with `provider: gemini`). Agent tokens in the paper are the agent loop alone (`tokens_split.total`,
without the decomposer call) for every family; `tokens_split` carries prompt / output / total / calls per system.

`baseline_prompts/` holds the archived full-schema prompt per baseline run with SHA-256 hashes; the hash of every prompt equals
the hash of the corresponding Gemini prompt in `../main_experiment/baseline_prompts/` (byte-identical across all four
models). `campaign_manifests/` holds the runner manifests; `aggregation/aggregate_xval2.py`, run without arguments, produces `xval2_numbers.json`
(Table 10: tokens per tier, growth factors, EX, break-even from straight-line fits) from these logs and the September Gemini
logs in `../main_experiment/runs/`.

**Interrupted attempts.** The Claude OCG-32 baseline run was interrupted by an exhausted API account balance: the first attempt
produced model output for 15 of the 49 questions before every remaining request was refused, and the runner's two automatic
re-attempts were refused from the first request. The three interrupted files and the runner's stdout (with the path of the
local checkout shortened to `<repo>`) are kept in `failed_attempts/` and are not aggregated; the reported `run_20260929_122141_xval2_claude_p1c_bfull_ocg32_sch14_iter1.json` is
the first complete execution of that run, started after the balance was restored. No other run in this folder was re-executed.

The July 2026 replication in `../../legacy_logs/cross_family_2026_07/` (gpt-5-mini and Claude Sonnet 5 against the earlier, information-poorer
baseline dump) is kept for the record and is not used in the paper.
