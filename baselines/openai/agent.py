"""OpenAI agent + baseline runners — protocol-paritetni sa Gemini putanjom.

Mirrors eval_exec's Gemini paths step for step so cross-model comparisons are
apples-to-apples:
  * identical system prompts (built from the same config files),
  * identical seed context (build_seed_context),
  * identical 5-attempt validate-and-execute post-check loop with the same
    feedback strings and retry messages,
  * identical crash-retry envelope (MAX_AGENT_RETRIES, backoff + jitter),
  * identical token accounting (sum of per-response total_tokens; retries of
    the whole agent keep only the last attempt's tokens, matching Gemini).

Only the transport differs (OpenAI chat completions vs Gemini chat).
Sampling is provider-default (no temperature override) to match the paper's
protocol; newer OpenAI models reject non-default temperature anyway.
"""

import json
import os
import random
import re
import time

from openai import OpenAI

from agent import TOOL_DECLARATIONS, build_seed_context, build_system_prompt
from rag.dispatcher import dispatch_tool
from rag.constants import MAX_TOOL_ROUNDS, MAX_AGENT_RETRIES

from .tool_converter import convert_to_openai_tools

MAX_POST_CHECK_ATTEMPTS = 5


def _client() -> OpenAI:
    return OpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))


def _eval_helpers():
    """Lazy import to avoid a circular import (eval_exec imports this module)."""
    import eval_exec
    return eval_exec


def _usage_tokens(resp) -> int:
    if getattr(resp, "usage", None):
        return resp.usage.total_tokens or 0
    return 0


def _format_validation_feedback(validation: dict) -> str:
    err_lines = []
    for err in validation["errors"]:
        line = f"- {err.get('error', 'Unknown error')}"
        if err.get('did_you_mean'):
            line += f" — use {err['did_you_mean'][0]} instead"
        elif err.get('suggestion'):
            line += f" — {err['suggestion']}"
        err_lines.append(line)
    return "Schema validation errors:\n" + "\n".join(err_lines)


def _execution_sanity_feedback(result, err) -> str | None:
    """Same empty/all-zero heuristics as the Gemini paths."""
    if err:
        return f"SQL execution error: {err}"
    if result is not None and len(result) == 0:
        return ("Query returned 0 rows. Check your date filters, join conditions, "
                "or WHERE clauses — they may be too restrictive.")
    if result is not None and len(result) > 0:
        all_null_or_zero = True
        for row in result[:20]:
            for val in row:
                if val is not None:
                    try:
                        if float(val) != 0:
                            all_null_or_zero = False
                            break
                    except (ValueError, TypeError):
                        all_null_or_zero = False
                        break
            if not all_null_or_zero:
                break
        if all_null_or_zero:
            sample = str(result[:3])
            return (f"Query returned {len(result)} rows but all values are NULL or 0: {sample}. "
                    "This is likely wrong. Check your joins and filters.")
    return None


