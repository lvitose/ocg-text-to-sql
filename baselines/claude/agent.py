"""Claude (Anthropic) agent + baseline runners — protokol-paritetni sa Gemini putanjom.

Identičan protokol kao Gemini i OpenAI putanje (isti promptovi iz istih funkcija,
ista 5-attempt validate-and-execute petlja, isti crash-retry omotač, isto token
knjigovodstvo) — deljeni delovi se UVOZE iz baselines.openai.agent, ne dupliraju.
Samo transport je Anthropic messages API.

Sampling je provider-default (ne prosleđujemo temperature/thinking config).
"""

import json
import os
import random
import time

import anthropic

from agent import TOOL_DECLARATIONS, build_system_prompt
from rag.dispatcher import dispatch_tool
from rag.constants import MAX_TOOL_ROUNDS, MAX_AGENT_RETRIES

from baselines.openai.agent import (
    MAX_POST_CHECK_ATTEMPTS,
    _eval_helpers,
    _format_validation_feedback,
    _execution_sanity_feedback,
)

MAX_OUTPUT_TOKENS = 16000

# --- Eksperimentalni override "How to work" sekcije (samo za testiranje batchinga).
# Aktivira se sa CLAUDE_PARALLEL_PROMPT=strong; NE menja config/instructions.md.
_HOWTO_OLD = """Before calling any tool, **think about everything you might need** — which tables to inspect, which pairs need a join path, which literals in the question need grounding (brand names, supplier names, status or currency codes, tier enums) — and **call all of those tools in parallel in your first response.** Multiple `function_call` parts in one response is the expected shape.

If after the results come back you still need more information, call again — also in parallel where possible."""

_HOWTO_STRONG = """Your FIRST response MUST be one single batch of parallel tool calls — never a lone tool call, and never prose. Before anything else, plan the COMPLETE set of lookups you will need and issue them ALL AT ONCE in that first response:
- `get_table_columns` for EVERY table you might use (one call per table, all in the same response),
- `find_join_path` for EVERY table pair you might join,
- `get_distinct_values` / `search_columns_by_value` for EVERY literal in the question (brand names, supplier names, status or currency codes, tier enums).

A first response with fewer than 3 parallel tool calls is almost always a mistake. Do NOT alternate think → one tool → think → one tool — that wastes rounds and tokens. After the batch returns you should normally have everything needed to write the SQL; at most ONE more parallel batch is allowed for follow-ups, then write the SQL and validate it."""


def _apply_prompt_override(system_prompt: str) -> str:
    if os.environ.get("CLAUDE_PARALLEL_PROMPT") == "strong":
        if _HOWTO_OLD in system_prompt:
            return system_prompt.replace(_HOWTO_OLD, _HOWTO_STRONG)
        print("[claude adapter] UPOZORENJE: How-to-work sekcija nije nađena — override NIJE primenjen")
    return system_prompt


def convert_to_claude_tools(gemini_tools: list) -> list:
    """Gemini {name, description, parameters} -> Anthropic {name, description, input_schema}."""
    out = []
    for t in gemini_tools:
        params = t.get("parameters", {"type": "object", "properties": {}})
        if "properties" not in params:
            params = {**params, "properties": {}}
        out.append({
            "name": t["name"],
            "description": t.get("description", ""),
            "input_schema": params,
        })
    return out


