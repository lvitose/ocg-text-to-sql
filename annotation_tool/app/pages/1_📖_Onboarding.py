"""Onboarding page — read this once before writing anything."""

import os
import sys

import streamlit as st

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from app.lib.persist import ANNOTATORS
from app.lib.schema import (
    SCHEMA_TABLES, EXTENSION_24_ONLY, EXTENSION_32_ONLY, BUSINESS_AREAS
)


st.set_page_config(page_title="Onboarding · OCG Benchmark",
                   page_icon=":material/menu_book:", layout="wide")

annotator = st.session_state.get("annotator", ANNOTATORS[0])

st.title("Onboarding")
st.caption("Read this once before writing your first question.")

# ============================================================================
#  1. Domain
# ============================================================================
st.markdown("## 1. The OCG domain")
st.markdown(
    """
    OCG is a fictitious mid-sized European e-commerce company that sells
    physical products both directly to consumers and through partner channels.
    It operates a catalogue of 600 SKUs across 36 brands and 7 top-level
    categories, sourced from 19 suppliers across 6 countries. The dataset
    spans a 24-month window — January 2024 through December 2025 — during
    which the company recorded:

    - **3,107 customer orders** (~12% with split shipments)
    - **3,132 shipments** across 5 carriers
    - **14,748 product reviews**
    - **75 marketing campaigns** with attribution data
    - **263 CRM contracts** (drafts, active, expired, renewed) signed by employees
    - **Loyalty programme** with bronze / silver / gold / platinum tiers

    Every business question in the benchmark must be answerable purely from
    this schema — do not rely on outside knowledge or assumptions about real
    companies named in the data.
    """
)

# ============================================================================
#  2. Schema map
# ============================================================================
st.markdown("## 2. Schema map: 7 business areas")

