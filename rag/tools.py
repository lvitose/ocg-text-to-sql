"""
Complete toolset for Text-to-SQL agent.

Tools are grouped into:
  - Automatic: called at start, results given as initial context
  - Exploratory: agent calls when it needs more information
  - Verification: agent uses before finishing to check correctness

All tools read from the knowledge graph JSON.
"""

import json
import os
import numpy as np
import pandas as pd

from rag import constants
from rag.constants import TABLE_CSV_MAP


class AgentTools:
    """Toolset for Text-to-SQL agent backed by knowledge graph."""

    def __init__(self, graph_path=None, output_dir=None, embedding_index=None, value_index=None):
        if graph_path is None:
            graph_path = constants.output_path('knowledge_graph.json')
        if output_dir is None:
            output_dir = constants.output_path()

        with open(graph_path) as f:
            self.graph = json.load(f)

        self.output_dir = output_dir
        self.embedding_index = embedding_index
        self.value_index = value_index

        # Build lookups
        self.nodes = {n['id']: n for n in self.graph['nodes']}
        self.tables = {n['name']: n for n in self.graph['nodes'] if n['type'] == 'table'}
        self.metrics = {n['name']: n for n in self.graph['nodes'] if n['type'] == 'metric'}

        # Column lookup: table_name -> [column_nodes]
        self._table_columns = {}
        for n in self.graph['nodes']:
            if n['type'] == 'column':
                t = n['table']
                if t not in self._table_columns:
                    self._table_columns[t] = []
                self._table_columns[t].append(n)

        # Build table-level adjacency for join paths
        self._table_graph = {}
        self._join_details = {}  # (src_table, tgt_table) -> edge info
        for edge in self.graph['edges']:
            if edge['type'] == 'RELATES_TO':
                src = edge['source'].replace('table:', '')
                tgt = edge['target'].replace('table:', '')
                if src not in self._table_graph:
                    self._table_graph[src] = set()
                self._table_graph[src].add(tgt)
                if tgt not in self._table_graph:
                    self._table_graph[tgt] = set()
                self._table_graph[tgt].add(src)
                self._join_details[(src, tgt)] = edge

        # FK edges for join conditions
        self._fk_edges = []
        for edge in self.graph['edges']:
            if edge['type'] == 'JOINS_TO':
                self._fk_edges.append(edge)

    def _csv_file_for(self, table_name):
        """CSV filename for a table: OCG map first, then <table>.csv if the
        table exists in the active knowledge graph (non-OCG datasets)."""
        csv_file = TABLE_CSV_MAP.get(table_name)
        if csv_file is None and table_name in self.tables:
            csv_file = f'{table_name}.csv'
        return csv_file

    # =========================================================================
    # AUTOMATIC TOOLS (called at start)
    # =========================================================================

    def search_schema(self, question: str, top_k: int = 15, table: str | None = None, only_keys: bool = False,
                      min_score: float | None = None, types: list | None = None) -> dict:
        """
        Vector search for columns and/or metrics most relevant to the question.

        Args:
            question: Search query
            top_k: Max results (default 15)
            table: Filter to columns from this table only (ignored for metrics)
            only_keys: If True, return only PK/FK columns (ignored for metrics)
            min_score: Minimum similarity score threshold (e.g., 0.4)
            types: List of node types to include, e.g. ['column', 'metric'].
                   Defaults to both.
        """
        if self.embedding_index is None:
            return {"error": "Embedding index not loaded"}

        allowed = set(types) if types else {'column', 'metric'}

        search_k = top_k * 5 if (table or only_keys) else top_k * 2
        results = self.embedding_index.search(question, top_k=search_k)
        output = []
        for node_id, score in results:
            if len(output) >= top_k:
                break
            node = self.nodes.get(node_id)
            if not node or node['type'] not in allowed:
                continue
            if min_score and score < min_score:
                break

            if node['type'] == 'column':
                if table and node['table'] != table:
                    continue
                if only_keys and not (node.get('is_primary_key') or node.get('is_foreign_key')):
                    continue
                entry = {
                    'type': 'column',
                    'column': f"{node['table']}.{node['name']}",
                    'score': round(score, 3),
                    'description': node.get('description', ''),
                    'data_type': node.get('data_type', ''),
                    'popular_values': node.get('popular_values', [])[:5],
                }
                if node.get('is_primary_key'):
                    entry['is_primary_key'] = True
                if node.get('is_foreign_key'):
                    entry['is_foreign_key'] = True
                    entry['fk_target'] = node.get('fk_target')

            elif node['type'] == 'metric':
                columns_used = []
                for edge in self.graph['edges']:
                    if edge['type'] == 'CALCULATED_FROM' and edge['source'] == node['id']:
                        col_node = self.nodes.get(edge['target'])
                        if col_node:
                            columns_used.append(f"{col_node['table']}.{col_node['name']}")
                entry = {
                    'type': 'metric',
                    'metric': node['name'],
                    'score': round(score, 3),
                    'description': node.get('description', ''),
                    'calculation': node.get('calculation', ''),
                    'filters': node.get('filters', ''),
                    'notes': node.get('notes', ''),
                    'columns_used': columns_used,
                }
            else:
                continue

            output.append(entry)
        return output

    def search_columns(self, question, top_k=15, table=None, only_keys=False, min_score=None):
        """Backward-compatible wrapper: search only columns."""
        return self.search_schema(question, top_k=top_k, table=table,
                                  only_keys=only_keys, min_score=min_score,
                                  types=['column'])

    def match_values(self, question):
        """
        Tokenize question and match against popular values index.
        Returns columns where a value match was found.
        """
        if self.value_index is None:
            return {"error": "Value index not loaded"}

        results = self.value_index.match(question)
        output = []
        seen = set()
        for node_id, score, matched_value in results:
            node = self.nodes.get(node_id)
            if node and node['type'] == 'column':
                key = f"{node['table']}.{node['name']}"
                if key not in seen:
                    seen.add(key)
                    output.append({
                        'column': key,
                        'matched_value': matched_value,
                        'score': round(score, 2),
                        'description': node.get('description', ''),
                    })
        return output

    # =========================================================================
    # EXPLORATORY TOOLS (agent calls when needed)
    # =========================================================================

    def get_table_columns(self, table_name: str, like: str | None = None, only_keys: bool = False, compact: bool = True, _skip_annotations: bool = False) -> dict:
        """
        Get columns of a table with flexible filtering.

        Args:
            table_name: Table to inspect
            like: Filter column names (SQL LIKE pattern: '%revenue%', 'order_%', etc.)
            only_keys: If True, return only PK and FK columns
            compact: Default True. Returns minimal info (name, type, PK/FK only — no description or values).
                     Set to False explicitly when you need rich column metadata.
            _skip_annotations: Internal flag — when True, never attach schema-trap warnings even
                     if ANNOTATIONS_MODE=on. Used by the seed builder which emits its own annotations.
        """
        columns = self._table_columns.get(table_name, [])
        if not columns:
            return {"error": f"Table '{table_name}' not found"}

        # Filter by LIKE pattern
        if like:
            import re
            pattern = like.replace('%', '.*').replace('_', '.')
            columns = [c for c in columns if re.match(pattern, c['name'], re.IGNORECASE)]

        # Filter to keys only
        if only_keys:
            columns = [c for c in columns if c.get('is_primary_key') or c.get('is_foreign_key')]

        output = []
        for col in sorted(columns, key=lambda c: c['name']):
            if compact:
                entry = {'name': col['name'], 'data_type': col.get('data_type', '')}
                if col.get('is_primary_key'):
                    entry['pk'] = True
                if col.get('is_foreign_key'):
                    entry['fk'] = col.get('fk_target')
            else:
                entry = {
                    'name': col['name'],
                    'data_type': col.get('data_type', ''),
                    'description': col.get('description', ''),
                    'is_primary_key': col.get('is_primary_key', False),
                    'is_foreign_key': col.get('is_foreign_key', False),
                    'popular_values': col.get('popular_values', []),
                }
                if col.get('fk_target'):
                    entry['fk_target'] = col['fk_target']
            output.append(entry)

        # Schema-trap annotations (gated by ANNOTATIONS_MODE=on).
        # Internal callers (seed builder) pass _skip_annotations=True because they
        # emit their own annotation block.
        if not _skip_annotations:
            from rag.annotations import get_table_annotations
            notes = get_table_annotations(table_name)
            if notes:
                return {'table': table_name, 'columns': output, 'warnings': notes}
        return output

    def get_table_description(self, table_name):
        """
        Get table description, grain, column count, and all FK relationships.
        """
        table = self.tables.get(table_name)
        if not table:
            return {"error": f"Table '{table_name}' not found"}

        columns = self._table_columns.get(table_name, [])

        # Get relationships
        relationships = []
        for edge in self.graph['edges']:
            if edge['type'] == 'RELATES_TO' and edge['source'] == f"table:{table_name}":
                tgt = edge['target'].replace('table:', '')
                relationships.append({
                    'target_table': tgt,
                    'semantic_label': edge.get('semantic_label', ''),
                    'cardinality': edge.get('cardinality', ''),
                    'join_type': edge.get('join_type', ''),
                    'description': edge.get('description', ''),
                })

        result = {
            'name': table_name,
            'description': table.get('description', ''),
            'grain': table.get('grain', ''),
            'column_count': len(columns),
            'primary_key': table.get('primary_key', []),
            'relationships': relationships,
        }
        # Schema-trap annotations (ANNOTATIONS_MODE=on)
        from rag.annotations import get_table_annotations
        notes = get_table_annotations(table_name)
        if notes:
            result['warnings'] = notes
        return result

    def _cardinality_warning(self, cardinality):
        """Return a warning string for non-one-to-one cardinalities, or empty string."""
        c = (cardinality or '').lower()
        if c == 'one-to-one':
            return ''
        if c in ('one-to-many', 'many-to-one'):
            return ("FAN-OUT RISK: joining these tables duplicates rows on the 'one' side. "
                    "If you aggregate metrics from both tables (AVG/SUM/COUNT), the 'one' side will be inflated. "
                    "Compute each side's metrics in a SEPARATE CTE first, then join the pre-aggregated results.")
        if c == 'many-to-many':
            return ("FAN-OUT RISK: the join key is not unique on either side — a direct join produces a cartesian explosion. "
                    "Deduplicate one side first with SELECT DISTINCT key pairs before joining.")
        return ''

    def get_foreign_keys(self, table_name):
        """
        Get all FK relationships for a table (both outgoing and incoming).
        Format: source.column → target.column [semantic_label, cardinality]
        """
        outgoing = []
        incoming = []

        for edge in self._fk_edges:
            src_parts = edge['source'].replace('column:', '').split('.')
            tgt_parts = edge['target'].replace('column:', '').split('.')
            if len(src_parts) == 2 and len(tgt_parts) == 2:
                src_table, src_col = src_parts
                tgt_table, tgt_col = tgt_parts

                info = {
                    'join': f"{src_table}.{src_col} = {tgt_table}.{tgt_col}",
                    'semantic_label': edge.get('semantic_label', ''),
                    'cardinality': edge.get('cardinality', ''),
                    'join_type': edge.get('join_type', ''),
                    'description': edge.get('description', ''),
                }
                warning = self._cardinality_warning(edge.get('cardinality', ''))
                if warning:
                    info['warning'] = warning

                if src_table == table_name:
                    outgoing.append(info)
                elif tgt_table == table_name:
                    incoming.append(info)

        return {'outgoing': outgoing, 'incoming': incoming}

    def find_join_path(self, table_a: str, table_b: str) -> dict:
        """
        Find shortest join path between two tables.
        Returns list of tables on the path and join conditions.
        """
        if table_a not in self.tables:
            return {"error": f"Table '{table_a}' not found"}
        if table_b not in self.tables:
            return {"error": f"Table '{table_b}' not found"}

        # BFS shortest path
        from collections import deque
        visited = {table_a}
        queue = deque([(table_a, [table_a])])

        while queue:
            current, path = queue.popleft()
            for neighbor in self._table_graph.get(current, set()):
                if neighbor == table_b:
                    full_path = path + [neighbor]
                    # Build join conditions along the path
                    joins = []
                    for i in range(len(full_path) - 1):
                        t1, t2 = full_path[i], full_path[i + 1]
                        edge = self._join_details.get((t1, t2)) or self._join_details.get((t2, t1))
                        if edge:
                            # Find column-level join
                            for fk in self._fk_edges:
                                src_t = fk['source'].replace('column:', '').split('.')[0]
                                tgt_t = fk['target'].replace('column:', '').split('.')[0]
                                if (src_t == t1 and tgt_t == t2) or (src_t == t2 and tgt_t == t1):
                                    src_col = fk['source'].replace('column:', '')
                                    tgt_col = fk['target'].replace('column:', '')
                                    join_info = {
                                        'condition': f"{src_col} = {tgt_col}",
                                        'join_type': fk.get('join_type', 'inner'),
                                        'cardinality': fk.get('cardinality', ''),
                                        'semantic_label': fk.get('semantic_label', ''),
                                        'description': fk.get('description', ''),
                                    }
                                    warning = self._cardinality_warning(fk.get('cardinality', ''))
                                    if warning:
                                        join_info['warning'] = warning
                                    joins.append(join_info)
                                    break
                    result = {'path': full_path, 'joins': joins, 'hops': len(full_path) - 1}
                    # Cross-table trap annotation (ANNOTATIONS_MODE=on)
                    from rag.annotations import get_join_annotation
                    note = get_join_annotation(table_a, table_b)
                    if note:
                        result['schema_trap'] = note
                    return result

                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, path + [neighbor]))

        return {"error": f"No path found between '{table_a}' and '{table_b}'"}

    def get_column_details(self, table_name, column_name):
        """
        Detailed info about a single column: type, description, popular values,
        PK/FK status, and basic stats.
        """
        col_id = f"column:{table_name}.{column_name}"
        node = self.nodes.get(col_id)
        if not node:
            return {"error": f"Column '{table_name}.{column_name}' not found"}

        result = {
            'column': f"{table_name}.{column_name}",
            'data_type': node.get('data_type', ''),
            'description': node.get('description', ''),
            'is_primary_key': node.get('is_primary_key', False),
            'is_foreign_key': node.get('is_foreign_key', False),
            'fk_target': node.get('fk_target'),
            'popular_values': node.get('popular_values', []),
        }

        # Try to get basic stats from CSV
        csv_file = self._csv_file_for(table_name)
        if csv_file:
            csv_path = os.path.join(self.output_dir, csv_file)
            if os.path.exists(csv_path):
                df = pd.read_csv(csv_path, usecols=[column_name], nrows=50000)
                series = df[column_name].dropna()
                result['distinct_count'] = int(series.nunique())
                result['null_count'] = int(df[column_name].isna().sum())
                if series.dtype in ('float64', 'int64'):
                    result['min'] = float(series.min())
                    result['max'] = float(series.max())
                    result['mean'] = round(float(series.mean()), 2)

        return result

    def list_all_tables(self):
        """
        List all tables in the database with description and column count.
        """
        output = []
        for name, node in sorted(self.tables.items()):
            cols = self._table_columns.get(name, [])
            output.append({
                'name': name,
                'description': node.get('description', ''),
                'column_count': len(cols),
                'grain': node.get('grain', ''),
            })
        return output

    def search_tables_by_topic(self, topic, top_k=5):
        """
        Vector search over TABLE nodes only, returns top-K tables
        relevant to a topic.
        """
        if self.embedding_index is None:
            return {"error": "Embedding index not loaded"}

        results = self.embedding_index.search(topic, top_k=50)
        output = []
        for node_id, score in results:
            node = self.nodes.get(node_id)
            if node and node['type'] == 'table':
                output.append({
                    'table': node['name'],
                    'score': round(score, 3),
                    'description': node.get('description', ''),
                })
                if len(output) >= top_k:
                    break
        return output

    def get_metric_definition(self, metric_name):
        """
        Get the full definition of a business metric: formula, filters,
        columns used, and notes.
        """
        metric = self.metrics.get(metric_name)
        if not metric:
            # Try fuzzy match
            for name, m in self.metrics.items():
                if metric_name.lower() in name.lower() or name.lower() in metric_name.lower():
                    metric = m
                    break
        if not metric:
            return {"error": f"Metric '{metric_name}' not found. Available: {list(self.metrics.keys())}"}

        # Find which columns this metric uses
        columns_used = []
        for edge in self.graph['edges']:
            if edge['type'] == 'CALCULATED_FROM' and edge['source'] == metric['id']:
                col_id = edge['target']
                col_node = self.nodes.get(col_id)
                if col_node:
                    columns_used.append(f"{col_node['table']}.{col_node['name']}")

        return {
            'name': metric['name'],
            'description': metric.get('description', ''),
            'calculation': metric.get('calculation', ''),
            'filters': metric.get('filters', ''),
            'notes': metric.get('notes', ''),
            'columns_used': columns_used,
        }

    def list_all_metrics(self):
        """
        List all defined business metrics with short descriptions.
        """
        output = []
        for name, node in sorted(self.metrics.items()):
            output.append({
                'name': name,
                'description': node.get('description', '')[:100],
                'calculation': node.get('calculation', ''),
            })
        return output

    def search_columns_by_value(self, value):
        """
        Find which columns contain a specific value in their popular values.
        Useful for finding where a specific entity (brand, city, status) lives.
        """
        value_lower = value.lower().strip()
        results = []
        for n in self.graph['nodes']:
            if n['type'] != 'column':
                continue
            popular = n.get('popular_values', [])
            for v in popular:
                if str(v).lower() == value_lower:
                    results.append({
                        'column': f"{n['table']}.{n['name']}",
                        'matched_value': str(v),
                        'description': n.get('description', ''),
                        'all_values': popular,
                    })
                    break
        return results

    def find_tables_with_column(self, column_name):
        """
        Find all tables that have a column with this name.
        Useful for understanding which tables share a key (e.g., customer_id, order_id).
        """
        results = []
        for table_name, columns in self._table_columns.items():
            for col in columns:
                if col['name'] == column_name:
                    results.append({
                        'table': table_name,
                        'data_type': col.get('data_type', ''),
                        'is_primary_key': col.get('is_primary_key', False),
                        'is_foreign_key': col.get('is_foreign_key', False),
                        'description': col.get('description', '')[:80],
                    })
        return results

    def get_common_columns(self, table_a, table_b):
        """
        Find columns that exist in both tables (by name).
        Helps identify potential join keys between two tables.
        """
        cols_a = {c['name']: c for c in self._table_columns.get(table_a, [])}
        cols_b = {c['name']: c for c in self._table_columns.get(table_b, [])}

        common = set(cols_a.keys()) & set(cols_b.keys())
        if not common:
            return {"message": f"No common column names between {table_a} and {table_b}. Use find_join_path to find the join path through intermediate tables."}

        results = []
        for col_name in sorted(common):
            a = cols_a[col_name]
            b = cols_b[col_name]
            results.append({
                'column': col_name,
                'type_a': a.get('data_type', ''),
                'type_b': b.get('data_type', ''),
                'is_pk_in_a': a.get('is_primary_key', False),
                'is_pk_in_b': b.get('is_primary_key', False),
            })
        return results

    # =========================================================================
    # VERIFICATION TOOLS (agent uses before finishing)
    # =========================================================================

    def check_join_validity(self, table_a, column_a, table_b, column_b):
        """
        Check if a join between two columns is valid (FK exists or types match).
        Returns validity status with explanation.
        """
        # Check if FK edge exists
        for edge in self._fk_edges:
            src = edge['source'].replace('column:', '')
            tgt = edge['target'].replace('column:', '')
            if (src == f"{table_a}.{column_a}" and tgt == f"{table_b}.{column_b}") or \
               (src == f"{table_b}.{column_b}" and tgt == f"{table_a}.{column_a}"):
                result = {
                    'valid': True,
                    'reason': 'Direct FK relationship exists',
                    'join_type': edge.get('join_type', 'inner'),
                    'cardinality': edge.get('cardinality', ''),
                    'semantic_label': edge.get('semantic_label', ''),
                }
                warning = self._cardinality_warning(edge.get('cardinality', ''))
                if warning:
                    result['warning'] = warning
                return result

        # Check data types match
        col_a = self.nodes.get(f"column:{table_a}.{column_a}")
        col_b = self.nodes.get(f"column:{table_b}.{column_b}")
        if not col_a:
            return {'valid': False, 'reason': f"Column '{table_a}.{column_a}' not found"}
        if not col_b:
            return {'valid': False, 'reason': f"Column '{table_b}.{column_b}' not found"}

        type_a = col_a.get('data_type', '')
        type_b = col_b.get('data_type', '')
        if type_a == type_b and type_a:
            return {
                'valid': True,
                'reason': f'No FK defined, but data types match ({type_a}). Verify semantically.',
                'warning': 'This join is not defined in the schema — double check it makes sense.',
            }

        return {
            'valid': False,
            'reason': f"No FK relationship and types differ ({type_a} vs {type_b})",
        }

    def get_sample_rows(self, table_name, limit=2):
        """
        Get sample rows from a table to help understand the data.
        Default limit is 2 to keep context small; raise only when a wider sample is needed.
        """
        csv_file = self._csv_file_for(table_name)
        if not csv_file:
            return {"error": f"Table '{table_name}' not found"}

        csv_path = os.path.join(self.output_dir, csv_file)
        if not os.path.exists(csv_path):
            return {"error": f"CSV file not found for '{table_name}'"}

        df = pd.read_csv(csv_path, nrows=limit)
        return df.to_dict('records')

    # =========================================================================
    # SQL VALIDATION
    # =========================================================================

    def validate_sql(self, sql: str) -> dict:
        """
        Parse a SQL query and verify that every table and column reference
        actually exists in the schema. Returns a list of errors (empty = valid).
        """
        import re

        known_tables = set(self.tables.keys())
        known_columns = {}  # table -> set of column names
        for t in known_tables:
            known_columns[t] = {c['name'] for c in self._table_columns.get(t, [])}

        # Extract alias -> real table mapping from FROM/JOIN clauses
        alias_pattern = re.compile(
            r'\b(?:FROM|JOIN)\s+(?:`[^`]+`\.)?'
            r'(\w+)'
            r'(?:\s+(?:AS\s+)?(\w+))?',
            re.IGNORECASE,
        )
        aliases = {}
        for match in alias_pattern.finditer(sql):
            table = match.group(1)
            alias = match.group(2)
            if table.lower() in {t.lower() for t in known_tables}:
                real = next(t for t in known_tables if t.lower() == table.lower())
                aliases[alias.lower() if alias else real.lower()] = real
                aliases[real.lower()] = real

        # Also handle CTE names so we don't flag them
        cte_pattern = re.compile(r'\bWITH\b(.*?)(?=\bSELECT\b)', re.IGNORECASE | re.DOTALL)
        cte_match = cte_pattern.search(sql)
        cte_names = set()
        if cte_match:
            cte_block = cte_match.group(1)
            for m in re.finditer(r'(\w+)\s+AS\s*\(', cte_block, re.IGNORECASE):
                cte_names.add(m.group(1).lower())

        # Extract table.column references
        col_ref_pattern = re.compile(r'\b(\w+)\.(\w+)\b')
        errors = []
        checked = set()

        for match in col_ref_pattern.finditer(sql):
            qualifier = match.group(1)
            column = match.group(2)
            key = (qualifier.lower(), column.lower())
            if key in checked:
                continue
            checked.add(key)

            # Skip dataset prefixes, CTEs, and subquery aliases
            if qualifier.lower() in cte_names:
                continue
            if qualifier.lower() in ('win', 'demo_data'):
                continue

            real_table = aliases.get(qualifier.lower())
            if not real_table:
                continue

            valid_cols = known_columns.get(real_table, set())
            if column.lower() not in {c.lower() for c in valid_cols}:
                # Find close matches for suggestion
                suggestions = [c for c in valid_cols
                               if column.lower() in c.lower() or c.lower() in column.lower()]
                err = {
                    'error': f"Column '{column}' does not exist in table '{real_table}'",
                    'table': real_table,
                    'invalid_column': column,
                    'used_as': f"{qualifier}.{column}",
                }
                if suggestions:
                    err['did_you_mean'] = sorted(suggestions)[:5]
                else:
                    err['available_columns'] = sorted(valid_cols)[:15]
                errors.append(err)

        if not errors:
            # Also check table references exist
            for alias, real in aliases.items():
                if real not in known_tables:
                    errors.append({'error': f"Table '{real}' not found in schema"})

        # Try executing on DuckDB to catch function errors, syntax issues, etc.
        if not errors:
            try:
                import duckdb
                con = duckdb.connect()
                for t in known_tables:
                    csv_path = os.path.join(self.output_dir, f'{t}.csv')
                    if os.path.exists(csv_path):
                        con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_csv_auto('{csv_path}', sample_size=-1) LIMIT 0")
                con.execute(f"EXPLAIN {sql}")
            except Exception as e:
                err_msg = str(e).split('\n')[0]
                errors.append({'error': f"DuckDB error: {err_msg}"})

        if errors:
            return {'valid': False, 'errors': errors}
        return {'valid': True, 'message': 'All table and column references are valid.'}

    def execute_sql(self, sql: str) -> dict:
        """
        Execute a SQL query on DuckDB and return the result summary.
        Returns row count, column names, and first 5 sample rows.
        """
        import duckdb
        known_tables = set(self.tables.keys())
        try:
            con = duckdb.connect()
            for t in known_tables:
                csv_path = os.path.join(self.output_dir, f'{t}.csv')
                if os.path.exists(csv_path):
                    con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_csv_auto('{csv_path}')")
            clean_sql = sql.replace('`', '')
            rel = con.execute(clean_sql)
            columns = [desc[0] for desc in rel.description] if rel and rel.description else []
            rows = rel.fetchall()
            sample = [list(r) for r in rows[:5]]
            return {
                'status': 'success',
                'row_count': len(rows),
                'columns': columns,
                'sample_rows': sample,
            }
        except Exception as e:
            return {'status': 'error', 'error': str(e).split('\n')[0]}

    def get_distinct_values(self, table_name, column_name, limit=50):
        """
        Get distinct values of a column from the actual data.
        Returns up to `limit` values (max 100) sorted by frequency.
        """
        import duckdb
        if limit > 100:
            limit = 100
        csv_path = os.path.join(self.output_dir, f'{table_name}.csv')
        if not os.path.exists(csv_path):
            return {'error': f"Table '{table_name}' not found"}
        try:
            con = duckdb.connect()
            con.execute(f"CREATE TABLE {table_name} AS SELECT * FROM read_csv_auto('{csv_path}')")
            rows = con.execute(f"SELECT {column_name}, COUNT(*) as cnt FROM {table_name} WHERE {column_name} IS NOT NULL GROUP BY {column_name} ORDER BY cnt DESC LIMIT {limit}").fetchall()
            return {
                'table': table_name,
                'column': column_name,
                'distinct_count': len(rows),
                'values': [{'value': row[0], 'count': row[1]} for row in rows],
            }
        except Exception as e:
            return {'error': str(e).split('\n')[0]}

    def explore(self, entity):
        """
        Explore a node in the knowledge graph — return its full 1-hop neighborhood.
        Works for tables, columns, and metrics. Returns all connected information in one call.
        """
        entity_lower = entity.strip().lower()

        # Try to find as table
        table_id = f"table:{entity_lower}"
        if table_id in self.nodes:
            node = self.nodes[table_id]
            result = {
                'type': 'table',
                'name': node['name'],
                'description': node.get('description', ''),
                'grain': node.get('grain', ''),
            }
            # Columns
            cols = self.get_table_columns(node['name'], compact=True)
            result['columns'] = cols if isinstance(cols, list) else []
            # Relationships (with cardinality warnings)
            fks = self.get_foreign_keys(node['name'])
            result['relationships'] = fks
            # Metrics that use columns from this table
            related_metrics = []
            for n_id, n in self.nodes.items():
                if n.get('type') != 'metric':
                    continue
                for edge in self.graph.get('edges', []):
                    if edge.get('type') == 'CALCULATED_FROM' and edge['source'] == n_id:
                        col_table = edge['target'].replace('column:', '').split('.')[0]
                        if col_table == node['name']:
                            related_metrics.append({
                                'metric': n['name'],
                                'description': n.get('description', '')[:80],
                                'calculation': n.get('calculation', ''),
                            })
                            break
            if related_metrics:
                result['metrics_using_this_table'] = related_metrics
            return result

        # Try to find as column (table.column format)
        if '.' in entity:
            col_id = f"column:{entity_lower}"
        else:
            # Search by column name across all tables
            col_id = None
            for n_id in self.nodes:
                if n_id.startswith('column:') and n_id.endswith(f'.{entity_lower}'):
                    col_id = n_id
                    break

        if col_id and col_id in self.nodes:
            node = self.nodes[col_id]
            table_name = col_id.replace('column:', '').split('.')[0]
            col_name = col_id.replace('column:', '').split('.')[1]
            result = self.get_column_details(table_name, col_name)
            result['type'] = 'column'
            # Find metrics that use this column
            metrics_using = []
            for edge in self.graph.get('edges', []):
                if edge.get('type') in ('CALCULATED_FROM', 'FILTERED_BY') and edge['target'] == col_id:
                    metric_node = self.nodes.get(edge['source'])
                    if metric_node:
                        metrics_using.append({
                            'metric': metric_node['name'],
                            'role': 'calculated_from' if edge['type'] == 'CALCULATED_FROM' else 'filtered_by',
                            'calculation': metric_node.get('calculation', ''),
                        })
            if metrics_using:
                result['metrics_using_this_column'] = metrics_using
            # Find join paths from this column
            joins = []
            for edge in self._fk_edges:
                src = edge['source'].replace('column:', '')
                tgt = edge['target'].replace('column:', '')
                if src == f"{table_name}.{col_name}" or tgt == f"{table_name}.{col_name}":
                    joins.append({
                        'join': f"{src} = {tgt}",
                        'cardinality': edge.get('cardinality', ''),
                    })
                    warning = self._cardinality_warning(edge.get('cardinality', ''))
                    if warning:
                        joins[-1]['warning'] = warning
            if joins:
                result['joins'] = joins
            return result

        # Try to find as metric
        for n_id, n in self.nodes.items():
            if n.get('type') == 'metric' and n['name'].lower() == entity_lower:
                result = self.get_metric_definition(n['name'])
                result['type'] = 'metric'
                return result

        # Try fuzzy — search by embedding
        hits = self.search_schema(entity, top_k=5)
        if hits:
            return {
                'type': 'search_results',
                'message': f"'{entity}' not found as exact node. Here are the closest matches:",
                'results': hits,
            }

        return {'error': f"'{entity}' not found in knowledge graph"}

    # =========================================================================
    # QUERY PLAN
    # =========================================================================

    def suggest_query_plan(self, question, top_k=12):
        """
        Analyze a question and return a complete query plan: tables, columns,
        join paths (with cardinality warnings), metrics, and CTE suggestions.

        Combines search_schema + match_values + find_join_path into one call.
        """
        hits = self.search_schema(question, top_k=top_k)
        values = self.match_values(question) if self.value_index else []

        tables_needed = {}
        metrics_needed = []

        for h in hits:
            if h['type'] == 'column':
                table = h['column'].split('.')[0]
                col_name = h['column'].split('.')[1]
                if table not in tables_needed:
                    tables_needed[table] = {
                        'columns': [],
                        'description': self.tables.get(table, {}).get('description', ''),
                        'grain': self.tables.get(table, {}).get('grain', ''),
                    }
                tables_needed[table]['columns'].append({
                    'name': col_name,
                    'score': h['score'],
                    'description': h.get('description', '')[:60],
                })
            elif h['type'] == 'metric':
                metrics_needed.append({
                    'name': h['metric'],
                    'calculation': h.get('calculation', ''),
                    'filters': h.get('filters', ''),
                    'notes': h.get('notes', ''),
                    'columns_used': h.get('columns_used', []),
                })
                for col_ref in h.get('columns_used', []):
                    table = col_ref.split('.')[0]
                    if table not in tables_needed:
                        tables_needed[table] = {
                            'columns': [],
                            'description': self.tables.get(table, {}).get('description', ''),
                            'grain': self.tables.get(table, {}).get('grain', ''),
                        }

        for v in values:
            table = v['column'].split('.')[0]
            if table not in tables_needed:
                tables_needed[table] = {
                    'columns': [],
                    'description': self.tables.get(table, {}).get('description', ''),
                    'grain': self.tables.get(table, {}).get('grain', ''),
                }

        # Rank tables by total relevance score and limit join pairs
        table_scores = {}
        for h in hits:
            if h['type'] == 'column':
                t = h['column'].split('.')[0]
                table_scores[t] = max(table_scores.get(t, 0), h['score'])
        top_tables = sorted(table_scores.keys(), key=lambda t: -table_scores.get(t, 0))[:5]
        table_list = [t for t in top_tables if t in tables_needed]

        joins = []
        cte_suggestions = []
        seen_paths = set()

        for i, t1 in enumerate(table_list):
            for t2 in table_list[i + 1:]:
                path = self.find_join_path(t1, t2)
                if 'path' not in path:
                    continue

                # Deduplicate — skip if we already have a path covering these tables
                path_key = tuple(sorted([t1, t2]))
                if path_key in seen_paths:
                    continue
                seen_paths.add(path_key)

                join_entry = {
                    'from': t1,
                    'to': t2,
                    'path': path['path'],
                    'hops': path['hops'],
                    'conditions': [],
                }

                for j in path.get('joins', []):
                    condition = {
                        'on': j['condition'],
                        'type': j.get('join_type', 'inner'),
                        'cardinality': j.get('cardinality', ''),
                    }
                    if j.get('warning'):
                        condition['warning'] = j['warning'][:80]
                        cte_suggestions.append(
                            f"Pre-aggregate before joining {t1} <-> {t2} "
                            f"({j.get('cardinality', '')})"
                        )
                    join_entry['conditions'].append(condition)

                joins.append(join_entry)

                for intermediate in path['path'][1:-1]:
                    if intermediate not in tables_needed:
                        tables_needed[intermediate] = {
                            'columns': [],
                            'description': self.tables.get(intermediate, {}).get('description', ''),
                            'grain': self.tables.get(intermediate, {}).get('grain', ''),
                            'role': 'intermediate (join bridge)',
                        }

        return {
            'tables': tables_needed,
            'joins': joins,
            'metrics': metrics_needed,
            'value_matches': [
                {'value': v['matched_value'], 'column': v['column']}
                for v in values
            ],
            'cte_suggestions': list(set(cte_suggestions)),
        }

    # =========================================================================
    # GRAPH TRAVERSAL
    # =========================================================================

    def traverse(self, table, follow=None):
        """Navigate the knowledge graph by following semantic relationships.

        Without `follow`: shows all available connections FROM this table
        (like 'ls' — what can I reach from here?).

        With `follow`: follows that semantic relationship label and returns
        the target table's info + its own onward connections
        (like 'cd' — go there and show me what's next).

        Args:
            table: source table name
            follow: semantic relationship label to traverse (e.g. 'supplies',
                    'purchased_in', 'shipped_via'). If None, lists all available.

        Returns:
            Without follow: list of available connections with labels + targets + cardinality
            With follow: target table info + columns + onward connections + join condition used
        """
        if table not in self.tables:
            return {"error": f"Table '{table}' not found. Use list_all_tables() to see available tables."}

        # Gather all relationships from this table (outgoing + incoming)
        connections = []
        for edge in self.graph.get('edges', []):
            if edge.get('type') != 'RELATES_TO':
                continue
            src = edge['source'].replace('table:', '')
            tgt = edge['target'].replace('table:', '')

            if src == table:
                connections.append({
                    'direction': 'outgoing',
                    'label': edge.get('semantic_label', ''),
                    'target': tgt,
                    'cardinality': edge.get('cardinality', ''),
                    'join_type': edge.get('join_type', ''),
                    'description': edge.get('description', '')[:100],
                })
            elif tgt == table:
                connections.append({
                    'direction': 'incoming',
                    'label': edge.get('reverse_label', edge.get('semantic_label', '')),
                    'target': src,
                    'cardinality': edge.get('cardinality', ''),
                    'join_type': edge.get('join_type', ''),
                    'description': edge.get('description', '')[:100],
                })

        # Without follow: return available connections
        if not follow:
            return {
                'table': table,
                'available_connections': connections,
                'hint': "Call traverse(table, follow='<label>') to follow a connection and see the target table.",
            }

        # With follow: find the matching connection and traverse
        follow_lower = follow.lower().strip()
        matched = None
        for conn in connections:
            if conn['label'].lower() == follow_lower:
                matched = conn
                break

        if not matched:
            available_labels = [c['label'] for c in connections]
            return {
                "error": f"No relationship labeled '{follow}' from table '{table}'.",
                "available_labels": available_labels,
            }

        target_table = matched['target']

        # Get join condition (from FK edges)
        join_condition = None
        for fk in self._fk_edges:
            src_t = fk['source'].replace('column:', '').split('.')[0]
            tgt_t = fk['target'].replace('column:', '').split('.')[0]
            if (src_t == table and tgt_t == target_table) or (src_t == target_table and tgt_t == table):
                join_condition = f"{fk['source'].replace('column:', '')} = {fk['target'].replace('column:', '')}"
                break

        # Get target table info
        target_cols = self.get_table_columns(target_table, compact=True, _skip_annotations=True)
        target_desc = self.tables.get(target_table, {}).get('description', '')

        # Get onward connections from target
        onward = []
        for edge in self.graph.get('edges', []):
            if edge.get('type') != 'RELATES_TO':
                continue
            src = edge['source'].replace('table:', '')
            tgt = edge['target'].replace('table:', '')
            if src == target_table and tgt != table:
                onward.append({
                    'label': edge.get('semantic_label', ''),
                    'target': tgt,
                    'cardinality': edge.get('cardinality', ''),
                })
            elif tgt == target_table and src != table:
                onward.append({
                    'label': edge.get('reverse_label', edge.get('semantic_label', '')),
                    'target': src,
                    'cardinality': edge.get('cardinality', ''),
                })

        # Cardinality warning
        warning = self._cardinality_warning(matched['cardinality'])

        result = {
            'traversed': f"{table} --[{follow}]--> {target_table}",
            'join_condition': join_condition,
            'cardinality': matched['cardinality'],
            'arrived_at': {
                'table': target_table,
                'description': target_desc[:120],
                'columns': target_cols if isinstance(target_cols, list) else [],
            },
            'onward_connections': onward,
        }
        if warning:
            result['warning'] = warning
        return result

    # =========================================================================
    # SEMANTIC EDGE SEARCH + MULTI-HOP SUBGRAPH (GraphRAG extensions)
    # =========================================================================

    def _build_relationship_embeddings(self):
        """Lazy-build embeddings over RELATES_TO edges. Cached on instance."""
        if getattr(self, '_rel_embeddings', None) is not None:
            return
        if self.embedding_index is None:
            self._rel_embeddings = None
            self._rel_meta = []
            return

        rel_meta = []
        rel_texts = []
        for edge in self.graph.get('edges', []):
            if edge.get('type') != 'RELATES_TO':
                continue
            src = edge['source'].replace('table:', '')
            tgt = edge['target'].replace('table:', '')
            label = edge.get('semantic_label', '') or ''
            reverse = edge.get('reverse_label', '') or ''
            desc = edge.get('description', '') or ''
            card = edge.get('cardinality', '') or ''

            text = f"{src} {label} {tgt} | reverse: {reverse} | {desc}"
            rel_texts.append(text)
            rel_meta.append({
                'source_table': src,
                'target_table': tgt,
                'semantic_label': label,
                'reverse_label': reverse,
                'cardinality': card,
                'description': desc,
            })

        if not rel_texts:
            self._rel_embeddings = None
            self._rel_meta = []
            return

        embs = self.embedding_index._embed_texts(rel_texts)
        # Normalize defensively (minilm already normalizes; openai already normalized in build)
        norms = np.linalg.norm(embs, axis=1, keepdims=True)
        norms[norms == 0] = 1
        self._rel_embeddings = (embs / norms).astype(np.float32)
        self._rel_meta = rel_meta

    def semantic_relationship_search(self, query: str, top_k: int = 10, min_score: float | None = None) -> dict:
        """Vector search over typed relationships (RELATES_TO edges).

        Embeds each edge as "<src> <semantic_label> <tgt> | reverse: <r> | <description>"
        and returns the top_k most similar edges to the query. Use this when the
        question implies a relationship rather than a single column — e.g.,
        "how do orders connect to payments", "which tables describe shipping",
        "find joins involving returns". Complements column/metric search.
        """
        self._build_relationship_embeddings()
        if self._rel_embeddings is None or len(self._rel_meta) == 0:
            return {"error": "No relationship embeddings available (embedding_index missing or no RELATES_TO edges)."}

        q_emb = self.embedding_index._embed_texts([query])[0]
        q_norm = np.linalg.norm(q_emb)
        if q_norm > 0:
            q_emb = q_emb / q_norm

        sims = self._rel_embeddings @ q_emb
        order = np.argsort(sims)[::-1]

        results = []
        for idx in order[:top_k]:
            score = float(sims[idx])
            if min_score is not None and score < min_score:
                break
            meta = self._rel_meta[idx]
            results.append({
                **meta,
                'score': round(score, 3),
            })

        return {
            'query': query,
            'total_relationships': len(self._rel_meta),
            'results': results,
        }

    def k_hop_subgraph(self, start_table: str, k: int = 2, edge_labels: list | None = None) -> dict:
        """Extract the k-hop subgraph around start_table.

        BFS over RELATES_TO edges (typed, semantically-labeled). Returns all
        reachable tables within `k` hops + the relationships connecting them.
        Optionally filter by `edge_labels` (semantic labels like 'contains',
        'paid_via') to constrain traversal to a domain.

        Use for multi-hop questions: agent calls once and gets the entire
        relevant neighborhood instead of chaining multiple traverse() calls.
        """
        if start_table not in self.tables:
            return {"error": f"Table '{start_table}' not found."}
        if k < 1:
            return {"error": "k must be >= 1"}
        if k > 4:
            return {"error": "k capped at 4 to avoid blowing up the response."}

        label_filter = None
        if edge_labels:
            label_filter = {l.lower().strip() for l in edge_labels}

        # BFS
        visited = {start_table: 0}
        frontier = [start_table]
        edges_used = []  # list of dicts

        for hop in range(1, k + 1):
            next_frontier = []
            for cur in frontier:
                for edge in self.graph.get('edges', []):
                    if edge.get('type') != 'RELATES_TO':
                        continue
                    src = edge['source'].replace('table:', '')
                    tgt = edge['target'].replace('table:', '')
                    label = edge.get('semantic_label', '') or ''
                    reverse = edge.get('reverse_label', '') or ''

                    # Outgoing
                    if src == cur:
                        if label_filter and label.lower() not in label_filter:
                            continue
                        if tgt not in visited:
                            visited[tgt] = hop
                            next_frontier.append(tgt)
                        edge_key = (src, tgt, label)
                        if not any(e['source_table'] == src and e['target_table'] == tgt and e['semantic_label'] == label for e in edges_used):
                            edges_used.append({
                                'source_table': src,
                                'target_table': tgt,
                                'semantic_label': label,
                                'reverse_label': reverse,
                                'cardinality': edge.get('cardinality', ''),
                                'hop': hop,
                            })
                    # Incoming (treat as reachable)
                    elif tgt == cur:
                        if label_filter and reverse.lower() not in label_filter and label.lower() not in label_filter:
                            continue
                        if src not in visited:
                            visited[src] = hop
                            next_frontier.append(src)
                        if not any(e['source_table'] == src and e['target_table'] == tgt and e['semantic_label'] == label for e in edges_used):
                            edges_used.append({
                                'source_table': src,
                                'target_table': tgt,
                                'semantic_label': label,
                                'reverse_label': reverse,
                                'cardinality': edge.get('cardinality', ''),
                                'hop': hop,
                            })
            frontier = next_frontier
            if not frontier:
                break

        tables_by_hop = {}
        for tbl, h in visited.items():
            tables_by_hop.setdefault(h, []).append(tbl)

        return {
            'start': start_table,
            'k': k,
            'edge_labels_filter': edge_labels,
            'tables_by_hop': tables_by_hop,
            'total_tables': len(visited),
            'relationships': edges_used,
        }