class _ClaudeChat:
    """Stateful chat preko Anthropic messages API, ogledalo _ChatState-a."""

    def __init__(self, model: str, system_prompt: str, tools: list | None):
        # max_retries: transport-level only (429 / 5xx / connection errors are re-sent by the SDK);
        # a failed request reports no usage, so token accounting is unaffected.
        # keys that are not scoped to a workspace must send the workspace id with every request
        headers = ({"anthropic-workspace-id": os.environ["ANTHROPIC_WORKSPACE_ID"]}
                   if os.environ.get("ANTHROPIC_WORKSPACE_ID") else None)
        self.client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""), max_retries=6,
                                          default_headers=headers)
        self.model = model
        self.system = system_prompt
        self.tools = tools
        self.messages: list = []
        self.total_tokens = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.api_calls = 0

    def send(self, user_content: str):
        # Ako je poslednja asistentova poruka ostala sa neodgovorenim tool_use
        # blokovima (istekao MAX_TOOL_ROUNDS), API zahteva tool_result blokove
        # pre bilo kakvog teksta — inače 400. Zatvaramo ih sintetičkim odgovorom.
        pending = self._pending_tool_use_ids()
        if pending:
            blocks = [{"type": "tool_result", "tool_use_id": tid,
                       "content": "(no result: tool budget exhausted)"} for tid in pending]
            blocks.append({"type": "text", "text": user_content})
            self.messages.append({"role": "user", "content": blocks})
        else:
            self.messages.append({"role": "user", "content": user_content})
        return self._complete()

    def _pending_tool_use_ids(self) -> list:
        if not self.messages or self.messages[-1].get("role") != "assistant":
            return []
        content = self.messages[-1].get("content") or []
        return [getattr(b, 'id', None) or b.get('id')
                for b in content
                if (getattr(b, 'type', None) or (isinstance(b, dict) and b.get('type'))) == 'tool_use']

    def send_tool_results(self, results: list[tuple[str, str]]):
        """results: list of (tool_use_id, json_result_string) — svi u JEDNOJ user poruci."""
        blocks = [{"type": "tool_result", "tool_use_id": rid, "content": content}
                  for rid, content in results]
        self.messages.append({"role": "user", "content": blocks})
        return self._complete()

    def _complete(self):
        kwargs = dict(model=self.model, max_tokens=MAX_OUTPUT_TOKENS,
                      system=self.system, messages=self.messages)
        if self.tools:
            kwargs["tools"] = self.tools
        resp = self.client.messages.create(**kwargs)
        self.api_calls += 1
        if resp.usage:
            # no cache_control is ever sent, so the cache fields are 0; counted anyway so that
            # prompt tokens are complete under any server-side accounting
            inp = ((resp.usage.input_tokens or 0)
                   + (getattr(resp.usage, "cache_creation_input_tokens", 0) or 0)
                   + (getattr(resp.usage, "cache_read_input_tokens", 0) or 0))
            self.prompt_tokens += inp
            self.completion_tokens += resp.usage.output_tokens or 0
            self.total_tokens += inp + (resp.usage.output_tokens or 0)
        # istorija: asistentov sadržaj se vraća netaknut (uklj. tool_use blokove)
        self.messages.append({"role": "assistant", "content": resp.content})
        return resp

    @staticmethod
    def text_of(resp) -> str:
        return ''.join(b.text for b in resp.content if getattr(b, 'type', '') == 'text')

    @staticmethod
    def tool_uses(resp) -> list:
        return [b for b in resp.content if getattr(b, 'type', '') == 'tool_use']


def _split(chat: "_ClaudeChat") -> dict:
    """Same shape as the Gemini and OpenAI paths' tokens_split. No extended thinking is requested,
    so the API reports input and output tokens only (thoughts = 0 by construction)."""
    return {"calls": chat.api_calls, "prompt": chat.prompt_tokens,
            "output": chat.completion_tokens, "thoughts": 0, "thoughts_reported": False,
            "unattributed": max(0, chat.total_tokens - chat.prompt_tokens - chat.completion_tokens),
            "total": chat.total_tokens, "provider": "anthropic", "model": chat.model}


def _run_tool_loop(chat: _ClaudeChat, resp, tools, tool_log: list, rounds: int,
                   tool_calls: int, retry_attempt: int | None = None):
    for _ in range(MAX_TOOL_ROUNDS):
        fn_calls = chat.tool_uses(resp)
        if not fn_calls:
            break
        rounds += 1
        results = []
        for tc in fn_calls:
            tool_calls += 1
            args = dict(tc.input) if tc.input else {}
            log_entry = {"name": tc.name, "args": dict(args), "round": rounds}
            if retry_attempt is not None:
                log_entry["retry_attempt"] = retry_attempt
            try:
                result = dispatch_tool(tc.name, args, tools)
                log_entry["error"] = None
            except Exception as e:
                result = {"error": str(e)}
                log_entry["error"] = str(e)[:80]
            tool_log.append(log_entry)
            results.append((tc.id, json.dumps(result, default=str)))
        try:
            resp = chat.send_tool_results(results)
        except Exception as e:
            try:
                resp = chat.send(f"Error: {e}. Try again and write the SQL.")
            except Exception:
                break
    return resp, rounds, tool_calls


