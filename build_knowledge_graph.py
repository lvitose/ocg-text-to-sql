#!/usr/bin/env python3
"""
Build a knowledge graph from YAML config files.

Reads:
  - config/table_descriptions.yaml  (tables + columns + descriptions)
  - config/relationships.yaml       (joins, cardinality, PK/FK)
  - config/metrics.yaml             (business metrics, calculations, filters)

Produces:
  - output/knowledge_graph.json     (nodes + edges)

Node types:
  - table:  {id, type, name, description, grain}
  - column: {id, type, name, description, table, is_pk, is_fk, fk_target}
  - metric: {id, type, name, description, calculation, filters}

Edge types:
  - HAS_COLUMN:      table → column
  - RELATES_TO:      table → table  (cardinality, join_type, description)
  - JOINS_TO:        column → column (the actual column-level join path)
  - CALCULATED_FROM: metric → column (used in calculation)
  - FILTERED_BY:     metric → column (used in filter condition)
"""

import json
import logging
import os
import re
import yaml
import pandas as pd

logger = logging.getLogger(__name__)


def load_yaml(path):
    with open(path, 'r') as f:
        return yaml.safe_load(f)


from rag.constants import TABLE_CSV_MAP
from rag import constants


def _table_csvs(output_dir):
    """Yield (table_name, csv_filename) pairs for the active dataset.

    OCG mode (no OCG_DATASET_DIR): the fixed TABLE_CSV_MAP, unchanged.
    Dataset mode: every *.csv in output_dir, table name = filename stem.
    """
    if constants.DATASET_DIR is None:
        yield from TABLE_CSV_MAP.items()
        return
    for fname in sorted(os.listdir(output_dir)):
        if fname.endswith('.csv'):
            yield fname[:-4], fname


def compute_column_dtypes(output_dir):
    """
    Infer BigQuery-style data types from CSV data.

    Returns:
        Dict of {(table_name, col_name): bq_type_string}
    """
    dtype_map = {
        'int64': 'INT64', 'int32': 'INT64', 'float64': 'FLOAT64', 'float32': 'FLOAT64',
        'bool': 'BOOLEAN', 'object': 'STRING', 'datetime64[ns]': 'TIMESTAMP',
    }
    result = {}

    for table_name, csv_file in _table_csvs(output_dir):
        csv_path = os.path.join(output_dir, csv_file)
        if not os.path.exists(csv_path):
            continue
        df = pd.read_csv(csv_path, nrows=100)
        for col in df.columns:
            pd_type = str(df[col].dtype)
            # Check if it looks like a date
            if pd_type == 'object':
                sample = df[col].dropna().head(5).tolist()
                if sample and all(isinstance(s, str) and len(s) == 10 and '-' in s for s in sample):
                    try:
                        pd.to_datetime(sample)
                        result[(table_name, col)] = 'DATE'
                        continue
                    except Exception:
                        pass
            result[(table_name, col)] = dtype_map.get(pd_type, 'STRING')

    return result


def _is_id_like_name(col_name):
    """Heuristic: name suggests an identifier column whose values are not
    meaningful to query as literals (e.g. order_id, customer_uuid)."""
    n = col_name.lower()
    suffixes = ('_id', '_uuid', '_hash', '_key', '_token', '_pk')
    if any(n.endswith(s) for s in suffixes):
        return True
    if n in ('id', 'uuid', 'hash'):
        return True
    return False


def _is_free_text_series(series, max_avg_len=80):
    """Heuristic: string column whose values are long free-form text
    (descriptions, comments) that pollute a value index with sentence shards."""
    if series.dtype != object:
        return False
    sample = series.dropna().astype(str).head(200)
    if len(sample) == 0:
        return False
    avg_len = sample.str.len().mean()
    return avg_len > max_avg_len


