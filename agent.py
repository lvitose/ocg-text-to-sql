#!/usr/bin/env python3
"""
Text-to-SQL agent powered by Gemini 2.5 Flash with tool use.

Pipeline:
  1. Load project context + tips into system prompt
  2. Run automatic tools (search_schema, match_values) for seed context
  3. Send question + seed to Gemini with all tools available
  4. Agent explores schema via tool calls, then returns SQL

Usage:
    python3 agent.py "What is the total revenue by product category?"
    python3 agent.py --interactive
"""

import json
import os
import sys
import time

import google.generativeai as genai

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rag.embeddings import EmbeddingIndex
from rag.value_index import ValueIndex
from rag.tools import AgentTools


from rag import constants
from rag.constants import AGENT_MODEL, MAX_TOOL_ROUNDS
SEED_VERSION = os.environ.get("SEED_VERSION", "v1")  # "v1" or "v2"


def load_text_file(path: str) -> str:
    with open(path) as f:
        return f.read()


TIPS_VERSION = os.environ.get("TIPS_VERSION", "tips")  # "tips" or "tips_test"


def build_system_prompt() -> str:
    """Agent system prompt = shared blocks + tool-specific workflow.

    Shared with the vanilla baseline: project.md, tips.md, sql_principles.md.
    Agent-only: instructions.md (the tool-using workflow).
    """
    instructions = load_text_file(constants.config_path('instructions.md'))
    project = load_text_file(constants.config_path('project.md'))
    sql_principles = load_text_file(constants.config_path('sql_principles.md'))
    # When ANNOTATIONS_MODE=on, prefer the minimal tips file (universal SQL/DuckDB
    # rules only) — table-specific traps live on the tables themselves and are
    # injected by the seed builder + tool methods.
    annotations_on = os.environ.get("ANNOTATIONS_MODE", "off").lower() == "on"
    tips_file = 'tips_minimal' if annotations_on else TIPS_VERSION
    tips = load_text_file(constants.config_path(f'{tips_file}.md'))

    # Assemble: instructions head (role) + shared blocks + tool workflow.
    # The shared blocks (project, tips, sql_principles) are identical to what
    # the vanilla baseline gets — only the tool-using workflow at the bottom
    # is agent-specific.
    head, _, tail = instructions.partition('## How to work')
    prompt = (f"{head.rstrip()}\n\n"
              f"{project}\n\n"
              f"{tips}\n\n"
              f"{sql_principles}\n\n"
              f"## How to work{tail}")
    # Seed v4 moves the table directory OUT of the per-question seed and into the
    # system prompt (a schema constant). eval_exec writes the directory to a file and
    # points this env var at it when --seed v4 is active; unset = prompt unchanged.
    directory_file = os.environ.get("OCG_TABLE_DIRECTORY_FILE")
    if directory_file and os.path.exists(directory_file):
        prompt += "\n\n## Table directory (all tables; verify columns before use)\n" + load_text_file(directory_file)
    if os.environ.get("TOOLSET", "v1") == "v2":
        # instructions.md names the v1 tools; align the workflow text with the v2 set so
        # the prompt never tells the model to call a tool that no longer exists.
        prompt = (prompt
                  .replace("`validate_sql(sql)`", "`sql(sql, mode=\"validate\")`")
                  .replace("`find_join_path` for every table pair you join",
                           "`join_path` ONCE with every table you join — it returns the "
                           "whole join tree with fan-out warnings"))
    return prompt


def active_tool_declarations():
    """Tool declarations for the active TOOLSET env (v1 = the 18 released tools,
    v2 = the five consolidated tools of rag/tools_v2.py used by the building-agents stack)."""
    if os.environ.get("TOOLSET", "v1") == "v2":
        from rag.tools_v2 import TOOL_DECLARATIONS_V2
        return TOOL_DECLARATIONS_V2
    return TOOL_DECLARATIONS


