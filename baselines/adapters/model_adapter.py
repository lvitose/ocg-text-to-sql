"""
Unified Gemini caller for baseline systems.

Provides a single `call_llm(prompt, ...)` function that any baseline in
`baselines/` can use to make a one-shot text completion against Gemini Flash
(or any other Gemini model via the `model` argument). Token usage is returned
alongside the response text so baselines can report their cost in the run JSON.

This wraps `google.generativeai` the same way the OCG agent does
(`agent.py:428` and `eval_exec.py:396-401`) so the cross-system comparison in
the paper is apples-to-apples — same API, same key, same token accounting.

GEMINI_API_KEY must be set in the environment before calling this.
"""

import os
import google.generativeai as genai

_configured = False


def _ensure_configured():
    global _configured
    if _configured:
        return
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY not set — baselines need it to call Gemini. "
            "Set it the same way the OCG agent does."
        )
    genai.configure(api_key=api_key)
    _configured = True


def call_llm(
    prompt: str,
    model: str = "gemini-2.5-flash",
    temperature: float = 0.0,
    max_tokens: int = 600,
    stop_sequences=None,
) -> dict:
    """Single-shot text completion.

    Args:
        prompt: full prompt text (system + few-shot + question, etc.)
        model: Gemini model id. Default matches the OCG agent.
        temperature: sampling temperature. DIN-SQL uses 0.0 for deterministic
                     reproduction; callers can override for C3's self-consistency.
        max_tokens: maximum completion length. DIN-SQL's original uses 600 for
                    generation and 350 for debugging — callers set this per stage.
        stop_sequences: optional list of stop strings. DIN-SQL uses ["Q:"] so
                        the model stops at the next few-shot question rather
                        than hallucinating a continuation.

    Returns dict:
        text:              generated response text
        tokens:            total_token_count from usage_metadata (prompt + completion)
        prompt_tokens:     prompt_token_count (may be None if unavailable)
        completion_tokens: candidates_token_count (may be None if unavailable)
    """
    _ensure_configured()

    generation_config = genai.types.GenerationConfig(
        temperature=temperature,
        max_output_tokens=max_tokens,
        stop_sequences=stop_sequences or [],
    )

    gm = genai.GenerativeModel(model)
    response = gm.generate_content(prompt, generation_config=generation_config)

    # Extract text defensively — Gemini sometimes returns empty parts on stop
    # sequence hits or max_tokens truncation.
    try:
        text = response.text
    except Exception:
        # Fall back to assembling from candidates
        try:
            parts = response.candidates[0].content.parts
            text = "".join(getattr(p, "text", "") for p in parts)
        except Exception:
            text = ""

    usage = getattr(response, "usage_metadata", None)
    total = getattr(usage, "total_token_count", 0) if usage else 0
    prompt_t = getattr(usage, "prompt_token_count", None) if usage else None
    completion_t = getattr(usage, "candidates_token_count", None) if usage else None

    return {
        "text": text,
        "tokens": total or 0,
        "prompt_tokens": prompt_t,
        "completion_tokens": completion_t,
    }
