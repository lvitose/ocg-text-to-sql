#!/usr/bin/env python3
"""seed_recall_v4.py -- two audit statistics for the paper, recomputed on the
September-2026 rerun logs (Part 1A, seeded agent, OCG-14/24/32 x 3 iterations).

STATISTIC 1  table-qualified seed recall of gold-SQL columns
STATISTIC 2  do failing agent SQLs reference the correct physical tables?

Inputs
  RUNS_DIR/run_*.json      run logs; only labels p1a_agent_ocg{14,24,32}_iter{1,2,3}
                           (files containing "smoke" are skipped). Default: the runs/ folder beside
                           this script's folder (layout of the released logs), else <dataset>/output/runs.
  knowledge graph          per run, KG nodes of type table / column / metric. The file name comes from the
                           run log (knowledge_graph_path); it is read from ../knowledge_graph/ when that
                           folder exists (released logs), else from the logged path, else from CSV_DIR.
                           Its SHA-256 must equal the hash recorded in the run log.
  CSV_DIR/<table>.csv      physical table headers. Default: the database/ folder of the data record when this
                           script sits in it, else <dataset>/output (the same CSVs the harness loads via
                           eval_exec.create_duckdb).  Used ONLY to qualify gold columns that
                           exist physically but are absent from the KG (g_orders.order_year).
  YAML_QUESTIONS           optional; supplies extra gold variants for a sensitivity number.

Outputs (next to this script unless --out is given)
  seed_recall_v4.json      all numbers, definitions, per-record details
  seed_recall_v4.md        two compact tables per tier + definitions + caveats

Run
  python seed_recall_v4.py --out <dir>                     inside the data record (no other argument needed)
  OCG_DATASET_DIR=<dataset dir> python seed_recall_v4.py   elsewhere (or --runs / --csv-dir / --yaml / --out)
  Without the table CSVs the gold columns are qualified against the knowledge graph only and the numbers
  can differ.
"""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import os
import re
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope

# Defaults: the released-logs layout around this script when it exists, else the dataset directory ($OCG_DATASET_DIR);
# every path can also be given on the command line.
_HERE = os.path.dirname(os.path.abspath(__file__))
_DATASET = os.environ.get("OCG_DATASET_DIR") or os.path.expanduser("~/ocg-paper-rerun")


def _first(*paths: str) -> str:
    return next((p for p in paths if os.path.exists(p)), paths[-1])


RUNS_DIR = _first(os.path.join(_HERE, "..", "runs"), os.path.join(_DATASET, "output", "runs"))
CSV_DIR = _first(os.path.join(_HERE, "..", "..", "..", "..", "database"), os.path.join(_DATASET, "output"))
YAML_QUESTIONS = _first(os.path.join(_HERE, "..", "..", "..", "..", "config", "ocg120_benchmark.yaml"),
                        os.path.join(_DATASET, "config", "ocg120_benchmark.yaml"))
KG_DIR = os.path.join(_HERE, "..", "knowledge_graph")
OUT_DIR = _HERE


def _portable(path: str) -> str:
    """Form of an input path written to the output file: relative to the dataset directory ("<dataset>/...") when
    inside it, otherwise relative to this script's folder; never an absolute path of the machine that ran it."""
    p, ds = os.path.abspath(path), os.path.abspath(_DATASET)
    if p == ds or p.startswith(ds + os.sep):
        return "/".join(["<dataset>"] + os.path.relpath(p, ds).split(os.sep)) if p != ds else "<dataset>"
    return "/".join(os.path.relpath(p, _HERE).split(os.sep))


def resolve_kg(logged_path: str, sha256: str | None, csv_dir: str) -> str:
    """Locate the knowledge graph a run used (see the module docstring) and check its hash against the run log."""
    name = os.path.basename(logged_path)
    path = _first(os.path.join(KG_DIR, name), logged_path, os.path.join(csv_dir, name))
    if sha256:
        with open(path, "rb") as fh:
            found = hashlib.sha256(fh.read()).hexdigest()
        if found != sha256:
            raise RuntimeError(f"{path}: SHA-256 {found[:12]} differs from the hash in the run log ({sha256[:12]})")
    return path
LABEL_RE = re.compile(r"^p1a_agent_ocg(14|24|32)_iter([123])$")
DIALECT = "duckdb"
TIERS = (14, 24, 32)
ITERS = (1, 2, 3)

