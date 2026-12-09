"""
Schema-specific trap annotations.

Single source of truth for traps that used to live in tips.md. Each warning
is attached to the table or join it actually concerns, so the agent only
sees it when it loads that table or considers that join.

Two delivery channels (both controlled by ANNOTATIONS_MODE=on):
  1. Seed builder reads TABLE_ANNOTATIONS for every mentioned table and emits
     warnings inside the seed context.
  2. Tools (get_table_columns, get_table_description, find_join_path) read
     the same dicts and append warnings to their responses.

Why two channels: the seed surfaces traps proactively for tables it has
already brought into scope (cheap, no extra round-trip). The tool channel
covers tables the agent fetches on-demand that weren't in the seed.

Default = OFF. Enable with `ANNOTATIONS_MODE=on` env var or `--annotations`
CLI flag in eval_exec.py.
"""

import os


def annotations_enabled():
    return os.environ.get("ANNOTATIONS_MODE", "off").lower() == "on"


# Shared tip strings (deduped naturally by string equality at emit time)
_ORDERS_VS_ITEMS = (
    "!! For order-level questions (AOV, order count, monthly trend) use g_orders. "
    "For product-level filters (brand, category, material) or product-only revenue "
    "use g_order_items WHERE item_type='product'. Shortcut: g_orders.products_revenue_gross "
    "for product-only revenue without joining items."
)


TABLE_ANNOTATIONS = {
    "g_orders": [
        "!! ALWAYS filter `is_cancelled = FALSE` for revenue/order-count/business metrics, "
        "unless the question explicitly asks about cancellations.",
        "!! total_amount includes products + shipping + vouchers - returns. For product-only "
        "revenue use `products_revenue_gross` or aggregate g_order_items WHERE item_type='product'.",
        "!! nth_order is computed across ALL orders (cancelled included). For 'first non-cancelled "
        "order' use MIN(order_date) WHERE is_cancelled = FALSE — do NOT use nth_order = 1 as a shortcut.",
        _ORDERS_VS_ITEMS,
    ],
    "g_order_items": [
        "!! is_return = TRUE rows have NEGATIVE revenue_gross. For demand use is_return = FALSE; "
        "for product-only revenue use item_type = 'product' AND is_return = FALSE.",
        _ORDERS_VS_ITEMS,
    ],
    "g_products": [
        "!! Precomputed lifetime metrics (total_revenue_gross, total_orders_count, return_rate, "
        "total_quantity_*) are ALL-TIME with NO date/customer/order filters. If the question has "
        "any time/customer/order-attribute filter, aggregate from g_order_items instead.",
    ],
    "g_customer_analytics": [
        "!! Precomputed lifetime metrics (lifetime_revenue_gross, avg_order_value_gross, "
        "return_rate_percent, lifetime_orders) are ALL-TIME only. For time-windowed customer "
        "queries, aggregate from g_orders / g_order_items.",
    ],
    "product_property_optimized": [
        "!! Key-value table — each property is a row, not a column. Filter with "
        "`WHERE property_name = 'X' AND property_value = 'Y'`. To use a property as a "
        "column for grouping, pivot or use a subquery.",
    ],
    "silver_google_events_mock": [
        "!! ~30% of sessions have NULL customer_id (anonymous browsers). Only logged-in "
        "sessions have customer_id. Use LEFT JOIN when connecting events to customers.",
        "!! For session-level aggregations group by session_id; sessions are either entirely "
        "logged-in or entirely anonymous (no mixed sessions in this dataset).",
    ],
    "shipments": [
        "!! 12% of orders have 2+ shipments (split shipping). Joining g_orders → shipments "
        "inflates order counts — use COUNT(DISTINCT order_id) or pre-aggregate. Cancelled and "
        "pickup orders have no shipments.",
    ],
}


# Cross-table warnings — fire when both tables are involved in a join.
# Keyed by frozenset({table_a, table_b}) for symmetric lookup.
JOIN_ANNOTATIONS = {
    frozenset({"product_reviews", "g_products"}): (
        "!! FAN-OUT: reviews join on group_id (not sku). Multiple SKUs share the same group → "
        "joining produces multiple rows per review. Pre-aggregate reviews per group_id in a CTE "
        "before computing AVG(rating) or COUNT, or use SELECT DISTINCT on the group_id."
    ),
    frozenset({"supplier_purchase_order_items", "g_products"}): (
        "!! unit_cost is wholesale (~30-60% of retail). g_products.current_price is retail. "
        "True product margin = current_price - unit_cost. Don't use g_products.margin_rate for "
        "this — it's based on historical sales price, not supplier acquisition cost."
    ),
    frozenset({"g_orders", "shipments"}): (
        "!! 12% of orders have 2+ shipments. Direct join inflates COUNT(*) by shipment count. "
        "Use COUNT(DISTINCT order_id) or pre-aggregate shipments per order_id in a CTE first."
    ),
}


def get_table_annotations(table_name):
    """Return list of annotation strings for a table, or empty list."""
    if not annotations_enabled():
        return []
    return TABLE_ANNOTATIONS.get(table_name, [])


def get_join_annotation(table_a, table_b):
    """Return cross-table annotation string if both tables have one, else None."""
    if not annotations_enabled():
        return None
    return JOIN_ANNOTATIONS.get(frozenset({table_a, table_b}))
