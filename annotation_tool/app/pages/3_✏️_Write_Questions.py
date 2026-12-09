"""Write Questions — the editor.

Left column: list of the annotator's questions. Right column: editor for the
selected (or new) question, with live SQL execution.
"""

import os
import sys
from datetime import datetime

import streamlit as st

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from app.lib.duck import run_sql
from app.lib.persist import (
    ANNOTATORS, load_questions, upsert_question, delete_question,
    next_question_id, question_template,
)
from app.lib.quotas import quota_status, QUOTA_PER_TIER, QUOTA_PER_DIFFICULTY
from app.lib.tier import infer_tier, validate_tier, extract_tables


st.set_page_config(page_title="Write Questions · OCG Benchmark",
                   page_icon=":material/edit_note:", layout="wide")


# ----------------------------------------------------------------------
#  Identity & state
# ----------------------------------------------------------------------

annotator = st.session_state.get("annotator", ANNOTATORS[0])

st.title("Write Questions")
st.caption(f"Editing as **{annotator}**. Switch identity in the sidebar.")


# Editor state — which question is currently being edited
if "edit_qid" not in st.session_state:
    st.session_state["edit_qid"] = None  # None means "new question form"


# ----------------------------------------------------------------------
#  Helpers
# ----------------------------------------------------------------------

def _diff_emoji(d: str) -> str:
    return {"easy": "🟦", "hard": "🟨", "very_hard": "🟥"}.get(d, "⬜")

def _tier_emoji(t: int) -> str:
    return {14: "🟢", 24: "🟡", 32: "🔵"}.get(t, "⚪")

def _truncate(s: str, n: int = 60) -> str:
    s = (s or "").strip().replace("\n", " ")
    return s if len(s) <= n else s[:n - 1] + "…"


def _save_question(form: dict) -> None:
    form["updated_at"] = datetime.utcnow().isoformat(timespec="seconds")
    if not form.get("id"):
        form["id"] = next_question_id(annotator)
        form["created_at"] = form["updated_at"]
    upsert_question(annotator, form)
    st.session_state["edit_qid"] = form["id"]
    st.success(f"Saved {form['id']}.", icon=":material/save:")


def _new_question_form() -> dict:
    return question_template(annotator)


# ----------------------------------------------------------------------
#  Sidebar (within the page) — quota progress block
# ----------------------------------------------------------------------

questions = load_questions(annotator)
status = quota_status(questions)


# ----------------------------------------------------------------------
#  Layout: left list + right editor
# ----------------------------------------------------------------------

list_col, edit_col = st.columns([1, 2])

# ----- LEFT: question list -----
with list_col:
    st.markdown("### My questions")

    # New-question button
    if st.button("New question", icon=":material/add:",
                 use_container_width=True):
        st.session_state["edit_qid"] = None
        st.rerun()

    # Sortable list
    if not questions:
        st.info("No questions yet — click **New question** above to start.")
    else:
        for q in questions:
            qid = q["id"]
            tier = q.get("min_schema_size", 14)
            diff = q.get("difficulty", "hard")
            label = (
                f"{_tier_emoji(tier)} {_diff_emoji(diff)}  "
                f"**{qid}**  ·  {_truncate(q.get('text', ''), 50)}"
            )
            if st.button(label, key=f"select_{qid}", use_container_width=True):
                st.session_state["edit_qid"] = qid
                st.rerun()

    # Quick quota recap below the list
    st.markdown("---")
    st.markdown("##### Quota progress")
    for tier in (14, 24, 32):
        ti = status["tier"][tier]
        pct = ti["pct"]
        st.markdown(
            f"{_tier_emoji(tier)} **OCG-{tier}**: "
            f"{ti['done']} / {ti['target']}  "
            f"({pct}%)"
        )
        st.progress(min(1.0, ti["done"] / max(1, ti["target"])))

