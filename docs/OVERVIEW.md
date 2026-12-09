# Benchmark, pipeline and configuration

Reference material for the repository. The steps to reproduce the paper are in the [README](../README.md).

## The OCG-120 benchmark

| Tier | Tables | Column nodes | Metrics | Graph nodes / edges | Questions answerable |
|---|---|---|---|---|---|
| OCG-14 | 14 | 257 | 13 | 284 / 377 | 49 |
| OCG-24 | 24 | 371 | 19 | 414 / 545 | 90 |
| OCG-32 | 32 | 561 | 23 | 616 / 790 | 120 |

The tiers are nested: every table of OCG-14 is in OCG-24 and OCG-32, and the 49 questions of OCG-14 are part of the 90 and
the 120. Running those 49 questions on all three tiers changes the schema size and nothing else (the scaling control of the
paper).

- **File.** `config/ocg120_benchmark.yaml`. Each question has an `id`, the `question`, `expected_sql` (one or more gold
  variants), a `difficulty` (19 easy, 56 hard, 45 very hard), `min_schema_size` (the smallest tier that holds every table
  the gold SQL needs) and `ordered` (83 questions prescribe a row order, 37 do not).
- **Authoring.** Four annotators wrote 30 questions each and every question was reviewed by another annotator.
  `annotation_tool/questions/all_questions.yaml` holds the same 120 questions with authorship and review metadata,
  `annotation_tool/reviews/` the review decisions, and [`annotation_tool/`](../annotation_tool/README.md) the tool they used.
- **Wording.** Questions are written in business language, without table or column names.
- **Scoring.** Execution match on DuckDB (`rag/comparison.py`): a 1 % numeric tolerance, percentage and ratio forms of the
  same value treated as equal, row order checked only for `ordered` questions, row counts required to match, and a pass
  against any gold variant counting as a pass.

### Database

32 tables in 13 business domains, about 215 000 rows:

| Domain | Tables | Content |
|--------|--------|---------|
| Orders | `g_orders`, `g_order_items`, `g_order_properties` | E-commerce orders with line items and metadata |
| Customers | `g_customer_analytics` | Customer profiles with lifetime aggregates |
| Products | `g_products`, `product_property_optimized`, `product_reviews` | Product catalogue, key-value attributes, reviews |
| Inventory | `inventory_snapshots` | Stock snapshots per SKU and warehouse |
| Suppliers | `suppliers`, `supplier_purchase_orders`, `supplier_purchase_order_items` | Supplier profiles and procurement |
| Shipping | `shipments`, `shipment_events` | Shipments with carrier tracking events |
| Web analytics | `silver_google_events_mock` | GA-style event stream |
| Finance | `payment_transactions`, `currency_exchange_rates`, `gl_entries` | Payments, exchange rates, general ledger |
| Marketing | `marketing_campaigns`, `campaign_daily_spend`, `campaign_attributions` | Campaigns with spend and attribution |
| HR and operations | `employees`, `warehouse_shifts` | Employee records and shift scheduling |
| IT and compliance | `application_incidents`, `data_subject_requests` | Incidents and GDPR requests |
| CRM | `crm_leads`, `crm_opportunities`, `crm_activities`, `crm_quotes`, `crm_contracts`, `crm_pipeline_history` | Sales pipeline |
| Loyalty | `loyalty_members`, `loyalty_transactions` | Points-based loyalty programme |

OCG-14 is the first six domains plus web analytics, OCG-24 adds finance, marketing, HR and operations, and IT and
compliance, OCG-32 adds CRM and loyalty (`SCHEMA_TABLES` in `rag/constants.py`).

The data are synthetic. `generate.py` and `generate_extensions.py` write the tables as CSV files; identifiers are drawn at
random and some dates are placed relative to the day of generation, so each run of the generators produces a new instance
of the database with the same schema and statistically similar content. The experiments of the paper ran on the instance generated
on 28 and 29 April 2026 (214 890 rows); the gold results stored in the run logs come from that instance. It is archived,
with checksums, in the data record of the paper (folder `database/`), next to the run logs.

### Knowledge graph

`build_knowledge_graph.py` reads `config/table_descriptions.yaml`, `config/relationships.yaml`, `config/metrics.yaml` and
the CSV files (for value lists) and writes a typed graph. No LLM takes part in the build.

- **Nodes:** `table`, `column`, `metric` (32, 561 and 23 on OCG-32).
- **Edges:** `HAS_COLUMN` (table → column), `RELATES_TO` (table ↔ table, with cardinality, join type and a semantic label),
  `JOINS_TO` (column → column, the join condition), `CALCULATED_FROM` and `FILTERED_BY` (metric → column).

Relationship labels read as sentences:

```
g_orders --[contains]--> g_order_items
g_orders --[placed_by]--> g_customer_analytics
crm_leads --[converts_to]--> crm_opportunities
marketing_campaigns --[tracks_spend]--> campaign_daily_spend
```

## Pipeline