def compute_popular_values(output_dir,
                           categorical_top_n=500,
                           display_top_n=5,
                           all_values_threshold=50,
                           free_text_max_avg_len=80):
    """
    Read CSV files and compute popular values per column.

    The same `popular_values` field on each column node is consumed by two
    downstream layers with different needs:

      * Display layers (seed per-column "values:" line, embedding text input)
        slice the first few entries — they use values as data hints.
      * The value index (rag/value_index.py) iterates the full list to build
        an inverted hash from value strings to columns. This is what catches
        a literal in the question (e.g. "Milka") and grounds it to the right
        column even when the cross-encoder ranking would have missed it.

    Storing only the top 5 values per column was historically fine for
    display but starves the value index on categorical-lookup columns that
    have 50–500 distinct values (brands, suppliers, channels, payment
    methods, …). This routine therefore stores up to `categorical_top_n`
    (default 500) values for such columns while keeping `display_top_n`
    (default 5) for high-cardinality numeric/free-text/identifier columns
    where storing more would be noise rather than signal.

    Cardinality × type policy:
      - n_unique <= all_values_threshold (default 50): all distinct values
        regardless of type (status fields, countries, payment methods, …)
      - n_unique > threshold AND identifier-like name (foo_id, foo_uuid): []
      - n_unique > threshold AND free-text (avg str length > 80 chars): []
      - n_unique > threshold AND categorical lookup (object dtype, not id,
        not free-text): top `categorical_top_n` (default 500)
      - n_unique > threshold AND numeric / other: top `display_top_n` (5)

    Returns:
        Dict of {(table_name, col_name): [val1, val2, ...]} where values
        are sorted by frequency (most common first).
    """
    popular = {}

    # Counters for visibility into the policy decisions
    stats = {
        "all_values_kept": 0,
        "categorical_lookup_capped": 0,
        "id_like_skipped": 0,
        "free_text_skipped": 0,
        "high_card_numeric_capped": 0,
    }

    for table_name, csv_file in _table_csvs(output_dir):
        csv_path = os.path.join(output_dir, csv_file)
        if not os.path.exists(csv_path):
            continue

        df = pd.read_csv(csv_path, nrows=50000)

        for col in df.columns:
            series = df[col].dropna()
            if len(series) == 0:
                popular[(table_name, col)] = []
                continue

            n_unique = series.nunique()

            if n_unique <= all_values_threshold:
                # Low cardinality: include ALL distinct values, sorted by frequency
                top_vals = series.value_counts().index.tolist()
                stats["all_values_kept"] += 1
            elif _is_id_like_name(col):
                # Identifier — do not index its values for literal lookup
                top_vals = []
                stats["id_like_skipped"] += 1
            elif _is_free_text_series(series, max_avg_len=free_text_max_avg_len):
                # Free-text — values are long sentences, useless for literal grounding
                top_vals = []
                stats["free_text_skipped"] += 1
            elif pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
                # (pandas ≥3 infers 'str' dtype instead of object for string
                # columns — checking `== object` alone silently reroutes every
                # string column into the 5-value numeric cap below)
                # High-cardinality categorical lookup (brands, suppliers, …) —
                # store up to categorical_top_n so the value index covers the
                # long tail beyond the most frequent few.
                top_vals = series.value_counts().head(categorical_top_n).index.tolist()
                stats["categorical_lookup_capped"] += 1
            else:
                # High-cardinality numeric (prices, counts, dates already handled
                # via dtype) — keep only display_top_n so the value index does
                # not flood with numeric strings.
                top_vals = series.value_counts().head(display_top_n).index.tolist()
                stats["high_card_numeric_capped"] += 1

            # Convert to clean Python types for JSON serialization
            clean_vals = []
            for v in top_vals:
                if isinstance(v, (int, float)):
                    if pd.isna(v):
                        continue
                    # Keep numbers as-is but cap decimal display
                    if isinstance(v, float) and v == int(v):
                        clean_vals.append(int(v))
                    else:
                        clean_vals.append(round(v, 4) if isinstance(v, float) else v)
                else:
                    clean_vals.append(str(v))
            popular[(table_name, col)] = clean_vals

    print("compute_popular_values policy breakdown:")
    for k, v in stats.items():
        print(f"  {k:<32} {v}")
    n_indexed_cols = sum(1 for v in popular.values() if v)
    n_total_values = sum(len(v) for v in popular.values())
    print(f"  columns with at least one value:  {n_indexed_cols}")
    print(f"  total values across all columns:  {n_total_values}")

    return popular


def build_pk_fk_index(relationships):
    """Build lookup dicts for PK and FK status per column."""
    pk_set = set()
    fk_map = {}  # (table, col) -> "target_table.target_col"

    for table, info in relationships.items():
        for col in info.get('primary_key', []):
            pk_set.add((table, col))
        for col, target in info.get('foreign_keys', {}).items():
            fk_map[(table, col)] = target

    return pk_set, fk_map


