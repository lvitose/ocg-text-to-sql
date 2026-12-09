"""Submit — pre-flight checks + write final YAMLs the annotator emails.

Two tabs:
  - 📝 My questions   — submit your own 30 questions
  - 🔍 My reviews     — submit your reviews of your assigned author
"""

import os
import sys
from datetime import datetime

import pandas as pd
import streamlit as st
import yaml

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
SUBMISSIONS_DIR = os.path.join(_REPO_ROOT, "submissions")

from app.lib.duck import run_sql
from app.lib.persist import (
    ANNOTATORS, REVIEW_MAP, load_questions, load_reviews,
    annotator_file, review_file,
)
from app.lib.quotas import quota_status, QUOTA_PER_TIER, QUOTA_TOTAL
from app.lib.tier import infer_tier


# ----------------------------------------------------------------------
#  Submission destination — change this to your real email if needed.
# ----------------------------------------------------------------------
SUBMISSION_EMAIL = "vitosevicluka@gmail.com"


st.set_page_config(page_title="Submit · OCG Benchmark",
                   page_icon=":material/send:", layout="wide")


annotator = st.session_state.get("annotator", ANNOTATORS[0])

st.title("Submit")
st.caption(
    f"Submitting as **{annotator}**. Generate the final YAML in either tab, "
    f"then email it to `{SUBMISSION_EMAIL}`."
)


tab_questions, tab_reviews = st.tabs(
    ["My questions", "My reviews"]
)


# ======================================================================
#  Tab 1 — Questions
# ======================================================================
with tab_questions:
    questions = load_questions(annotator)
    status = quota_status(questions)

    st.markdown(f"#### Submitting `questions/{annotator}.yaml`")

    if not questions:
        st.info(
            "You haven't written any questions yet — go to "
            "**✏️ Write Questions** first."
        )
    else:
        st.markdown("##### Pre-flight check")

        errors: list[str] = []
        warnings_: list[str] = []

        if status["total"] < QUOTA_TOTAL:
            warnings_.append(
                f"You have **{status['total']} / {QUOTA_TOTAL}** questions — "
                f"below the target. You can still submit, but please flag "
                f"it in your email."
            )
        elif status["total"] > QUOTA_TOTAL:
            warnings_.append(
                f"You have **{status['total']} / {QUOTA_TOTAL}** questions — "
                "over the target. That's fine, just confirms the surplus is "
                "intentional."
            )

        for tier in (14, 24, 32):
            ti = status["tier"][tier]
            if ti["done"] < ti["target"]:
                warnings_.append(
                    f"OCG-{tier}: **{ti['done']} / {ti['target']}** — "
                    f"missing {ti['target'] - ti['done']}."
                )

        st.caption("Re-running every SQL to catch breakage from data updates…")
        sql_results = []
        prog = st.progress(0.0)
        for i, q in enumerate(questions, 1):
            sql_text = (q.get("expected_sql") or [""])[0] \
                if isinstance(q.get("expected_sql"), list) \
                else (q.get("expected_sql") or "")
            if not (q.get("text") or "").strip():
                errors.append(f"`{q['id']}`: empty question text.")
            if not sql_text.strip():
                errors.append(f"`{q['id']}`: empty SQL.")
                sql_results.append((q["id"], "empty", 0, 0.0))
                prog.progress(i / len(questions))
                continue
            df, err, dt = run_sql(sql_text)
            if err:
                errors.append(f"`{q['id']}`: SQL error — {err[:140]}")
                sql_results.append((q["id"], f"error: {err[:60]}", 0, dt))
            elif df is None or df.empty:
                warnings_.append(f"`{q['id']}`: SQL ran but returned 0 rows.")
                sql_results.append((q["id"], "0 rows", 0, dt))
            else:
                sql_results.append((q["id"], "ok", len(df), dt))
            declared = q.get("min_schema_size", 14)
            inferred = infer_tier(sql_text)
            if inferred and declared < inferred:
                errors.append(
                    f"`{q['id']}`: declared OCG-{declared} but SQL needs "
                    f"OCG-{inferred}."
                )
            prog.progress(i / len(questions))
        prog.empty()

        pf_cols = st.columns(3)
        with pf_cols[0]:
            st.metric("Total questions", f"{status['total']} / {QUOTA_TOTAL}")
        with pf_cols[1]:
            n_ok = sum(1 for _, s, *_ in sql_results if s == "ok")
            st.metric("SQL runs cleanly", f"{n_ok} / {len(questions)}")
        with pf_cols[2]:
            st.metric("Hard errors", str(len(errors)))

        if errors:
            st.error(
                "**Hard errors — fix these before submitting:**\n\n"
                + "\n".join(f"- {e}" for e in errors),
                icon=":material/error:",
            )
        elif warnings_:
            st.warning(
                "**Warnings — you can still submit but please review:**\n\n"
                + "\n".join(f"- {w}" for w in warnings_),
                icon=":material/warning:",
            )
        else:
            st.success("All checks passed. Ready to submit.",
                       icon=":material/check_circle:")

        with st.expander("Per-question result detail", expanded=False):
            rdf = pd.DataFrame(sql_results,
                                columns=["ID", "Status", "Rows", "Time (s)"])
            rdf["Time (s)"] = rdf["Time (s)"].round(3)
            st.dataframe(rdf, use_container_width=True, hide_index=True)

        st.markdown("---")
        st.markdown("##### Submit")

        if errors:
            st.info("Submission disabled until hard errors are fixed.")
        else:
            payload_path = annotator_file(annotator)
            if os.path.exists(payload_path):
                with open(payload_path, 'rb') as f:
                    yaml_bytes = f.read()
            else:
                yaml_bytes = yaml.safe_dump(
                    sorted(questions, key=lambda q: q.get("id", "")),
                    sort_keys=False, allow_unicode=True,
                    default_flow_style=False
                ).encode()

            today = datetime.utcnow().strftime("%Y-%m-%d")
            filename = f"{annotator}_{today}.yaml"
            final_path = os.path.join(SUBMISSIONS_DIR, filename)

            submit_clicked = st.button(
                "Submit — generate final questions YAML",
                icon=":material/upload:",
                type="primary",
                key="submit_questions",
            )

            if submit_clicked:
                os.makedirs(SUBMISSIONS_DIR, exist_ok=True)
                with open(final_path, "wb") as f:
                    f.write(yaml_bytes)
                st.session_state["q_submitted_path"] = final_path
                st.session_state["q_submitted_at"] = (
                    datetime.utcnow().isoformat(timespec="seconds")
                )

            if st.session_state.get("q_submitted_path") == final_path \
                    and os.path.exists(final_path):
                submitted_at = st.session_state.get("q_submitted_at", "")
                st.success(
                    f"Final YAML generated at **{submitted_at} UTC**.",
                    icon=":material/check_circle:",
                )
                st.markdown("**Where is the file?**")
                st.code(final_path, language="text")
                subject = (
                    f"[OCG benchmark] {annotator} — "
                    f"{status['total']} questions ({today})"
                )
                st.markdown(
                    f"**What to do next**\n"
                    f"1. Open your mail client and start a new message to "
                    f"**`{SUBMISSION_EMAIL}`**.\n"
                    f"2. Subject: `{subject}`\n"
                    f"3. **Attach the file** at the path above (drag from "
                    f"Finder, or *Attach File* → "
                    f"`submissions/{filename}`).\n"
                    f"4. Send."
                )
                with open(final_path, "rb") as f:
                    st.download_button(
                        label="Or download the file directly",
                        icon=":material/download:",
                        data=f.read(),
                        file_name=filename,
                        mime="application/x-yaml",
                        key="download_questions",
                    )
                with st.expander("Preview the YAML", expanded=False):
                    st.code(yaml_bytes.decode(), language="yaml")
            else:
                st.caption(
                    f"Click **Submit** to write `submissions/{filename}`, "
                    f"then email it to `{SUBMISSION_EMAIL}`."
                )


