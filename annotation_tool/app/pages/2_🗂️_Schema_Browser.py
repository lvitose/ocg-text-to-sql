"""Schema Browser — search and inspect every table, column, and metric."""

import os
import sys

import pandas as pd
import streamlit as st

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from app.lib.duck import get_columns, get_sample_rows, count_rows, list_tables
from app.lib.schema import (
    SCHEMA_TABLES, EXTENSION_24_ONLY, EXTENSION_32_ONLY, BUSINESS_AREAS,
    table_to_area, table_min_tier,
    load_table_descriptions, load_relationships, load_metrics,
)


st.set_page_config(page_title="Schema Browser · OCG Benchmark",
                   page_icon=":material/schema:", layout="wide")


# ----------------------------------------------------------------------
#  Helpers
# ----------------------------------------------------------------------

def _tier_emoji(table: str) -> str:
    t = table_min_tier(table)
    return {14: "🟢", 24: "🟡", 32: "🔵"}.get(t, "⚪")


def _tier_badge_html(tier: int) -> str:
    cls = {14: "ocg-badge-14", 24: "ocg-badge-24", 32: "ocg-badge-32"}.get(tier, "")
    return f'<span class="ocg-badge {cls}">OCG-{tier}</span>'


_TIER_FILL = {14: "#dcfce7", 24: "#fef3c7", 32: "#dbeafe"}
_TIER_STROKE = {14: "#15803d", 24: "#b45309", 32: "#1d4ed8"}


def _dot_escape(s: str) -> str:
    return (s or "").replace('"', '\\"')


def _build_schema_dot(tables: list[str], relationships: dict, group_by_area: bool,
                       show_labels: bool) -> str:
    """Produce a Graphviz DOT string for an ER-style diagram of `tables`."""
    table_set = set(tables)
    lines = [
        'digraph schema {',
        '  rankdir=LR;',
        '  bgcolor="#ffffff";',
        '  node [shape=box, style="rounded,filled", fontname="Helvetica", '
        'fontsize=11, margin="0.15,0.08"];',
        '  edge [fontname="Helvetica", fontsize=9, color="#94a3b8", '
        'arrowsize=0.7];',
        '  graph [splines=true, overlap=false, nodesep=0.4, ranksep=0.7];',
    ]

    def _emit_node(t: str) -> str:
        tier = table_min_tier(t) or 32
        fill = _TIER_FILL[tier]
        stroke = _TIER_STROKE[tier]
        return (
            f'    "{t}" [label="{t}\\nOCG-{tier}", '
            f'fillcolor="{fill}", color="{stroke}", penwidth=1.4];'
        )

    if group_by_area:
        for i, (area, area_tables) in enumerate(BUSINESS_AREAS.items()):
            in_area = [t for t in area_tables if t in table_set]
            if not in_area:
                continue
            lines.append(f'  subgraph cluster_{i} {{')
            lines.append(f'    label="{_dot_escape(area)}";')
            lines.append('    style="rounded,dashed";')
            lines.append('    color="#cbd5e1";')
            lines.append('    fontcolor="#475569";')
            lines.append('    fontname="Helvetica-Bold";')
            for t in in_area:
                lines.append(_emit_node(t))
            lines.append('  }')
        # Tables with no business area
        orphans = [t for t in tables if not table_to_area(t)]
        for t in orphans:
            lines.append(_emit_node(t))
    else:
        for t in tables:
            lines.append(_emit_node(t))

    # Edges from FK relationships
    seen_edges: set[tuple[str, str, str]] = set()
    for src in tables:
        rels = (relationships.get(src) or {}).get('relationships') or []
        for r in rels:
            tgt = r.get('target')
            if tgt not in table_set or tgt == src:
                continue
            label = r.get('semantic_label', '') if show_labels else ''
            edge_key = (src, tgt, label)
            if edge_key in seen_edges:
                continue
            seen_edges.add(edge_key)
            card = r.get('cardinality', '')
            arrow = 'normal'
            head = 'normal'
            if card == 'one-to-many':
                head = 'crow'
            elif card == 'many-to-one':
                arrow = 'crow'
            elif card == 'many-to-many':
                arrow, head = 'crow', 'crow'
            attrs = [f'arrowtail={arrow}', f'arrowhead={head}', 'dir=both']
            if label:
                attrs.append(f'label="{_dot_escape(label)}"')
            lines.append(
                f'  "{src}" -> "{tgt}" [{", ".join(attrs)}];'
            )

    lines.append('}')
    return '\n'.join(lines)