def parse_metric_columns(metric_info):
    """Extract (table, column) tuples from metric columns list."""
    results = []
    for col_ref in metric_info.get('columns', []):
        parts = col_ref.split('.')
        if len(parts) == 2:
            results.append((parts[0], parts[1]))
    return results


def parse_filter_columns(metric_info):
    """Extract (table, column) tuples from the filter string."""
    filters = metric_info.get('filters', '') or ''
    # Match patterns like "table.column" in filter text
    matches = re.findall(r'(\w+)\.(\w+)', filters)
    return [(t, c) for t, c in matches]


def build_graph(descriptions, relationships, metrics, popular_values=None, column_dtypes=None):
    """Build the knowledge graph from all YAML sources."""
    nodes = []
    edges = []
    node_ids = set()
    popular_values = popular_values or {}
    column_dtypes = column_dtypes or {}

    pk_set, fk_map = build_pk_fk_index(relationships)

    # --- Domain mapping for visual clustering ---
    TABLE_DOMAIN = {
        # Core orders & customers
        'g_orders': 'orders', 'g_order_items': 'orders', 'g_order_properties': 'orders',
        'g_customer_analytics': 'customers',
        # Product catalog
        'g_products': 'products', 'product_property_optimized': 'products',
        'product_reviews': 'products',
        # Web analytics
        'silver_google_events_mock': 'web_analytics',
        # Inventory
        'inventory_snapshots': 'inventory',
        # Suppliers & procurement
        'suppliers': 'suppliers', 'supplier_purchase_orders': 'suppliers',
        'supplier_purchase_order_items': 'suppliers',
        # Logistics
        'shipments': 'logistics', 'shipment_events': 'logistics',
        # Finance
        'payment_transactions': 'finance', 'currency_exchange_rates': 'finance',
        'gl_entries': 'finance',
        # Marketing
        'marketing_campaigns': 'marketing', 'campaign_daily_spend': 'marketing',
        'campaign_attributions': 'marketing',
        # HR & Operations
        'employees': 'hr_ops', 'warehouse_shifts': 'hr_ops',
        # IT & Compliance
        'application_incidents': 'it_compliance', 'data_subject_requests': 'it_compliance',
        # CRM / Sales
        'crm_leads': 'crm', 'crm_opportunities': 'crm', 'crm_activities': 'crm',
        'crm_quotes': 'crm', 'crm_contracts': 'crm', 'crm_pipeline_history': 'crm',
        # Loyalty
        'loyalty_members': 'loyalty', 'loyalty_transactions': 'loyalty',
    }

    # --- Table and Column nodes ---
    for table_name, table_info in descriptions.items():
        table_id = f"table:{table_name}"
        rel_info = relationships.get(table_name, {})

        nodes.append({
            'id': table_id,
            'type': 'table',
            'name': table_name,
            'description': table_info.get('description', ''),
            'grain': rel_info.get('grain', ''),
            'primary_key': rel_info.get('primary_key', []),
            'domain': TABLE_DOMAIN.get(table_name, 'other'),
        })
        node_ids.add(table_id)

        for col_name, col_desc in table_info.get('columns', {}).items():
            col_id = f"column:{table_name}.{col_name}"
            is_pk = (table_name, col_name) in pk_set
            fk_target = fk_map.get((table_name, col_name))
            top_values = popular_values.get((table_name, col_name), [])
            data_type = column_dtypes.get((table_name, col_name), 'STRING')

            nodes.append({
                'id': col_id,
                'type': 'column',
                'name': col_name,
                'table': table_name,
                'description': col_desc,
                'data_type': data_type,
                'is_primary_key': is_pk,
                'is_foreign_key': fk_target is not None,
                'fk_target': fk_target,
                'popular_values': top_values,
            })
            node_ids.add(col_id)

            # HAS_COLUMN edge
            edges.append({
                'type': 'HAS_COLUMN',
                'source': table_id,
                'target': col_id,
            })

    # --- Relationship edges (table-to-table + column-to-column joins) ---
    for table_name, rel_info in relationships.items():
        table_id = f"table:{table_name}"

        for rel in rel_info.get('relationships', []):
            target_table = rel['target']
            target_table_id = f"table:{target_table}"

            # RELATES_TO: table → table
            edges.append({
                'type': 'RELATES_TO',
                'source': table_id,
                'target': target_table_id,
                'cardinality': rel.get('cardinality', ''),
                'join_type': rel.get('join_type', ''),
                'semantic_label': rel.get('semantic_label', ''),
                'reverse_label': rel.get('reverse_label', ''),
                'description': rel.get('description', ''),
            })

            # JOINS_TO: column → column
            join_info = rel.get('join', {})
            source_col = join_info.get('source', '')
            target_col = join_info.get('target', '')

            if source_col and target_col:
                source_col_id = f"column:{table_name}.{source_col}"
                target_col_id = f"column:{target_table}.{target_col}"

                edges.append({
                    'type': 'JOINS_TO',
                    'source': source_col_id,
                    'target': target_col_id,
                    'cardinality': rel.get('cardinality', ''),
                    'join_type': rel.get('join_type', ''),
                    'semantic_label': rel.get('semantic_label', ''),
                    'reverse_label': rel.get('reverse_label', ''),
                    'description': rel.get('description', ''),
                })

    # --- Metric nodes and edges ---
    for metric_name, metric_info in metrics.items():
        metric_id = f"metric:{metric_name}"

        nodes.append({
            'id': metric_id,
            'type': 'metric',
            'name': metric_name,
            'description': metric_info.get('description', ''),
            'calculation': metric_info.get('calculation', ''),
            'filters': metric_info.get('filters', ''),
            'notes': metric_info.get('notes', ''),
            'columns': metric_info.get('columns', []),
        })
        node_ids.add(metric_id)

        # CALCULATED_FROM: metric → column (calculation columns)
        calc_columns = parse_metric_columns(metric_info)
        filter_columns = parse_filter_columns(metric_info)

        # Deduplicate: columns used in both calc and filter get CALCULATED_FROM
        filter_only = set(filter_columns) - set(calc_columns)

        for table, col in calc_columns:
            col_id = f"column:{table}.{col}"
            if col_id in node_ids:
                edges.append({
                    'type': 'CALCULATED_FROM',
                    'source': metric_id,
                    'target': col_id,
                })

        # FILTERED_BY: metric → column (filter-only columns)
        for table, col in filter_only:
            col_id = f"column:{table}.{col}"
            if col_id in node_ids:
                edges.append({
                    'type': 'FILTERED_BY',
                    'source': metric_id,
                    'target': col_id,
                })

    return {'nodes': nodes, 'edges': edges}


