"""
OCG YAML schema → DIN-SQL-style schema text.

DIN-SQL's prompts (and most published NL2SQL baselines) expect the database
schema as a plain-text block like:

    Table g_orders, columns = [*,order_id,customer_id,total_amount,is_cancelled,...]
    Table g_order_items, columns = [*,order_id,line_item_number,product_sku,...]
    ...
    Foreign_keys = [g_order_items.order_id = g_orders.order_id, g_order_items.product_sku = g_products.sku, ...]

This module reads `config/table_descriptions.yaml` and `config/relationships.yaml`
and produces that exact format for our 14 OCG tables.

The "*" as the first column is a DIN-SQL convention meaning "any column" — it's
how their few-shot examples reference columns. We preserve it verbatim.
"""

import os
import yaml

_CONFIG_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "config",
)

_cached_schema_text = None


def build_din_sql_schema_text() -> str:
    """Build the full schema text block for DIN-SQL prompts.

    Reads YAML config once, caches the result. Re-importing the module clears
    the cache (nothing persistent on disk).

    Returns a string ending with a newline, ready to be embedded in a prompt.
    """
    global _cached_schema_text
    if _cached_schema_text is not None:
        return _cached_schema_text

    with open(os.path.join(_CONFIG_DIR, "table_descriptions.yaml")) as f:
        table_descriptions = yaml.safe_load(f)
    with open(os.path.join(_CONFIG_DIR, "relationships.yaml")) as f:
        relationships = yaml.safe_load(f)

    # Preserve deterministic table order — sort alphabetically so the prompt is
    # reproducible across Python runs (dict iteration order is insertion-order
    # in Python 3.7+ but YAML loader order is load-dependent, not specified).
    table_names = sorted(table_descriptions.keys())

    lines = []
    for t in table_names:
        cols = list(table_descriptions[t]["columns"].keys())
        # DIN-SQL convention: `*` as first column entry
        col_list = "[*," + ",".join(cols) + "]"
        lines.append(f"Table {t}, columns = {col_list}")

    # Collect foreign keys from relationships.yaml
    fks = []
    for t in table_names:
        fk_map = (relationships.get(t, {}) or {}).get("foreign_keys", {}) or {}
        for col, target in fk_map.items():
            fks.append(f"{t}.{col} = {target}")
    # Deterministic FK order
    fks.sort()
    fk_line = "Foreign_keys = [" + ",".join(fks) + "]"

    _cached_schema_text = "\n".join(lines) + "\n" + fk_line + "\n"
    return _cached_schema_text