DEFINITIONS = {
    "statistic_1": (
        "Table-qualified seed recall of gold columns. For each gold SQL variant of a question the set of "
        "physical (table, column) pairs is extracted with sqlglot (dialect duckdb): parse, then "
        "sqlglot.optimizer.qualify.qualify() against the tier schema so that unqualified columns and aliases "
        "resolve to their source; a pair is kept only when the resolved source is a base table that is a node "
        "of the tier knowledge graph (columns whose source is a CTE or derived table are dropped; the physical "
        "columns referenced inside the CTE are counted in the CTE's own scope). The qualification schema is "
        "{table: {column: type}} built from the KG column nodes, extended with the physical column headers of "
        "the tier tables (CSV files loaded by the harness); the extension matters only for g_orders.order_year, "
        "which four gold queries use and which the KG does not list. A pair (t, c) is COVERED by the seed if "
        "(a) the 'Relevant Columns' or 'Value Matches' section contains the whole-word token 't.c', or (b) the "
        "'Exact Column Names' section has a line for table t that lists c. The 'Database Overview' and "
        "'Relevant Metrics' sections are not used (a metrics-inclusive number and a stricter entry-only number, which "
        "accepts only the column entry itself or the value-match target rather than any token in the section text, "
        "are reported as sensitivities). "
        "Per (question, tier, iteration) record: recall_v = |covered| / |gold pairs| for every variant v; the "
        "variant with the maximum recall is recorded (the seed must support at least one correct formulation) "
        "together with whether it is complete (recall = 1.0); recall against the first variant is kept for "
        "reference. Per tier (pooled over the three iterations, and per iteration): micro recall = sum of "
        "covered pairs / sum of gold pairs over records (max-variant); macro recall = mean of per-record "
        "recall; complete share = share of records with recall 1.0; execution accuracy (agent.pass) split by "
        "complete vs incomplete coverage. Table-level recall = share of gold tables of the max-variant "
        "(every base-table reference of the query, including tables without column references) that appear as "
        "a 'table:' line in 'Exact Column Names' or as the table part of a 't.c' token in 'Relevant Columns' "
        "('Value Matches' is not used for the table-level measure, as specified). Variants that fail to parse "
        "or qualify are skipped and counted; records with no qualifiable variant or with zero gold pairs are "
        "excluded from the macro/complete/accuracy figures and counted."
    ),
    "statistic_2": (
        "Do failing agent SQLs reference the correct physical tables? For every (question, tier, iteration) "
        "with agent.pass = false and a non-empty agent SQL, tables_agent = the set of base-table references "
        "(sqlglot Table nodes whose name is a table of the tier KG; CTE names are ignored) and, for each gold "
        "variant, tables_gold likewise. The failure references the correct physical tables if some gold "
        "variant satisfies tables_gold is a subset of tables_agent (the agent may join extra tables). Reported "
        "per tier and pooled: number of failing records with non-empty SQL, number of empty-SQL failures, "
        "the share of non-empty failures with correct tables, and per distinct (question, tier) that failed in "
        "at least one iteration: 'all' counts the combination as correct-tables when it has at least one "
        "non-empty failing SQL and every non-empty failing SQL references the correct tables; 'any' counts it "
        "when at least one does. Combinations whose failures all have empty SQL count as not correct-tables "
        "under both criteria and are reported separately."
    ),
}


# ----------------------------------------------------------------------------- inputs
def load_runs(runs_dir: str) -> dict[tuple[int, int], dict]:
    runs: dict[tuple[int, int], dict] = {}
    for path in sorted(glob.glob(os.path.join(runs_dir, "run_*.json"))):
        if "smoke" in os.path.basename(path):
            continue
        with open(path) as fh:
            data = json.load(fh)
        m = LABEL_RE.match(data.get("label", ""))
        if not m:
            continue
        key = (int(m.group(1)), int(m.group(2)))
        if key in runs:
            raise RuntimeError(f"duplicate run for tier/iter {key}: {path} and {runs[key]['_path']}")
        data["_path"] = path
        runs[key] = data
    missing = [(t, i) for t in TIERS for i in ITERS if (t, i) not in runs]
    if missing:
        raise RuntimeError(f"missing runs for (tier, iter): {missing}")
    return runs


def load_kg(path: str) -> tuple[set[str], dict[str, dict[str, str]]]:
    with open(path) as fh:
        kg = json.load(fh)
    tables: set[str] = set()
    columns: dict[str, dict[str, str]] = {}
    for node in kg["nodes"]:
        if node.get("type") == "table":
            tables.add(node["name"].lower())
        elif node.get("type") == "column":
            columns.setdefault(node["table"].lower(), {})[node["name"].lower()] = (
                (node.get("data_type") or "TEXT").upper()
            )
    for t in columns:
        if t not in tables:
            raise RuntimeError(f"{path}: column node references unknown table {t}")
    return tables, columns


def physical_schema(tables: set[str], kg_columns: dict, csv_dir: str):
    """KG schema extended with the physical CSV header columns of the tier tables."""
    schema = {t: dict(kg_columns.get(t, {})) for t in tables}
    extra: dict[str, list[str]] = {}
    kg_only: dict[str, list[str]] = {}
    for t in sorted(tables):
        p = os.path.join(csv_dir, f"{t}.csv")
        if not os.path.exists(p):
            continue
        with open(p, newline="") as fh:
            header = [c.strip().lower() for c in next(csv.reader(fh))]
        for c in header:
            if c and c not in schema[t]:
                schema[t][c] = "TEXT"
                extra.setdefault(t, []).append(c)
        for c in sorted(set(kg_columns.get(t, {})) - set(header)):
            kg_only.setdefault(t, []).append(c)
    return schema, extra, kg_only


def load_yaml_variants(path: str) -> dict[str, list[str]]:
    if not path or not os.path.exists(path):
        return {}
    try:
        import yaml  # type: ignore
    except ImportError:
        return {}
    with open(path) as fh:
        doc = yaml.safe_load(fh)
    out = {}
    for q in doc.get("questions", []):
        v = q.get("expected_sql")
        out[q["id"]] = list(v) if isinstance(v, list) else [v]
    return out


def gold_variants(result: dict) -> list[str]:
    v = result.get("expected_sql")
    if isinstance(v, str):
        return [v]
    return [x for x in (v or []) if isinstance(x, str) and x.strip()]


# ----------------------------------------------------------------------------- SQL analysis
class QualifyFailure(Exception):
    pass


def _resolve_source(scope, alias: str):
    s = scope
    while s is not None:
        if alias in s.sources:
            return s.sources[alias]
        s = s.parent
    return None