class _ChatState:
    """Stateful chat over OpenAI chat completions, mirroring Gemini's chat session."""

    def __init__(self, model: str, system_prompt: str, tools: list | None):
        self.client = _client()
        self.model = model
        self.tools = tools
        self.messages = [{"role": "system", "content": system_prompt}]
        self.total_tokens = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.reasoning_tokens = 0
        self.api_calls = 0

    def send(self, user_content: str):
        # Ako je poslednja asistentova poruka ostala sa neodgovorenim tool_calls
        # (istekao MAX_TOOL_ROUNDS), API zahteva tool poruke pre novog user
        # sadržaja — zatvaramo ih sintetičkim odgovorom da izbegnemo 400.
        last = self.messages[-1] if self.messages else {}
        if last.get("role") == "assistant" and last.get("tool_calls"):
            for tc in last["tool_calls"]:
                self.messages.append({"role": "tool", "tool_call_id": tc["id"],
                                      "content": '{"error": "no result: tool budget exhausted"}'})
        self.messages.append({"role": "user", "content": user_content})
        return self._complete()

    def send_tool_results(self, results: list[tuple[str, str]]):
        """results: list of (tool_call_id, json_result_string)."""
        for call_id, content in results:
            self.messages.append({"role": "tool", "tool_call_id": call_id, "content": content})
        return self._complete()

    def _complete(self):
        kwargs = dict(model=self.model, messages=self.messages)
        if self.tools:
            kwargs["tools"] = self.tools
            kwargs["tool_choice"] = "auto"
        resp = self.client.chat.completions.create(**kwargs)
        self.total_tokens += _usage_tokens(resp)
        self.api_calls += 1
        if getattr(resp, "usage", None):
            self.prompt_tokens += resp.usage.prompt_tokens or 0
            self.completion_tokens += resp.usage.completion_tokens or 0
            details = getattr(resp.usage, "completion_tokens_details", None)
            if details is not None:
                self.reasoning_tokens += getattr(details, "reasoning_tokens", 0) or 0
        msg = resp.choices[0].message
        # Append the assistant turn (incl. tool_calls) to history, as required.
        assistant_entry = {"role": "assistant", "content": msg.content or ""}
        if msg.tool_calls:
            assistant_entry["tool_calls"] = [
                {"id": tc.id, "type": "function",
                 "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ]
        self.messages.append(assistant_entry)
        return msg


def _run_tool_loop(chat: _ChatState, msg, tools, tool_log: list, rounds: int,
                   tool_calls: int, retry_attempt: int | None = None):
    """Drain function calls until the model stops calling tools.

    Returns (final_msg, rounds, tool_calls)."""
    for _ in range(MAX_TOOL_ROUNDS):
        fn_calls = msg.tool_calls or []
        if not fn_calls:
            break
        rounds += 1
        results = []
        for tc in fn_calls:
            tool_calls += 1
            try:
                args = json.loads(tc.function.arguments) if tc.function.arguments else {}
            except json.JSONDecodeError:
                args = {}
            log_entry = {"name": tc.function.name, "args": dict(args), "round": rounds}
            if retry_attempt is not None:
                log_entry["retry_attempt"] = retry_attempt
            try:
                result = dispatch_tool(tc.function.name, args, tools)
                log_entry["error"] = None
            except Exception as e:
                result = {"error": str(e)}
                log_entry["error"] = str(e)[:80]
            tool_log.append(log_entry)
            results.append((tc.id, json.dumps(result, default=str)))
        try:
            msg = chat.send_tool_results(results)
        except Exception as e:
            try:
                msg = chat.send("Error: {}. Try again and write the SQL.".format(e))
            except Exception:
                break
    return msg, rounds, tool_calls


def _run_openai_agent_once(question: str, tools, seed: str, system_prompt: str,
                           model: str):
    """Single agent attempt — mirror of eval_exec._run_agent_once."""
    ev = _eval_helpers()
    openai_tools = convert_to_openai_tools(TOOL_DECLARATIONS)
    chat = _ChatState(model, system_prompt, openai_tools)

    t0 = time.time()
    tool_calls = 0
    tool_log: list = []
    rounds = 0

    msg = chat.send(f"Question: {question}\n\n{seed}")
    msg, rounds, tool_calls = _run_tool_loop(chat, msg, tools, tool_log, rounds, tool_calls)

    sql = ev._clean_sql(ev.extract_sql(msg.content or ""))

    # Forced post-check loop — identical protocol to the Gemini agent.
    if sql and len(sql) > 10:
        for attempt in range(MAX_POST_CHECK_ATTEMPTS):
            feedback = None

            skip_validate = (attempt == 0 and any(c["name"] == "validate_sql" for c in tool_log))
            if not skip_validate:
                validation = tools.validate_sql(sql)
                tool_calls += 1
                had_errors = not validation.get("valid", True)
                tool_log.append({
                    "name": "validate_sql", "forced": True, "attempt": attempt + 1,
                    "found_errors": had_errors,
                    "errors": validation.get("errors", []) if had_errors else [],
                })
                if had_errors:
                    feedback = _format_validation_feedback(validation)

            if not feedback:
                try:
                    verify_con = ev.create_duckdb()
                    result, cols, err = ev.execute_sql(verify_con, sql)
                    feedback = _execution_sanity_feedback(result, err)
                except Exception:
                    pass

            if not feedback:
                break

            if attempt == MAX_POST_CHECK_ATTEMPTS - 1:
                tool_log.append({"name": "post_check", "forced": True, "attempt": attempt + 1,
                                 "issue": feedback[:120], "exhausted": True})
                break

            tool_log.append({"name": "post_check", "forced": True, "attempt": attempt + 1,
                             "issue": feedback[:120]})
            try:
                retry_message = (
                    f"Your previous SQL attempt failed (attempt {attempt + 1} of "
                    f"{MAX_POST_CHECK_ATTEMPTS}). Here is the full context again so you can "
                    "rewrite using only real columns from the schema below.\n\n"
                    "=== ORIGINAL QUESTION ===\n"
                    f"{question}\n\n"
                    "=== SCHEMA CONTEXT (seed) ===\n"
                    f"{seed}\n\n"
                    "=== ERROR FROM YOUR PREVIOUS SQL ===\n"
                    f"{feedback}\n\n"
                    "Rewrite the ENTIRE SQL query. Use ONLY column names that appear in the schema "
                    "above — do not invent columns. If unsure which column to use, check the 'Exact "
                    "Column Names' section of the schema. "
                    "Return the corrected SQL in a ```sql ... ``` code block."
                )
                msg = chat.send(retry_message)
                msg, rounds, tool_calls = _run_tool_loop(
                    chat, msg, tools, tool_log, rounds, tool_calls, retry_attempt=attempt + 1)
                sql_fixed = ev.extract_sql(msg.content or "")
                if sql_fixed and len(sql_fixed) > 10:
                    sql = ev._clean_sql(sql_fixed)
                else:
                    tool_log.append({"name": "post_check", "forced": True, "attempt": attempt + 1,
                                     "issue": "retry produced empty SQL", "exhausted": True})
                    break
            except Exception as e:
                tool_log.append({"name": "post_check", "forced": True, "attempt": attempt + 1,
                                 "issue": f"retry exception: {type(e).__name__}", "exhausted": True})
                break

    elapsed = time.time() - t0
    tool_log.append({"name": "_token_breakdown", "prompt": chat.prompt_tokens,
                     "completion": chat.completion_tokens, "reasoning": chat.reasoning_tokens,
                     "api_calls": chat.api_calls})
    return sql, elapsed, tool_calls, chat.total_tokens, tool_log, rounds, _split(chat)


def _split(chat: "_ChatState") -> dict:
    """Same shape as the Gemini path's tokens_split: prompt / output (visible) / unattributed (reasoning) / total."""
    # Gemini-path keys: prompt / output (visible) / thoughts (reasoning, reported by the API) /
    # unattributed (total minus the three) / total / calls.
    return {"calls": chat.api_calls, "prompt": chat.prompt_tokens,
            "output": chat.completion_tokens - chat.reasoning_tokens,
            "thoughts": chat.reasoning_tokens, "thoughts_reported": True,
            "unattributed": max(0, chat.total_tokens - chat.prompt_tokens - chat.completion_tokens),
            "total": chat.total_tokens, "provider": "openai", "model": chat.model}


def run_openai_agent(question: str, tools, model: str = "gpt-5-mini") -> dict:
    """Agent with crash/empty-SQL retries — mirror of eval_exec._run_with_retries."""
    system_prompt = build_system_prompt()
    ev = _eval_helpers()
    seed, dec_usage = ev._seed_with_decomposer_usage(question, tools)   # seed identical to the Gemini path; its decomposer call is a Gemini call, recorded separately

    errors: list = []
    last_tool_log: list = []
    total_elapsed = 0.0

    for attempt in range(MAX_AGENT_RETRIES):
        try:
            sql, elapsed, tool_calls, tokens, tool_log, rounds, split = _run_openai_agent_once(
                question, tools, seed, system_prompt, model)
            total_elapsed += elapsed
            if sql and len(sql) > 10:
                if errors:
                    tool_log.insert(0, {"name": "_retry_info", "attempts": attempt + 1,
                                        "prior_errors": [e[:120] for e in errors]})
                split["decomposer"] = dict(dec_usage or {}, provider="gemini")
                return {"sql": sql, "tool_calls": tool_calls, "elapsed": total_elapsed,
                        "tokens": tokens, "tool_log": tool_log, "rounds": rounds, "seed": seed,
                        "tokens_split": split}
            errors.append(f"Attempt {attempt+1}: Empty SQL (tools={tool_calls}, rounds={rounds})")
            last_tool_log = tool_log
        except Exception as e:
            errors.append(f"Attempt {attempt+1}: {type(e).__name__}: {str(e)[:200]}")

        if attempt < MAX_AGENT_RETRIES - 1:
            time.sleep((2 ** (attempt + 1)) + random.uniform(0, 2.0))

    error_log = [{"name": "_all_retries_failed", "attempts": MAX_AGENT_RETRIES,
                  "errors": [e[:150] for e in errors]}] + last_tool_log
    return {"sql": '', "tool_calls": 0, "elapsed": total_elapsed, "tokens": 0,
            "tool_log": error_log, "rounds": 0, "seed": seed, "tokens_split": None}


def run_openai_baseline(question: str, full_schema: str, model: str = "gpt-5-mini",
                        tools=None, local_con=None):
    """Vanilla baseline with the same 5-attempt validate+execute retry loop and the
    same system prompt as the Gemini baseline. Mirror of run_baseline_with_retry.

    Returns (sql, total_elapsed, total_tokens, retry_log, tokens_split).
    Backwards-compatible: if tools/local_con are not supplied, runs single-shot
    (no post-check) and returns an empty retry_log.
    """
    ev = _eval_helpers()
    sys_prompt = ev._baseline_system_prompt(full_schema)
    chat = _ChatState(model, sys_prompt, tools=None)

    total_elapsed = 0.0
    retry_log: list = []

    t0 = time.time()
    msg = chat.send(f"Question: {question}")
    total_elapsed += time.time() - t0
    sql = ev._clean_sql(ev.extract_sql(msg.content or ""))

    if tools is None or local_con is None:
        return sql, total_elapsed, chat.total_tokens, retry_log, _split(chat)

    for attempt in range(MAX_POST_CHECK_ATTEMPTS):
        if not sql or len(sql) <= 10:
            retry_log.append({"attempt": attempt + 1, "issue": "empty SQL", "exhausted": True})
            break

        feedback = None
        validation = tools.validate_sql(sql)
        had_errors = not validation.get("valid", True)
        log_entry: dict = {"attempt": attempt + 1, "validate_errors": had_errors}
        if had_errors:
            feedback = _format_validation_feedback(validation)

        if not feedback:
            try:
                result, cols, err = ev.execute_sql(local_con, sql)
                feedback = _execution_sanity_feedback(result, err)
            except Exception as e:
                feedback = f"Execution failure: {type(e).__name__}: {str(e)[:120]}"

        if not feedback:
            log_entry["issue"] = None
            retry_log.append(log_entry)
            break

        log_entry["issue"] = feedback[:120]
        if attempt == MAX_POST_CHECK_ATTEMPTS - 1:
            log_entry["exhausted"] = True
            retry_log.append(log_entry)
            break
        retry_log.append(log_entry)

        retry_user_message = (
            f"Question: {question}\n\n"
            f"Your previous SQL attempt failed (attempt {attempt + 1} of {MAX_POST_CHECK_ATTEMPTS}).\n\n"
            "=== PREVIOUS SQL ===\n"
            f"```sql\n{sql}\n```\n\n"
            "=== ERROR ===\n"
            f"{feedback}\n\n"
            "Rewrite the ENTIRE SQL query using ONLY column names that appear in the schema "
            "(provided in the system instruction above). Do not invent columns. Return the "
            "corrected SQL in a ```sql ... ``` block."
        )
        try:
            t0 = time.time()
            # Gemini's baseline retry is stateless (generate_content re-sends only
            # system + retry message); mirror that by dropping prior chat history.
            chat.messages = chat.messages[:1]
            msg = chat.send(retry_user_message)
            total_elapsed += time.time() - t0
            sql_fixed = ev._clean_sql(ev.extract_sql(msg.content or ""))
            if sql_fixed and len(sql_fixed) > 10:
                sql = sql_fixed
            else:
                retry_log.append({"attempt": attempt + 1, "issue": "retry produced empty SQL", "exhausted": True})
                break
        except Exception as e:
            retry_log.append({"attempt": attempt + 1, "issue": f"retry exception: {type(e).__name__}", "exhausted": True})
            break

    retry_log.append({"_token_breakdown": True, "prompt": chat.prompt_tokens,
                      "completion": chat.completion_tokens, "reasoning": chat.reasoning_tokens,
                      "api_calls": chat.api_calls})
    return sql, total_elapsed, chat.total_tokens, retry_log, _split(chat)
