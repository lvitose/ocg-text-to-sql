"""My Progress — coverage matrix and quota tracking dashboard."""

import os
import sys
from collections import Counter

import pandas as pd
import streamlit as st

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from app.lib.persist import ANNOTATORS, load_questions
from app.lib.quotas import (
    quota_status, QUOTA_PER_TIER, QUOTA_PER_DIFFICULTY, QUOTA_TOTAL,
)
from app.lib.tier import extract_tables, infer_tier
from app.lib.duck import run_sql
from app.lib.schema import (
    EXTENSION_24_ONLY, EXTENSION_32_ONLY, table_to_area, BUSINESS_AREAS,
)


st.set_page_config(page_title="My Progress · OCG Benchmark",
                   page_icon=":material/insights:", layout="wide")


annotator = st.session_state.get("annotator", ANNOTATORS[0])
questions = load_questions(annotator)
status = quota_status(questions)

st.title("My Progress")
st.caption(f"Coverage and quota status for **{annotator}**.")


# ----------------------------------------------------------------------
#  Top-line metrics
# ----------------------------------------------------------------------

m_cols = st.columns(4)
with m_cols[0]:
    st.metric("Total questions", f"{status['total']} / {QUOTA_TOTAL}")
with m_cols[1]:
    st.metric("OCG-14", f"{status['tier'][14]['done']} / {QUOTA_PER_TIER[14]}")
with m_cols[2]:
    st.metric("OCG-24", f"{status['tier'][24]['done']} / {QUOTA_PER_TIER[24]}")
with m_cols[3]:
    st.metric("OCG-32", f"{status['tier'][32]['done']} / {QUOTA_PER_TIER[32]}")


# ----------------------------------------------------------------------
#  Tier × difficulty matrix
# ----------------------------------------------------------------------

st.markdown("## Tier × difficulty matrix")
matrix = {(t, d): 0 for t in (14, 24, 32) for d in ("easy", "hard", "very_hard")}
for q in questions:
    t = q.get("min_schema_size", 14)
    d = q.get("difficulty", "hard")
    if (t, d) in matrix:
        matrix[(t, d)] += 1

m_df = pd.DataFrame(
    [[matrix[(t, d)] for d in ("easy", "hard", "very_hard")] for t in (14, 24, 32)],
    index=["OCG-14", "OCG-24", "OCG-32"],
    columns=["easy", "hard", "very_hard"],
)
m_df["TOTAL"] = m_df.sum(axis=1)
m_df.loc["TOTAL"] = m_df.sum(axis=0)

st.dataframe(m_df, use_container_width=True)


# ----------------------------------------------------------------------
#  Business-area coverage
# ----------------------------------------------------------------------

st.markdown("## Business-area coverage")
area_counts = Counter()
for q in questions:
    sql_text = (q.get("expected_sql") or [""])[0] if isinstance(q.get("expected_sql"), list) \
               else (q.get("expected_sql") or "")
    tables = extract_tables(sql_text)
    seen_areas = set()
    for t in tables:
        a = table_to_area(t)
        if a:
            seen_areas.add(a)
    for a in seen_areas:
        area_counts[a] += 1

area_rows = [
    {"Business area": area, "Questions touching this area": area_counts.get(area, 0)}
    for area in BUSINESS_AREAS.keys()
]
st.dataframe(pd.DataFrame(area_rows), use_container_width=True, hide_index=True)


# ----------------------------------------------------------------------
#  Suggestions / nudges
# ----------------------------------------------------------------------

st.markdown("## Suggestions")
suggestions: list[str] = []

for tier in (14, 24, 32):
    ti = status["tier"][tier]
    rem = ti["remaining"]
    if rem > 0:
        if tier == 14:
            ex = "single-table aggregations, simple joins on g_orders / g_products / suppliers"
        elif tier == 24:
            ex = (
                f"questions that require ≥1 of: {', '.join(EXTENSION_24_ONLY[:5])} …"
            )
        else:
            ex = f"questions that require ≥1 of: {', '.join(EXTENSION_32_ONLY[:5])} …"
        suggestions.append(
            f"OCG-{tier}: still need **{rem}** more questions. Try: {ex}"
        )

# Difficulty
for diff in ("easy", "hard", "very_hard"):
    have = status["difficulty"][diff]["done"]
    target = status["difficulty"][diff]["target"]
    if have < target - 2:
        suggestions.append(
            f"Only **{have}/{target}** {diff} questions — try a few more."
        )
    elif have > target + 3:
        suggestions.append(
            f"You have **{have}** {diff} questions (target {target}). Maybe shift one to a different difficulty."
        )

# Area
under_covered = [a for a, n in area_counts.items() if n == 0]
if under_covered:
    suggestions.append(
        "These business areas have **no questions yet**: "
        + ", ".join(under_covered)
        + ". You can leave some empty if your tier quota fits other areas, but check with the team."
    )

if not suggestions:
    st.success("No outstanding nudges. Looking good.",
               icon=":material/check_circle:")
else:
    for s in suggestions:
        st.markdown(f"- {s}")


# ----------------------------------------------------------------------
#  Quality checks per question
# ----------------------------------------------------------------------

st.markdown("## Per-question quality flags")

if not questions:
    st.info("No questions yet.")
    st.stop()


def _check(q: dict) -> list[str]:
    flags = []
    text = q.get("text", "").strip()
    sql_text = (q.get("expected_sql") or [""])[0] if isinstance(q.get("expected_sql"), list) \
               else (q.get("expected_sql") or "")
    if not text:
        flags.append("warn: empty question text")
    if not sql_text:
        flags.append("warn: empty SQL")
        return flags

    # Tier match
    declared = q.get("min_schema_size", 14)
    inferred = infer_tier(sql_text)
    if inferred and declared < inferred:
        flags.append(f"error: tier mismatch (declared OCG-{declared}, SQL needs OCG-{inferred})")
    elif inferred and declared > inferred:
        flags.append(f"warn: declared OCG-{declared} but SQL would also run on OCG-{inferred}")

    # Run SQL
    df, err, dt = run_sql(sql_text)
    if err:
        flags.append(f"error: SQL — {err[:80]}")
    elif df is None or df.empty:
        flags.append("warn: SQL runs but returns 0 rows")

    # ORDER BY check when difficulty is very_hard or text mentions "top"
    text_l = text.lower()
    if any(kw in text_l for kw in ("top ", "first ", "highest ", "lowest ", "rank ")):
        if "order by" not in sql_text.lower():
            flags.append("warn: question implies ranking but SQL has no ORDER BY")

    return flags


flag_rows = []
for q in questions:
    flags = _check(q)
    flag_rows.append({
        "ID": q["id"],
        "Tier": q.get("min_schema_size", "?"),
        "Difficulty": q.get("difficulty", ""),
        "Question": (q.get("text", "")[:80] + "…") if len(q.get("text", "")) > 80 else q.get("text", ""),
        "Flags": "  ·  ".join(flags) if flags else "clean",
    })

flag_df = pd.DataFrame(flag_rows)
st.dataframe(flag_df, use_container_width=True, hide_index=True)