# Tool declarations for Gemini function calling
TOOL_DECLARATIONS = [
    {
        "name": "get_table_columns",
        "description": "Get columns of a table. By default returns a COMPACT view (name + type + PK/FK only) to save context — set compact=false for full descriptions and popular values. Use 'like' to filter by name pattern or 'only_keys' for just PK/FK columns.",
        "parameters": {
            "type": "object",
            "properties": {
                "table_name": {"type": "string", "description": "Name of the table"},
                "like": {"type": "string", "description": "Filter column names with SQL LIKE pattern. Examples: '%revenue%', 'order_%', '%_id'. Omit to get all columns."},
                "only_keys": {"type": "boolean", "description": "If true, return only primary key and foreign key columns. Useful to quickly see join columns."},
                "compact": {"type": "boolean", "description": "Default TRUE: minimal info (name, type, PK/FK only). Set to FALSE only when you need full descriptions and popular values for every column."}
            },
            "required": ["table_name"]
        }
    },
    {
        "name": "find_join_path",
        "description": "Find the shortest join path between two tables. Returns the chain of tables and exact join conditions.",
        "parameters": {
            "type": "object",
            "properties": {
                "table_a": {"type": "string", "description": "Source table name"},
                "table_b": {"type": "string", "description": "Target table name"}
            },
            "required": ["table_a", "table_b"]
        }
    },
    {
        "name": "get_column_details",
        "description": "Get detailed info about a specific column: type, description, popular values, distinct count, min/max/mean for numeric columns.",
        "parameters": {
            "type": "object",
            "properties": {
                "table_name": {"type": "string", "description": "Table name"},
                "column_name": {"type": "string", "description": "Column name"}
            },
            "required": ["table_name", "column_name"]
        }
    },
    {
        "name": "list_all_tables",
        "description": "List all 14 tables in the database with short descriptions and column counts.",
        "parameters": {"type": "object", "properties": {}}
    },
    {
        "name": "search_schema",
        "description": "Semantic search for columns and/or metrics relevant to a query. Returns results ranked by similarity with a 'type' field ('column' or 'metric'). Can filter by table, key status, minimum score, or node types.",
        "parameters": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "Search query (e.g., 'revenue by brand', 'delivery time', 'return rate')"},
                "top_k": {"type": "integer", "description": "Max results (default 15)"},
                "table": {"type": "string", "description": "Filter to columns from this table only (ignored for metrics)"},
                "only_keys": {"type": "boolean", "description": "If true, return only PK/FK columns (ignored for metrics)"},
                "min_score": {"type": "number", "description": "Minimum similarity score (e.g., 0.4)"},
                "types": {"type": "array", "items": {"type": "string"}, "description": "Node types to include: ['column', 'metric']. Default: both."}
            },
            "required": ["question"]
        }
    },
    {
        "name": "search_tables_by_topic",
        "description": "Semantic search over tables (not columns) to find tables relevant to a topic.",
        "parameters": {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "description": "Topic to search for"}
            },
            "required": ["topic"]
        }
    },
    {
        "name": "get_metric_definition",
        "description": "Get the formula, filters, and columns used by a business metric (e.g., revenue_gross, return_rate, demand_value).",
        "parameters": {
            "type": "object",
            "properties": {
                "metric_name": {"type": "string", "description": "Metric name"}
            },
            "required": ["metric_name"]
        }
    },
    {
        "name": "search_columns_by_value",
        "description": "Find which columns contain a specific value (e.g., 'DHL', 'begin_checkout', 'Electronics'). Searches popular values of all columns.",
        "parameters": {
            "type": "object",
            "properties": {
                "value": {"type": "string", "description": "Value to search for"}
            },
            "required": ["value"]
        }
    },
    {
        "name": "find_tables_with_column",
        "description": "Find all tables that have a column with this name. Useful for understanding which tables share a key (e.g., 'customer_id' exists in g_orders, g_order_items, g_customer_analytics, product_reviews, shipments, silver_google_events_mock).",
        "parameters": {
            "type": "object",
            "properties": {
                "column_name": {"type": "string", "description": "Column name to search for"}
            },
            "required": ["column_name"]
        }
    },
    {
        "name": "get_sample_rows",
        "description": "Get a few sample rows from a table to understand the data format and values.",
        "parameters": {
            "type": "object",
            "properties": {
                "table_name": {"type": "string", "description": "Table name"},
                "limit": {"type": "integer", "description": "Number of rows (default 2, max 10)"}
            },
            "required": ["table_name"]
        }
    },
    {
        "name": "validate_sql",
        "description": "MANDATORY before returning SQL. Validates that all table and column references in a SQL query exist in the schema. Returns errors with suggestions if invalid columns are found.",
        "parameters": {
            "type": "object",
            "properties": {
                "sql": {"type": "string", "description": "The SQL query to validate"}
            },
            "required": ["sql"]
        }
    },
    {
        "name": "execute_sql",
        "description": "Execute a SQL query on DuckDB and return the result. Use this to test your query before returning it — check if the row count and values make sense for the question.",
        "parameters": {
            "type": "object",
            "properties": {
                "sql": {"type": "string", "description": "The SQL query to execute"}
            },
            "required": ["sql"]
        }
    },
    {
        "name": "get_distinct_values",
        "description": "Get all distinct values of a column from the actual data, sorted by frequency. Use this BEFORE writing WHERE filters to see exact values — never guess string values.",
        "parameters": {
            "type": "object",
            "properties": {
                "table_name": {"type": "string", "description": "Table name"},
                "column_name": {"type": "string", "description": "Column name"},
                "limit": {"type": "integer", "description": "Max values to return (default 25, max 100)"}
            },
            "required": ["table_name", "column_name"]
        }
    },
    {
        "name": "explore",
        "description": "Explore a single node in the knowledge graph in ONE call. Pass a table name (e.g. 'g_orders'), a column (e.g. 'g_orders.total_amount'), or a metric name (e.g. 'revenue_gross'). Returns the full 1-hop neighborhood: for a table you get columns + all outgoing/incoming relationships with cardinality warnings + metrics that depend on this table; for a column you get type, popular values, stats, metrics that use it, and all join paths that touch it; for a metric you get the calculation, filters, and columns used. Prefer this over chaining get_table_description + get_foreign_keys + get_table_columns for orientation.",
        "parameters": {
            "type": "object",
            "properties": {
                "entity": {"type": "string", "description": "Table name, column name (table.column), or metric name to explore"}
            },
            "required": ["entity"]
        }
    },
    {
        "name": "suggest_query_plan",
        "description": "Generate a full query plan for a natural language question in one call. Runs schema search + value matching + join-path resolution and returns: candidate tables ranked by relevance, columns per table, join paths with cardinality warnings, relevant metrics, and CTE suggestions for fan-out handling. Use at the start of a complex question (or mid-loop if your initial plan turns out wrong) to get a structured starting point instead of assembling it tool-by-tool.",
        "parameters": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "The natural language question to plan for"},
                "top_k": {"type": "integer", "description": "Max schema hits to consider (default 12)"}
            },
            "required": ["question"]
        }
    },
    {
        "name": "list_all_metrics",
        "description": "List all business metrics defined in the knowledge graph with their short descriptions and calculation formulas. Use this to discover which metrics are precomputed so you don't recompute them from raw columns.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "semantic_relationship_search",
        "description": "Vector search over typed relationships (edges) in the knowledge graph. Use when the question implies a relationship rather than a single column — e.g., 'how do orders connect to payments', 'find joins involving returns', 'shipping path from warehouse'. Returns ranked edges with semantic_label, source/target tables, cardinality, and similarity score.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural language description of the relationship to find"},
                "top_k": {"type": "integer", "description": "Max results (default 10)"},
                "min_score": {"type": "number", "description": "Minimum similarity score (e.g. 0.4)"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "k_hop_subgraph",
        "description": "Extract the k-hop neighborhood around a starting table — all tables reachable within k typed-relationship hops, plus the edges connecting them. Use for multi-hop questions to get the entire relevant subgraph in one call (instead of chaining traverse() calls). Optional edge_labels filters traversal to specific semantic labels (e.g. only 'contains' or 'paid_via').",
        "parameters": {
            "type": "object",
            "properties": {
                "start_table": {"type": "string", "description": "Starting table name"},
                "k": {"type": "integer", "description": "Number of hops (default 2, max 4)"},
                "edge_labels": {"type": "array", "items": {"type": "string"}, "description": "Optional list of semantic labels to constrain traversal (e.g. ['contains', 'paid_via'])"}
            },
            "required": ["start_table"]
        }
    },
]


