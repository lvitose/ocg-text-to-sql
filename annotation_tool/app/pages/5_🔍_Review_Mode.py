"""Review Mode — review another annotator's questions, one by one."""

import os
import sys
from datetime import datetime

import streamlit as st

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from app.lib.duck import run_sql
from app.lib.persist import (
    ANNOTATORS, REVIEW_MAP, load_questions, load_reviews, upsert_review,
)


st.set_page_config(page_title="Review Mode · OCG Benchmark",
                   page_icon=":material/rate_review:", layout="wide")


reviewer = st.session_state.get("annotator", ANNOTATORS[0])
author = REVIEW_MAP.get(reviewer)

st.title("Review Mode")
st.caption(
    f"Reviewing as **{reviewer}**. Your assigned author is **{author}**."
)

if not author:
    st.error(f"No review assignment found for {reviewer}.")
    st.stop()


# Load author's questions and existing reviews
questions = load_questions(author)
existing_reviews = load_reviews(reviewer, author)
review_by_qid = {r.get("question_id"): r for r in existing_reviews}

if not questions:
    st.warning(f"{author} hasn't written any questions yet.",
               icon=":material/info:")
    st.stop()


# Selection
qid_options = [q["id"] for q in questions]
done_count = sum(1 for q in questions if q["id"] in review_by_qid)
st.progress(done_count / max(1, len(qid_options)))
st.caption(f"{done_count} / {len(qid_options)} reviews completed")

# Visual overview: one chip per question, green = reviewed, grey = pending,
# with the currently-selected question outlined.
chips_html = ['<div style="display:flex;flex-wrap:wrap;gap:4px;'
              'margin:0.4rem 0 0.8rem 0;">']
_current = st.session_state.get("review_qid")
for qid in qid_options:
    is_done = qid in review_by_qid
    is_cur  = (qid == _current)
    bg     = "#16a34a" if is_done else "#e5e7eb"
    fg     = "#ffffff" if is_done else "#374151"
    border = "2px solid #1d4ed8" if is_cur else "1px solid transparent"
    chips_html.append(
        f'<span title="{qid}" '
        f'style="background:{bg};color:{fg};border:{border};'
        f'padding:0.15rem 0.55rem;border-radius:999px;'
        f'font-size:0.78rem;font-weight:600;font-family:monospace;'
        f'min-width:3.6rem;text-align:center;">{qid.split(".")[-1]}</span>'
    )
chips_html.append('</div>')
st.markdown("".join(chips_html), unsafe_allow_html=True)

if "review_qid" not in st.session_state \
        or st.session_state["review_qid"] not in qid_options:
    st.session_state["review_qid"] = qid_options[0]


# Format options for the selectbox dropdown — use a leading icon so done
# vs pending is obvious at a glance even inside the closed dropdown.
def _fmt(qid):
    q = next((x for x in questions if x["id"] == qid), {})
    text = (q.get("text", "")[:40] + "…") if len(q.get("text", "")) > 40 else q.get("text", "")
    icon = "✅" if qid in review_by_qid else "⬜"
    return f"{icon}  {qid}  ·  {text}"


def _step_review_qid(delta: int):
    """Move selection by delta. Runs as a button on_click callback —
    callbacks fire before widgets are instantiated this rerun, so it's
    legal to mutate `review_qid` here even though a widget owns the key."""
    cur = st.session_state.get("review_qid", qid_options[0])
    if cur not in qid_options:
        return
    i = qid_options.index(cur)
    j = max(0, min(len(qid_options) - 1, i + delta))
    st.session_state["review_qid"] = qid_options[j]


col_pick, col_navigation = st.columns([3, 1])

with col_pick:
    selected = st.selectbox(
        "Select question to review",
        options=qid_options,
        format_func=_fmt,
        key="review_qid",
    )

with col_navigation:
    nav_cols = st.columns(2)
    with nav_cols[0]:
        st.button("Prev", icon=":material/chevron_left:",
                  use_container_width=True,
                  on_click=_step_review_qid, args=(-1,))
    with nav_cols[1]:
        st.button("Next", icon=":material/chevron_right:",
                  use_container_width=True,
                  on_click=_step_review_qid, args=(1,))