def gold_column_pairs(sql: str, schema: dict, kg_tables: set[str]) -> tuple[set[tuple[str, str]], int]:
    """Physical (table, column) pairs referenced by a gold SQL. Raises QualifyFailure."""
    try:
        tree = sqlglot.parse_one(sql, read=DIALECT)
        tree = qualify(tree, schema=schema, dialect=DIALECT, validate_qualify_columns=True)
    except (SqlglotError, Exception) as e:  # ParseError / OptimizeError / anything else
        raise QualifyFailure(f"{type(e).__name__}: {str(e)[:160]}") from e
    pairs: set[tuple[str, str]] = set()
    unresolved = 0
    for scope in traverse_scope(tree):
        for col in scope.columns:
            if not col.table:
                unresolved += 1
                continue
            src = _resolve_source(scope, col.table)
            if isinstance(src, exp.Table):
                if src.name.lower() in kg_tables:
                    pairs.add((src.name.lower(), col.name.lower()))
            elif src is None:
                unresolved += 1
            # else: source is a CTE / derived-table scope -> not a physical pair
    return pairs, unresolved


def referenced_tables(sql: str, kg_tables: set[str]) -> set[str]:
    """Base tables of the tier KG referenced by Table nodes (CTE names ignored)."""
    exprs = [e for e in sqlglot.parse(sql, read=DIALECT) if e is not None]
    cte_names = {cte.alias_or_name.lower() for e in exprs for cte in e.find_all(exp.CTE)}
    tables = set()
    for e in exprs:
        for t in e.find_all(exp.Table):
            name = t.name.lower()
            if name in kg_tables and name not in cte_names:
                tables.add(name)
    return tables


# ----------------------------------------------------------------------------- seed parsing
HEADER_RE = re.compile(r"^=== (.+?) ===\s*$", re.M)
SECTION_KEYS = (
    ("Database Overview", "overview"),
    ("Relevant Metrics", "metrics"),
    ("Relevant Columns", "columns"),
    ("Value Matches", "values"),
    ("Exact Column Names", "exact"),
)
TC_RE = re.compile(r"(?<![\w.])([A-Za-z_]\w*)\.([A-Za-z_]\w*)(?!\w)")
EXACT_LINE_RE = re.compile(r"^\s*([A-Za-z_]\w*):\s*(.*?)\s*$", re.M)
# stricter matcher used for the 'entry_only' sensitivity: the column entry itself
# ("  0.999  g_products.brand (STRING) -- ...") and the value-match target ('"lit" -> t.c -- ...')
ENTRY_RE = re.compile(r"^\s*\d+(?:\.\d+)?\s+([A-Za-z_]\w*)\.([A-Za-z_]\w*)(?!\w)", re.M)
ARROW_RE = re.compile(r"(?:\u2192|->)\s*([A-Za-z_]\w*)\.([A-Za-z_]\w*)(?!\w)")


def parse_seed_sections(text: str) -> tuple[dict[str, str], list[str]]:
    sections: dict[str, str] = {}
    unknown: list[str] = []
    heads = list(HEADER_RE.finditer(text))
    for i, h in enumerate(heads):
        title = h.group(1)
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        key = next((k for prefix, k in SECTION_KEYS if title.startswith(prefix)), None)
        if key is None:
            unknown.append(title)
            key = "other"
        sections[key] = sections.get(key, "") + "\n" + text[h.end():end]
    return sections, unknown


class SeedIndex:
    def __init__(self, seed_text: str):
        self.sections, self.unknown_sections = parse_seed_sections(seed_text or "")
        self.tc_columns = {(a.lower(), b.lower()) for a, b in TC_RE.findall(self.sections.get("columns", ""))}
        self.tc_values = {(a.lower(), b.lower()) for a, b in TC_RE.findall(self.sections.get("values", ""))}
        self.tc_metrics = {(a.lower(), b.lower()) for a, b in TC_RE.findall(self.sections.get("metrics", ""))}
        self.entry_columns = {(a.lower(), b.lower()) for a, b in ENTRY_RE.findall(self.sections.get("columns", ""))}
        self.arrow_values = {(a.lower(), b.lower()) for a, b in ARROW_RE.findall(self.sections.get("values", ""))}
        self.exact: dict[str, set[str]] = {}
        for m in EXACT_LINE_RE.finditer(self.sections.get("exact", "")):
            cols = {c.strip().lower() for c in m.group(2).split(",") if c.strip()}
            self.exact.setdefault(m.group(1).lower(), set()).update(cols)
        self.tables_in_columns = {t for t, _ in self.tc_columns}

    def covers(self, t: str, c: str, include_metrics: bool = False, entry_only: bool = False) -> bool:
        if c in self.exact.get(t, ()):
            return True
        if entry_only:
            return (t, c) in self.entry_columns or (t, c) in self.arrow_values
        if (t, c) in self.tc_columns or (t, c) in self.tc_values:
            return True
        return include_metrics and (t, c) in self.tc_metrics

    def has_table(self, t: str) -> bool:
        return t in self.exact or t in self.tables_in_columns


