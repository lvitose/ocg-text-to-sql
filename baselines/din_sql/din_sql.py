"""
DIN-SQL driver for the OCG benchmark.

Replaces the original Spider-tied `__main__` block in DIN-SQL.py (lines 602-694)
with one that uses our model adapter (Gemini Flash), our DuckDB executor, and
our OCG YAML schema. The 4-stage pipeline structure — schema linking, class
classification, SQL generation, self-correction — follows the paper and the
official driver exactly.

Source of the pipeline:
    https://github.com/MohammadrezaPourreza/Few-shot-NL2SQL-with-prompting
    File: DIN-SQL.py, lines 602-694

Citation:
Pourreza, M. & Rafiei, D. (2023). DIN-SQL: Decomposed In-Context Learning of
Text-to-SQL with Self-Correction. NeurIPS 2023. arXiv:2304.11015
"""

import time

from baselines.adapters.model_adapter import call_llm
from baselines.adapters.duckdb_adapter import execute_sql
from baselines.din_sql.prompt_makers import (
    schema_linking_prompt_maker,
    classification_prompt_maker,
    easy_prompt_maker,
    medium_prompt_maker,
    hard_prompt_maker,
    debuger,
)


def generate_sql(
    question: str,
    schema_text: str,
    db_con,
    model: str = "gemini-2.5-flash",
) -> dict:
    """Run DIN-SQL's 4-stage pipeline on one question.

    Args:
        question: natural-language question
        schema_text: pre-built schema block from schema_adapter.build_din_sql_schema_text()
        db_con: DuckDB connection (for stage 4 self-correction on SQL errors)
        model: Gemini model id. Default matches the OCG agent for fair comparison.

    Returns dict:
        sql: final SQL string
        time: elapsed wall-clock seconds
        tokens: total Gemini tokens across all stages
        tool_log: list of stage records (dashboard / debug)
        rounds: number of LLM calls actually made (3 or 4 depending on self-correction)
        error: set if the pipeline crashed mid-way, else None
    """
    trace = []
    total_tokens = 0
    start = time.time()

    try:
        # ------ Stage 1: schema linking ------
        sl_prompt = schema_linking_prompt_maker(question, schema_text)
        sl_resp = call_llm(
            sl_prompt,
            model=model,
            max_tokens=600,
            stop_sequences=["Q:"],  # matches DIN-SQL.py:581 — stop at next question
        )
        schema_links = _safe_split(sl_resp["text"], "Schema_links: ", default="[]")
        total_tokens += sl_resp["tokens"]
        trace.append({
            "stage": "schema_link",
            "output": schema_links[:200],
            "tokens": sl_resp["tokens"],
        })

        # ------ Stage 2: classification ------
        cls_prompt = classification_prompt_maker(question, schema_text, schema_links[1:] if schema_links else "")
        cls_resp = call_llm(
            cls_prompt,
            model=model,
            max_tokens=600,
            stop_sequences=["Q:"],
        )
        predicted_class = _safe_split(cls_resp["text"], "Label: ", default='"NESTED"')
        total_tokens += cls_resp["tokens"]
        trace.append({
            "stage": "classify",
            "output": predicted_class[:200],
            "tokens": cls_resp["tokens"],
        })

        # ------ Stage 3: SQL generation (prompt varies by class) ------
        if '"EASY"' in predicted_class:
            gen_prompt = easy_prompt_maker(question, schema_text, schema_links)
            class_used = "EASY"
        elif '"NON-NESTED"' in predicted_class:
            gen_prompt = medium_prompt_maker(question, schema_text, schema_links)
            class_used = "NON-NESTED"
        else:
            sub_questions = _extract_sub_questions(cls_resp["text"])
            gen_prompt = hard_prompt_maker(question, schema_text, schema_links, sub_questions)
            class_used = "NESTED"

        gen_resp = call_llm(
            gen_prompt,
            model=model,
            max_tokens=600,
            stop_sequences=["Q:"],
        )
        sql = _extract_sql(gen_resp["text"])
        total_tokens += gen_resp["tokens"]
        trace.append({
            "stage": "generate",
            "class": class_used,
            "output": sql[:300],
            "tokens": gen_resp["tokens"],
        })

        # ------ Stage 4: self-correction (only on execution error) ------
        rows, columns, err = execute_sql(db_con, sql)
        if err:
            dbg_prompt = debuger(question, schema_text, sql)
            dbg_resp = call_llm(
                dbg_prompt,
                model=model,
                max_tokens=350,
                stop_sequences=["#", ";", "\n\n"],  # matches DIN-SQL.py:599
            )
            # DIN-SQL's debugger prompt ends with "\n#### SQLite FIXED SQL QUERY\nSELECT"
            # so the original expected the LLM to continue mid-query. Gemini Flash
            # often responds in markdown instead, so we extract via the same
            # fence-aware logic as stage 3 and fall back to prepending "SELECT ".
            extracted = _extract_sql(dbg_resp["text"])
            if extracted and extracted.strip().upper().startswith("SELECT"):
                sql = extracted
            else:
                sql = ("SELECT " + extracted).strip() if extracted else sql
            total_tokens += dbg_resp["tokens"]
            trace.append({
                "stage": "debug",
                "output": sql[:300],
                "tokens": dbg_resp["tokens"],
                "original_error": str(err)[:200],
            })

        return {
            "sql": sql,
            "time": time.time() - start,
            "tokens": total_tokens,
            "tool_log": trace,
            "rounds": len(trace),
            "error": None,
        }

    except Exception as e:
        return {
            "sql": "",
            "time": time.time() - start,
            "tokens": total_tokens,
            "tool_log": trace,
            "rounds": len(trace),
            "error": f"{type(e).__name__}: {str(e)[:200]}",
        }


# ---------- output-parsing helpers ----------
# These mimic DIN-SQL's original brittle string-splitting approach. When the
# LLM doesn't follow the expected format (which does happen with Gemini Flash),
# we fall back to the same defaults the paper's driver uses.

def _safe_split(text: str, marker: str, default: str) -> str:
    """Split `text` on `marker` and return the trailing chunk, or `default`."""
    try:
        return text.split(marker)[1].strip()
    except (IndexError, AttributeError):
        return default


def _extract_sql(text: str) -> str:
    """Pull the SQL out of a stage-3 generation response.

    DIN-SQL's original prompts end with "\\nSQL:" so the LLM was expected to
    continue with the SQL right after. Gemini Flash is less obedient about
    format and often wraps SQL in markdown code fences (```sql ... ```), so
    we handle three shapes:
      1. "... SQL: SELECT ..."         (DIN-SQL's expected format)
      2. "```sql\\nSELECT ...\\n```"   (markdown fence)
      3. bare "SELECT ..."             (raw)
    """
    if not text:
        return ""

    # 1. DIN-SQL marker
    if "SQL: " in text:
        text = text.split("SQL: ", 1)[1]

    text = text.strip()

    # 2. markdown fences — strip ```sql ... ``` or ``` ... ```
    if text.startswith("```"):
        # drop opening fence (with or without language tag)
        lines = text.split("\n", 1)
        text = lines[1] if len(lines) > 1 else ""
        # drop closing fence
        if "```" in text:
            text = text.rsplit("```", 1)[0]
        text = text.strip()

    return text


def _extract_sub_questions(cls_response: str) -> str:
    """For NESTED questions, DIN-SQL's classifier output encodes sub-questions."""
    try:
        return cls_response.split('questions = ["')[1].split('"]')[0]
    except (IndexError, AttributeError):
        return ""
