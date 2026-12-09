#!/usr/bin/env python3
"""
Text-to-SQL Benchmark Dashboard — Plotly Dash

Usage:
    python dashboard.py              # Launch dashboard on port 8050
    python dashboard.py --port 8080  # Custom port
"""

import json
import os
import glob
import statistics
from datetime import datetime

from dash import Dash, html, dcc, callback, Input, Output, State, ALL, ctx, no_update, ClientsideFunction
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ============================================================================
# Constants
# ============================================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
RUNS_DIR = os.path.join(OUTPUT_DIR, "runs")

C = {
    "accent": "#4f46e5",
    "accent_light": "#e0e7ff",
    "accent_mid": "#818cf8",
    "success": "#16a34a",
    "success_bg": "#dcfce7",
    "success_light": "#f0fdf4",
    "danger": "#dc2626",
    "danger_bg": "#fee2e2",
    "danger_light": "#fef2f2",
    "warning": "#d97706",
    "warning_bg": "#fef3c7",
    "purple": "#7c3aed",
    "purple_bg": "#ede9fe",
    "blue": "#2563eb",
    "blue_bg": "#dbeafe",
    "bg": "#f8fafc",
    "white": "#ffffff",
    "card": "#ffffff",
    "border": "#e2e8f0",
    "border_light": "#f1f5f9",
    "text": "#0f172a",
    "text2": "#334155",
    "muted": "#64748b",
    "light": "#94a3b8",
}

CHART_CFG = {"displayModeBar": False, "responsive": True}
DIFF_COLORS = {"easy": C["success"], "hard": C["warning"], "very_hard": C["danger"]}

# ============================================================================
# Data Loading
# ============================================================================

def load_all_runs():
    runs = []
    if os.path.isdir(RUNS_DIR):
        for fp in sorted(glob.glob(os.path.join(RUNS_DIR, "run_*.json"))):
            with open(fp) as f:
                data = json.load(f)
            key = os.path.basename(fp).replace(".json", "")
            results = data.get("results", data) if isinstance(data, dict) else data
            meta = {k: v for k, v in data.items() if k != "results"} if isinstance(data, dict) else {}
            runs.append({
                "key": key, "label": meta.get("label", key),
                "timestamp": meta.get("timestamp", ""),
                "agent_model": meta.get("agent_model", ""),
                "baseline_model": meta.get("baseline_model", ""),
                "embedding": meta.get("embedding", ""),
                "modes": meta.get("modes", []),
                "summary": meta.get("summary", {}),
                "schema_size": meta.get("schema_size"),
                "reranker": meta.get("reranker", False),
                "seed_version": meta.get("seed_version", ""),
                "results": results,
            })
    latest_path = os.path.join(OUTPUT_DIR, "eval_exec_results.json")
    if os.path.exists(latest_path) and not runs:
        with open(latest_path) as f:
            results = json.load(f)
        runs.append({
            "key": "latest", "label": "Latest Run",
            "timestamp": datetime.fromtimestamp(os.path.getmtime(latest_path)).isoformat(),
            "agent_model": "", "baseline_model": "", "embedding": "", "modes": [], "summary": {},
            "results": results,
        })
    return runs


def compute_stats(results):
    modes = set()
    for r in results:
        if "agent" in r: modes.add("agent")
        if "baseline" in r: modes.add("baseline")
    stats = {}
    for mode in modes:
        entries = [r for r in results if mode in r]
        passed = [r for r in entries if r[mode].get("pass")]
        # Soft score: use saved value or fall back to 1.0/0.0 for strict pass/fail
        soft_sum = sum(r[mode].get("soft", 1.0 if r[mode].get("pass") else 0.0) for r in entries)
        total_time = sum(r[mode].get("time", 0) for r in entries)
        total_tokens = sum(r[mode].get("tokens", 0) for r in entries)
        total_tools = sum(r[mode].get("tools", 0) for r in entries) if mode == "agent" else 0
        by_diff = {}
        for diff in ["easy", "hard", "very_hard"]:
            d = [r for r in entries if r.get("difficulty") == diff]
            by_diff[diff] = {"total": len(d), "passed": sum(1 for r in d if r[mode].get("pass"))}
        tool_usage = {}
        for r in entries:
            for c in r[mode].get("tool_log", []):
                tool_usage[c["name"]] = tool_usage.get(c["name"], 0) + 1
        total_rounds = sum(r[mode].get("rounds", 0) for r in entries) if mode == "agent" else 0
        stats[mode] = {
            "total": len(entries), "passed": len(passed),
            "failed": len(entries) - len(passed),
            "accuracy": len(passed) / len(entries) * 100 if entries else 0,
            "soft_accuracy": soft_sum / len(entries) * 100 if entries else 0,
            "avg_time": total_time / len(entries) if entries else 0,
            "total_tokens": total_tokens,
            "avg_tokens": total_tokens / len(entries) if entries else 0,
            "avg_tools": total_tools / len(entries) if entries else 0,
            "avg_rounds": total_rounds / len(entries) if entries else 0,
            "by_difficulty": by_diff, "tool_usage": tool_usage,
        }
    return stats


ALL_RUNS = load_all_runs()
ALL_STATS = {r["key"]: compute_stats(r["results"]) for r in ALL_RUNS}

# ============================================================================
# Chart Helpers
# ============================================================================

def light_layout(**kw):
    base = dict(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, -apple-system, sans-serif", color=C["text2"], size=12),
        margin=dict(l=50, r=20, t=40, b=50),
        xaxis=dict(gridcolor="#f1f5f9", zerolinecolor="#e2e8f0", linecolor="#e2e8f0"),
        yaxis=dict(gridcolor="#f1f5f9", zerolinecolor="#e2e8f0", linecolor="#e2e8f0"),
        legend=dict(orientation="h", yanchor="bottom", y=-0.25, xanchor="center", x=0.5,
                    font=dict(size=11, color=C["muted"])),
        bargap=0.3,
    )
    base.update(kw)
    return base


def empty_fig(msg="No data"):
    fig = go.Figure()
    fig.update_layout(**light_layout(), annotations=[
        dict(text=msg, x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
             font=dict(size=14, color=C["light"]))])
    return fig

# ============================================================================
# Custom CSS
# ============================================================================