def _run_claude_agent_once(question: str, tools, seed: str, system_prompt: str, model: str):
    """Ogledalo eval_exec._run_agent_once — identičan post-check protokol."""
    ev = _eval_helpers()
    claude_tools = convert_to_claude_tools(TOOL_DECLARATIONS)
    chat = _ClaudeChat(model, system_prompt, claude_tools)

    t0 = time.time()
    tool_calls = 0
    tool_log: list = []
    rounds = 0

    resp = chat.send(f"Question: {question}\n\n{seed}")
    resp, rounds, tool_calls = _run_tool_loop(chat, resp, tools, tool_log, rounds, tool_calls)

    sql = ev._clean_sql(ev.extract_sql(chat.text_of(resp)))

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
                resp = chat.send(retry_message)
                resp, rounds, tool_calls = _run_tool_loop(
                    chat, resp, tools, tool_log, rounds, tool_calls, retry_attempt=attempt + 1)
                sql_fixed = ev.extract_sql(chat.text_of(resp))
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
                     "completion": chat.completion_tokens, "reasoning": 0,
                     "api_calls": chat.api_calls})
    return sql, elapsed, tool_calls, chat.total_tokens, tool_log, rounds, _split(chat)


def run_claude_agent(question: str, tools, model: str = "claude-haiku-4-5") -> dict:
    """Agent sa crash/empty-SQL retry omotačem — ogledalo _run_with_retries."""
    system_prompt = _apply_prompt_override(build_system_prompt())
    ev = _eval_helpers()
    seed, dec_usage = ev._seed_with_decomposer_usage(question, tools)   # same seed construction as the Gemini path; the decomposer call is a Gemini call, recorded separately

    errors: list = []
    last_tool_log: list = []
    total_elapsed = 0.0

    for attempt in range(MAX_AGENT_RETRIES):
        try:
            sql, elapsed, tool_calls, tokens, tool_log, rounds, split = _run_claude_agent_once(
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


def run_claude_baseline(question: str, full_schema: str, model: str = "claude-haiku-4-5",
                        tools=None, local_con=None):
    """Vanilla baseline — isti prompt i ista retry petlja kao Gemini baseline.

    Returns (sql, total_elapsed, total_tokens, retry_log, tokens_split).
    """
    ev = _eval_helpers()
    sys_prompt = ev._baseline_system_prompt(full_schema)
    chat = _ClaudeChat(model, sys_prompt, tools=None)

    total_elapsed = 0.0
    retry_log: list = []

    t0 = time.time()
    resp = chat.send(f"Question: {question}")
    total_elapsed += time.time() - t0
    sql = ev._clean_sql(ev.extract_sql(chat.text_of(resp)))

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
            "corrected SQL in a ```sql ``` block."
        )
        try:
            t0 = time.time()
            # stateless retry kao kod Gemini baseline-a: brišemo istoriju, system ostaje
            chat.messages = []
            resp = chat.send(retry_user_message)
            total_elapsed += time.time() - t0
            sql_fixed = ev._clean_sql(ev.extract_sql(chat.text_of(resp)))
            if sql_fixed and len(sql_fixed) > 10:
                sql = sql_fixed
            else:
                retry_log.append({"attempt": attempt + 1, "issue": "retry produced empty SQL", "exhausted": True})
                break
        except Exception as e:
            retry_log.append({"attempt": attempt + 1, "issue": f"retry exception: {type(e).__name__}", "exhausted": True})
            break

    retry_log.append({"_token_breakdown": True, "prompt": chat.prompt_tokens,
                      "completion": chat.completion_tokens, "reasoning": 0,
                      "api_calls": chat.api_calls})
    return sql, total_elapsed, chat.total_tokens, retry_log, _split(chat)
