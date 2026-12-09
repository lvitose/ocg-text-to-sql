# OCG-120: a Text-to-SQL benchmark with a semantic layer

OCG-120 is a benchmark of 120 business questions with gold SQL over one synthetic e-commerce warehouse. It ships with
the semantic layer that such a warehouse has in practice: documented tables and columns, join relationships with
cardinality and meaning, and named business metrics with their formulas. The same warehouse comes in three nested
schema tiers, so the same questions can be asked while the schema grows.

| Tier | Tables | Columns | Metrics | Questions answerable |
|---|---|---|---|---|
| OCG-14 | 14 | 252 | 13 | 49 |
| OCG-24 | 24 | 366 | 19 | 90 |
| OCG-32 | 32 | 556 | 23 | 120 |

The tiers are nested: every table of OCG-14 is in OCG-24 and OCG-32, and the 49 questions of OCG-14 are among the 90 and
the 120.

The benchmark was introduced in

> L. Vitošević, P. Milošević, A. Vukićević, R. Nikolić, D. Ćulibrk. *Agentic Schema Linking with Graph-RAG: A
> Cost-Efficient Approach to Text-to-SQL.* Preprint, https://doi.org/10.21203/rs.3.rs-11888405/v1.

This repository holds the benchmark, the code of that paper and its run logs. The first part of this page is for using
the benchmark with your own system, the second for reproducing the paper.

## Part 1. Use the benchmark

### What is in it

| Path | Content |
|---|---|
| `config/ocg120_benchmark.yaml` | The 120 questions. Each has an `id`, the `question`, `expected_sql` (one or more gold variants), a `difficulty` (19 easy, 56 hard, 45 very hard), `min_schema_size` (the smallest tier that holds every table the gold SQL needs) and `ordered` (whether the question prescribes a row order). |
| `database/` | The database: 32 tables as CSV files, 214 890 rows, with `SHA256SUMS`. |
| `config/table_descriptions.yaml` | Descriptions of every table and column. |
| `config/relationships.yaml` | Join relationships with cardinality, join condition and a semantic label. |
| `config/metrics.yaml` | The named business metrics with their formulas and filters. |
| `rag/constants.py` | `SCHEMA_TABLES` and `SCHEMA_METRICS`: which tables and metrics belong to each tier. |
| `rag/comparison.py` | The comparator that decides whether an answer is correct. |

Questions are written in business language, without table or column names. Four annotators wrote 30 questions each and
every question was reviewed by another annotator; `annotation_tool/questions/` and `annotation_tool/reviews/` hold the
questions with authorship and the review decisions.

### Three steps

```bash
pip install duckdb pyyaml

# 1. Load the database (optional: DuckDB also reads the CSV files directly)
python scripts/benchmark/load_database.py --schema-size 32 --out ocg32.duckdb

# 2. Run your system on the questions of config/ocg120_benchmark.yaml and save its answers
#    as {"luka.001": "SELECT ...", "luka.002": "SELECT ...", ...} in my_answers.json

# 3. Score them
python scripts/benchmark/evaluate.py --predictions my_answers.json --schema-size 32
```

`--schema-size 14`, `24` or `32` loads the tables of that tier and scores the questions answerable on it. The script
prints execution accuracy overall and by difficulty, and `--out report.json` writes the verdict for every question.
`--predictions gold` scores the gold SQL itself, as a check of the setup.

The documentation to give to a model is in the three YAML files above. For a tier, keep the tables listed in
`SCHEMA_TABLES` and the metrics listed in `SCHEMA_METRICS`. A ready-made single text per tier, with every description,
value list, join and metric, is the schema part of the archived baseline prompts in
`release_logs/paper_logs/main_experiment/baseline_prompts/`.

### How an answer is scored

The answer is executed on DuckDB and its result is compared with the result of each gold variant. A match with any
variant is a pass. The comparator allows a 1 % numeric tolerance, treats the percentage and the ratio form of the same
value as equal, ignores column names and column order, accepts additional columns, checks row order only for questions marked
`ordered`, and requires the same number of rows.

Three ordered questions (`luka.002`, `marko.011`, `marko.015`) have ties in the sort or grouping key, so the order of
the tied rows is not fixed and a correct answer can fail on them. The failure audit of the paper labels these cases as
semantically equivalent.

## Part 2. Reproduce the paper

There are two ways:

1. **Recompute every number from the released run logs.** No API key, a few minutes.
2. **Re-run the experiments.** Needs an API key for the model under test.

The data record of the paper (database, run logs, knowledge graphs, failure audit) is also archived at Zenodo,
https://doi.org/10.5281/zenodo.24336973.

### Main result