# ============================================================================
# Graph Agent — separate tool set and prompt
# ============================================================================

GRAPH_TOOL_DECLARATIONS = [
    {
        "name": "explore",
        "description": "Explore a node in the knowledge graph. Pass a table name (e.g. 'g_orders'), column name (e.g. 'g_orders.total_amount'), or metric name (e.g. 'revenue_gross'). Returns the full neighborhood: columns, relationships with cardinality warnings, connected metrics, join paths, popular values. If the entity is not found, returns fuzzy search results.",
        "parameters": {
            "type": "object",
            "properties": {
                "entity": {"type": "string", "description": "Table name, column name (table.column), or metric name to explore"}
            },
            "required": ["entity"]
        }
    },
    {
        "name": "traverse",
        "description": "Navigate the knowledge graph by following semantic relationships between tables. Without 'follow': shows all available connections FROM a table (outgoing and incoming relationships with their semantic labels). With 'follow': traverses that labeled edge and returns the target table's columns, join condition, cardinality warning, and its own onward connections. Use this to walk the graph step-by-step and discover join paths.",
        "parameters": {
            "type": "object",
            "properties": {
                "table": {"type": "string", "description": "Source table name to traverse from"},
                "follow": {"type": "string", "description": "Semantic relationship label to follow (e.g. 'supplies', 'purchased_in', 'shipped_via'). Omit to see all available connections."}
            },
            "required": ["table"]
        }
    },
    {
        "name": "search",
        "description": "Semantic search over the knowledge graph. Finds columns and metrics relevant to a natural language query, ranked by similarity.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural language search query"},
                "top_k": {"type": "integer", "description": "Max results (default 10)"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "validate_sql",
        "description": "Validate a SQL query against the schema. Checks all table/column references exist and tests execution on DuckDB. Returns errors with suggestions.",
        "parameters": {
            "type": "object",
            "properties": {
                "sql": {"type": "string", "description": "The SQL query to validate"}
            },
            "required": ["sql"]
        }
    },
    {
        "name": "execute_sql",
        "description": "Execute SQL on DuckDB and return the result (row count, columns, first 5 rows). Use to verify your query makes sense before returning it.",
        "parameters": {
            "type": "object",
            "properties": {
                "sql": {"type": "string", "description": "The SQL query to execute"}
            },
            "required": ["sql"]
        }
    },
]