# ----------------------------------------------------------------------------- statistic 1
def evaluate_record(variants, seed: SeedIndex, pair_cache, schema_key, schema, kg_tables, include_metrics,
                    entry_only=False):
    """Evaluate one (question, tier, iteration) record under one mode."""
    per_variant = []
    n_failed = 0
    for idx, sql in enumerate(variants):
        ck = (schema_key, sql)
        if ck not in pair_cache:
            try:
                pairs, unresolved = gold_column_pairs(sql, schema, kg_tables)
                pair_cache[ck] = ("ok", pairs, unresolved)
            except QualifyFailure as e:
                pair_cache[ck] = ("fail", str(e), 0)
        status, payload, unresolved = pair_cache[ck]
        if status == "fail":
            n_failed += 1
            per_variant.append(None)
            continue
        pairs = payload
        covered = {p for p in pairs if seed.covers(p[0], p[1], include_metrics, entry_only)}
        per_variant.append(
            dict(idx=idx, n_gold=len(pairs), n_covered=len(covered),
                 recall=(len(covered) / len(pairs)) if pairs else None,
                 covered=sorted(covered), uncovered=sorted(pairs - covered), unresolved=unresolved)
        )
    out = dict(n_variants=len(variants), n_variants_failed=n_failed, recall=None, complete=None,
               n_gold=0, n_covered=0, variant_idx=None, excluded=None, covered=[], uncovered=[],
               first_recall=None, first_complete=None, unresolved=0)
    ok = [v for v in per_variant if v is not None]
    if not ok:
        out["excluded"] = "no_variant_qualified"
        return out
    defined = [v for v in ok if v["recall"] is not None]
    if not defined:
        out["excluded"] = "zero_gold_pairs"
        return out
    best = max(defined, key=lambda v: (v["recall"], -v["idx"]))  # ties -> first variant
    out.update(recall=best["recall"], complete=best["recall"] == 1.0, n_gold=best["n_gold"],
               n_covered=best["n_covered"], variant_idx=best["idx"], covered=best["covered"],
               uncovered=best["uncovered"], unresolved=best["unresolved"])
    first = per_variant[0]
    if first is not None and first["recall"] is not None:
        out["first_recall"] = first["recall"]
        out["first_complete"] = first["recall"] == 1.0
    return out


def pct(x, nd=1):
    return None if x is None else round(100.0 * x, nd)


def aggregate_stat1(records: list[dict], mode: str) -> dict:
    ev = [r["modes"][mode] for r in records]
    used = [(r, e) for r, e in zip(records, ev) if e["recall"] is not None]
    sum_gold = sum(e["n_gold"] for _, e in used)
    sum_cov = sum(e["n_covered"] for _, e in used)
    recalls = [e["recall"] for _, e in used]
    complete = [(r, e) for r, e in used if e["complete"]]
    incomplete = [(r, e) for r, e in used if not e["complete"]]
    firsts = [e["first_recall"] for _, e in used if e["first_recall"] is not None]
    n_pass_c = sum(1 for r, _ in complete if r["pass"])
    n_pass_i = sum(1 for r, _ in incomplete if r["pass"])
    n_pass = sum(1 for r in records if r["pass"])
    agg = dict(
        records=len(records),
        records_used=len(used),
        records_excluded_no_variant_qualified=sum(1 for e in ev if e["excluded"] == "no_variant_qualified"),
        records_excluded_zero_gold_pairs=sum(1 for e in ev if e["excluded"] == "zero_gold_pairs"),
        variants_total=sum(e["n_variants"] for e in ev),
        variants_failed=sum(e["n_variants_failed"] for e in ev),
        gold_pairs=sum_gold,
        covered_pairs=sum_cov,
        micro_recall_pct=pct(sum_cov / sum_gold) if sum_gold else None,
        macro_recall_pct=pct(statistics.mean(recalls)) if recalls else None,
        complete_records=len(complete),
        complete_share_pct=pct(len(complete) / len(used)) if used else None,
        pass_given_complete=dict(k=n_pass_c, n=len(complete), pct=pct(n_pass_c / len(complete)) if complete else None),
        pass_given_incomplete=dict(k=n_pass_i, n=len(incomplete), pct=pct(n_pass_i / len(incomplete)) if incomplete else None),
        pass_overall=dict(k=n_pass, n=len(records), pct=pct(n_pass / len(records)) if records else None),
        first_variant_macro_recall_pct=pct(statistics.mean(firsts)) if firsts else None,
        first_variant_complete_share_pct=pct(sum(1 for _, e in used if e["first_complete"]) / len(firsts)) if firsts else None,
    )
    if mode == "primary":
        tg = sum(r["table"]["n_gold_tables"] for r, _ in used)
        tc = sum(r["table"]["n_covered_tables"] for r, _ in used)
        agg["table_level"] = dict(
            gold_tables=tg, covered_tables=tc, micro_recall_pct=pct(tc / tg) if tg else None,
            all_tables_present_records=sum(1 for r, _ in used if r["table"]["all_present"]),
            all_tables_present_share_pct=pct(sum(1 for r, _ in used if r["table"]["all_present"]) / len(used)) if used else None,
        )
    return agg