Two systems answer the same questions with the same model: an **agent** that starts from a short retrieved seed and
explores a knowledge graph with tools, and a **baseline** that receives the complete schema in one prompt (paper §6.1,
three iterations, Gemini 2.5 Flash):

| Tier | Questions | Agent EX (%) | Baseline EX (%) | Agent tokens / question | Baseline tokens / question |
|---|---|---|---|---|---|
| OCG-14 | 49 | 88.4 ± 1.2 | 95.2 ± 2.4 | 25.5 k | 33.3 k |
| OCG-24 | 90 | 87.4 ± 1.7 | 84.1 ± 2.6 | 23.5 k | 49.7 k |
| OCG-32 | 120 | 85.6 ± 2.4 | 85.3 ± 0.5 | 25.0 k | 67.3 k |

EX is execution accuracy, mean ± sample standard deviation over the three iterations. Tokens per question include every
LLM call.

### Install

```bash
pip install -r requirements.txt
```

Python 3.10 or newer. The runs of the paper used Python 3.14 with DuckDB 1.5, pandas 3.0 and sentence-transformers 5.4.
Optional: `pip install openai anthropic` for the runs with other model families, `pip install sqlglot` for the
seed-recall script.

### 1. Recompute the numbers from the released logs

No API key is needed. Each script reads the run logs next to it and prints the figures of the paper.

```bash
# Main experiment, scaling control, no-seed ablation (paper §6, Tables 4 and 6-8)
cd release_logs/paper_logs/main_experiment/aggregation
python paper_numbers_v4.py /tmp/paper_numbers.json

# Two supplementary controls: seed without tools, full schema with tools (paper §6.2)
cd ../../controls/aggregation
python seed_only_report.py --out /tmp/seed_only_report.md
python full_schema_tools_report.py --out /tmp/full_schema_tools_report.md

# Replication with other models (paper §8, Table 10, Figure 14)
cd ../../cross_family/aggregation
python aggregate_xval2.py --out /tmp/xval2_numbers.json
```

The output of each script is also stored next to it (`paper_numbers_v4.json`, `seed_only_report.json`,
`full_schema_tools_report.json`, `xval2_numbers.json`), so a fresh run can be compared with the archived one.

| Paper | Logs | Script |
|---|---|---|
| §6.1 main experiment and scaling control, §6.2 no-seed ablation | `release_logs/paper_logs/main_experiment/runs/` (39 logs) | `main_experiment/aggregation/paper_numbers_v4.py` |
| §6.2 seed without tools | `release_logs/paper_logs/controls/seed_only/runs/` (9 logs) | `controls/aggregation/seed_only_report.py` |
| §6.2 full schema with tools | `release_logs/paper_logs/controls/full_schema_tools/runs/` (9 logs) | `controls/aggregation/full_schema_tools_report.py` |
| §6.3 failure taxonomy | `release_logs/paper_logs/main_experiment/failure_audit/` | `scripts/eval/taxonomy_v4.py` |
| §8 other models | `release_logs/paper_logs/cross_family/runs/` (24 logs) | `cross_family/aggregation/aggregate_xval2.py` |

[`release_logs/paper_logs/README.md`](release_logs/paper_logs/README.md) maps every table and figure to its files.

### 2. Re-run the experiments

#### 2.1 API key

```bash
cp .env.example .env          # set GEMINI_API_KEY in .env
set -a; source .env; set +a   # the code reads the key from the environment
```

`OPENAI_API_KEY` and `ANTHROPIC_API_KEY` are needed only for the runs with other model families (§2.5).

#### 2.2 Dataset directory

The runner works on a dataset directory that holds a copy of `config/` and the database in `output/`.

```bash
DS=~/ocg-dataset
mkdir -p $DS/output/runs && cp -r config $DS/config
```

**Database of the paper (recommended).** Copy the 32 CSV files of `database/` into the dataset directory. The gold
results in the released logs come from this instance.

```bash
cp database/*.csv $DS/output/
```

**A new database.** The generators write a new instance with the same schema and statistically similar content.
Identifiers are drawn at random and some dates depend on the day of generation, so the rows differ from the instance of
the paper.

```bash
python generate.py --output $DS/output
python generate_extensions.py --output $DS/output
```

#### 2.3 Knowledge graphs

```bash
for s in 14 24 32; do OCG_DATASET_DIR=$DS python build_knowledge_graph.py --size $s --categorical-top-n 5; done
```

No LLM takes part in the build. `--categorical-top-n 5` is the setting of the graphs used in the paper; those graphs are in
`release_logs/paper_logs/main_experiment/knowledge_graph/`.

#### 2.4 Main campaign and controls