from rag.dispatcher import dispatch_tool, dispatch_graph_tool


def build_graph_system_prompt():
    project = load_text_file(constants.config_path('project.md'))

    return f"""You are a DuckDB SQL expert. Write SQL to answer questions about an e-commerce database.

{project}

You have access to a knowledge graph that maps the entire database schema — tables, columns, metrics, and their relationships.

## Your tools

1. **explore(entity)** — Your primary tool. Pass a table name, column name, or metric name to see everything about it: columns, data types, relationships to other tables (with cardinality and fan-out warnings), connected business metrics, and popular values. Start here.

2. **search(query)** — Semantic search when you don't know exact names. Returns relevant columns and metrics ranked by similarity.

3. **validate_sql(sql)** — Check your SQL before returning. Verifies column references and tests on DuckDB.

4. **execute_sql(sql)** — Run your SQL and see the actual result (row count + sample rows). Use to verify the output makes sense.

## How to work

1. Start by exploring the main tables relevant to the question. The explore tool gives you columns, joins (with cardinality warnings), and metrics in one call.
2. If a relationship has a FAN-OUT WARNING, you MUST pre-aggregate in CTEs before joining.
3. When you see a metric (like revenue_gross), explore it to understand its formula and filters.
4. Always validate and optionally execute your SQL before returning.
5. DuckDB syntax: use `date1 - date2` for date diffs. No JULIANDAY or TIMESTAMP_DIFF.
6. Tables are loaded directly — no dataset prefix.

Return ONLY SQL in ```sql ... ``` block."""