# The question being reviewed
q = next(x for x in questions if x["id"] == selected)
prior_review = review_by_qid.get(selected, {})

st.markdown("---")

# ----- Question display -----
st.markdown(f"### {selected}  ·  {q.get('difficulty', '')}  ·  OCG-{q.get('min_schema_size', '?')}")
st.markdown(f"**Question text:**")
st.markdown(f"> {q.get('text', '')}")

with st.expander("Author notes", expanded=bool(q.get("notes"))):
    st.markdown(q.get("notes") or "_(no notes)_")

# ----- SQL -----
st.markdown("**Expected SQL:**")
sql_text = (q.get("expected_sql") or [""])[0] if isinstance(q.get("expected_sql"), list) \
           else q.get("expected_sql", "")
st.code(sql_text, language="sql")

# ----- Run -----
run_col1, run_col2 = st.columns([1, 4])
with run_col1:
    if st.button("Run SQL", icon=":material/play_arrow:",
                 type="primary", use_container_width=True):
        df, err, dt = run_sql(sql_text)
        if err:
            st.error(f"SQL error: {err}", icon=":material/error:")
        else:
            st.success(f"Returned {len(df)} rows in {dt:.2f}s.")
            st.dataframe(df, use_container_width=True, hide_index=True)
with run_col2:
    if q.get("ordered"):
        st.caption("Author marked **result is ordered** — verify ORDER BY captures the intended order.")


st.markdown("---")
st.markdown("### Review")

# ----- Review form -----
with st.form(f"review_form_{selected}"):
    rev_cols = st.columns(2)
    with rev_cols[0]:
        unambiguous = st.radio(
            "Is the question unambiguous?",
            options=["Yes", "No"],
            horizontal=True,
            index=0 if prior_review.get("unambiguous", True) else 1,
        )
        sql_runs = st.radio(
            "Does the SQL run cleanly?",
            options=["Yes", "No"],
            horizontal=True,
            index=0 if prior_review.get("sql_runs", True) else 1,
        )
        result_reasonable = st.radio(
            "Is the result reasonable?",
            options=["Yes", "No"],
            horizontal=True,
            index=0 if prior_review.get("result_reasonable", True) else 1,
        )
        difficulty_fair = st.radio(
            "Difficulty rating fair?",
            options=["Yes", "No"],
            horizontal=True,
            index=0 if prior_review.get("difficulty_fair", True) else 1,
        )

    with rev_cols[1]:
        recommendation = st.radio(
            "Recommendation",
            options=["Accept", "Revise", "Reject"],
            index=["Accept", "Revise", "Reject"].index(prior_review.get("recommendation", "Accept")),
        )
        ambiguity_note = st.text_area(
            "If ambiguous: describe the alternative interpretation",
            value=prior_review.get("ambiguity_note") or "",
            height=80,
        )
        alternative_sql = st.text_area(
            "Alternative SQL (if a different but valid SQL would change the result)",
            value=prior_review.get("alternative_sql") or "",
            height=110,
        )
        comment = st.text_area(
            "Free-form comment",
            value=prior_review.get("comment") or "",
            height=70,
        )

    submitted = st.form_submit_button("Save review", icon=":material/save:",
                                       type="primary")
    if submitted:
        review = {
            "question_id": selected,
            "reviewer": reviewer,
            "author": author,
            "unambiguous": unambiguous == "Yes",
            "sql_runs": sql_runs == "Yes",
            "result_reasonable": result_reasonable == "Yes",
            "difficulty_fair": difficulty_fair == "Yes",
            "recommendation": recommendation,
            "ambiguity_note": ambiguity_note.strip() or None,
            "alternative_sql": alternative_sql.strip() or None,
            "comment": comment.strip() or None,
            "reviewed_at": datetime.utcnow().isoformat(timespec="seconds"),
        }
        upsert_review(reviewer, author, review)
        st.success(f"Review saved for {selected}.", icon=":material/save:")