# ----------------------------------------------------------------------------- statistic 2
def aggregate_stat2(fails: list[dict]) -> dict:
    nonempty = [f for f in fails if not f["empty_sql"]]
    parse_failed = [f for f in nonempty if f["correct_tables"] is None]
    correct = [f for f in nonempty if f["correct_tables"]]
    per_qt: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for f in fails:
        per_qt[(f["id"], f["tier"])].append(f)
    qt_all = qt_any = qt_empty_only = 0
    qt_rows = []
    for (qid, tier), lst in sorted(per_qt.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        ne = [f for f in lst if not f["empty_sql"]]
        all_ok = bool(ne) and all(f["correct_tables"] for f in ne)
        any_ok = any(bool(f["correct_tables"]) for f in ne)
        if not ne:
            qt_empty_only += 1
        qt_all += all_ok
        qt_any += any_ok
        qt_rows.append(dict(id=qid, tier=tier, failing_iters=[f["iter"] for f in lst],
                            empty_sql_iters=[f["iter"] for f in lst if f["empty_sql"]],
                            correct_tables_per_iter={str(f["iter"]): f["correct_tables"] for f in ne},
                            all_correct=all_ok, any_correct=any_ok,
                            tables_gold=lst[0]["tables_gold"],
                            tables_agent={str(f["iter"]): f["tables_agent"] for f in ne}))
    n_qt = len(per_qt)
    return dict(
        failing_records=len(fails),
        failing_records_nonempty_sql=len(nonempty),
        failing_records_empty_sql=len(fails) - len(nonempty),
        agent_sql_parse_failures=len(parse_failed),
        correct_tables_per_failure=dict(k=len(correct), n=len(nonempty),
                                        pct=pct(len(correct) / len(nonempty)) if nonempty else None),
        distinct_question_tier_failed=n_qt,
        distinct_question_tier_empty_sql_only=qt_empty_only,
        correct_tables_all_failing_sqls=dict(k=qt_all, n=n_qt, pct=pct(qt_all / n_qt) if n_qt else None),
        correct_tables_any_failing_sql=dict(k=qt_any, n=n_qt, pct=pct(qt_any / n_qt) if n_qt else None),
        per_question_tier=qt_rows,
    )


# ----------------------------------------------------------------------------- markdown
def _f(x, nd=1):
    return "n/a" if x is None else f"{x:.{nd}f}"


def _kn(d):
    return f"{d['k']}/{d['n']} ({_f(d['pct'])} %)" if d and d["n"] else "n/a"


def render_md(out: dict) -> str:
    s1, s2, sn = out["statistic_1"], out["statistic_2"], out["sanity"]
    L = []
    L.append("# Seed recall and table selection audit (v4, September-2026 rerun logs)\n")
    L.append(f"Generated {out['generated_at']} by `{os.path.basename(out['script'])}` (sqlglot {out['sqlglot_version']}). "
             f"Runs: Part 1A seeded agent, labels `{out['inputs']['label_pattern']}`, three iterations per tier; "
             f"records = (question, tier, iteration).\n")
    L.append("## Statistic 1: table-qualified seed recall of gold columns (max-recall variant)\n")
    L.append("| Tier | Questions | Records used | Gold pairs | Micro recall | Macro recall | Complete seeds | EX \\| complete | EX \\| incomplete | Table recall (all tables present) | Micro per iteration |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    rows = [(f"OCG-{t}", s1["per_tier"][str(t)], s1["per_iteration"][str(t)]) for t in TIERS]
    rows.append(("Pooled (q x tier)", s1["pooled_all_tiers"], None))
    for name, a, per_it in rows:
        it_txt = " / ".join(_f(per_it[str(i)]["micro_recall_pct"]) for i in ITERS) if per_it else "-"
        L.append(f"| {name} | {a['questions']} | {a['records_used']} of {a['records']} | {a['gold_pairs']} | "
                 f"{_f(a['micro_recall_pct'])} % | {_f(a['macro_recall_pct'])} % | {a['complete_records']} ({_f(a['complete_share_pct'])} %) | "
                 f"{_kn(a['pass_given_complete'])} | {_kn(a['pass_given_incomplete'])} | {_f(a['table_level']['micro_recall_pct'])} % "
                 f"({_f(a['table_level']['all_tables_present_share_pct'])} %) | {it_txt} |")
    L.append("")
    L.append("Sensitivity (pooled over iterations; micro / macro / complete-share, %):\n")
    L.append("| Tier | incl. Relevant-Metrics tokens | entry-only tokens (stricter) | strict KG-only schema (variants skipped) | yaml variants (max over all) | first variant (macro / complete) |")
    L.append("|---|---|---|---|---|---|")
    for key in [str(t) for t in TIERS] + ["pooled_all_tiers"]:
        se = s1["sensitivity"][key]
        pt = s1["per_tier"][key] if key != "pooled_all_tiers" else s1["pooled_all_tiers"]
        m, k, y, eo = se["incl_metrics"], se["strict_kg"], se["yaml_variants"], se["entry_only"]
        L.append(f"| {'OCG-' + key if key != 'pooled_all_tiers' else 'Pooled'} | {_f(m['micro_recall_pct'])} / {_f(m['macro_recall_pct'])} / {_f(m['complete_share_pct'])} | "
                 f"{_f(eo['micro_recall_pct'])} / {_f(eo['macro_recall_pct'])} / {_f(eo['complete_share_pct'])} | "
                 f"{_f(k['micro_recall_pct'])} / {_f(k['macro_recall_pct'])} / {_f(k['complete_share_pct'])} ({k['variants_failed']} of {k['variants_total']} skipped, {k['records_used']} records) | "
                 f"{_f(y['micro_recall_pct'])} / {_f(y['macro_recall_pct'])} / {_f(y['complete_share_pct'])} | "
                 f"{_f(pt['first_variant_macro_recall_pct'])} / {_f(pt['first_variant_complete_share_pct'])} |")
    L.append("")
    L.append("**Definition.** " + out["definitions"]["statistic_1"] + "\n")

    L.append("## Statistic 2: do failing agent SQLs reference the correct physical tables?\n")
    L.append("| Tier | Failing records | of which empty SQL | Correct tables per failure (non-empty SQL) | Distinct failing (question, tier) | All failing SQLs correct | Any failing SQL correct | Empty-SQL-only combos |")
    L.append("|---|---|---|---|---|---|---|---|")
    for t in list(TIERS) + ["pooled"]:
        a = s2["per_tier"][str(t)] if t != "pooled" else s2["pooled"]
        L.append(f"| {'OCG-' + str(t) if t != 'pooled' else 'Pooled'} | {a['failing_records']} | {a['failing_records_empty_sql']} | "
                 f"{_kn(a['correct_tables_per_failure'])} | {a['distinct_question_tier_failed']} | "
                 f"{_kn(a['correct_tables_all_failing_sqls'])} | {_kn(a['correct_tables_any_failing_sql'])} | {a['distinct_question_tier_empty_sql_only']} |")
    L.append("")
    L.append("**Definition.** " + out["definitions"]["statistic_2"] + "\n")

    L.append("## Sanity checks and caveats\n")
    L.append(f"- {sn['records_total']} records = {sn['distinct_question_tier']} distinct (question, tier) combinations x 3 iterations; "
             f"{sn['distinct_questions']} distinct questions; empty seeds: {sn['seeds_empty']}; seeds without a 'Relevant Columns' section: "
             f"{sn['seeds_without_relevant_columns']}; without 'Exact Column Names': {sn['seeds_without_exact_columns']}; unknown seed sections: {sn['unknown_seed_sections'] or 'none'}.")
    L.append(f"- Gold variants: the run logs carry one gold SQL per question (a string), so the max-recall and first-variant numbers coincide; "
             f"the benchmark yaml carries a second variant for {sn['yaml_multi_variant_questions'] or 'no'} question(s) (sensitivity column).")
    L.append(f"- Parsing/qualification (primary, physical schema): {sn['variants_primary']['failed']} of {sn['variants_primary']['total']} variants failed; "
             f"unresolved column references: {sn['unresolved_columns_primary']}. Strict KG-only schema: {sn['variants_strict_kg']['failed']} of "
             f"{sn['variants_strict_kg']['total']} variants fail (questions {sorted({q for q, _ in sn['variants_strict_kg']['failed_question_tier']})}, "
             f"all because of `g_orders.order_year`, which the KG does not list); the primary numbers keep these queries and count that pair as uncovered.")
    notes = {t: v["physical_columns_absent_from_kg"] for t, v in out["schema_notes"].items()}
    L.append(f"- KG vs physical schema: physical columns absent from the KG (per tier): {json.dumps(notes)}; KG columns absent from the CSVs (KG-32): "
             f"{json.dumps(out['schema_notes']['32']['kg_columns_absent_from_csv'])}.")
    L.append(f"- Example covered pair: {json.dumps(sn['example_covered_pair'])}; example uncovered pair: {json.dumps(sn['example_uncovered_pair'])}; "
             f"example wrong-table failure: {json.dumps(sn['example_wrong_tables_failure'])}; USING-join expansion check: {json.dumps(sn['using_join_example'])}.")
    L.append(f"- Most frequent uncovered pairs (records): {', '.join(f'{p} ({n})' for p, n in sn['uncovered_pair_frequency'][:12])}.")
    L.append(f"- Coverage matcher: {sn['pairs_covered_only_by_description_tokens']} of {s1['pooled_all_tiers']['gold_pairs']} gold pairs are covered only by a "
             f"'t.c' token inside description text of the 'Relevant Columns' / 'Value Matches' sections (typically an FK note), not by a column entry; "
             f"the 'entry-only' sensitivity column excludes them.")
    L.append(f"- Agent SQL parse failures in Statistic 2: {s2['pooled']['agent_sql_parse_failures']}.")
    L.append("")
    return "\n".join(L)


# ----------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", default=RUNS_DIR)
    ap.add_argument("--csv-dir", default=CSV_DIR)
    ap.add_argument("--yaml", default=YAML_QUESTIONS)
    ap.add_argument("--out", default=OUT_DIR)
    args = ap.parse_args()

    runs = load_runs(args.runs)
    yaml_variants = load_yaml_variants(args.yaml)
    print(f"runs: {len(runs)} files; sqlglot {sqlglot.__version__}; yaml variants loaded: {len(yaml_variants)}")

    # per-tier schema
    tier_info: dict[int, dict] = {}
    for tier in TIERS:
        kg_paths = {runs[(tier, i)]["knowledge_graph_path"] for i in ITERS}
        kg_shas = {runs[(tier, i)].get("knowledge_graph_sha256") for i in ITERS}
        if len(kg_paths) != 1 or len(kg_shas) != 1:
            raise RuntimeError(f"tier {tier}: iterations use different KGs: {kg_paths} {kg_shas}")
        kg_sha = kg_shas.pop()
        kg_path = resolve_kg(kg_paths.pop(), kg_sha, args.csv_dir)
        tables, kg_cols = load_kg(kg_path)
        if not any(os.path.exists(os.path.join(args.csv_dir, f"{t}.csv")) for t in tables):
            print(f"  WARNING: no table CSVs in {args.csv_dir} (set OCG_DATASET_DIR or --csv-dir); "
                  f"gold columns are qualified against the knowledge graph only")
        phys, extra, kg_only = physical_schema(tables, kg_cols, args.csv_dir)
        tier_info[tier] = dict(kg_path=kg_path, kg_sha256=kg_sha, tables=tables, kg_schema=kg_cols,
                               physical_schema=phys, physical_not_in_kg=extra, kg_not_in_csv=kg_only)
        print(f"  OCG-{tier}: {len(tables)} tables, {sum(len(v) for v in kg_cols.values())} KG columns, "
              f"physical columns absent from KG: {extra or 'none'}")

    # ---- per-record evaluation
    records: list[dict] = []
    fails: list[dict] = []
    pair_cache: dict = {}
    unknown_sections: set[str] = set()
    modes = ("primary", "incl_metrics", "entry_only", "strict_kg", "yaml_variants")
    for (tier, it) in sorted(runs):
        run = runs[(tier, it)]
        ti = tier_info[tier]
        ids_seen = set()
        for r in run["results"]:
            if r["id"] in ids_seen:
                raise RuntimeError(f"duplicate question id {r['id']} in {run['_path']}")
            ids_seen.add(r["id"])
            agent = r["agent"]
            seed = SeedIndex(agent.get("seed") or "")
            unknown_sections.update(seed.unknown_sections)
            variants = gold_variants(r)
            if not variants:
                raise RuntimeError(f"{r['id']} tier {tier}: no gold SQL")
            yv = list(yaml_variants.get(r["id"]) or variants)
            if variants[0].strip() not in {v.strip() for v in yv}:
                yv = variants + [v for v in yv if v.strip() != variants[0].strip()]
            rec_modes = {
                "primary": evaluate_record(variants, seed, pair_cache, f"{tier}:phys", ti["physical_schema"], ti["tables"], False),
                "incl_metrics": evaluate_record(variants, seed, pair_cache, f"{tier}:phys", ti["physical_schema"], ti["tables"], True),
                "entry_only": evaluate_record(variants, seed, pair_cache, f"{tier}:phys", ti["physical_schema"], ti["tables"], False, entry_only=True),
                "strict_kg": evaluate_record(variants, seed, pair_cache, f"{tier}:kg", ti["kg_schema"], ti["tables"], False),
                "yaml_variants": evaluate_record(yv, seed, pair_cache, f"{tier}:phys", ti["physical_schema"], ti["tables"], False),
            }
            prim = rec_modes["primary"]
            tbl = dict(n_gold_tables=0, n_covered_tables=0, all_present=None, gold_tables=[], missing_tables=[])
            if prim["variant_idx"] is not None:
                gt = referenced_tables(variants[prim["variant_idx"]], ti["tables"])
                miss = sorted(t for t in gt if not seed.has_table(t))
                tbl = dict(n_gold_tables=len(gt), n_covered_tables=len(gt) - len(miss),
                           all_present=not miss, gold_tables=sorted(gt), missing_tables=miss)
            rec = dict(tier=tier, iter=it, id=r["id"], difficulty=r.get("difficulty"),
                       seed_chars=len(agent.get("seed") or ""),
                       seed_sections=sorted(k for k in seed.sections if k != "other"),
                       modes=rec_modes, table=tbl)
            rec["pass"] = bool(agent.get("pass")) and not str(agent.get("detail") or "").startswith("All expected rows found (generated has")   # rule set v1.1
            records.append(rec)
            # ---- statistic 2
            if not agent.get("pass"):
                sql = (agent.get("sql") or "").strip()
                gold_tables = [referenced_tables(v, ti["tables"]) for v in variants]
                if not all(gold_tables):
                    raise RuntimeError(f"{r['id']} tier {tier}: gold variant without base-table reference")
                f = dict(tier=tier, iter=it, id=r["id"], difficulty=r.get("difficulty"), empty_sql=not sql,
                         tables_gold=[sorted(g) for g in gold_tables], tables_agent=[], correct_tables=None,
                         agent_parse_error=None)
                if sql:
                    try:
                        ta = referenced_tables(sql, ti["tables"])
                        f["tables_agent"] = sorted(ta)
                        f["correct_tables"] = any(g <= ta for g in gold_tables)
                    except (SqlglotError, Exception) as e:
                        f["agent_parse_error"] = f"{type(e).__name__}: {str(e)[:120]}"
                fails.append(f)

    # ---- aggregates
    stat1 = dict(per_tier={}, per_iteration={}, pooled_all_tiers={}, sensitivity={}, by_difficulty_pooled={})
    for tier in TIERS:
        rt = [x for x in records if x["tier"] == tier]
        stat1["per_tier"][str(tier)] = aggregate_stat1(rt, "primary")
        stat1["per_tier"][str(tier)]["questions"] = len({x["id"] for x in rt})
        stat1["per_iteration"][str(tier)] = {
            str(it): aggregate_stat1([x for x in rt if x["iter"] == it], "primary") for it in ITERS
        }
        stat1["sensitivity"][str(tier)] = {m: aggregate_stat1(rt, m) for m in modes if m != "primary"}
    stat1["pooled_all_tiers"] = aggregate_stat1(records, "primary")
    stat1["pooled_all_tiers"]["questions"] = len({(x["id"], x["tier"]) for x in records})
    stat1["sensitivity"]["pooled_all_tiers"] = {m: aggregate_stat1(records, m) for m in modes if m != "primary"}
    for dif in sorted({x["difficulty"] for x in records if x["difficulty"]}):
        stat1["by_difficulty_pooled"][dif] = aggregate_stat1([x for x in records if x["difficulty"] == dif], "primary")

    stat2 = dict(per_tier={str(t): aggregate_stat2([f for f in fails if f["tier"] == t]) for t in TIERS},
                 pooled=aggregate_stat2(fails))

    # ---- sanity checks / examples
    prim_recs = [(r, r["modes"]["primary"]) for r in records]
    cov_ex = next(((r, e) for r, e in prim_recs if e["covered"]), None)
    unc_ex = next(((r, e) for r, e in prim_recs if e["uncovered"]), None)
    wrong_ex = next((f for f in fails if f["correct_tables"] is False), None)
    using_ex = None
    for r, e in prim_recs:
        if r["id"] == "ratko.005" and r["tier"] == 14 and r["iter"] == 1:
            using_ex = dict(id=r["id"], tier=r["tier"], pairs=[f"{t}.{c}" for t, c in e["covered"] + e["uncovered"]])
    unc_freq: dict[tuple[str, str], int] = defaultdict(int)
    for _, e in prim_recs:
        for p in e["uncovered"]:
            unc_freq[tuple(p)] += 1
    sanity = dict(
        runs=[dict(tier=t, iter=i, file=os.path.basename(runs[(t, i)]["_path"]), label=runs[(t, i)]["label"],
                   n_questions=len(runs[(t, i)]["results"]), kg=os.path.basename(runs[(t, i)]["knowledge_graph_path"]),
                   kg_sha256=runs[(t, i)].get("knowledge_graph_sha256"), agent_model=runs[(t, i)].get("agent_model"))
              for (t, i) in sorted(runs)],
        records_total=len(records),
        distinct_question_tier=len({(r["id"], r["tier"]) for r in records}),
        distinct_questions=len({r["id"] for r in records}),
        seeds_empty=sum(1 for r in records if r["seed_chars"] == 0),
        seeds_without_relevant_columns=sum(1 for r in records if "columns" not in r["seed_sections"]),
        seeds_without_exact_columns=sum(1 for r in records if "exact" not in r["seed_sections"]),
        unknown_seed_sections=sorted(unknown_sections),
        unresolved_columns_primary=sum(e["unresolved"] for _, e in prim_recs),
        variants_primary=dict(total=stat1["pooled_all_tiers"]["variants_total"], failed=stat1["pooled_all_tiers"]["variants_failed"]),
        variants_strict_kg=dict(total=stat1["sensitivity"]["pooled_all_tiers"]["strict_kg"]["variants_total"],
                                failed=stat1["sensitivity"]["pooled_all_tiers"]["strict_kg"]["variants_failed"],
                                failed_question_tier=sorted({(r["id"], r["tier"]) for r in records
                                                             if r["modes"]["strict_kg"]["n_variants_failed"]})),
        yaml_multi_variant_questions=sorted(q for q, v in yaml_variants.items() if len(v) > 1),
        pairs_covered_only_by_description_tokens=sum(
            r["modes"]["primary"]["n_covered"] - r["modes"]["entry_only"]["n_covered"] for r in records),
        example_covered_pair=(dict(id=cov_ex[0]["id"], tier=cov_ex[0]["tier"], iter=cov_ex[0]["iter"],
                                   pair=".".join(cov_ex[1]["covered"][0])) if cov_ex else None),
        example_uncovered_pair=(dict(id=unc_ex[0]["id"], tier=unc_ex[0]["tier"], iter=unc_ex[0]["iter"],
                                     pair=".".join(unc_ex[1]["uncovered"][0])) if unc_ex else None),
        example_wrong_tables_failure=(dict(id=wrong_ex["id"], tier=wrong_ex["tier"], iter=wrong_ex["iter"],
                                           tables_gold=wrong_ex["tables_gold"], tables_agent=wrong_ex["tables_agent"]) if wrong_ex else None),
        using_join_example=using_ex,
        uncovered_pair_frequency=sorted(((f"{t}.{c}", n) for (t, c), n in unc_freq.items()), key=lambda x: (-x[1], x[0]))[:25],
    )

    out = dict(
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        script=os.path.basename(__file__),
        sqlglot_version=sqlglot.__version__,
        inputs=dict(runs_dir=_portable(args.runs), csv_dir=_portable(args.csv_dir),
                    yaml=_portable(args.yaml) if yaml_variants else None,
                    label_pattern=LABEL_RE.pattern, dialect=DIALECT),
        definitions=DEFINITIONS,
        schema_notes={str(t): dict(kg_path=_portable(ti["kg_path"]), kg_sha256=ti["kg_sha256"], n_tables=len(ti["tables"]),
                                   n_kg_columns=sum(len(v) for v in ti["kg_schema"].values()),
                                   physical_columns_absent_from_kg=ti["physical_not_in_kg"],
                                   kg_columns_absent_from_csv=ti["kg_not_in_csv"]) for t, ti in tier_info.items()},
        statistic_1=stat1,
        statistic_2=stat2,
        sanity=sanity,
        records=[dict(tier=r["tier"], iter=r["iter"], id=r["id"], difficulty=r["difficulty"], **{"pass": r["pass"]},
                      recall=r["modes"]["primary"]["recall"], complete=r["modes"]["primary"]["complete"],
                      n_gold=r["modes"]["primary"]["n_gold"], n_covered=r["modes"]["primary"]["n_covered"],
                      uncovered=[f"{t}.{c}" for t, c in r["modes"]["primary"]["uncovered"]],
                      covered=[f"{t}.{c}" for t, c in r["modes"]["primary"]["covered"]],
                      excluded=r["modes"]["primary"]["excluded"],
                      recall_incl_metrics=r["modes"]["incl_metrics"]["recall"],
                      recall_entry_only=r["modes"]["entry_only"]["recall"],
                      recall_strict_kg=r["modes"]["strict_kg"]["recall"],
                      gold_tables=r["table"]["gold_tables"], missing_tables=r["table"]["missing_tables"])
                 for r in records],
        failures=[dict(tier=f["tier"], iter=f["iter"], id=f["id"], empty_sql=f["empty_sql"],
                       correct_tables=f["correct_tables"], tables_gold=f["tables_gold"], tables_agent=f["tables_agent"],
                       agent_parse_error=f["agent_parse_error"]) for f in fails],
    )
    os.makedirs(args.out, exist_ok=True)
    json_path = os.path.join(args.out, "seed_recall_v4.json")
    with open(json_path, "w") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    md_text = render_md(out)
    md_path = os.path.join(args.out, "seed_recall_v4.md")
    with open(md_path, "w") as fh:
        fh.write(md_text)

    # ---- console summary
    print("\nSANITY")
    for k in ("records_total", "distinct_question_tier", "distinct_questions", "seeds_empty",
              "seeds_without_relevant_columns", "seeds_without_exact_columns", "unknown_seed_sections",
              "unresolved_columns_primary", "variants_primary", "variants_strict_kg", "yaml_multi_variant_questions",
              "pairs_covered_only_by_description_tokens",
              "example_covered_pair", "example_uncovered_pair", "example_wrong_tables_failure", "using_join_example"):
        print(f"  {k}: {json.dumps(sanity[k], ensure_ascii=False)}")
    print("  most frequent uncovered pairs:", sanity["uncovered_pair_frequency"][:10])
    print("\n" + md_text)
    print(f"\nwrote {json_path}\nwrote {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