```
Question (natural language)
      ↓
 [1] Concept decomposition (Gemini 2.5 Flash): the question is split into 2–5 search concepts
      ↓
 [2] Two-stage retrieval per concept: bi-encoder (all-MiniLM-L6-v2) → top 50 candidates,
     cross-encoder (ms-marco-MiniLM-L-6-v2) re-scores them
      ↓
 [3] Seed context (about 2.2–2.5 k tokens): the retained columns and metrics, with value matches
      ↓
 [4] Agent loop (Gemini 2.5 Flash by default): 18 tools over the knowledge graph and the data
      ↓
 [5] Post-check: the candidate SQL is validated against the graph and executed on DuckDB; an error or an
     empty result goes back to the model for a rewrite (at most five checks, same loop for the baseline)
      ↓
 [6] The executed result is compared with the gold result
```


### Agent tools

**Schema exploration**
- `get_table_columns`: columns with types, PK/FK, optional descriptions and popular values
- `find_join_path`: shortest path between two tables with join conditions and cardinality warnings
- `search_schema`: vector search over columns and metrics
- `explore`: the 1-hop neighbourhood of any node (table, column or metric)
- `get_column_details`: detailed statistics for one column
- `list_all_tables`: table inventory with descriptions
- `search_tables_by_topic`: semantic search over table descriptions
- `search_columns_by_value`: which columns contain a given value
- `find_tables_with_column`: all tables that share a column name
- `get_distinct_values`: distinct values from the data (for WHERE filters)
- `get_sample_rows`: sample rows of a table
- `get_metric_definition`: formula and columns of a business metric
- `list_all_metrics`: all defined business metrics
- `suggest_query_plan`: tables, joins and CTEs for a question in one call

**Graph reasoning**
- `semantic_relationship_search`: vector search over typed relationships (edges)
- `k_hop_subgraph`: the k-hop neighbourhood of a table

**Validation and execution**
- `validate_sql`: checks that every table and column reference exists
- `execute_sql`: runs SQL on DuckDB and returns the result

The paper (§4.6) groups the same 18 tools by function: schema discovery (8), joins and relationships (5), values and
samples (3), commitment (2).

## Configuration

| Where | What |
|---|---|
| `.env` | API keys (`GEMINI_API_KEY`; `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` for the adapters) |
| `config/table_descriptions.yaml` | Descriptions of the 32 tables and 561 columns |
| `config/relationships.yaml` | Join relationships with cardinality and semantic labels |
| `config/metrics.yaml` | 23 business metric definitions |
| `config/ocg120_benchmark.yaml` | The OCG-120 questions with gold SQL |
| `config/eval_questions.yaml` | The 132-question development set (not used in the paper) |
| `config/instructions.md`, `config/sql_principles.md`, `config/tips.md` | Text injected into the system prompts |
| `config/runtime.yaml` | Reference list of every tunable default and the environment variable that overrides it |

Defaults, which are also the settings of the paper unless stated otherwise:

| Component | Default | Override |
|---|---|---|
| Seed | v3 | `--seed {v1,v2,v3,v4}`, `--no-seed`, env `SEED_V3_*` |
| Reranker | on (sigmoid-normalised scores) | `--no-reranker`, env `RERANKER_ENABLED`, `RERANKER_NORM` |
| Embeddings | `minilm` (local) | `--embedding {minilm,openai,qwen3}` |
| Tool set | v1 (18 tools) | `--toolset {v1,v2}` |
| Decomposer | Gemini 2.5 Flash, prompt v1 | `MODEL_NAME` in `rag/decomposer.py`, env `DECOMPOSER_VERSION` |
| Agent and baseline model | `gemini-2.5-flash` | `--model`, env `AGENT_MODEL`, `BASELINE_MODEL` |
| Baseline schema dump | `legacy` (the paper uses `full`) | `--baseline-info`, `--baseline-values-cap`, `--baseline-values-complete-below` |
| Schema tier | all 32 tables | `--schema-size {14,24,32}` |

Other switches for component studies: `--annotations` (schema-trap annotations on tables and joins), `--system din-sql` (a
legacy DIN-SQL adapter in `baselines/din_sql/`, not used for any result in the paper), `RERANKER_NORM=minmax`.

## Other entry points

```bash
python agent.py "What is the total revenue by product category?"   # one question
python agent.py --interactive
python dashboard.py          # http://localhost:8050, analytics over the archived runs
python visualize_graph.py    # writes output/knowledge_graph.html
```

## Annotation tool

[`annotation_tool/`](../annotation_tool/README.md) is the Streamlit tool with which the benchmark questions were written and
reviewed: live SQL execution on DuckDB, automatic tier validation and a round-robin reviewer assignment.

```bash
cd annotation_tool
./setup.sh
.venv/bin/streamlit run app/My_Profile.py   # http://localhost:8501
```

## Extending the benchmark

- **Questions:** add entries in the format of `config/ocg120_benchmark.yaml`; write them in business language and execute
  the gold SQL on DuckDB first.
- **Tables:** add a generator in `generators/`, describe the table in `config/table_descriptions.yaml`, its joins in
  `config/relationships.yaml`, and rebuild the knowledge graph.
- **Metrics:** add them to `config/metrics.yaml` and rebuild the knowledge graph.