def _render_table_detail(table_name: str, descriptions, relationships, metrics,
                          all_tables_in_db):
    info = descriptions.get(table_name, {}) or {}
    rels = relationships.get(table_name, {}) or {}
    tier = table_min_tier(table_name) or 32
    area = table_to_area(table_name) or "Other"

    # Header
    badge = _tier_badge_html(tier)
    st.markdown(
        f"## {table_name}  {badge}",
        unsafe_allow_html=True,
    )

    # Description + grain + row count
    desc = info.get('description', '_(no description in schema/table_descriptions.yaml)_')
    grain = rels.get('grain', '')
    pk = rels.get('primary_key', [])

    summary_cols = st.columns(3)
    with summary_cols[0]:
        st.markdown(f"**Business area**  \n{area}")
    with summary_cols[1]:
        if grain:
            st.markdown(f"**Grain**  \n{grain}")
        else:
            st.markdown("**Grain**  \n_(unspecified)_")
    with summary_cols[2]:
        if table_name in all_tables_in_db:
            try:
                n = count_rows(table_name)
                st.markdown(f"**Row count**  \n{n:,}")
            except Exception:
                st.markdown("**Row count**  \n—")
        else:
            st.markdown("**Row count**  \n_table not loaded in DuckDB_")

    if pk:
        st.markdown(f"**Primary key**: {', '.join(f'`{c}`' for c in pk)}")

    st.markdown(desc)

    # ----------- Columns -----------
    st.markdown("### Columns")
    yaml_columns = info.get('columns', {}) or {}

    if table_name in all_tables_in_db:
        try:
            duck_cols = get_columns(table_name)
            # duck DESCRIBE returns: column_name, column_type, null, key, default, extra
            duck_col_names = list(duck_cols['column_name'])
        except Exception as exc:
            duck_cols = pd.DataFrame()
            duck_col_names = []
            st.warning(f"Could not fetch columns from DuckDB: {exc}")
    else:
        duck_cols = pd.DataFrame()
        duck_col_names = list(yaml_columns.keys())

    # Build a unified table of columns
    fk_map = (rels.get('foreign_keys') or {})
    pk_set = set(pk)

    rows = []
    for col_name in duck_col_names or list(yaml_columns.keys()):
        dtype = ''
        if not duck_cols.empty and col_name in duck_cols['column_name'].values:
            dtype = duck_cols.loc[duck_cols['column_name'] == col_name, 'column_type'].iloc[0]
        flag = ''
        if col_name in pk_set:
            flag += 'PK '
        if col_name in fk_map:
            flag += f"FK→`{fk_map[col_name]}` "
        rows.append({
            'Column': col_name,
            'Type': dtype,
            'Flags': flag.strip(),
            'Description': yaml_columns.get(col_name, ''),
        })
    cols_df = pd.DataFrame(rows)
    st.dataframe(cols_df, use_container_width=True, hide_index=True)

    # ----------- Foreign-key relationships -----------
    related = rels.get('relationships', []) or []
    if related:
        st.markdown("### Foreign-key relationships")
        rel_rows = []
        for r in related:
            j = r.get('join', {}) or {}
            rel_rows.append({
                'Direction': '➜',
                'From': f"{table_name}.{j.get('source','')}",
                'To': f"{r.get('target','')}.{j.get('target','')}",
                'Cardinality': r.get('cardinality', ''),
                'Type': r.get('join_type', ''),
                'Semantic': r.get('semantic_label', ''),
            })
        st.dataframe(pd.DataFrame(rel_rows), use_container_width=True, hide_index=True)

    # ----------- Metrics that use this table -----------
    metric_uses = []
    for mname, mdef in metrics.items():
        m_tables = (mdef or {}).get('tables', []) or []
        if table_name in m_tables:
            metric_uses.append({
                'Metric': mname,
                'Calculation': mdef.get('calculation', ''),
                'Filters': mdef.get('filters', '') or '—',
            })
    if metric_uses:
        st.markdown("### Named metrics that use this table")
        st.dataframe(pd.DataFrame(metric_uses), use_container_width=True, hide_index=True)

    # ----------- Sample rows -----------
    if table_name in all_tables_in_db:
        with st.expander("Show 5 sample rows", expanded=False):
            try:
                sample = get_sample_rows(table_name, n=5)
                st.dataframe(sample, use_container_width=True, hide_index=True)
            except Exception as exc:
                st.warning(f"Could not fetch sample rows: {exc}")


# ----------------------------------------------------------------------
#  Page layout
# ----------------------------------------------------------------------