cols = st.columns(2)
for i, (area, tables) in enumerate(BUSINESS_AREAS.items()):
    with cols[i % 2]:
        st.markdown(
            f"""
            <div class="ocg-card">
              <h4 style="margin: 0 0 0.4rem 0;">{area}</h4>
              <p style="margin: 0; color: #475569; font-size: 0.92rem;">
              {", ".join(f"<code>{t}</code>" for t in tables)}
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.info(
    "Use the **Schema Browser** page (next in the sidebar) to drill into "
    "the columns, foreign keys, sample rows, and metric definitions of any "
    "table.",
    icon=":material/info:",
)

# ============================================================================
#  3. The three tiers
# ============================================================================
st.markdown("## 3. The three schema tiers (nested)")

st.markdown(
    """
    The benchmark splits the 32-table schema into three nested tiers. A
    question is assigned to the smallest tier in which all its required
    tables exist. Larger tiers contain every table from smaller ones, plus
    an *extension* of new tables.
    """
)

t_cols = st.columns(3)

with t_cols[0]:
    st.markdown(
        f"""
        <div class="ocg-card">
          <h4 style="margin-top: 0;">
            <span class="ocg-badge ocg-badge-14">OCG-14</span> Core
          </h4>
          <p>{len(SCHEMA_TABLES[14])} tables — Core commerce, suppliers,
          fulfilment, reviews, web events. Everything an early-stage shop
          needs to record sales and ship orders.</p>
          <p style="font-size: 0.85rem; color: #64748b;">A question that uses
          only these tables is a 14-tier question. It runs on all three
          tiers (14, 24, 32).</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with t_cols[1]:
    st.markdown(
        f"""
        <div class="ocg-card">
          <h4 style="margin-top: 0;">
            <span class="ocg-badge ocg-badge-24">OCG-24</span> + Marketing /
            Finance / Ops
          </h4>
          <p>Adds {len(EXTENSION_24_ONLY)} tables: marketing campaigns and
          attribution, payments and currency, GL entries, employees,
          warehouse shifts, incidents, GDPR.</p>
          <p style="font-size: 0.85rem; color: #64748b;">A question that
          uses any of these is a 24-tier question. It runs on tiers 24 and
          32 only.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with t_cols[2]:
    st.markdown(
        f"""
        <div class="ocg-card">
          <h4 style="margin-top: 0;">
            <span class="ocg-badge ocg-badge-32">OCG-32</span> + CRM /
            Loyalty
          </h4>
          <p>Adds {len(EXTENSION_32_ONLY)} tables: full CRM pipeline (leads,
          opportunities, activities, quotes, contracts, pipeline history)
          and the loyalty programme (members, transactions).</p>
          <p style="font-size: 0.85rem; color: #64748b;">A question that
          uses any of these is a 32-tier question. It runs only on
          OCG-32.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with st.expander("Show full extension table lists"):
    e_cols = st.columns(2)
    with e_cols[0]:
        st.markdown("**OCG-24 extension tables:**")
        for t in EXTENSION_24_ONLY:
            st.markdown(f"- `{t}`")
    with e_cols[1]:
        st.markdown("**OCG-32 extension tables:**")
        for t in EXTENSION_32_ONLY:
            st.markdown(f"- `{t}`")

# ============================================================================
#  4. Your contract
# ============================================================================
st.markdown("## 4. Your contract")
st.markdown(
    """
    Each annotator writes **30 questions** distributed across tiers and
    difficulty levels. Tier and difficulty are *both* mandatory — the app
    will warn you if you drift from the targets.
    """
)

q_cols = st.columns(2)
with q_cols[0]:
    st.markdown(
        """
        ### Tier quota (mandatory)

        | Tier | Questions | Notes |
        |---|---|---|
        | 🟢 OCG-14 | **12** | answerable on core schema |
        | 🟡 OCG-24 | **11** | must require a 24-extension table |
        | 🔵 OCG-32 | **7** | must require a 32-extension table |
        | **Total** | **30** | |
        """
    )

with q_cols[1]:
    st.markdown(
        """
        ### Difficulty quota (rough — ±2 OK)

        | Difficulty | Questions | Examples |
        |---|---|---|
        | easy | 5 | single-table aggregations, simple filters |
        | hard | 15 | 2–4 table joins, derived metrics |
        | very_hard | 10 | composite scorecards, fan-out, time-slicing |
        """
    )

st.warning(
    "A question is **OCG-24** only if its expected SQL references at least one "
    "table from the OCG-24 extension list. Same rule for OCG-32. Don't mark "
    "a question as a higher tier just to fill quota — the editor checks this "
    "automatically.",
    icon=":material/warning:",
)

# ============================================================================
#  5. Sample questions per tier
# ============================================================================
st.markdown("## 5. Sample questions per tier")

st.markdown(
    """
    Use these as calibration. Each shows a fully-specified question, an
    expected SQL, and the rationale for the difficulty / tier rating.
    """
)

with st.expander("OCG-14 · easy — single-table aggregation"):
    st.markdown(
        """
        **Question.** *"How many non-cancelled orders are in the database?"*

        **Expected SQL.**
        ```sql
        SELECT COUNT(*) AS order_count
        FROM g_orders
        WHERE is_cancelled = FALSE
        ```

        **Why easy.** Single table, single aggregation, single filter.
        No joins. No ordering matters because there is one row.

        **Why 14-tier.** `g_orders` is in the OCG-14 core tables.
        """
    )

with st.expander("OCG-14 · hard — multi-table join with derived metric"):
    st.markdown(
        """
        **Question.** *"What is the average review rating per top-level
        product category? Round to 2 decimals. Order by rating
        descending."*

        **Expected SQL.**
        ```sql
        SELECT p.top_category_label,
               ROUND(AVG(r.rating), 2) AS avg_rating
        FROM product_reviews r
        JOIN g_products p ON r.group_id = p.group_id
        GROUP BY p.top_category_label
        ORDER BY avg_rating DESC
        ```

        **Why hard.** Two-table join, AVG aggregation, explicit rounding,
        explicit ordering. Fan-out risk if products had multiple reviews —
        here it's correct because we aggregate AFTER the join.

        **Why 14-tier.** `product_reviews` and `g_products` are both
        OCG-14 core tables.
        """
    )

with st.expander("OCG-24 · hard — uses a marketing extension table"):
    st.markdown(
        """
        **Question.** *"For each marketing channel, what is the total
        attributed revenue from orders placed in 2025? Round to 2
        decimals."*

        **Expected SQL.**
        ```sql
        SELECT mc.channel,
               ROUND(SUM(go.total_amount * ca.attribution_weight), 2) AS attributed_revenue
        FROM campaign_attributions ca
        JOIN marketing_campaigns mc ON ca.campaign_id = mc.campaign_id
        JOIN g_orders go ON ca.order_id = go.order_id
        WHERE EXTRACT(YEAR FROM go.order_date) = 2025
          AND go.is_cancelled = FALSE
        GROUP BY mc.channel
        ORDER BY attributed_revenue DESC
        ```

        **Why 24-tier.** `campaign_attributions` and `marketing_campaigns`
        are 24-extension tables. `g_orders` is core but the question
        cannot be answered without the campaign tables.
        """
    )

with st.expander("OCG-32 · very_hard — composite CRM + loyalty question"):
    st.markdown(
        """
        **Question.** *"For customers who were originally acquired through
        CRM leads that converted in 2025 AND who are currently gold or
        platinum loyalty members, what is the total gross order revenue
        from non-cancelled orders? Round to 2 decimals."*

        **Expected SQL.**
        ```sql
        SELECT ROUND(SUM(go.total_amount), 2) AS total_revenue
        FROM g_orders go
        JOIN crm_leads cl ON go.customer_id = cl.converted_to_customer_id
        JOIN loyalty_members lm ON go.customer_id = lm.customer_id
        WHERE cl.status = 'converted'
          AND EXTRACT(YEAR FROM cl.converted_date) = 2025
          AND lm.tier IN ('gold', 'platinum')
          AND go.is_cancelled = FALSE
        ```

        **Why very_hard.** Three filter conditions, three-table join, time
        slicing, conditional `IN` filter on enum. Easy to get wrong by
        forgetting one of the cross-conditions.

        **Why 32-tier.** Both `crm_leads` and `loyalty_members` are
        32-extension tables.
        """
    )

# ============================================================================
#  6. Quality checklist
# ============================================================================
st.markdown("## 6. Quality checklists")

q_cols2 = st.columns(2)

with q_cols2[0]:
    st.markdown(
        """
        ### Question
        - [ ] Answerable from schema alone (no outside knowledge)
        - [ ] Single defensible interpretation
        - [ ] Output format specified (rounding, ordering, LIMIT)
        - [ ] Categorical labels match data exactly (`'completed'`, not `Completed`)
        - [ ] Date filters explicit (year, range — not "recent")
        - [ ] Edge cases stated (cancelled? returned? active products?)
        - [ ] ≤ 60 words, complete sentence
        """
    )

with q_cols2[1]:
    st.markdown(
        """
        ### Expected SQL
        - [ ] Runs without error on DuckDB (test with the *Run* button)
        - [ ] Returns at least one non-trivial row
        - [ ] Uses verbatim column names from schema
        - [ ] All question filters applied
        - [ ] No invented columns or tables
        - [ ] If question implies ordering, `ORDER BY` is present
        - [ ] If a named metric exists (e.g. `revenue_gross`), uses its definition
        """
    )

# ============================================================================
#  7. Bulk drafting with an LLM
# ============================================================================
st.markdown("## 7. Bulk drafting with an LLM (optional)")

st.markdown(
    """
    If you'd rather not type every question into the editor by hand, you can
    have an LLM draft a starting YAML for you. Then save it as
    `questions/<your_name>.yaml` in this project — the app reads that file
    on every reload, so your questions show up immediately in **✏️ Write
    Questions**, where you can review and edit each one before submitting.

    **Workflow:**

    1. Open Claude or ChatGPT.
    2. **Attach the three schema files** from the `schema/` folder of this
       repo: `table_descriptions.yaml`, `relationships.yaml`, `metrics.yaml`
       (or paste their contents directly into the chat).
    3. Paste the prompt below, replacing `<your_name>` with `luka`,
       `maksim`, `marko`, or `ratko`.
    4. Save the YAML output to `questions/<your_name>.yaml`.
    5. Open **✏️ Write Questions** in this app and verify each question runs
       — the LLM is fast but not always right, especially on JOIN paths
       and named metrics.
    """
)

ext_24 = "\n".join(f"   - {t}" for t in EXTENSION_24_ONLY)
ext_32 = "\n".join(f"   - {t}" for t in EXTENSION_32_ONLY)
core_14 = "\n".join(f"   - {t}" for t in sorted(SCHEMA_TABLES[14]))

llm_prompt = f"""\
ROLE
You are helping draft questions for a Text-to-SQL benchmark on a synthetic
e-commerce database called OCG.

INPUTS
I have attached three schema files:
  1. table_descriptions.yaml  — every table and column, with descriptions
  2. relationships.yaml       — primary keys, foreign keys, semantic labels
  3. metrics.yaml             — named business metrics with canonical SQL

Read all three carefully before generating anything. Build a mental model of:
  - what each table represents and its grain,
  - how tables join (use relationships.yaml; do not invent join keys),
  - which named metrics already exist (prefer them over re-deriving).

THE SCHEMA IS NESTED IN 3 TIERS
- OCG-14 (core, 14 tables):
{core_14}
- OCG-24 = OCG-14 + 10 extension tables:
{ext_24}
- OCG-32 = OCG-24 + 8 extension tables:
{ext_32}

A question's tier is the SMALLEST tier whose table set contains every table
the SQL references.

YOUR TASK
Draft 30 questions distributed as:
- 12 questions on OCG-14   (use only core tables)
- 11 questions on OCG-24   (each MUST reference at least one OCG-24 extension table)
-  7 questions on OCG-32   (each MUST reference at least one OCG-32 extension table)

Difficulty mix (rough; ±2 OK):
- 5 easy
- 15 hard
- 10 very_hard

DEFINITIONS
- easy:      single-table aggregation, simple filters, no joins
- hard:      2–4 table joins, derived metrics, time-slicing, explicit ordering
- very_hard: composite scorecards, fan-out-aware aggregation, multi-condition
             filters, window functions, conditional metrics

QUALITY RULES — every question must:
- be written in plain natural business language — the way a non-technical
  stakeholder would phrase the request,
- NEVER mention table names, column names, enum values, SQL keywords,
  CASE expressions, or other database/schema artefacts in the question
  text. The question text must NOT leak any part of the answer SQL,
- NEVER mention the expected output shape, computed value, or any hint
  that gives away the SQL plan (no "use a CASE", no "join through X",
  no "GROUP BY this", no naming a specific column, etc.),
- be answerable from the schema alone (no outside knowledge),
- have a single defensible interpretation,
- specify rounding / ordering / LIMIT explicitly when the answer
  requires it, but always in business language ("rounded to 2 decimals",
  "from highest to lowest"),
- use a metric from metrics.yaml when one applies, instead of re-deriving,
- have an `expected_sql` that runs cleanly on DuckDB and uses verbatim
  column and table names from the schema (the SQL DOES use real
  identifiers; only the question text must not),
- not duplicate other questions in the set (vary tables, angles, time windows).

If a question implies a specific row order ("top 5", "highest first",
"in chronological order"), include ORDER BY in the SQL and set ordered: true.

OUTPUT FORMAT
Return ONE YAML document and nothing else — a list of 30 dicts, exactly in
this shape (this is the format the annotation app reads from
`questions/<your_name>.yaml`):

```yaml
- id: <your_name>.001
  text: >-
    Question text. Write it as a single logical sentence; YAML's `>-` folds
    newlines into spaces.
  difficulty: easy            # easy | hard | very_hard
  min_schema_size: 14         # 14 | 24 | 32 — must match the SQL's true tier
  expected_sql:
    - |-
      select ...
      from ...
      where ...
  ordered: false              # true if the question implies a specific order
  notes: ''
  author: <your_name>         # luka | maksim | marko | ratko
  status: draft
  created_at: '2026-05-03T12:00:00'
  updated_at: '2026-05-03T12:00:00'
```

Number IDs sequentially: <your_name>.001 through <your_name>.030.
Use today's date for created_at and updated_at, ISO format,
seconds precision, no timezone (e.g. '2026-05-03T12:00:00').

Output the YAML and nothing else — no commentary before or after, no
explanations between questions. I will save it directly to
`questions/<your_name>.yaml` and review each question in the app.
"""

st.markdown(
    "**Copy this prompt** (use the copy icon in the top-right of the box):"
)
st.code(llm_prompt, language="markdown")

st.info(
    "**Treat the LLM output as a draft, not the final.** Open the saved file "
    "in **Write Questions** and run every SQL — LLMs are confident even "
    "when they hallucinate column names or invent join paths. The editor's "
    "tier validator and SQL runner are there to catch this before you submit.",
    icon=":material/warning:",
)


st.markdown("---")
st.success(
    "When you're ready, jump to **Schema Browser** in the sidebar to "
    "explore the tables, then **Write Questions** to start writing.",
    icon=":material/rocket_launch:",
)