# ======================================================================
#  Tab 2 — Reviews
# ======================================================================
with tab_reviews:
    author = REVIEW_MAP.get(annotator)

    if not author:
        st.error(f"No review assignment found for {annotator}.")
        st.stop()

    st.markdown(
        f"#### Submitting `reviews/{annotator}_reviews_{author}.yaml`"
    )
    st.caption(
        f"Your review assignment: **{annotator}** reviews **{author}**'s "
        f"questions."
    )

    author_questions = load_questions(author)
    reviews = load_reviews(annotator, author)
    review_by_qid = {r.get("question_id"): r for r in reviews}

    if not author_questions:
        st.info(
            f"{author} hasn't submitted any questions yet — there's nothing "
            f"for you to review. Check back later."
        )
    elif not reviews:
        st.info(
            "You haven't reviewed any of {author}'s questions yet — go to "
            "**🔍 Review Mode** first.".format(author=author)
        )
    else:
        st.markdown("##### Pre-flight check")

        rev_errors: list[str] = []
        rev_warnings: list[str] = []

        # Coverage: did the reviewer review every question?
        missing = [q["id"] for q in author_questions
                   if q["id"] not in review_by_qid]
        if missing:
            rev_warnings.append(
                f"You haven't reviewed **{len(missing)}** of "
                f"{author}'s {len(author_questions)} questions: "
                + ", ".join(f"`{m}`" for m in missing[:8])
                + ("…" if len(missing) > 8 else "")
            )

        # Sanity: each review must point to an existing question and have
        # mandatory fields filled.
        rec_counts = {"Accept": 0, "Revise": 0, "Reject": 0}
        unambiguous_counts = {True: 0, False: 0}
        for r in reviews:
            qid = r.get("question_id")
            if qid not in {q["id"] for q in author_questions}:
                rev_errors.append(
                    f"Review for `{qid}` references a question that no "
                    f"longer exists in {author}'s set."
                )
            rec = r.get("recommendation")
            if rec not in rec_counts:
                rev_errors.append(
                    f"Review for `{qid}`: missing or invalid recommendation."
                )
            else:
                rec_counts[rec] += 1
            unamb = r.get("unambiguous")
            if isinstance(unamb, bool):
                unambiguous_counts[unamb] += 1
            # Encourage a comment on Revise/Reject
            if rec in ("Revise", "Reject"):
                if not (r.get("comment") or "").strip() \
                        and not (r.get("ambiguity_note") or "").strip():
                    rev_warnings.append(
                        f"Review for `{qid}` is **{rec}** but has no "
                        f"comment or ambiguity note — the author won't know "
                        f"what to fix."
                    )

        m_cols = st.columns(4)
        with m_cols[0]:
            st.metric("Reviews done",
                       f"{len(reviews)} / {len(author_questions)}")
        with m_cols[1]:
            st.metric("Accept", str(rec_counts["Accept"]))
        with m_cols[2]:
            st.metric("Revise", str(rec_counts["Revise"]))
        with m_cols[3]:
            st.metric("Reject", str(rec_counts["Reject"]))

        if rev_errors:
            st.error(
                "**Hard errors — fix these before submitting:**\n\n"
                + "\n".join(f"- {e}" for e in rev_errors),
                icon=":material/error:",
            )
        elif rev_warnings:
            st.warning(
                "**Warnings — you can still submit but please review:**\n\n"
                + "\n".join(f"- {w}" for w in rev_warnings),
                icon=":material/warning:",
            )
        else:
            st.success("All checks passed. Ready to submit.",
                       icon=":material/check_circle:")

        with st.expander("Per-review summary", expanded=False):
            rrows = []
            for r in reviews:
                rrows.append({
                    "Question": r.get("question_id"),
                    "Recommendation": r.get("recommendation"),
                    "Unambiguous": r.get("unambiguous"),
                    "SQL runs": r.get("sql_runs"),
                    "Has alt SQL": bool((r.get("alternative_sql") or "").strip()),
                    "Reviewed at": r.get("reviewed_at"),
                })
            st.dataframe(pd.DataFrame(rrows),
                          use_container_width=True, hide_index=True)

        st.markdown("---")
        st.markdown("##### Submit")

        if rev_errors:
            st.info("Submission disabled until hard errors are fixed.")
        else:
            r_payload_path = review_file(annotator, author)
            if os.path.exists(r_payload_path):
                with open(r_payload_path, 'rb') as f:
                    r_yaml_bytes = f.read()
            else:
                r_yaml_bytes = yaml.safe_dump(
                    reviews, sort_keys=False, allow_unicode=True,
                    default_flow_style=False
                ).encode()

            today = datetime.utcnow().strftime("%Y-%m-%d")
            r_filename = f"{annotator}_reviews_{author}_{today}.yaml"
            r_final_path = os.path.join(SUBMISSIONS_DIR, r_filename)

            r_submit_clicked = st.button(
                "Submit — generate final reviews YAML",
                icon=":material/upload:",
                type="primary",
                key="submit_reviews",
            )

            if r_submit_clicked:
                os.makedirs(SUBMISSIONS_DIR, exist_ok=True)
                with open(r_final_path, "wb") as f:
                    f.write(r_yaml_bytes)
                st.session_state["r_submitted_path"] = r_final_path
                st.session_state["r_submitted_at"] = (
                    datetime.utcnow().isoformat(timespec="seconds")
                )

            if st.session_state.get("r_submitted_path") == r_final_path \
                    and os.path.exists(r_final_path):
                submitted_at = st.session_state.get("r_submitted_at", "")
                st.success(
                    f"Final reviews YAML generated at **{submitted_at} UTC**.",
                    icon=":material/check_circle:",
                )
                st.markdown("**Where is the file?**")
                st.code(r_final_path, language="text")
                r_subject = (
                    f"[OCG benchmark] {annotator} reviews of {author} — "
                    f"{len(reviews)} reviews ({today})"
                )
                st.markdown(
                    f"**What to do next**\n"
                    f"1. Open your mail client and start a new message to "
                    f"**`{SUBMISSION_EMAIL}`**.\n"
                    f"2. Subject: `{r_subject}`\n"
                    f"3. **Attach the file** at the path above (drag from "
                    f"Finder, or *Attach File* → "
                    f"`submissions/{r_filename}`).\n"
                    f"4. Send."
                )
                with open(r_final_path, "rb") as f:
                    st.download_button(
                        label="Or download the file directly",
                        icon=":material/download:",
                        data=f.read(),
                        file_name=r_filename,
                        mime="application/x-yaml",
                        key="download_reviews",
                    )
                with st.expander("Preview the YAML", expanded=False):
                    st.code(r_yaml_bytes.decode(), language="yaml")
            else:
                st.caption(
                    f"Click **Submit** to write `submissions/{r_filename}`, "
                    f"then email it to `{SUBMISSION_EMAIL}`."
                )