CUSTOM_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
body { background: #f8fafc !important; font-family: 'Inter', -apple-system, sans-serif !important; color: #0f172a !important; }
.main-header { background: #ffffff; border-bottom: 1px solid #e2e8f0; padding: 1.2rem 2rem; box-shadow: 0 1px 3px rgba(0,0,0,0.04); }
.main-header h1 { color: #0f172a; font-weight: 700; font-size: 1.6rem; margin: 0; }
.main-header p { color: #64748b; margin: 0.15rem 0 0; font-size: 0.85rem; }
.kpi-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 1.2rem 1.5rem; transition: all 0.2s; box-shadow: 0 1px 3px rgba(0,0,0,0.04); }
.kpi-card:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.08); border-color: #c7d2fe; }
.kpi-label { color: #64748b; font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.08em; font-weight: 600; }
.kpi-value { font-size: 2rem; font-weight: 700; margin: 0.2rem 0; line-height: 1.2; }
.kpi-sub { color: #94a3b8; font-size: 0.78rem; }
.chart-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 1rem; margin-bottom: 1rem; box-shadow: 0 1px 3px rgba(0,0,0,0.04); }
.badge-accent { background: #e0e7ff; color: #4338ca; border-radius: 6px; padding: 0.3rem 0.8rem; font-size: 0.78rem; font-weight: 600; }
.badge-success { background: #dcfce7; color: #15803d; border-radius: 6px; padding: 0.3rem 0.8rem; font-size: 0.78rem; font-weight: 600; }
.badge-easy { background: #dcfce7; color: #15803d; border-radius: 4px; padding: 0.15rem 0.55rem; font-size: 0.7rem; font-weight: 600; }
.badge-hard { background: #fef3c7; color: #92400e; border-radius: 4px; padding: 0.15rem 0.55rem; font-size: 0.7rem; font-weight: 600; }
.badge-very_hard { background: #fee2e2; color: #991b1b; border-radius: 4px; padding: 0.15rem 0.55rem; font-size: 0.7rem; font-weight: 600; }

/* Question rows */
.q-row { cursor: pointer; padding: 0.7rem 1rem; border-radius: 8px; transition: background 0.12s; display: flex; align-items: center; gap: 0; }
.q-row:hover { background: #f1f5f9; }
.q-row-pass { border-left: 3px solid #16a34a; }
.q-row-fail { border-left: 3px solid #dc2626; }
.pill-pass { background: #dcfce7; color: #15803d; border-radius: 20px; padding: 0.2rem 0.65rem; font-size: 0.72rem; font-weight: 600; display: inline-block; }
.pill-fail { background: #fee2e2; color: #991b1b; border-radius: 20px; padding: 0.2rem 0.65rem; font-size: 0.72rem; font-weight: 600; display: inline-block; }
.expand-arrow { transition: transform 0.2s; color: #94a3b8; font-size: 0.85rem; min-width: 24px; text-align: center; }
.expand-arrow.open { transform: rotate(90deg); }
.q-detail { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 1.2rem; margin: 0.3rem 0 0.8rem 27px; animation: slideDown 0.15s ease-out; }
@keyframes slideDown { from { opacity: 0; max-height: 0; } to { opacity: 1; max-height: 2000px; } }
.sql-block { background: #1e293b; border-radius: 8px; padding: 1rem; font-family: 'JetBrains Mono', monospace; font-size: 0.76rem; color: #e2e8f0; white-space: pre-wrap; word-break: break-word; max-height: 300px; overflow-y: auto; line-height: 1.5; }
.result-table { width: 100%; font-size: 0.75rem; border-collapse: collapse; }
.result-table th { background: #f1f5f9; color: #475569; padding: 0.4rem 0.6rem; text-align: left; font-weight: 600; border-bottom: 2px solid #e2e8f0; font-size: 0.7rem; }
.result-table td { padding: 0.35rem 0.6rem; border-bottom: 1px solid #f1f5f9; color: #334155; font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; }
.result-table tr:hover td { background: #f8fafc; }
.nav-tabs { border-bottom: 2px solid #e2e8f0 !important; padding: 0 1.5rem; background: #fff; }
.nav-tabs .nav-link { color: #64748b !important; border: none !important; padding: 0.7rem 1.2rem; font-weight: 500; font-size: 0.88rem; }
.nav-tabs .nav-link.active { color: #4f46e5 !important; border-bottom: 2px solid #4f46e5 !important; background: transparent !important; font-weight: 600; }
.nav-tabs .nav-link:hover { color: #4f46e5 !important; }
.run-selector { background: #fff; border-bottom: 1px solid #e2e8f0; padding: 0.7rem 1.5rem; }
.q-divider { border-bottom: 1px solid #f1f5f9; }
::-webkit-scrollbar { width: 6px; } ::-webkit-scrollbar-track { background: #f8fafc; } ::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 3px; }
"""

# ============================================================================
# Component Factories
# ============================================================================

def kpi_card(label, value, sub="", color=C["text"]):
    return html.Div([
        html.Div(label, className="kpi-label"),
        html.Div(value, className="kpi-value", style={"color": color}),
        html.Div(sub, className="kpi-sub"),
    ], className="kpi-card")


def diff_badge(d):
    return html.Span(d.replace("_", " "), className=f"badge-{d}")


def status_pill(passed):
    return html.Span("PASS" if passed else "FAIL", className="pill-pass" if passed else "pill-fail")


def sql_block(code):
    return html.Pre(code or "—", className="sql-block")


def result_table(data, label="Result", accent=C["accent"]):
    if not data or not data.get("rows"):
        return html.Div([
            html.Div(label, style={"fontSize": "0.75rem", "color": C["muted"], "fontWeight": "600", "marginBottom": "0.3rem"}),
            html.Div("No result data", style={"color": C["light"], "fontSize": "0.8rem", "padding": "0.5rem"}),
        ])
    cols = data.get("columns", [])
    rows = data.get("rows", [])
    header = html.Tr([html.Th(c) for c in cols])
    body = [html.Tr([html.Td(v if v is not None else html.Span("NULL", style={"color": "#cbd5e1"})) for v in row]) for row in rows[:20]]
    total = data.get("total_rows", len(rows))
    note = f"{total} rows" + (" (truncated)" if data.get("truncated") else "")
    return html.Div([
        html.Div(label, style={"fontSize": "0.75rem", "color": C["muted"], "fontWeight": "600", "marginBottom": "0.4rem"}),
        html.Div([
            html.Table([html.Thead(header), html.Tbody(body)], className="result-table"),
        ], style={"maxHeight": "250px", "overflowY": "auto", "border": f"1px solid {C['border']}", "borderRadius": "8px"}),
        html.Div(note, style={"color": C["light"], "fontSize": "0.7rem", "marginTop": "0.3rem"}),
    ])

# ============================================================================
# App Init
# ============================================================================

app = Dash(__name__, external_stylesheets=[dbc.themes.FLATLY], suppress_callback_exceptions=True)
app.title = "Text-to-SQL Benchmark"

# ============================================================================
# Layout
# ============================================================================

def get_run_options():
    opts = []
    for i, r in enumerate(ALL_RUNS):
        schema = f"OCG-{r['schema_size']}" if r.get('schema_size') else ""
        parts = [r['label'], schema, r['timestamp'][:16]]
        opts.append({"label": " — ".join(p for p in parts if p), "value": i})
    return opts


app.layout = html.Div([
    # Inject CSS
    html.Div(id="_css", children=[], style={"display": "none"}),
    dcc.Store(id="current-mode", data="agent"),
    dcc.Store(id="expanded-qs", data=[]),
    dcc.Store(id="q-filter-state", data={"filter": "all", "search": ""}),
    dcc.Store(id="trends-filter-state", data={"op": "gte", "n": 0}),

    # Header
    html.Div([
        dbc.Row([
            dbc.Col([
                html.H1("Text-to-SQL Benchmark"),
                html.P("Execution-based evaluation on DuckDB"),
            ], width="auto"),
            dbc.Col([
                html.Span(id="hdr-model", className="badge-accent", style={"marginRight": "0.5rem"}),
                html.Span(id="hdr-accuracy", className="badge-success"),
            ], className="d-flex align-items-center justify-content-end"),
        ], align="center"),
    ], className="main-header"),

    # Run Selector
    html.Div([
        dbc.Row([
            dbc.Col([
                html.Label("Run", style={"color": C["muted"], "fontSize": "0.75rem", "fontWeight": "600", "marginRight": "0.6rem"}),
                dcc.Dropdown(id="run-selector", options=get_run_options(),
                             value=len(ALL_RUNS) - 1 if ALL_RUNS else 0,
                             clearable=False, style={"minWidth": "380px"}),
            ], width="auto", className="d-flex align-items-center"),
            dbc.Col(id="run-meta", className="d-flex align-items-center justify-content-end",
                    style={"color": C["muted"], "fontSize": "0.8rem", "gap": "1rem"}),
        ], align="center"),
    ], className="run-selector"),

    # Tabs
    dbc.Tabs(id="main-tabs", active_tab="tab-overview", children=[
        dbc.Tab(label="Overview", tab_id="tab-overview"),
        dbc.Tab(label="Trends", tab_id="tab-trends"),
        dbc.Tab(label="Heatmap", tab_id="tab-heatmap"),
        dbc.Tab(label="Questions", tab_id="tab-questions"),
        dbc.Tab(label="Analysis", tab_id="tab-analysis"),
        dbc.Tab(label="Agent vs Baseline", tab_id="tab-comparison", id="comparison-tab"),
        dbc.Tab(label="Scaling", tab_id="tab-scaling"),
    ]),

    # Tab Content
    html.Div(id="tab-content", style={"padding": "1.2rem 1.5rem", "maxWidth": "1400px", "margin": "0 auto"}),

], style={"minHeight": "100vh", "background": C["bg"]})


# Inject CSS via a startup callback
app.clientside_callback(
    """function() {
        if (!document.getElementById('custom-css-injected')) {
            var s = document.createElement('style');
            s.id = 'custom-css-injected';
            s.textContent = `""" + CUSTOM_CSS.replace('`', '\\`') + """`;
            document.head.appendChild(s);
        }
        return '';
    }""",
    Output("_css", "children"),
    Input("run-selector", "value"),
)

# ============================================================================
# Helpers
# ============================================================================

def get_run(idx):
    if idx is None or idx >= len(ALL_RUNS): return None
    return ALL_RUNS[idx]

def get_stats(idx):
    run = get_run(idx)
    if not run: return {}
    return ALL_STATS.get(run["key"], compute_stats(run["results"]))

# ============================================================================
# Callbacks — Header
# ============================================================================

@callback(
    Output("hdr-model", "children"), Output("hdr-accuracy", "children"),
    Output("run-meta", "children"), Output("comparison-tab", "disabled"),
    Input("run-selector", "value"),
)
def update_header(idx):
    run = get_run(idx)
    if not run: return "—", "—", "", True
    stats = get_stats(idx)
    model = run.get("agent_model") or run.get("baseline_model") or "unknown"
    mode_stats = stats.get("agent", stats.get("baseline", {}))
    acc = mode_stats.get("accuracy", 0)
    soft = mode_stats.get("soft_accuracy", 0)
    n = len(run["results"])
    schema = run.get('schema_size')
    schema_str = f"OCG-{schema}" if schema else "all"
    rr = " + reranker" if run.get('reranker') else ""
    meta = [
        html.Span(f"{n} questions"),
        html.Span(f"Schema: {schema_str}", className="badge-accent") if schema else None,
        html.Span(f"Embedding: {run.get('embedding', '—')}{rr}"),
        html.Span(run["timestamp"][:16]),
    ]
    meta = [m for m in meta if m is not None]
    has_both = "agent" in stats and "baseline" in stats
    acc_label = f"{acc:.1f}% strict / {soft:.1f}% soft" if abs(soft - acc) > 0.5 else f"{acc:.1f}%"
    return model, acc_label, meta, not has_both


# ============================================================================
# Callbacks — Tab Content
# ============================================================================

@callback(
    Output("tab-content", "children"),
    Input("main-tabs", "active_tab"), Input("run-selector", "value"),
    Input("current-mode", "data"), Input("expanded-qs", "data"),
    Input("q-filter-state", "data"),
)
def render_tab(tab, idx, mode, expanded, filter_state):
    run = get_run(idx)
    if not run: return html.Div("No runs found.", style={"color": C["muted"], "padding": "3rem", "textAlign": "center"})
    stats = get_stats(idx)
    if mode not in stats:
        mode = list(stats.keys())[0] if stats else "agent"
    if tab == "tab-overview": return build_overview(run, stats, mode)
    elif tab == "tab-trends": return build_trends_shell()
    elif tab == "tab-heatmap": return build_heatmap_tab(mode)
    elif tab == "tab-questions": return build_questions_tab(run, mode, expanded or [], filter_state or {})
    elif tab == "tab-analysis": return build_analysis(run, stats, mode)
    elif tab == "tab-comparison": return build_comparison(run, stats)
    elif tab == "tab-scaling": return build_scaling_tab()
    return html.Div()


# ============================================================================
# Overview Tab
# ============================================================================

def build_overview(run, stats, mode):
    s = stats.get(mode, {})
    if not s: return html.Div("No data for this mode")
    entries = [r for r in run["results"] if mode in r]

    # Mode toggle
    modes = list(stats.keys())
    toggle = []
    if len(modes) > 1:
        toggle = [dbc.ButtonGroup([
            dbc.Button(m.title(), id={"type": "mode-btn", "index": m}, size="sm",
                       color="primary" if m == mode else "light")
            for m in modes
        ], style={"marginBottom": "1rem"})]

    avg_rounds = s.get('avg_rounds', 0)
    tools_per_round = s['avg_tools'] / avg_rounds if avg_rounds > 0 else 0
    kpis = dbc.Row([
        dbc.Col(kpi_card("Execution Accuracy", f"{s['accuracy']:.1f}%", f"{s['passed']}/{s['total']} questions", C["accent"]), md=3),
        dbc.Col(kpi_card("Passed / Failed", f"{s['passed']} / {s['failed']}", f"{s['total']} total", C["success"] if s['accuracy'] > 90 else C["warning"]), md=3),
        dbc.Col(kpi_card("Avg Response Time", f"{s['avg_time']:.1f}s", f"{s['avg_time'] * s['total']:.0f}s total", C["blue"]), md=3),
        dbc.Col(kpi_card("Avg Tokens / Question", f"{s['avg_tokens']/1000:.1f}K", f"{s['total_tokens']:,} total", C["purple"]), md=3),
    ], className="g-3 mb-3")
    kpis2 = dbc.Row([
        dbc.Col(kpi_card("Avg Tool Calls", f"{s['avg_tools']:.1f}", f"per question", C["accent"]), md=3) if mode == "agent" else html.Div(),
        dbc.Col(kpi_card("Avg Rounds", f"{avg_rounds:.1f}", f"{tools_per_round:.1f} tools/round", C["blue"]), md=3) if mode == "agent" and avg_rounds > 0 else html.Div(),
    ], className="g-3 mb-4") if mode == "agent" else html.Div()

    # 1. Accuracy by difficulty
    by_d = s.get("by_difficulty", {})
    diff_fig = go.Figure()
    for d in ["easy", "hard", "very_hard"]:
        dd = by_d.get(d, {"total": 0, "passed": 0})
        pct = dd["passed"] / dd["total"] * 100 if dd["total"] else 0
        diff_fig.add_trace(go.Bar(
            x=[d.replace("_", " ").title()], y=[pct], name=d, showlegend=False,
            marker_color=DIFF_COLORS[d], marker_line=dict(width=0),
            text=[f"{dd['passed']}/{dd['total']}"], textposition="outside",
            hovertemplate=f"{pct:.0f}% ({dd['passed']}/{dd['total']})<extra></extra>",
        ))
    diff_fig.update_layout(**light_layout(title="Accuracy by Difficulty", yaxis_range=[0, 110], height=300))

    # 2. Pass/Fail
    pf_fig = go.Figure(go.Pie(
        values=[s["passed"], s["failed"]], labels=["Passed", "Failed"],
        marker_colors=[C["success"], C["danger"]], hole=0.65,
        textinfo="label+percent", textfont=dict(size=12, color=C["text2"]),
    ))
    pf_fig.update_layout(**light_layout(title="Pass / Fail", height=300))

    # 3. Response time
    times = [r[mode].get("time", 0) for r in entries]
    passes = [r[mode].get("pass", False) for r in entries]
    ids = [f"Q{r['id']}" for r in entries]
    colors = [C["success"] if p else C["danger"] for p in passes]
    time_fig = go.Figure(go.Bar(x=ids, y=times, marker_color=colors,
                                hovertemplate="Q%{x}: %{y:.1f}s<extra></extra>"))
    time_fig.update_layout(**light_layout(title="Response Time per Question", height=260,
                                          xaxis=dict(tickangle=-45, tickfont=dict(size=7))))

    # 4. Token distribution
    bins = [0, 3000, 5000, 7000, 10000, 15000, 20000, 50000, 999999]
    labels = ["0-3K", "3-5K", "5-7K", "7-10K", "10-15K", "15-20K", "20-50K", "50K+"]
    tokens = [r[mode].get("tokens", 0) for r in entries]
    counts = [0] * len(labels)
    for t in tokens:
        for i in range(len(bins) - 1):
            if bins[i] <= t < bins[i + 1]: counts[i] += 1; break
    tok_fig = go.Figure(go.Bar(x=labels, y=counts, marker_color=C["warning"],
                                hovertemplate="%{x}: %{y} questions<extra></extra>"))
    tok_fig.update_layout(**light_layout(title="Token Usage Distribution", height=280))

    # 5. Tool calls
    tool_fig = empty_fig("No tool data")
    if mode == "agent":
        tc = [r[mode].get("tools", 0) for r in entries]
        max_t = max(tc) if tc else 0
        tc_fig_x = list(range(max_t + 1))
        tc_fig_y = [tc.count(i) for i in tc_fig_x]
        tool_fig = go.Figure(go.Bar(x=tc_fig_x, y=tc_fig_y, marker_color=C["purple"],
                                     hovertemplate="%{x} tools: %{y} questions<extra></extra>"))
        tool_fig.update_layout(**light_layout(title="Tool Calls Distribution", height=280, xaxis_title="Tool calls"))

    # 6. Rounds distribution
    rounds_fig = empty_fig("No round data")
    rounds_pass_fig = empty_fig("No round data")
    if mode == "agent":
        round_vals = [r[mode].get("rounds", 0) for r in entries]
        if any(rv > 0 for rv in round_vals):
            max_r = max(round_vals)
            r_labels = list(range(max_r + 1))
            r_counts = [round_vals.count(i) for i in r_labels]
            rounds_fig = go.Figure(go.Bar(x=r_labels, y=r_counts, marker_color=C["blue"],
                                           hovertemplate="%{x} rounds: %{y} questions<extra></extra>"))
            rounds_fig.update_layout(**light_layout(title="Rounds Distribution", height=280, xaxis_title="Rounds"))

            # 7. Rounds vs Correctness
            pass_e = [r for r in entries if r[mode].get("pass")]
            fail_e = [r for r in entries if not r[mode].get("pass")]
            rounds_pass_fig = go.Figure()
            rounds_pass_fig.add_trace(go.Bar(
                x=r_labels,
                y=[sum(1 for r in pass_e if r[mode].get("rounds", 0) == i) for i in r_labels],
                name="Pass", marker_color=C["success"]))
            rounds_pass_fig.add_trace(go.Bar(
                x=r_labels,
                y=[sum(1 for r in fail_e if r[mode].get("rounds", 0) == i) for i in r_labels],
                name="Fail", marker_color=C["danger"]))
            rounds_pass_fig.update_layout(**light_layout(title="Rounds vs Correctness", height=280,
                                                          barmode="stack", xaxis_title="Rounds"))

    # Tool usage table
    tool_table = []
    tu = s.get("tool_usage", {})
    if tu:
        rows = []
        for name, count in sorted(tu.items(), key=lambda x: -x[1]):
            rows.append(html.Tr([
                html.Td(name, style={"fontFamily": "JetBrains Mono, monospace", "fontSize": "0.8rem", "color": C["text2"]}),
                html.Td(str(count), style={"textAlign": "right", "fontWeight": "600"}),
            ]))
        tool_table = [html.Div([
            html.H6("Tool Usage", style={"color": C["muted"], "fontSize": "0.78rem", "fontWeight": "600", "marginBottom": "0.5rem"}),
            html.Table([
                html.Thead(html.Tr([html.Th("Tool"), html.Th("Calls", style={"textAlign": "right"})])),
                html.Tbody(rows),
            ], className="result-table", style={"maxWidth": "400px"}),
        ], className="chart-card")]

    return html.Div(toggle + [kpis, kpis2,
        dbc.Row([
            dbc.Col(html.Div(dcc.Graph(figure=diff_fig, config=CHART_CFG), className="chart-card"), md=6),
            dbc.Col(html.Div(dcc.Graph(figure=pf_fig, config=CHART_CFG), className="chart-card"), md=6),
        ]),
        html.Div(dcc.Graph(figure=time_fig, config=CHART_CFG), className="chart-card"),
        dbc.Row([
            dbc.Col(html.Div(dcc.Graph(figure=tok_fig, config=CHART_CFG), className="chart-card"), md=6),
            dbc.Col(html.Div(dcc.Graph(figure=tool_fig, config=CHART_CFG), className="chart-card"), md=6),
        ]),
        dbc.Row([
            dbc.Col(html.Div(dcc.Graph(figure=rounds_fig, config=CHART_CFG), className="chart-card"), md=6),
            dbc.Col(html.Div(dcc.Graph(figure=rounds_pass_fig, config=CHART_CFG), className="chart-card"), md=6),
        ]),
    ] + tool_table)


# ============================================================================
# Trends Tab
# ============================================================================

OP_LABELS = {"gte": "≥", "gt": ">", "lte": "≤", "lt": "<", "eq": "="}


def _apply_trends_filter(trends_filter):
    """Return (all_sorted_runs, filtered_runs) based on the filter state."""
    tf = trends_filter or {"op": "gte", "n": 0}
    op  = tf.get("op", "gte")
    thr = int(tf.get("n") or 0)
    OP_FN = {
        "gte": lambda n: n >= thr,
        "gt":  lambda n: n > thr,
        "lte": lambda n: n <= thr,
        "lt":  lambda n: n < thr,
        "eq":  lambda n: n == thr,
    }
    keep = OP_FN.get(op, lambda n: True)
    all_sorted = sorted(ALL_RUNS, key=lambda r: r["timestamp"])
    return all_sorted, [r for r in all_sorted if keep(len(r["results"]))]


def build_trends_shell():
    """Static shell: filter controls + empty placeholder for charts.
    Filter controls are rendered ONCE and never re-rendered on filter change.
    Charts are updated by a dedicated callback."""
    OP_LABELS = {"gte": "≥", "gt": ">", "lte": "≤", "lt": "<", "eq": "="}
    filter_bar = html.Div([
        html.Span("Show runs with", style={"fontSize": "0.83rem", "color": C["muted"], "marginRight": "0.5rem"}),
        dcc.Dropdown(
            id="trends-op",
            options=[{"label": lbl, "value": val} for val, lbl in OP_LABELS.items()],
            value="gte", clearable=False,
            style={"width": "76px", "display": "inline-block", "verticalAlign": "middle",
                   "fontSize": "0.83rem"},
        ),
        dcc.Input(
            id="trends-n", type="number", value=0, min=0, step=1, debounce=True,
            style={"width": "72px", "marginLeft": "0.4rem", "borderRadius": "6px",
                   "border": f"1px solid {C['border']}", "padding": "0.3rem 0.5rem",
                   "fontSize": "0.83rem", "verticalAlign": "middle"},
        ),
        html.Span("questions", style={"fontSize": "0.83rem", "color": C["muted"], "marginLeft": "0.5rem"}),
        html.Span(id="trends-count-badge",
                  style={"marginLeft": "1.2rem", "fontSize": "0.8rem", "color": C["accent"],
                         "fontWeight": "600", "background": C["accent_light"],
                         "borderRadius": "6px", "padding": "0.2rem 0.6rem"}),
    ], style={"display": "flex", "alignItems": "center", "background": C["white"],
              "border": f"1px solid {C['border']}", "borderRadius": "10px",
              "padding": "0.6rem 1rem", "marginBottom": "1.2rem",
              "boxShadow": "0 1px 3px rgba(0,0,0,0.04)"})

    return html.Div([
        filter_bar,
        html.Div(id="trends-charts",
                 children=html.Div("Loading…", style={"color": C["muted"], "padding": "2rem"})),
    ])

def build_trends_charts(mode, trends_filter):
    """Pure chart content — called by the dedicated trends-charts callback."""
    all_sorted, runs = _apply_trends_filter(trends_filter)

    if len(runs) < 2:
        return html.Div("Not enough runs match the filter (need at least 2).",
                        style={"color": C["muted"], "padding": "2rem", "textAlign": "center"})

    short_labels = [r["label"] for r in runs]

    # ── Per-run series ───────────────────────────────────────────────────────
    def series(m):
        acc, avg_t, avg_tok, avg_tools, n_qs = [], [], [], [], []
        diff_acc = {"easy": [], "hard": [], "very_hard": []}
        for run in runs:
            st = ALL_STATS.get(run["key"], {}).get(m)
            if st:
                acc.append(st["accuracy"])
                avg_t.append(st["avg_time"])
                avg_tok.append(st["avg_tokens"] / 1000)
                avg_tools.append(st["avg_tools"] if m == "agent" else None)
                n_qs.append(st["total"])
                for d in diff_acc:
                    dd = st["by_difficulty"].get(d, {"total": 0, "passed": 0})
                    diff_acc[d].append(dd["passed"] / dd["total"] * 100 if dd["total"] else None)
            else:
                acc.append(None); avg_t.append(None); avg_tok.append(None)
                avg_tools.append(None); n_qs.append(0)
                for d in diff_acc: diff_acc[d].append(None)
        return acc, avg_t, avg_tok, avg_tools, n_qs, diff_acc

    agent_series = series("agent")  if any("agent"    in ALL_STATS.get(r["key"], {}) for r in runs) else None
    base_series  = series("baseline") if any("baseline" in ALL_STATS.get(r["key"], {}) for r in runs) else None

    def ns(lst): return [v if v is not None else None for v in lst]
    mk = dict(size=7)

    # 1. Accuracy over time
    acc_fig = go.Figure()
    if agent_series:
        acc_fig.add_trace(go.Scatter(x=short_labels, y=ns(agent_series[0]), mode="lines+markers",
            name="Agent", line=dict(color=C["accent"], width=2.5), marker={**mk, "color": C["accent"]},
            hovertemplate="%{x}<br>Agent: <b>%{y:.1f}%</b><extra></extra>"))
    if base_series:
        acc_fig.add_trace(go.Scatter(x=short_labels, y=ns(base_series[0]), mode="lines+markers",
            name="Baseline", line=dict(color=C["purple"], width=2, dash="dot"), marker={**mk, "color": C["purple"]},
            hovertemplate="%{x}<br>Baseline: <b>%{y:.1f}%</b><extra></extra>"))
    acc_fig.update_layout(**light_layout(title="Execution Accuracy Over Time (%)", height=320,
                          yaxis=dict(range=[0, 105], ticksuffix="%"), xaxis=dict(tickangle=-20)))

    # 2. Accuracy by difficulty
    diff_fig = go.Figure()
    src = agent_series if agent_series else base_series
    if src:
        for d, color in [("easy", C["success"]), ("hard", C["warning"]), ("very_hard", C["danger"])]:
            diff_fig.add_trace(go.Scatter(x=short_labels, y=ns(src[5][d]), mode="lines+markers",
                name=d.replace("_", " ").title(), line=dict(color=color, width=2),
                marker={**mk, "color": color}, connectgaps=False,
                hovertemplate=f"%{{x}}<br>{d}: <b>%{{y:.1f}}%</b><extra></extra>"))
    diff_fig.update_layout(**light_layout(title="Accuracy by Difficulty Over Time", height=320,
                           yaxis=dict(range=[0, 105], ticksuffix="%"), xaxis=dict(tickangle=-20)))

    # 3. Avg response time
    time_fig = go.Figure()
    if agent_series:
        time_fig.add_trace(go.Scatter(x=short_labels, y=ns(agent_series[1]), mode="lines+markers",
            name="Agent", line=dict(color=C["accent"], width=2.5), marker={**mk, "color": C["accent"]},
            hovertemplate="%{x}<br>Agent: <b>%{y:.1f}s</b><extra></extra>"))
    if base_series:
        time_fig.add_trace(go.Scatter(x=short_labels, y=ns(base_series[1]), mode="lines+markers",
            name="Baseline", line=dict(color=C["purple"], width=2, dash="dot"), marker={**mk, "color": C["purple"]},
            hovertemplate="%{x}<br>Baseline: <b>%{y:.1f}s</b><extra></extra>"))
    time_fig.update_layout(**light_layout(title="Avg Response Time per Question (s)", height=280,
                           yaxis_title="seconds", xaxis=dict(tickangle=-20)))

    # 4. Avg token usage
    tok_fig = go.Figure()
    if agent_series:
        tok_fig.add_trace(go.Scatter(x=short_labels, y=ns(agent_series[2]), mode="lines+markers",
            name="Agent", line=dict(color=C["warning"], width=2.5), marker={**mk, "color": C["warning"]},
            hovertemplate="%{x}<br>Agent: <b>%{y:.1f}K</b><extra></extra>"))
    if base_series:
        tok_fig.add_trace(go.Scatter(x=short_labels, y=ns(base_series[2]), mode="lines+markers",
            name="Baseline", line=dict(color=C["purple"], width=2, dash="dot"), marker={**mk, "color": C["purple"]},
            hovertemplate="%{x}<br>Baseline: <b>%{y:.1f}K</b><extra></extra>"))
    tok_fig.update_layout(**light_layout(title="Avg Token Usage per Question (K)", height=280,
                          yaxis_title="tokens (K)", xaxis=dict(tickangle=-20)))

    # 5. Avg tool calls (agent only)
    tools_fig = empty_fig("No agent runs")
    if agent_series and any(v is not None for v in agent_series[3]):
        tools_fig = go.Figure(go.Scatter(x=short_labels, y=ns(agent_series[3]), mode="lines+markers",
            name="Agent", line=dict(color=C["purple"], width=2.5), marker={**mk, "color": C["purple"]},
            fill="tozeroy", fillcolor="rgba(124,58,237,0.08)",
            hovertemplate="%{x}<br>Avg tools: <b>%{y:.1f}</b><extra></extra>"))
        tools_fig.update_layout(**light_layout(title="Avg Tool Calls per Question", height=280,
                                yaxis_title="tool calls", xaxis=dict(tickangle=-20)))

    # 6. Questions per run
    n_src = agent_series if agent_series else base_series
    nq_fig = go.Figure(go.Bar(x=short_labels, y=n_src[4] if n_src else [],
        marker_color=C["accent_mid"], marker_line=dict(width=0),
        hovertemplate="%{x}<br><b>%{y}</b> questions<extra></extra>"))
    nq_fig.update_layout(**light_layout(title="Questions Evaluated per Run", height=260,
                         yaxis_title="# questions", xaxis=dict(tickangle=-20)))

    # 7. Per-question changing results
    q_runs = {}
    for run in runs:
        for r in run["results"]:
            qid = r["id"]
            m_data = r.get(mode) or r.get("agent") or r.get("baseline")
            if m_data:
                q_runs.setdefault(qid, []).append((run["label"], m_data.get("pass", False), r["question"]))

    changed = {qid: e for qid, e in q_runs.items()
               if len(e) >= 2 and len(set(x[1] for x in e)) > 1}

    trend_rows = []
    for qid in sorted(changed.keys())[:20]:
        entries = changed[qid]
        q_text = entries[0][2][:60] + ("…" if len(entries[0][2]) > 60 else "")
        dots = [html.Span("●", title=f"{rl}: {'PASS' if p else 'FAIL'}",
                          style={"color": C["success"] if p else C["danger"],
                                 "fontSize": "1rem", "marginRight": "4px"})
                for rl, p, _ in entries]
        trend_rows.append(html.Div([
            html.Div(f"Q{qid}", style={"flex": "0 0 40px", "fontWeight": "600",
                                        "color": C["accent"], "fontSize": "0.8rem"}),
            html.Div(q_text, style={"flex": "1 1 0", "fontSize": "0.78rem", "color": C["text2"],
                                     "overflow": "hidden", "textOverflow": "ellipsis", "whiteSpace": "nowrap"}),
            html.Div(dots, style={"flex": "0 0 auto", "display": "flex",
                                   "alignItems": "center", "marginLeft": "1rem"}),
        ], style={"display": "flex", "alignItems": "center", "padding": "0.4rem 0.8rem",
                  "borderBottom": f"1px solid {C['border_light']}"}))

    q_trend_section = html.Div([
        html.H6("Questions with Changing Results Across Runs",
                style={"fontWeight": "600", "color": C["muted"], "fontSize": "0.78rem",
                       "marginBottom": "0.5rem", "textTransform": "uppercase", "letterSpacing": "0.06em"}),
        html.Div(trend_rows if trend_rows else
                 [html.Div("All questions consistent across these runs.",
                           style={"padding": "1rem", "color": C["muted"], "fontSize": "0.85rem"})],
                 style={"maxHeight": "420px", "overflowY": "auto"}),
    ], className="chart-card")

    # KPIs
    latest  = next((v for v in reversed(agent_series[0]) if v is not None), None) if agent_series else None
    earliest = next((v for v in agent_series[0] if v is not None), None) if agent_series else None
    delta = (latest - earliest) if (latest is not None and earliest is not None and latest != earliest) else None
    delta_color = C["success"] if (delta or 0) >= 0 else C["danger"]
    delta_str = (f"+{delta:.1f}pp" if delta >= 0 else f"{delta:.1f}pp") if delta is not None else "—"

    kpis = dbc.Row([
        dbc.Col(kpi_card("Runs in View", str(len(runs)),
                         f"{runs[0]['timestamp'][:10]} → {runs[-1]['timestamp'][:10]}", C["accent"]), md=3),
        dbc.Col(kpi_card("Latest Accuracy", f"{latest:.1f}%" if latest is not None else "—",
                         f"Agent · {runs[-1]['label']}", C["accent"]), md=3),
        dbc.Col(kpi_card("Accuracy Δ (first→last)", delta_str, "agent", delta_color), md=3),
        dbc.Col(kpi_card("Questions w/ Changing Results", str(len(changed)),
                         f"out of {len(q_runs)} unique", C["warning"]), md=3),
    ], className="g-3 mb-4")

    return html.Div([
        kpis,
        dbc.Row([
            dbc.Col(html.Div(dcc.Graph(figure=acc_fig, config=CHART_CFG), className="chart-card"), md=8),
            dbc.Col(html.Div(dcc.Graph(figure=nq_fig,  config=CHART_CFG), className="chart-card"), md=4),
        ]),
        html.Div(dcc.Graph(figure=diff_fig, config=CHART_CFG), className="chart-card"),
        dbc.Row([
            dbc.Col(html.Div(dcc.Graph(figure=time_fig, config=CHART_CFG), className="chart-card"), md=6),
            dbc.Col(html.Div(dcc.Graph(figure=tok_fig,  config=CHART_CFG), className="chart-card"), md=6),
        ]),
        html.Div(dcc.Graph(figure=tools_fig, config=CHART_CFG), className="chart-card"),
        q_trend_section,
    ])


# ============================================================================
# Heatmap Tab
# ============================================================================

def build_heatmap_tab(mode):
    if len(ALL_RUNS) < 1: return html.Div("No runs available")
    all_qids = {}
    for run in ALL_RUNS:
        for r in run["results"]:
            qid = r["id"]
            if qid not in all_qids:
                all_qids[qid] = {"question": r["question"], "difficulty": r.get("difficulty", ""), "fails": 0, "total": 0}
    qids = sorted(all_qids.keys())
    run_labels = [r["label"] for r in ALL_RUNS]
    z, hover, y_labels = [], [], []
    for qid in qids:
        row, hr = [], []
        q = all_qids[qid]
        for run in ALL_RUNS:
            result = next((r for r in run["results"] if r["id"] == qid), None)
            if result and mode in result:
                p = result[mode].get("pass", False)
                row.append(1 if p else 0)
                hr.append(f"Q{qid} | {run['label']}<br>{'PASS' if p else 'FAIL'} | {result[mode].get('time',0):.1f}s")
                q["total"] += 1
                if not p: q["fails"] += 1
            else:
                row.append(None); hr.append(f"Q{qid} | {run['label']}<br>N/A")
        z.append(row); hover.append(hr)
        y_labels.append(f"Q{qid} [{q['difficulty'][:1].upper()}] {q['question'][:45]}...")

    idx = sorted(range(len(qids)), key=lambda i: all_qids[qids[i]]["fails"] / max(all_qids[qids[i]]["total"], 1), reverse=True)
    z = [z[i] for i in idx]; hover = [hover[i] for i in idx]; y_labels = [y_labels[i] for i in idx]

    fig = go.Figure(go.Heatmap(
        z=z, x=run_labels, y=y_labels,
        colorscale=[[0, C["danger"]], [1, C["success"]]], zmin=0, zmax=1,
        hoverongaps=False, hovertext=hover, hoverinfo="text", showscale=False, xgap=2, ygap=1,
    ))
    fig.update_layout(**light_layout(
        title=f"Question Stability — {mode.title()}", height=max(400, len(qids) * 22),
        yaxis=dict(tickfont=dict(size=7.5, family="JetBrains Mono"), autorange="reversed"),
        xaxis=dict(tickfont=dict(size=9), side="top"), margin=dict(l=340, r=20, t=60, b=30),
    ))

    ap = sum(1 for q in qids if all_qids[q]["fails"] == 0 and all_qids[q]["total"] > 0)
    af = sum(1 for q in qids if all_qids[q]["fails"] == all_qids[q]["total"] and all_qids[q]["total"] > 0)
    fl = len(qids) - ap - af

    summary = dbc.Row([
        dbc.Col(html.Span([html.Strong(str(ap), style={"color": C["success"]}), " always pass"], style={"fontSize": "0.85rem"})),
        dbc.Col(html.Span([html.Strong(str(fl), style={"color": C["warning"]}), " flaky"], style={"fontSize": "0.85rem"})),
        dbc.Col(html.Span([html.Strong(str(af), style={"color": C["danger"]}), " always fail"], style={"fontSize": "0.85rem"})),
        dbc.Col(html.Span([html.Strong(str(len(ALL_RUNS))), " runs"], style={"fontSize": "0.85rem", "color": C["muted"]})),
    ], className="g-3", style={"padding": "0.8rem 1rem", "background": "#fff", "borderRadius": "10px", "border": f"1px solid {C['border']}", "marginBottom": "1rem"})

    return html.Div([summary, html.Div(dcc.Graph(figure=fig, config=CHART_CFG), className="chart-card")])


# ============================================================================
# Questions Tab
# ============================================================================

def build_questions_tab(run, mode, expanded, filter_state=None):
    filter_state = filter_state or {"filter": "all", "search": ""}
    active_filter = filter_state.get("filter", "all")
    search_text = filter_state.get("search", "")

    all_entries = [r for r in run["results"] if mode in r]

    # Apply status / difficulty filter
    if active_filter == "pass":
        entries = [r for r in all_entries if r[mode].get("pass")]
    elif active_filter == "fail":
        entries = [r for r in all_entries if not r[mode].get("pass")]
    elif active_filter in ("easy", "hard", "very_hard"):
        entries = [r for r in all_entries if r.get("difficulty") == active_filter]
    else:
        entries = list(all_entries)

    # Apply search
    if search_text:
        entries = [r for r in entries if search_text.lower() in r["question"].lower()]

    def _btn(label, idx):
        active = active_filter == idx
        return dbc.Button(
            label,
            id={"type": "q-filter", "index": idx},
            size="sm",
            color="primary" if active else "light",
            style={"fontSize": "0.78rem", "fontWeight": "600" if active else "400"},
        )

    controls = dbc.Row([
        dbc.Col(dbc.Input(
            id="q-search", placeholder="Search questions...", type="text", debounce=True,
            value=search_text,
            style={"background": "#fff", "border": f"1px solid {C['border']}", "borderRadius": "8px", "fontSize": "0.85rem"},
        ), md=4),
        dbc.Col(dbc.ButtonGroup([
            _btn("All", "all"), _btn("Passed", "pass"), _btn("Failed", "fail"),
            _btn("Easy", "easy"), _btn("Hard", "hard"), _btn("Very Hard", "very_hard"),
        ]), className="d-flex justify-content-end"),
    ], className="mb-3", align="center")

    # Shared flex column widths — used identically in header and every data row
    # so alignment is pixel-perfect regardless of container width.
    COL = {
        "arrow":      {"flex": "0 0 28px",   "width": "28px"},
        "id":         {"flex": "0 0 52px",   "width": "52px"},
        "question":   {"flex": "1 1 0",      "minWidth": "0", "overflow": "hidden"},
        "difficulty": {"flex": "0 0 82px",   "width": "82px"},
        "status":     {"flex": "0 0 66px",   "width": "66px"},
        "time":       {"flex": "0 0 56px",   "width": "56px"},
        "tokens":     {"flex": "0 0 62px",   "width": "62px"},
        "detail":     {"flex": "0 0 160px",  "width": "160px", "minWidth": "0", "overflow": "hidden"},
    }
    ROW_FLEX = {"display": "flex", "alignItems": "center", "width": "100%"}

    _th = lambda t: html.Span(t, style={"fontWeight": "600", "color": C["muted"], "fontSize": "0.72rem", "textTransform": "uppercase", "letterSpacing": "0.04em"})

    header = html.Div([
        html.Div([
            html.Div("",        style={**COL["arrow"]}),
            html.Div(_th("#"),        style={**COL["id"]}),
            html.Div(_th("Question"), style={**COL["question"]}),
            html.Div(_th("Difficulty"), style={**COL["difficulty"]}),
            html.Div(_th("Status"),   style={**COL["status"]}),
            html.Div(_th("Time"),     style={**COL["time"]}),
            html.Div(_th("Tokens"),   style={**COL["tokens"]}),
            html.Div(_th("Detail"),   style={**COL["detail"]}),
        ], style={**ROW_FLEX, "padding": "0.5rem 1rem"}),
    ], style={"borderBottom": f"2px solid {C['border']}", "borderLeft": "3px solid transparent", "marginBottom": "0.3rem"})

    rows = []
    for r in entries:
        qid = r["id"]
        m = r[mode]
        passed = m.get("pass", False)
        is_expanded = qid in expanded
        row_class = "q-row q-row-pass" if passed else "q-row q-row-fail"
        arrow_class = "expand-arrow open" if is_expanded else "expand-arrow"

        summary = html.Div([
            html.Div([
                html.Div(html.Span("▶", className=arrow_class), style={**COL["arrow"]}),
                html.Div(html.Span(f"Q{qid}", style={"fontWeight": "600", "color": C["accent"], "fontSize": "0.85rem"}), style={**COL["id"]}),
                html.Div(html.Span(r["question"][:90] + ("…" if len(r["question"]) > 90 else ""),
                                   style={"fontSize": "0.82rem", "color": C["text2"], "overflow": "hidden", "textOverflow": "ellipsis", "whiteSpace": "nowrap", "display": "block"}),
                         style={**COL["question"]}),
                html.Div(diff_badge(r.get("difficulty", "")), style={**COL["difficulty"]}),
                html.Div(status_pill(passed), style={**COL["status"]}),
                html.Div(html.Span(f"{m.get('time', 0):.1f}s", style={"color": C["muted"], "fontSize": "0.8rem"}), style={**COL["time"]}),
                html.Div(html.Span(f"{m.get('tokens', 0)/1000:.1f}K", style={"color": C["muted"], "fontSize": "0.8rem"}), style={**COL["tokens"]}),
                html.Div(html.Span(m.get("detail", "")[:35], style={"color": C["light"], "fontSize": "0.73rem", "overflow": "hidden", "textOverflow": "ellipsis", "whiteSpace": "nowrap", "display": "block"}),
                         style={**COL["detail"]}),
            ], style=ROW_FLEX),
        ], className=row_class, id={"type": "q-toggle", "index": qid}, n_clicks=0)

        detail = None
        if is_expanded:
            tool_info = "—"
            if mode == "agent":
                tl = m.get("tool_log", [])
                names = [c["name"] for c in tl]
                tool_info = ", ".join(f"{n}:{names.count(n)}" for n in dict.fromkeys(names)) if names else "none"

            detail = html.Div([
                # Metrics
                dbc.Row([
                    dbc.Col(html.Div([html.Div("Time", style={"color": C["muted"], "fontSize": "0.7rem", "fontWeight": "600"}), html.Div(f"{m.get('time', 0):.2f}s", style={"fontWeight": "600"})]), width=2),
                    dbc.Col(html.Div([html.Div("Tokens", style={"color": C["muted"], "fontSize": "0.7rem", "fontWeight": "600"}), html.Div(f"{m.get('tokens', 0):,}", style={"fontWeight": "600"})]), width=2),
                    dbc.Col(html.Div([html.Div("Tools", style={"color": C["muted"], "fontSize": "0.7rem", "fontWeight": "600"}), html.Div(tool_info, style={"fontSize": "0.8rem"})]), width=4) if mode == "agent" else html.Div(),
                    dbc.Col(html.Div([html.Div("Detail", style={"color": C["muted"], "fontSize": "0.7rem", "fontWeight": "600"}), html.Div(m.get("detail", ""), style={"fontSize": "0.8rem", "color": C["danger"] if not passed else C["success"]})]), width=4),
                ], className="mb-3"),
                html.Hr(style={"borderColor": C["border"], "margin": "0.8rem 0"}),
                # SQL
                dbc.Row([
                    dbc.Col([
                        html.Div(f"Generated SQL ({mode})", style={"fontSize": "0.75rem", "color": C["accent"], "fontWeight": "600", "marginBottom": "0.4rem"}),
                        sql_block(m.get("sql", "")),
                    ], md=6),
                    dbc.Col([
                        html.Div("Expected SQL", style={"fontSize": "0.75rem", "color": C["success"], "fontWeight": "600", "marginBottom": "0.4rem"}),
                        sql_block(r.get("expected_sql", "")),
                    ], md=6),
                ], className="mb-3"),
                # Results
                dbc.Row([
                    dbc.Col(result_table(m.get("result"), "Generated Result", C["accent"]), md=6),
                    dbc.Col(result_table(r.get("expected_result"), "Expected Result", C["success"]), md=6),
                ]),
            ], className="q-detail")

        rows.append(html.Div([summary] + ([detail] if detail else []), className="q-divider"))

    count_label = f"{len(entries)} of {len(all_entries)} Questions" if len(entries) != len(all_entries) else f"{len(entries)} Questions"

    return html.Div([
        html.Div([
            html.H5(count_label, style={"fontWeight": "600", "marginBottom": "0"}),
            html.Span(f"{mode.title()} mode", style={"color": C["muted"], "fontSize": "0.8rem"}),
        ], style={"marginBottom": "1rem"}),
        controls, header,
        html.Div(rows, id="questions-list"),
    ])


# ============================================================================
# Analysis Tab
# ============================================================================

def build_analysis(run, stats, mode):
    entries = [r for r in run["results"] if mode in r]
    if not entries: return html.Div("No data")
    pass_e = [r for r in entries if r[mode].get("pass")]
    fail_e = [r for r in entries if not r[mode].get("pass")]

    # Scatter
    scatter = go.Figure()
    scatter.add_trace(go.Scatter(
        x=[r[mode].get("tokens", 0) for r in pass_e], y=[r[mode].get("time", 0) for r in pass_e],
        mode="markers", name="Pass", marker=dict(color=C["success"], size=7, opacity=0.7),
        customdata=[r["id"] for r in pass_e], hovertemplate="Q%{customdata}: %{x:,} tokens, %{y:.1f}s<extra>PASS</extra>",
    ))
    scatter.add_trace(go.Scatter(
        x=[r[mode].get("tokens", 0) for r in fail_e], y=[r[mode].get("time", 0) for r in fail_e],
        mode="markers", name="Fail", marker=dict(color=C["danger"], size=7, opacity=0.7),
        customdata=[r["id"] for r in fail_e], hovertemplate="Q%{customdata}: %{x:,} tokens, %{y:.1f}s<extra>FAIL</extra>",
    ))
    scatter.update_layout(**light_layout(title="Tokens vs Time", xaxis_title="Tokens", yaxis_title="Time (s)", height=350))

    # Time vs correctness
    pt = [r[mode].get("time", 0) for r in pass_e]
    ft = [r[mode].get("time", 0) for r in fail_e]
    tc = go.Figure()
    tc.add_trace(go.Bar(x=["Avg Time", "Median Time"], name="Pass",
                         y=[statistics.mean(pt) if pt else 0, statistics.median(pt) if pt else 0], marker_color=C["success"]))
    tc.add_trace(go.Bar(x=["Avg Time", "Median Time"], name="Fail",
                         y=[statistics.mean(ft) if ft else 0, statistics.median(ft) if ft else 0], marker_color=C["danger"]))
    tc.update_layout(**light_layout(title="Time vs Correctness", barmode="group", height=350, yaxis_title="Seconds"))

    # Tools vs correctness
    tools_fig = empty_fig("Agent-only metric")
    if mode == "agent":
        max_tools = max((r[mode].get("tools", 0) for r in entries), default=0)
        t_labels = list(range(max_tools + 1))
        tools_fig = go.Figure()
        tools_fig.add_trace(go.Bar(x=t_labels, y=[sum(1 for r in pass_e if r[mode].get("tools", 0) == t) for t in t_labels], name="Pass", marker_color=C["success"]))
        tools_fig.add_trace(go.Bar(x=t_labels, y=[sum(1 for r in fail_e if r[mode].get("tools", 0) == t) for t in t_labels], name="Fail", marker_color=C["danger"]))
        tools_fig.update_layout(**light_layout(title="Tool Calls vs Correctness", barmode="stack", height=350, xaxis_title="Tool calls"))

    # Error breakdown
    et = {"SQL Error": 0, "Row Mismatch": 0, "Value Mismatch": 0, "Crash": 0, "Other": 0}
    for r in fail_e:
        d = r[mode].get("detail", "").lower()
        if "sql error" in d: et["SQL Error"] += 1
        elif "mismatch" in d: et["Row Mismatch"] += 1
        elif "values differ" in d: et["Value Mismatch"] += 1
        elif "crash" in d or not r[mode].get("sql"): et["Crash"] += 1
        else: et["Other"] += 1
    et = {k: v for k, v in et.items() if v > 0}
    err_colors = [C["danger"], C["warning"], "#ec4899", C["purple"], C["light"]]
    err_fig = go.Figure(go.Pie(
        values=list(et.values()), labels=list(et.keys()), marker_colors=err_colors[:len(et)],
        hole=0.6, textinfo="label+value", textfont=dict(size=11, color=C["text2"]),
    ))
    err_fig.update_layout(**light_layout(title="Error Type Breakdown", height=350))

    return html.Div([
        dbc.Row([
            dbc.Col(html.Div(dcc.Graph(figure=scatter, config=CHART_CFG), className="chart-card"), md=6),
            dbc.Col(html.Div(dcc.Graph(figure=tc, config=CHART_CFG), className="chart-card"), md=6),
        ]),
        dbc.Row([
            dbc.Col(html.Div(dcc.Graph(figure=tools_fig, config=CHART_CFG), className="chart-card"), md=6),
            dbc.Col(html.Div(dcc.Graph(figure=err_fig, config=CHART_CFG), className="chart-card"), md=6),
        ]),
    ])


# ============================================================================
# Comparison Tab
# ============================================================================

def build_comparison(run, stats):
    if "agent" not in stats or "baseline" not in stats:
        return html.Div("This run has only one mode.", style={"color": C["muted"], "padding": "3rem", "textAlign": "center"})
    a, b = stats["agent"], stats["baseline"]

    cards = dbc.Row([
        dbc.Col(html.Div([
            html.Div([html.Span("●", style={"color": C["accent"], "marginRight": "0.4rem"}), "Agent"],
                      style={"fontSize": "0.85rem", "color": C["muted"], "fontWeight": "600"}),
            html.Div(f"{a['accuracy']:.1f}%", style={"fontSize": "2.5rem", "fontWeight": "700", "color": C["accent"]}),
            dbc.Row([
                dbc.Col(html.Div([html.Div("Avg Time", style={"fontSize": "0.68rem", "color": C["muted"]}), html.Div(f"{a['avg_time']:.1f}s", style={"fontWeight": "600"})]), style={"textAlign": "center"}),
                dbc.Col(html.Div([html.Div("Avg Tokens", style={"fontSize": "0.68rem", "color": C["muted"]}), html.Div(f"{a['avg_tokens']/1000:.1f}K", style={"fontWeight": "600"})]), style={"textAlign": "center"}),
                dbc.Col(html.Div([html.Div("Avg Tools", style={"fontSize": "0.68rem", "color": C["muted"]}), html.Div(f"{a['avg_tools']:.1f}", style={"fontWeight": "600"})]), style={"textAlign": "center"}),
            ], className="mt-3"),
        ], className="kpi-card"), md=6),
        dbc.Col(html.Div([
            html.Div([html.Span("●", style={"color": C["purple"], "marginRight": "0.4rem"}), "Baseline"],
                      style={"fontSize": "0.85rem", "color": C["muted"], "fontWeight": "600"}),
            html.Div(f"{b['accuracy']:.1f}%", style={"fontSize": "2.5rem", "fontWeight": "700", "color": C["purple"]}),
            dbc.Row([
                dbc.Col(html.Div([html.Div("Avg Time", style={"fontSize": "0.68rem", "color": C["muted"]}), html.Div(f"{b['avg_time']:.1f}s", style={"fontWeight": "600"})]), style={"textAlign": "center"}),
                dbc.Col(html.Div([html.Div("Avg Tokens", style={"fontSize": "0.68rem", "color": C["muted"]}), html.Div(f"{b['avg_tokens']/1000:.1f}K", style={"fontWeight": "600"})]), style={"textAlign": "center"}),
                dbc.Col(html.Div([html.Div("Questions", style={"fontSize": "0.68rem", "color": C["muted"]}), html.Div(str(b["total"]), style={"fontWeight": "600"})]), style={"textAlign": "center"}),
            ], className="mt-3"),
        ], className="kpi-card"), md=6),
    ], className="g-3 mb-4")

    # H2H
    results = run["results"]
    qids, colors, hovers = [], [], []
    bp = ao = bo = bf = 0
    for r in results:
        ap = r.get("agent", {}).get("pass") if "agent" in r else None
        bpp = r.get("baseline", {}).get("pass") if "baseline" in r else None
        if ap is None or bpp is None: continue
        qids.append(f"Q{r['id']}")
        if ap and bpp: colors.append(C["accent"]); bp += 1; hovers.append("Both PASS")
        elif ap: colors.append(C["success"]); ao += 1; hovers.append("Agent only")
        elif bpp: colors.append(C["warning"]); bo += 1; hovers.append("Baseline only")
        else: colors.append(C["danger"]); bf += 1; hovers.append("Both FAIL")

    h2h = go.Figure(go.Bar(x=qids, y=[1]*len(qids), marker_color=colors, hovertext=hovers, hoverinfo="text+x", showlegend=False))
    h2h.update_layout(**light_layout(title="Head-to-Head", height=280, yaxis_visible=False, xaxis=dict(tickangle=-45, tickfont=dict(size=6.5))))

    legend = dbc.Row([
        dbc.Col(html.Span(f"■ Both Pass ({bp})", style={"color": C["accent"]})),
        dbc.Col(html.Span(f"■ Agent Only ({ao})", style={"color": C["success"]})),
        dbc.Col(html.Span(f"■ Baseline Only ({bo})", style={"color": C["warning"]})),
        dbc.Col(html.Span(f"■ Both Fail ({bf})", style={"color": C["danger"]})),
    ], style={"fontSize": "0.78rem", "color": C["muted"], "padding": "0.3rem 0"})

    # Accuracy by difficulty
    df = go.Figure()
    for mn, color, st in [("Agent", C["accent"], a), ("Baseline", C["purple"], b)]:
        diffs = st.get("by_difficulty", {})
        xs, ys = [], []
        for d in ["easy", "hard", "very_hard"]:
            dd = diffs.get(d, {"total": 0, "passed": 0})
            xs.append(d.replace("_", " ").title())
            ys.append(dd["passed"] / dd["total"] * 100 if dd["total"] else 0)
        df.add_trace(go.Bar(x=xs, y=ys, name=mn, marker_color=color))
    df.update_layout(**light_layout(title="Accuracy by Difficulty", barmode="group", height=350, yaxis_range=[0, 110]))

    # Efficiency
    ef = go.Figure()
    ef.add_trace(go.Bar(x=["Avg Tokens", "Avg Time (s)"], name="Agent", y=[a["avg_tokens"], a["avg_time"]], marker_color=C["accent"]))
    ef.add_trace(go.Bar(x=["Avg Tokens", "Avg Time (s)"], name="Baseline", y=[b["avg_tokens"], b["avg_time"]], marker_color=C["purple"]))
    ef.update_layout(**light_layout(title="Efficiency", barmode="group", height=350))

    return html.Div([cards,
        html.Div([dcc.Graph(figure=h2h, config=CHART_CFG), legend], className="chart-card"),
        dbc.Row([
            dbc.Col(html.Div(dcc.Graph(figure=df, config=CHART_CFG), className="chart-card"), md=6),
            dbc.Col(html.Div(dcc.Graph(figure=ef, config=CHART_CFG), className="chart-card"), md=6),
        ]),
    ])


# ============================================================================
# Tab — Scaling
# ============================================================================

def build_scaling_tab():
    """Aggregate all runs by schema_size and mode, show scaling charts."""
    from collections import defaultdict

    # Group runs by (mode, schema_size)
    groups = defaultdict(list)
    for r in ALL_RUNS:
        schema = r.get("schema_size")
        if schema is None:
            continue
        stats = ALL_STATS.get(r["key"], compute_stats(r["results"]))
        for mode in stats:
            s = stats[mode]
            groups[(mode, int(schema))].append({
                "accuracy": s["accuracy"],
                "soft_accuracy": s.get("soft_accuracy", s["accuracy"]),
                "avg_tokens": s["avg_tokens"],
                "avg_time": s["avg_time"],
                "avg_tools": s.get("avg_tools", 0),
                "total": s["total"],
                "label": r["label"],
                "reranker": r.get("reranker", False),
            })

    if not groups:
        return html.Div([
            html.H4("Scaling Analysis", style={"marginBottom": "1rem"}),
            html.P("No runs with schema_size metadata found. Run eval with --schema-size flag.",
                    style={"color": C["muted"], "padding": "2rem"}),
        ])

    # Build summary table data
    MODE_COLORS = {"agent": C["accent"], "baseline": C["purple"]}
    MODE_LABELS = {"agent": "Agent", "baseline": "Vanilla"}
    sizes = sorted(set(k[1] for k in groups))
    modes = sorted(set(k[0] for k in groups))

    # Summary table
    table_rows = []
    for mode in modes:
        for sz in sizes:
            runs = groups.get((mode, sz), [])
            if not runs:
                continue
            avg_acc = sum(r["accuracy"] for r in runs) / len(runs)
            avg_soft = sum(r["soft_accuracy"] for r in runs) / len(runs)
            avg_tok = sum(r["avg_tokens"] for r in runs) / len(runs)
            avg_time = sum(r["avg_time"] for r in runs) / len(runs)
            accs = ", ".join(f"{r['accuracy']:.1f}" for r in runs)
            table_rows.append(html.Tr([
                html.Td(MODE_LABELS.get(mode, mode), style={"fontWeight": "600", "color": MODE_COLORS.get(mode, C["text"])}),
                html.Td(f"OCG-{sz}", style={"fontWeight": "600"}),
                html.Td(f"{len(runs)}"),
                html.Td(f"{avg_acc:.1f}%", style={"fontWeight": "700", "color": MODE_COLORS.get(mode, C["text"])}),
                html.Td(f"{avg_soft:.1f}%", style={"fontWeight": "600", "color": C["success"]}),
                html.Td(accs, style={"fontSize": "0.8rem", "color": C["muted"]}),
                html.Td(f"{avg_tok:,.0f}"),
                html.Td(f"{avg_time:.1f}s"),
            ]))

    summary_table = html.Table([
        html.Thead(html.Tr([
            html.Th("Mode"), html.Th("Schema"), html.Th("Runs"),
            html.Th("Strict"), html.Th("Soft"), html.Th("Strict (each)"),
            html.Th("Tokens (avg)"), html.Th("Time (avg)"),
        ], style={"borderBottom": f"2px solid {C['border']}"})),
        html.Tbody(table_rows),
    ], style={"width": "100%", "borderCollapse": "collapse", "fontSize": "0.9rem",
              "lineHeight": "2.2"})

    # --- Chart 1: Accuracy by schema size ---
    acc_fig = go.Figure()
    for mode in modes:
        xs, ys = [], []
        for sz in sizes:
            runs = groups.get((mode, sz), [])
            if runs:
                xs.append(f"OCG-{sz}")
                ys.append(sum(r["accuracy"] for r in runs) / len(runs))
        acc_fig.add_trace(go.Bar(
            x=xs, y=ys, name=MODE_LABELS.get(mode, mode),
            marker_color=MODE_COLORS.get(mode, C["muted"]),
            text=[f"{v:.1f}%" for v in ys], textposition="outside",
        ))
    acc_fig.update_layout(**light_layout(title="Accuracy by Schema Size", xaxis_title="Schema", yaxis_title="Accuracy (%)"))
    acc_fig.update_layout(barmode="group", yaxis_range=[0, 105])

    # --- Chart 2: Token scaling ---
    tok_fig = go.Figure()
    for mode in modes:
        xs, ys = [], []
        for sz in sizes:
            runs = groups.get((mode, sz), [])
            if runs:
                xs.append(f"OCG-{sz}")
                ys.append(sum(r["avg_tokens"] for r in runs) / len(runs))
        tok_fig.add_trace(go.Scatter(
            x=xs, y=ys, name=MODE_LABELS.get(mode, mode), mode="lines+markers+text",
            line=dict(color=MODE_COLORS.get(mode, C["muted"]), width=3),
            marker=dict(size=10),
            text=[f"{v:,.0f}" for v in ys], textposition="top center",
        ))
    tok_fig.update_layout(**light_layout(title="Token Cost by Schema Size", xaxis_title="Schema", yaxis_title="Avg Tokens / Question"))

    # --- Chart 3: Accuracy gap ---
    if "agent" in modes and "baseline" in modes:
        gap_xs, gap_ys = [], []
        for sz in sizes:
            a = groups.get(("agent", sz), [])
            b = groups.get(("baseline", sz), [])
            if a and b:
                a_acc = sum(r["accuracy"] for r in a) / len(a)
                b_acc = sum(r["accuracy"] for r in b) / len(b)
                gap_xs.append(f"OCG-{sz}")
                gap_ys.append(a_acc - b_acc)
        gap_fig = go.Figure(go.Bar(
            x=gap_xs, y=gap_ys,
            marker_color=[C["success"] if v > 0 else C["danger"] for v in gap_ys],
            text=[f"+{v:.1f}pp" if v > 0 else f"{v:.1f}pp" for v in gap_ys],
            textposition="outside",
        ))
        gap_fig.update_layout(**light_layout(title="Agent Advantage (Accuracy Gap)", xaxis_title="Schema", yaxis_title="Gap (pp)"))
        gap_chart = html.Div(dcc.Graph(figure=gap_fig, config=CHART_CFG), className="chart-card")
    else:
        gap_chart = html.Div()

    return html.Div([
        html.H4("Scaling Analysis", style={"marginBottom": "0.5rem"}),
        html.P("Comparing accuracy and token cost as schema complexity grows.",
                style={"color": C["muted"], "marginBottom": "1.5rem", "fontSize": "0.85rem"}),

        html.Div(summary_table, className="chart-card", style={"padding": "1rem", "marginBottom": "1.5rem"}),

        dbc.Row([
            dbc.Col(html.Div(dcc.Graph(figure=acc_fig, config=CHART_CFG), className="chart-card"), md=6),
            dbc.Col(html.Div(dcc.Graph(figure=tok_fig, config=CHART_CFG), className="chart-card"), md=6),
        ]),
        gap_chart,
    ])


# ============================================================================
# Callbacks — Mode + Expand
# ============================================================================

@callback(Output("current-mode", "data"), Input({"type": "mode-btn", "index": ALL}, "n_clicks"), prevent_initial_call=True)
def toggle_mode(_):
    if not ctx.triggered_id: return no_update
    return ctx.triggered_id["index"]


@callback(Output("expanded-qs", "data"), Input({"type": "q-toggle", "index": ALL}, "n_clicks"), State("expanded-qs", "data"), prevent_initial_call=True)
def toggle_question(n_clicks_list, expanded):
    if not ctx.triggered or not ctx.triggered_id: return no_update
    # Guard: only react to real clicks (n_clicks > 0), not to dynamic component mounts
    if not ctx.triggered[0].get("value"): return no_update
    qid = ctx.triggered_id["index"]
    expanded = list(expanded or [])
    if qid in expanded: expanded.remove(qid)
    else: expanded.append(qid)
    return expanded


@callback(
    Output("q-filter-state", "data"),
    Input({"type": "q-filter", "index": ALL}, "n_clicks"),
    Input("q-search", "value"),
    State("q-filter-state", "data"),
    prevent_initial_call=True,
)
def update_q_filter(n_clicks_list, search, current):
    if not ctx.triggered or not ctx.triggered_id: return no_update
    trigger = ctx.triggered[0]
    current = dict(current or {"filter": "all", "search": ""})
    triggered_id = ctx.triggered_id
    if isinstance(triggered_id, dict) and triggered_id.get("type") == "q-filter":
        # Guard against spurious fires on dynamic component mount (n_clicks=0)
        if not trigger.get("value"): return no_update
        current["filter"] = triggered_id["index"]
    elif triggered_id == "q-search":
        current["search"] = search or ""
    return current


@callback(
    Output("trends-filter-state", "data"),
    Input("trends-op", "value"),
    Input("trends-n", "value"),
    State("trends-filter-state", "data"),
    prevent_initial_call=True,
)
def update_trends_filter(op, n, current):
    if not ctx.triggered or not ctx.triggered_id: return no_update
    current = dict(current or {"op": "gte", "n": 0})
    tid = ctx.triggered_id
    if tid == "trends-op" and op:
        current["op"] = op
    elif tid == "trends-n":
        current["n"] = int(n) if n is not None else 0
    return current


@callback(
    Output("trends-charts", "children"),
    Output("trends-count-badge", "children"),
    Input("trends-filter-state", "data"),
    Input("current-mode", "data"),
    Input("main-tabs", "active_tab"),
)
def update_trends_charts(trends_filter, mode, active_tab):
    if active_tab != "tab-trends":
        return no_update, no_update
    all_sorted, runs = _apply_trends_filter(trends_filter or {})
    badge = f"→ {len(runs)} of {len(all_sorted)} runs"
    return build_trends_charts(mode, trends_filter or {}), badge


# ============================================================================
# Entry Point
# ============================================================================

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8050)
    parser.add_argument("--no-debug", action="store_true")
    args = parser.parse_args()
    print(f"\n  Text-to-SQL Benchmark Dashboard")
    print(f"  {len(ALL_RUNS)} runs loaded")
    print(f"  http://localhost:{args.port}\n")
    app.run(debug=not args.no_debug, port=args.port)
