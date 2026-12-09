"""OCG Benchmark — My Profile (Streamlit entry point).

Run with: streamlit run app/My_Profile.py

This is the landing page. It sets up shared state (annotator selector in
the sidebar) and shows a profile / welcome view. The other pages live in
pages/ and are picked up automatically by Streamlit.
"""

import os
import sys

import streamlit as st

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from app.lib.persist import ANNOTATORS, REVIEW_MAP, load_questions, load_reviews
from app.lib.quotas import quota_status, QUOTA_TOTAL


st.set_page_config(
    page_title="OCG Benchmark · My Profile",
    page_icon=":material/badge:",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ----------------------------------------------------------------------
#  Shared CSS — used by every page in the app.
# ----------------------------------------------------------------------

st.markdown(
    """
    <style>
      /* Headings: tighter spacing, slightly muted */
      h1, h2, h3, h4 { letter-spacing: -0.01em; }
      h1 { margin-bottom: 0.3rem; }
      h2 { color: #0f172a; }

      /* Cards */
      .ocg-card {
          background: #ffffff;
          border: 1px solid #e2e8f0;
          border-radius: 10px;
          padding: 1rem 1.25rem;
          margin-bottom: 0.75rem;
      }
      .ocg-card-muted {
          background: #f8fafc;
          border: 1px solid #e2e8f0;
          border-radius: 10px;
          padding: 0.85rem 1rem;
          margin-bottom: 0.75rem;
          font-size: 0.95rem;
      }

      /* Pill-style badges for tier and difficulty */
      .ocg-badge {
          display: inline-block;
          padding: 0.15rem 0.55rem;
          border-radius: 999px;
          font-size: 0.78rem;
          font-weight: 600;
          margin-right: 0.35rem;
      }
      .ocg-badge-14 { background: #dcfce7; color: #166534; }
      .ocg-badge-24 { background: #fef3c7; color: #92400e; }
      .ocg-badge-32 { background: #dbeafe; color: #1e40af; }
      .ocg-badge-easy      { background: #f1f5f9; color: #475569; }
      .ocg-badge-hard      { background: #fef3c7; color: #92400e; }
      .ocg-badge-veryhard  { background: #fee2e2; color: #991b1b; }

      /* Inline code blocks */
      div[data-testid="stMarkdownContainer"] code {
          background: #f1f5f9;
          color: #334155;
          padding: 0.1rem 0.35rem;
          border-radius: 4px;
          font-size: 0.92em;
      }

      /* Sidebar headings */
      [data-testid="stSidebar"] h2 { font-size: 1rem; }
      [data-testid="stSidebar"] h3 { font-size: 0.9rem; color: #475569; }

      /* Soften default Streamlit info / success / warning / error
         colours a touch for a more documentation-style feel */
      div[data-testid="stAlert"] {
          border-radius: 8px;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


# ----------------------------------------------------------------------
#  Sidebar: identity selector + progress snapshot.
# ----------------------------------------------------------------------

def _render_sidebar():
    st.sidebar.title("OCG Benchmark")
    st.sidebar.caption("Annotation tool")

    current = st.session_state.get("annotator", ANNOTATORS[0])
    selected = st.sidebar.selectbox(
        "Identity",
        ANNOTATORS,
        index=ANNOTATORS.index(current) if current in ANNOTATORS else 0,
        help=("Pick your name. The app remembers this for the session and "
              "uses it to load your question file."),
    )
    st.session_state["annotator"] = selected

    qs = load_questions(selected)
    status = quota_status(qs)
    st.sidebar.markdown("### Progress")
    st.sidebar.markdown(
        f"**{status['total']} / {status['total_target']}** questions written"
    )
    for tier in (14, 24, 32):
        ti = status['tier'][tier]
        st.sidebar.markdown(
            f"- OCG-{tier}: **{ti['done']} / {ti['target']}**"
        )

    st.sidebar.markdown("---")
    st.sidebar.caption("Light theme · DuckDB · YAML storage")


_render_sidebar()


# ----------------------------------------------------------------------
#  Main: profile + getting started.
# ----------------------------------------------------------------------

annotator = st.session_state.get("annotator", ANNOTATORS[0])
my_questions = load_questions(annotator)
my_status = quota_status(my_questions)

review_target = REVIEW_MAP.get(annotator)
review_target_qs = load_questions(review_target) if review_target else []
my_reviews = load_reviews(annotator, review_target) if review_target else []


st.title("My Profile")
st.caption(
    "Your workspace for authoring and reviewing benchmark questions on the "
    "OCG e-commerce schema."
)

st.markdown("---")

# Identity card + role summary
id_col, role_col = st.columns([1.4, 1])

with id_col:
    st.markdown(
        f"""
        <div class="ocg-card">
          <div style="color:#64748b; font-size:0.85rem; letter-spacing:0.04em;
                      text-transform:uppercase;">Logged in as</div>
          <div style="font-size:1.6rem; font-weight:600; margin-top:0.15rem;">
            {annotator}
          </div>
          <div style="color:#475569; font-size:0.92rem; margin-top:0.4rem;">
            Switch identity in the sidebar. Everything you write or review
            is keyed to the name selected there.
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with role_col:
    st.markdown(
        f"""
        <div class="ocg-card">
          <div style="color:#64748b; font-size:0.85rem; letter-spacing:0.04em;
                      text-transform:uppercase;">Review assignment</div>
          <div style="font-size:1.05rem; font-weight:500; margin-top:0.3rem;">
            {annotator} &rarr; reviews <b>{review_target or '—'}</b>
          </div>
          <div style="color:#475569; font-size:0.9rem; margin-top:0.35rem;">
            You will review the 30 questions written by
            <b>{review_target or 'no one (unassigned)'}</b>.
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# Snapshot metrics
st.markdown("### At a glance")
m_cols = st.columns(4)
with m_cols[0]:
    st.metric("My questions",
              f"{my_status['total']} / {QUOTA_TOTAL}")
with m_cols[1]:
    st.metric("OCG-14",
              f"{my_status['tier'][14]['done']} / {my_status['tier'][14]['target']}")
with m_cols[2]:
    st.metric("OCG-24",
              f"{my_status['tier'][24]['done']} / {my_status['tier'][24]['target']}")
with m_cols[3]:
    st.metric("OCG-32",
              f"{my_status['tier'][32]['done']} / {my_status['tier'][32]['target']}")

r_cols = st.columns(4)
with r_cols[0]:
    st.metric(
        f"Reviews of {review_target or '—'}",
        f"{len(my_reviews)} / {len(review_target_qs) if review_target_qs else 0}",
    )
with r_cols[1]:
    accept = sum(1 for r in my_reviews if r.get('recommendation') == 'Accept')
    st.metric("· Accept", str(accept))
with r_cols[2]:
    revise = sum(1 for r in my_reviews if r.get('recommendation') == 'Revise')
    st.metric("· Revise", str(revise))
with r_cols[3]:
    reject = sum(1 for r in my_reviews if r.get('recommendation') == 'Reject')
    st.metric("· Reject", str(reject))


st.markdown("---")

# Pages overview + contract
left, right = st.columns([1.6, 1])

with left:
    st.markdown(
        f"""
        ### Getting started

        1. **Onboarding** — read the domain overview, schema map, tier and
           difficulty rules, and the LLM-bulk-drafting prompt.
        2. **Schema Browser** — explore every table, column, and metric.
           Switch to the Diagram tab for an ER view of the filtered tables.
        3. **Write Questions** — the editor. Type a question, write the
           reference SQL, click *Run* to test it on DuckDB, click *Save*
           to commit it to your YAML file.
        4. **My Progress** — coverage matrix, business-area coverage, and
           per-question quality flags.
        5. **Review Mode** — read another annotator's questions and leave
           a structured review.
        6. **Submit** — pre-flight check, then generate the final YAML to
           email in.

        Use the sidebar to switch identity at any time.
        """
    )

with right:
    st.markdown(
        """
        <div class="ocg-card">
          <h4 style="margin-top: 0;">Your contract</h4>
          <p>Author <b>30 questions</b> across the three nested tiers:</p>
          <ul>
            <li><span class="ocg-badge ocg-badge-14">OCG-14</span> 12 — core schema</li>
            <li><span class="ocg-badge ocg-badge-24">OCG-24</span> 11 — must require a 24-tier table</li>
            <li><span class="ocg-badge ocg-badge-32">OCG-32</span> 7 — must require a 32-tier table</li>
          </ul>
          <p>Difficulty mix:
            <span class="ocg-badge ocg-badge-easy">5 easy</span>
            <span class="ocg-badge ocg-badge-hard">15 hard</span>
            <span class="ocg-badge ocg-badge-veryhard">10 very_hard</span>
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("---")

st.markdown(
    """
    #### When in doubt
    - **Don't invent business knowledge.** If the question can't be answered
      from the schema alone, drop it.
    - **Test your SQL before saving.** The editor has a *Run* button — use it.
    - **Be explicit about ambiguity.** State rounding precision, ordering,
      whether cancelled / returned items are included.
    - **Stay in your tier when possible.** Don't pad a 14-tier question with
      an irrelevant 32-tier table just to hit a quota.
    """
)
