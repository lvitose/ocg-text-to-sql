"""
Query decomposition using Gemini 2.5 Flash (MODEL_NAME below).

Breaks complex questions into independent search concepts
for better schema retrieval. Each concept is searched separately
and results are merged.

Two prompt variants exist for ablation studies:

  DECOMPOSER_VERSION=v1  (default, legacy)
    Original prompt — keeps filter values and literals intact.

  DECOMPOSER_VERSION=v2  (experimental)
    Rewrites derived filters into underlying storage concepts, decomposes
    ratios into numerator/denominator, drops ranking literals. Designed to
    produce concepts that cross-encoders rank well against column descriptions.

Switch with: DECOMPOSER_VERSION=v2 python eval_exec.py ...

The version in effect is logged in the eval run_meta as 'decomposer_version'.
"""

import json
import os
import re
import google.generativeai as genai
import threading

# Per-thread accumulator for the decomposer's own LLM usage. eval_exec resets it
# before building a seed and reads it afterwards, so the decomposer call — one
# extra generate_content per question that the agent's token total never
# included — is accounted for in the run log. Accounting only; no behaviour change.
_usage_tl = threading.local()


def reset_usage():
    _usage_tl.acc = {'model': MODEL_NAME, 'calls': 0, 'prompt': 0, 'output': 0,
                     'thoughts': 0, 'thoughts_reported': False, 'total': 0}


def get_usage():
    acc = getattr(_usage_tl, 'acc', None)
    if acc:
        acc = dict(acc)
        acc['unattributed'] = (acc['total'] - acc['prompt'] - acc['output']
                               - (acc['thoughts'] if acc['thoughts_reported'] else 0))
    return acc


def _record_usage(response):
    acc = getattr(_usage_tl, 'acc', None)
    um = getattr(response, 'usage_metadata', None)
    if acc is None or not um:
        return
    acc['calls'] += 1
    acc['prompt'] += getattr(um, 'prompt_token_count', 0) or 0
    acc['output'] += getattr(um, 'candidates_token_count', 0) or 0
    acc['total'] += getattr(um, 'total_token_count', 0) or 0
    th = getattr(um, 'thoughts_token_count', None)
    if th is not None:
        acc['thoughts'] += th or 0
        acc['thoughts_reported'] = True


MODEL_NAME = "gemini-2.5-flash"


PROMPT_V1 = '''Decompose this question into independent search concepts for database schema retrieval.
Each concept will be used to search column descriptions, so it must be self-contained and meaningful on its own.

Question: "{question}"

Rules:
- Each concept should be 2-6 words, meaningful enough to match a database column description
- Do NOT use abbreviations alone (not "POs" — use "purchase order delivery")
- Do NOT create generic/abstract concepts (not "scorecard" — use the specific metrics)
- Keep entity names and filter values intact ("DHL", "Switzerland", "Electronics")
- Combine related concepts rather than splitting too granularly
- Aim for 2-5 concepts total, not more
- Return ONLY the JSON array, nothing else

Example:
Question: "What is the total revenue by product category for orders from Germany?"
["total revenue", "product category", "orders from Germany"]

Example:
Question: "For each supplier show product count, average rating, revenue, and delivery delay"
["product count per supplier", "product review rating", "customer revenue", "purchase order delivery delay"]'''


PROMPT_V2 = '''Decompose this question into search concepts for database schema retrieval.
Each concept is matched against column/metric descriptions by a cross-encoder,
so concepts must look like column descriptions would look — not like filter
conditions or surface-form natural-language phrases.

Question: "{question}"

## Why this matters

A cross-encoder scores similarity between a query and a column's description.
Filter expressions like "X older than 40" don't appear in column descriptions
— they describe FILTERS, not STORED DATA. The cross-encoder will mis-score them.

## Rule 1 — Rewrite DERIVED filters into the UNDERLYING stored concept

If a filter is on a value COMPUTED from what the database stores, produce a
concept for the STORED column, not the derivation. Drop the comparison operator
and the literal number.
  - A filter on age is usually stored as a date (birth date, start date, ...)
  - A filter on "recent" is stored as a timestamp
  - A filter on a computed rate is stored as raw numerator / denominator

String values (countries, brand names, statuses) are handled by a separate
value-index — you do NOT need to rewrite those; keep them in the concept or
drop them, whichever reads more naturally.

## Rule 2 — For ratios / percentages, decompose into NUMERATOR and DENOMINATOR

If the question asks for a derived ratio, produce separate concepts for the
underlying columns that would be aggregated.
  "conversion rate" → concepts for "converted event" and "total event count"
  "return percentage" → concepts for "return flag" and "order count"

## Rule 3 — Drop ranking / ordering literals

"top 5", "bottom 10", "highest", "lowest", specific counts — these don't match
column names. Keep the attribute being ranked; drop the count and direction.
  "top 5 brands by margin" → concepts for "brand" and "margin"

## Rule 4 — Concept format

- Each concept: 2-5 words, looks like a column description
- Include the entity anchor if ambiguous (prefer "order date" over just "date")
- Aim for 3-5 concepts total
- Return ONLY a JSON array of strings

## Worked examples (generic, schema-agnostic)

Question: "How many users are older than 40?"
["user date of birth"]

Question: "What is the average order size for recent transactions?"
["order size", "transaction timestamp"]

Question: "Top 10 products by revenue among orders from Germany"
["product name", "order revenue", "orders from Germany"]

Question: "What percentage of leads converted to deals in 2024?"
["lead conversion status", "deal creation date", "lead count"]

Question: "For shipments with 2+ failed delivery attempts, what is the average time to final delivery?"
["delivery attempt event", "shipment delivery timestamp", "shipment creation timestamp"]'''