from rag.seed import build_seed_context as _build_seed_v1
from rag.seed_v2 import build_seed_context as _build_seed_v2
from rag.seed_v3 import build_seed_context as _build_seed_v3


def build_seed_context(question: str, tools) -> str:
    """Dispatch to the v1, v2, v3 or v4 seed builder based on SEED_VERSION."""
    if SEED_VERSION == "v1":
        return _build_seed_v1(question, tools)
    if SEED_VERSION == "v3":
        return _build_seed_v3(question, tools)
    if SEED_VERSION == "v4":
        # v4 = the building-agents ("v7") seed: qwen3 encoder with natural-sentence docs,
        # no reranker, top-12 ranked columns, names+tags for the top-4 tables, join map.
        from rag.seed_v4 import build_seed_context as _v4
        return _v4(question, tools)
    return _build_seed_v2(question, tools)



# dispatch_tool and dispatch_graph_tool imported from rag.dispatcher above


MAX_RETRIES = 2


def _run_agent_once(question, tools, seed, verbose=True):
    """Single attempt at running the agent. Returns (sql, tool_calls, elapsed)."""
    t0 = time.time()

    system_prompt = build_system_prompt()
    model = genai.GenerativeModel(
        AGENT_MODEL,
        system_instruction=system_prompt,
        tools=[{"function_declarations": TOOL_DECLARATIONS}],
    )

    chat = model.start_chat()
    user_message = f"Question: {question}\n\n{seed}"
    response = chat.send_message(user_message)

    tool_calls_total = 0
    for round_num in range(MAX_TOOL_ROUNDS):
        fn_calls = []
        for part in response.parts:
            if hasattr(part, 'function_call') and part.function_call:
                fn_calls.append(part.function_call)

        if not fn_calls:
            break

        response_parts = []
        for fc in fn_calls:
            tool_calls_total += 1
            args = dict(fc.args) if fc.args else {}
            if verbose:
                args_str = ', '.join(f'{k}="{v}"' for k, v in args.items())
                print(f"  Tool: {fc.name}({args_str})")

            try:
                result = dispatch_tool(fc.name, args, tools)
            except Exception as e:
                result = {"error": f"Tool '{fc.name}' failed: {str(e)}. Check arguments and try again."}

            response_parts.append(
                genai.protos.Part(
                    function_response=genai.protos.FunctionResponse(
                        name=fc.name,
                        response={"result": json.dumps(result, default=str)}
                    )
                )
            )

        try:
            response = chat.send_message(
                genai.protos.Content(parts=response_parts)
            )
        except Exception as e:
            # Malformed function call or API error — tell the model and let it retry
            if verbose:
                print(f"  API error: {e}")
            try:
                response = chat.send_message(
                    f"There was an error processing your tool calls: {str(e)}. "
                    f"Please try again — use the tools to explore the schema and write the SQL query."
                )
            except Exception:
                break

    # Extract final text
    final_text = ''
    for part in response.parts:
        if hasattr(part, 'text') and part.text:
            final_text += part.text

    elapsed = time.time() - t0

    # Extract SQL
    import re
    sql_match = re.search(r'```sql\s*(.*?)\s*```', final_text, re.DOTALL)
    sql = sql_match.group(1).strip() if sql_match else final_text.strip()

    # Force validate_sql if agent didn't call it
    if sql and len(sql) > 10:
        validation = tools.validate_sql(sql)
        if not validation.get("valid", True):
            if verbose:
                print(f"  [auto-validate] Found errors: {validation['errors']}")
            error_msg = json.dumps(validation["errors"], default=str)
            try:
                response = chat.send_message(
                    f"Your SQL has validation errors:\n{error_msg}\n\nFix the errors and return corrected SQL."
                )
                text2 = ''.join(p.text for p in response.parts if hasattr(p, 'text') and p.text)
                sql2_match = re.search(r'```sql\s*(.*?)\s*```', text2, re.DOTALL)
                sql2 = sql2_match.group(1).strip() if sql2_match else ''
                if sql2 and len(sql2) > 10:
                    sql = sql2
                    tool_calls_total += 1
                    if verbose:
                        print(f"  [auto-validate] SQL corrected")
            except Exception:
                pass

    return sql, tool_calls_total, elapsed