```bash
# Main campaign (paper §5-§6): 39 runs = main experiment and scaling control for both systems, plus the no-seed ablation
python scripts/eval/run_paper_campaign.py --dataset $DS --name paper_rerun --iters 3 --workers 4 --systems agent,bfull

# Control: seed without tools (paper §6.2). Replays the seeds of the agent runs above, so run it after them.
python scripts/eval/run_paper_campaign.py --dataset $DS --name seedonly --parts 3 --iters 3 --workers 4

# Control: full schema with tools (paper §6.2)
python scripts/eval/run_paper_campaign.py --dataset $DS --name fst --parts 4 --iters 3 --workers 4
```

The runner starts one `eval_exec.py` process per run, skips runs that are already complete and writes a manifest and a
log to `$DS/output/`. Run logs go to `$DS/output/runs/`, `runs_seedonly/` and `runs_fullschematools/`. `--dry-run` prints
every command without calling a model, and `--smoke 5` runs the first five questions only.

#### 2.5 Other models (paper §8)

The 49 questions of OCG-14 on the three tiers, for both systems:

```bash
python scripts/eval/run_paper_campaign.py --dataset $DS --name xval_1a --family openai --model gpt-5-mini \
    --parts 1a --tiers 14 --systems agent,bfull --iters 1
python scripts/eval/run_paper_campaign.py --dataset $DS --name xval_1c --family openai --model gpt-5-mini \
    --parts 1c --tiers 24,32 --systems agent,bfull --iters 1
```

Likewise with `--family claude --model claude-sonnet-5-5` and `--family gemini --model gemini-2.5-pro`. The manifests of
the reported runs are in the `campaign_manifests/` folders of `release_logs/paper_logs/` and record every invocation.

#### 2.6 Aggregate a re-run

```bash
OCG_DATASET_DIR=$DS python scripts/eval/aggregate_paper_campaign.py --dataset $DS --prefix p
```

#### 2.7 What to expect

The models sample, so a re-run does not return the published numbers digit for digit, even on the database of the
paper. The released logs are the record of the runs the paper reports. The strict exact-value re-score of Table 5
(`scripts/eval/aggregate_paper_campaign.py`) executes every SQL again and returns the published figures only on the
database of the paper.

#### A single run

```bash
python eval_exec.py --questions-file config/ocg120_benchmark.yaml --schema-size 32 --agent-only --label agent32
python eval_exec.py --questions-file config/ocg120_benchmark.yaml --schema-size 32 --baseline-only \
    --baseline-info full --baseline-values-cap 5 --baseline-values-complete-below 51 --label baseline32
```

`--question luka.001,filip.005` selects questions and `python eval_exec.py --help` lists every flag. Without
`--baseline-info full` the baseline receives a shorter schema dump than the one evaluated in the paper.

## Code version

This repository is a snapshot of the development repository of the paper. The main campaign ran at its commit
`3193475`, which the campaign manifests record; the snapshot adds the two supplementary controls, the aggregation
scripts, the run logs and the benchmark scripts. Every run log records the SHA-256 hash of the knowledge graph it used.

## Repository layout

```
├── config/                     # semantic layer, the OCG-120 questions, prompt texts
├── database/                   # the database of the paper, 32 CSV files
├── generators/                 # synthetic data generators, one module per domain
├── rag/                        # knowledge-graph tools, retrieval, seed, comparator
├── baselines/                  # adapters for other model families
├── scripts/benchmark/          # load the database, score a set of answers
├── scripts/eval/               # campaign runner, aggregation, failure audit
├── annotation_tool/            # the tool, the 120 questions with authorship, the reviews
├── release_logs/               # run logs, aggregation scripts, failure audit
├── docs/                       # OVERVIEW.md: benchmark, pipeline and configuration reference
├── agent.py                    # the agent
├── eval_exec.py                # evaluation harness (agent and baseline)
├── generate.py                 # data generation, 14 core tables
├── generate_extensions.py      # data generation, 18 further tables
└── build_knowledge_graph.py    # semantic layer + data → knowledge graph
```

[`docs/OVERVIEW.md`](docs/OVERVIEW.md) describes the benchmark, the database, the pipeline, the agent tools and every
configuration switch.

## Citation

Please cite the paper and the data record; [`CITATION.cff`](CITATION.cff) has the machine-readable form.

```
L. Vitošević, P. Milošević, A. Vukićević, R. Nikolić, D. Ćulibrk. Agentic Schema Linking with Graph-RAG: A
Cost-Efficient Approach to Text-to-SQL. Preprint, 2026. https://doi.org/10.21203/rs.3.rs-11888405/v1
```

## License

MIT, see [`LICENSE`](LICENSE).