def print_summary(graph):
    """Print graph statistics."""
    nodes = graph['nodes']
    edges = graph['edges']

    node_types = {}
    for n in nodes:
        t = n['type']
        node_types[t] = node_types.get(t, 0) + 1

    edge_types = {}
    for e in edges:
        t = e['type']
        edge_types[t] = edge_types.get(t, 0) + 1

    print("Knowledge Graph Summary")
    print("=" * 50)
    print(f"Total nodes: {len(nodes)}")
    for t, count in sorted(node_types.items()):
        print(f"  {t}: {count}")
    print(f"\nTotal edges: {len(edges)}")
    for t, count in sorted(edge_types.items()):
        print(f"  {t}: {count}")


def filter_yaml_by_size(descriptions, relationships, metrics, size):
    """Return (descriptions', relationships', metrics') restricted to SCHEMA_TABLES[size].

    size=None -> return inputs unchanged (full graph).
    """
    from rag.constants import SCHEMA_TABLES, SCHEMA_METRICS
    if size is None:
        return descriptions, relationships, metrics

    allowed_tables = set(SCHEMA_TABLES[size])
    allowed_metrics = set(SCHEMA_METRICS[size])

    desc2 = {t: v for t, v in descriptions.items() if t in allowed_tables}

    # Filter relationships: keep only entries for kept tables, and drop cross-table
    # relationships pointing to dropped tables.
    rels2 = {}
    for t, v in relationships.items():
        if t not in allowed_tables:
            continue
        v2 = dict(v)
        if 'relationships' in v2 and isinstance(v2['relationships'], list):
            v2['relationships'] = [
                r for r in v2['relationships']
                if r.get('target', '') in allowed_tables
            ]
        rels2[t] = v2

    # Filter metrics. YAML structure: top-level dict where each key is metric name.
    if isinstance(metrics, dict):
        metrics2 = {name: v for name, v in metrics.items() if name in allowed_metrics}
    else:
        metrics2 = metrics

    return desc2, rels2, metrics2


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--size", type=int, choices=[14, 24, 32], default=None,
                        help="Build a schema-size variant. Writes to knowledge_graph_{size}.json.")
    parser.add_argument("--output", default=None,
                        help="Override output path. Default: output/knowledge_graph[_size].json")
    parser.add_argument("--all-values-threshold", type=int, default=50,
                        help="Columns with at most this many distinct values store their COMPLETE value list (default 50).")
    parser.add_argument("--categorical-top-n", type=int, default=500,
                        help="High-cardinality text columns (brands, titles, names, …) store this many most-frequent "
                             "values (default 500, long-tail coverage for the value index). The paper re-run uses 5: "
                             "'at most 50 distinct → complete list, otherwise the 5 most frequent', which reproduces the "
                             "value lists the May 2026 experiment ran with.")
    parser.add_argument("--display-top-n", type=int, default=5,
                        help="High-cardinality numeric columns store this many most-frequent values (default 5).")
    args = parser.parse_args()

    output_dir = constants.output_path()

    descriptions = load_yaml(constants.config_path('table_descriptions.yaml'))
    relationships = load_yaml(constants.config_path('relationships.yaml'))
    metrics = load_yaml(constants.config_path('metrics.yaml'))

    if args.size:
        n_tables_before = len(descriptions)
        descriptions, relationships, metrics = filter_yaml_by_size(
            descriptions, relationships, metrics, args.size
        )
        print(f"Filtered to schema size {args.size}: {n_tables_before} -> {len(descriptions)} tables")

    print("Computing popular values from CSVs...")
    # Use defaults: categorical_top_n=500 (long-tail brands/suppliers),
    # display_top_n=5 (high-cardinality numeric/free-text caps), 50 unique
    # values triggers full enumeration. See compute_popular_values docstring.
    popular_values = compute_popular_values(output_dir,
                                            categorical_top_n=args.categorical_top_n,
                                            display_top_n=args.display_top_n,
                                            all_values_threshold=args.all_values_threshold)
    cols_with_values = sum(1 for v in popular_values.values() if v)
    print(f"  Found popular values for {cols_with_values} columns")

    print("Inferring column data types from CSVs...")
    column_dtypes = compute_column_dtypes(output_dir)
    print(f"  Inferred types for {len(column_dtypes)} columns")

    graph = build_graph(descriptions, relationships, metrics, popular_values, column_dtypes)

    os.makedirs(output_dir, exist_ok=True)
    if args.output:
        output_path = args.output
    elif args.size:
        output_path = os.path.join(output_dir, f'knowledge_graph_{args.size}.json')
    else:
        output_path = os.path.join(output_dir, 'knowledge_graph.json')
    with open(output_path, 'w') as f:
        json.dump(graph, f, indent=2, default=str)

    # Sidecar build record (policy, builder commit, checksum) so every run can state
    # exactly which value-list policy its knowledge graph was built with.
    import hashlib, subprocess, datetime as _dt
    try:
        builder_commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=os.path.dirname(os.path.abspath(__file__)), text=True).strip()
    except Exception:
        builder_commit = None
    with open(output_path, 'rb') as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    meta_path = os.path.join(output_dir, 'knowledge_graph_build_meta.json')
    try:
        with open(meta_path) as f:
            build_meta = json.load(f)
    except Exception:
        build_meta = {}
    build_meta[os.path.basename(output_path)] = {
        'built_at': _dt.datetime.now().isoformat(timespec='seconds'),
        'builder_commit': builder_commit,
        'schema_size': args.size,
        'sha256': digest,
        'popular_values_policy': {
            'all_values_threshold': args.all_values_threshold,
            'categorical_top_n': args.categorical_top_n,
            'display_top_n': args.display_top_n,
            'rule': (f"<= {args.all_values_threshold} distinct: complete list; id-like / free-text: none; "
                     f"text > {args.all_values_threshold} distinct: top {args.categorical_top_n}; "
                     f"numeric > {args.all_values_threshold} distinct: top {args.display_top_n}"),
        },
    }
    with open(meta_path, 'w') as f:
        json.dump(build_meta, f, indent=2)

    print_summary(graph)
    print(f"\nSaved to: {output_path}  (build record: {meta_path})")


if __name__ == '__main__':
    main()