def get_decomposer_version() -> str:
    """Return the active decomposer prompt version ('v1' or 'v2')."""
    return os.environ.get("DECOMPOSER_VERSION", "v1").lower()


def _get_prompt_template() -> str:
    return PROMPT_V2 if get_decomposer_version() == "v2" else PROMPT_V1


_model = None


def _get_model():
    global _model
    if _model is None:
        api_key = os.environ.get("GEMINI_API_KEY", "")
        if not api_key:
            return None
        genai.configure(api_key=api_key)
        _model = genai.GenerativeModel(MODEL_NAME)
    return _model


def _log_decomposer_event(event):
    """Append one decomposition event to output/decomposer_log.jsonl.
    Each line: {ts, version, outcome, attempts, error_type, n_concepts}.
    Use scripts/maintenance/analyze_decomposer_log.py to summarize.
    """
    log_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'output', 'decomposer_log.jsonl',
    )
    try:
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        with open(log_path, 'a') as f:
            f.write(json.dumps(event) + '\n')
    except Exception:
        pass  # logging must never break the eval


def _is_rate_limit(exc) -> bool:
    s = str(exc).lower()
    return '429' in s or 'rate limit' in s or 'resource exhausted' in s or 'quota' in s


def decompose_question(question, max_retries=3, retry_base_delay=4):
    """Decompose a question into search concepts using Gemini.

    Retry policy:
      - On rate-limit / quota errors (429), retry up to max_retries with
        exponential backoff (4s, 8s, 16s by default); a few seconds of
        backoff is usually enough to clear a transient burst.
      - On parse / value errors, do NOT retry — fall back immediately to
        [question]; retrying won't help if the model returned malformed
        JSON.

    Logging: every call appends a structured event to
    output/decomposer_log.jsonl so we can compute the fail rate
    after a run.

    Returns:
        List of concept strings. Falls back to [question] on any failure.
    """
    import time
    version = get_decomposer_version()
    base_event = {'ts': time.time(), 'version': version, 'q_len': len(question)}

    model = _get_model()
    if model is None:
        _log_decomposer_event({**base_event, 'outcome': 'no_api_key', 'attempts': 0, 'n_concepts': 1})
        return [question]

    prompt = _get_prompt_template().format(question=question)

    last_error_type = None
    for attempt in range(1, max_retries + 1):
        try:
            response = model.generate_content(prompt)
            _record_usage(response)
            text = response.text.strip()
            # Strip markdown code fences if present
            text = re.sub(r'^```(?:json)?\s*', '', text)
            text = re.sub(r'\s*```$', '', text)
            concepts = json.loads(text)
            if isinstance(concepts, list) and len(concepts) > 0:
                _log_decomposer_event({**base_event, 'outcome': 'success',
                                       'attempts': attempt, 'n_concepts': len(concepts)})
                return concepts
            # Empty/invalid response — don't retry, fall through
            _log_decomposer_event({**base_event, 'outcome': 'empty_response',
                                   'attempts': attempt, 'n_concepts': 1})
            return [question]
        except json.JSONDecodeError as e:
            # Malformed JSON — retry won't help
            _log_decomposer_event({**base_event, 'outcome': 'parse_error',
                                   'attempts': attempt, 'error_type': 'JSONDecodeError',
                                   'error_msg': str(e)[:120], 'n_concepts': 1})
            return [question]
        except Exception as e:
            last_error_type = type(e).__name__
            if _is_rate_limit(e) and attempt < max_retries:
                # Backoff and retry
                delay = retry_base_delay * (2 ** (attempt - 1))
                print(f"  Decomposer 429 (attempt {attempt}/{max_retries}); sleeping {delay}s...")
                time.sleep(delay)
                continue
            # Non-rate-limit error or out of retries → log + fallback
            _log_decomposer_event({**base_event, 'outcome': 'failed',
                                   'attempts': attempt, 'error_type': last_error_type,
                                   'error_msg': str(e)[:120], 'n_concepts': 1})
            print(f"  Decomposition failed: {e}")
            return [question]

    # Exhausted retries
    _log_decomposer_event({**base_event, 'outcome': 'rate_limit_exhausted',
                           'attempts': max_retries, 'error_type': last_error_type, 'n_concepts': 1})
    return [question]