st.title("Schema Browser")
st.caption("Every table, every column, every metric — searchable and clickable.")

filt_cols = st.columns([1, 1, 2])
with filt_cols[0]:
    tier_filter = st.selectbox(
        "Tier",
        options=["All tiers", "OCG-14 only", "OCG-24 extension", "OCG-32 extension"],
        index=0,
    )
with filt_cols[1]:
    area_filter = st.selectbox(
        "Business area",
        options=["All areas"] + list(BUSINESS_AREAS.keys()),
        index=0,
    )
with filt_cols[2]:
    search = st.text_input(
        "Search tables / columns",
        placeholder="e.g. revenue, supplier, brand, ...",
        help="Substring match against table names, column names, and column descriptions.",
    ).strip().lower()


descriptions = load_table_descriptions()
relationships = load_relationships()
metrics = load_metrics()
try:
    all_tables_in_db = set(list_tables())
except Exception:
    all_tables_in_db = set()


# Apply filters
if tier_filter == "OCG-14 only":
    candidate_tables = list(SCHEMA_TABLES[14])
elif tier_filter == "OCG-24 extension":
    candidate_tables = list(EXTENSION_24_ONLY)
elif tier_filter == "OCG-32 extension":
    candidate_tables = list(EXTENSION_32_ONLY)
else:
    candidate_tables = list(SCHEMA_TABLES[32])

if area_filter != "All areas":
    candidate_tables = [t for t in candidate_tables
                         if t in BUSINESS_AREAS.get(area_filter, [])]


def _table_matches_search(t: str) -> bool:
    if not search:
        return True
    if search in t.lower():
        return True
    info = descriptions.get(t, {}) or {}
    if search in (info.get('description') or '').lower():
        return True
    for col, desc in (info.get('columns') or {}).items():
        if search in col.lower() or search in str(desc).lower():
            return True
    return False


candidate_tables = sorted(t for t in candidate_tables if _table_matches_search(t))


if not candidate_tables:
    st.warning("No tables match the current filters.")
    st.stop()


tab_detail, tab_diagram = st.tabs(["📋 Table detail", "🗺️ Schema diagram"])

with tab_detail:
    list_col, detail_col = st.columns([1, 2.2])

    with list_col:
        st.markdown(f"**{len(candidate_tables)} tables**")
        if "browser_selected_table" not in st.session_state \
                or st.session_state["browser_selected_table"] not in candidate_tables:
            st.session_state["browser_selected_table"] = candidate_tables[0]
        selected = st.radio(
            "Pick a table",
            options=candidate_tables,
            format_func=lambda t: f"{_tier_emoji(t)} {t}",
            label_visibility="collapsed",
            key="browser_selected_table",
        )

    with detail_col:
        _render_table_detail(selected, descriptions, relationships, metrics,
                             all_tables_in_db)

with tab_diagram:
    st.caption(
        f"Showing **{len(candidate_tables)} tables** matching the filters above. "
        "Crow's-foot ends mark the *many* side; arrows the *one* side."
    )
    diag_cols = st.columns([1, 1, 4])
    with diag_cols[0]:
        group_by_area = st.checkbox("Group by area", value=True,
                                     key="diagram_group_by_area")
    with diag_cols[1]:
        show_labels = st.checkbox("Edge labels", value=False,
                                   key="diagram_show_labels",
                                   help="Show the semantic label on each FK edge.")

    if len(candidate_tables) > 32:
        st.warning(
            f"{len(candidate_tables)} tables — diagram may be dense. "
            "Use the Tier or Business-area filter above to focus on a subset.",
            icon=":material/info:",
        )

    dot = _build_schema_dot(candidate_tables, relationships,
                            group_by_area=group_by_area,
                            show_labels=show_labels)
    st.graphviz_chart(dot, use_container_width=True)

    with st.expander("Legend & reading tips", expanded=False):
        st.markdown(
            "- 🟢 **OCG-14** core tables (green)\n"
            "- 🟡 **OCG-24** extension tables (amber)\n"
            "- 🔵 **OCG-32** extension tables (blue)\n"
            "- An arrow `A → B` reads *A references B via a foreign key*.\n"
            "- A *crow's-foot* end means the *many* side of a relationship; a "
            "plain arrow means the *one* side. So `crow → arrow` is many-to-one.\n"
            "- Edges connect only to tables visible in the current filter — "
            "tighten the area/tier filter to focus on a subgraph."
        )

    with st.expander("Show DOT source", expanded=False):
        st.code(dot, language="dot")