# ----- RIGHT: editor -----
with edit_col:
    edit_qid = st.session_state.get("edit_qid")
    is_new = edit_qid is None

    if is_new:
        form = _new_question_form()
        st.markdown("### New question")
    else:
        form = next((q for q in questions if q["id"] == edit_qid), None)
        if form is None:
            st.warning("Question no longer exists. Showing new form.")
            form = _new_question_form()
            is_new = True
            st.markdown("### New question")
        else:
            st.markdown(f"### Editing `{edit_qid}`")

    # Form widgets keyed by qid. Each widget has a SHADOW session_state key
    # (prefix `_p_`) that is never a widget key — Streamlit does not garbage-
    # collect non-widget keys on page navigation, so the shadow survives a
    # trip to Schema Browser and back. The widget reads `value=` from the
    # shadow on each render; after the widget renders, we mirror the widget's
    # current value back into the shadow.
    key_prefix = form.get("id") or "_new"

    _form_sql_default = (
        (form.get("expected_sql") or [""])[0]
        if isinstance(form.get("expected_sql"), list)
        else form.get("expected_sql", "")
    )
    _shadows = {
        "text":    (f"_p_text_{key_prefix}",    form.get("text", "")),
        "diff":    (f"_p_diff_{key_prefix}",    form.get("difficulty", "hard")),
        "tier":    (f"_p_tier_{key_prefix}",    form.get("min_schema_size", 14)),
        "ordered": (f"_p_ordered_{key_prefix}", bool(form.get("ordered", False))),
        "sql":     (f"_p_sql_{key_prefix}",     _form_sql_default),
        "notes":   (f"_p_notes_{key_prefix}",   form.get("notes", "")),
    }
    for _, (skey, default) in _shadows.items():
        if skey not in st.session_state:
            st.session_state[skey] = default

    text = st.text_area(
        "Question text",
        value=st.session_state[_shadows["text"][0]],
        height=110,
        key=f"text_{key_prefix}",
        placeholder=(
            "e.g. For each carrier, what is the average review rating of "
            "products shipped by that carrier? Round to 2 decimals. Order by "
            "rating descending."
        ),
    )
    st.session_state[_shadows["text"][0]] = text

    meta_cols = st.columns(3)
    with meta_cols[0]:
        difficulty = st.selectbox(
            "Difficulty",
            options=["easy", "hard", "very_hard"],
            index=["easy", "hard", "very_hard"].index(
                st.session_state[_shadows["diff"][0]]),
            key=f"diff_{key_prefix}",
        )
        st.session_state[_shadows["diff"][0]] = difficulty
    with meta_cols[1]:
        min_schema = st.selectbox(
            "Min schema tier",
            options=[14, 24, 32],
            index=[14, 24, 32].index(st.session_state[_shadows["tier"][0]]),
            help=(
                "The smallest tier on which this question can run. "
                "Must match the SQL — if your SQL references a 32-only table, "
                "the tier must be 32."
            ),
            key=f"tier_{key_prefix}",
        )
        st.session_state[_shadows["tier"][0]] = min_schema
    with meta_cols[2]:
        ordered = st.checkbox(
            "Result is ordered",
            value=st.session_state[_shadows["ordered"][0]],
            help="Tick this if the question implies a specific row order (e.g. 'top 5', 'highest rating first').",
            key=f"ordered_{key_prefix}",
        )
        st.session_state[_shadows["ordered"][0]] = ordered

    sql = st.text_area(
        "Expected SQL",
        value=st.session_state[_shadows["sql"][0]],
        height=240,
        key=f"sql_{key_prefix}",
        help="Single SQL statement. End with a semicolon if you want, but DuckDB doesn't require it.",
    )
    st.session_state[_shadows["sql"][0]] = sql

    notes = st.text_area(
        "Notes (optional)",
        value=st.session_state[_shadows["notes"][0]],
        height=70,
        key=f"notes_{key_prefix}",
        placeholder=(
            "Mention edge cases you considered, alternative interpretations you "
            "ruled out, or anything a reviewer should know."
        ),
    )
    st.session_state[_shadows["notes"][0]] = notes

    # Action buttons row
    action_cols = st.columns([1, 1, 1, 3])
    with action_cols[0]:
        run_clicked = st.button("Run SQL", icon=":material/play_arrow:",
                                type="primary", use_container_width=True)
    with action_cols[1]:
        save_clicked = st.button("Save", icon=":material/save:",
                                  use_container_width=True)
    with action_cols[2]:
        if not is_new:
            delete_clicked = st.button("Delete", icon=":material/delete:",
                                        use_container_width=True)
        else:
            delete_clicked = False

    # ---- Tier inference & validation ----
    tier_msg_box = st.empty()
    inferred = infer_tier(sql) if sql.strip() else None
    if inferred is not None:
        ok, msg = validate_tier(min_schema, sql)
        tables_used = sorted(extract_tables(sql))
        with tier_msg_box.container():
            colA, colB = st.columns([2, 3])
            with colA:
                st.markdown(
                    f"**Inferred tier from SQL**: {_tier_emoji(inferred)} OCG-{inferred}"
                )
                st.markdown(
                    f"**Tables used**: {', '.join(f'`{t}`' for t in tables_used)}"
                )
            with colB:
                if ok:
                    st.info(msg, icon=":material/info:")
                else:
                    st.error(msg, icon=":material/error:")

    # ---- Run SQL ----
    if run_clicked:
        if not sql.strip():
            st.warning("Write a SQL query first.")
        else:
            df, err, dt = run_sql(sql)
            if err:
                st.error(f"SQL error: {err}", icon=":material/error:")
            elif df is None or df.empty:
                st.warning(f"Query ran in {dt:.2f}s but returned 0 rows.",
                           icon=":material/warning:")
            else:
                st.success(
                    f"Query ran in {dt:.2f}s, returned {len(df)} rows "
                    f"(showing first {min(100, len(df))}).",
                    icon=":material/check_circle:",
                )
                st.dataframe(df, use_container_width=True, hide_index=True)

    # ---- Save ----
    if save_clicked:
        if not text.strip():
            st.error("Question text is empty.", icon=":material/error:")
        elif not sql.strip():
            st.error("Expected SQL is empty.", icon=":material/error:")
        else:
            # Validate SQL runs
            df, err, dt = run_sql(sql)
            if err:
                st.error(f"Cannot save: SQL has an error — {err}",
                         icon=":material/error:")
            else:
                form["text"] = text.strip()
                form["difficulty"] = difficulty
                form["min_schema_size"] = min_schema
                form["ordered"] = ordered
                form["expected_sql"] = [sql.strip()]
                form["notes"] = notes.strip()
                form["author"] = annotator
                form["status"] = "draft"
                _save_question(form)
                st.rerun()

    # ---- Delete ----
    if delete_clicked:
        delete_question(annotator, edit_qid)
        st.session_state["edit_qid"] = None
        st.rerun()