def run_agent(question: str, tools, verbose: bool = True) -> str:
    """
    Run the agent with retry on empty SQL.

    If agent returns empty SQL, retry from scratch (fresh chat, new attempt).
    Uses exponential backoff on failures to handle API rate limits.
    """
    seed = build_seed_context(question, tools)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            sql, tool_calls, elapsed = _run_agent_once(question, tools, seed, verbose)
        except Exception as e:
            err_type = type(e).__name__
            if verbose:
                print(f"  Attempt {attempt} crashed ({err_type}): {e}")
            sql, tool_calls, elapsed = '', 0, 0

        if sql and len(sql) > 10:
            if verbose:
                if attempt > 1:
                    print(f"  Succeeded on attempt {attempt}")
                print(f"  Tool calls: {tool_calls}, Time: {elapsed:.1f}s")
                print()
                print(sql)
            return sql

        if verbose:
            print(f"  Attempt {attempt}: empty SQL, retrying...")

        if attempt < MAX_RETRIES:
            backoff = 2 ** attempt
            if verbose:
                print(f"  Waiting {backoff}s before retry...")
            time.sleep(backoff)

    if verbose:
        print(f"  All {MAX_RETRIES} attempts failed — no SQL generated")
    return ''


def init_tools():
    """Initialize all tools and indices."""
    with open(constants.output_path('knowledge_graph.json')) as f:
        graph = json.load(f)

    emb = EmbeddingIndex()
    cache_path = constants.output_path('embeddings_cache.json')
    if os.path.exists(cache_path):
        emb.load(cache_path, graph['nodes'])
    else:
        emb.build(graph['nodes'])
        emb.save(cache_path)

    val = ValueIndex()
    val.build(graph['nodes'])

    return AgentTools(embedding_index=emb, value_index=val)


def main():
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        print("Set GEMINI_API_KEY environment variable")
        sys.exit(1)
    genai.configure(api_key=api_key)

    print("Initializing agent...")
    tools = init_tools()

    if len(sys.argv) > 1 and sys.argv[1] != '--interactive':
        question = ' '.join(sys.argv[1:])
        print(f"\nQuestion: {question}\n")
        run_agent(question, tools)
        return

    # Interactive mode
    print("\nText-to-SQL Agent (Gemini 2.5 Flash)")
    print("Type a question or 'quit' to exit\n")

    while True:
        try:
            question = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not question or question.lower() in ('quit', 'exit', 'q'):
            break
        print()
        run_agent(question, tools)
        print()


if __name__ == '__main__':
    main()
