"""
Orders aggregator - aggregates order_items into g_orders table.

This module takes order_items_df and calculates all order-level metrics:
- Total amounts (revenue, margin)
- Product counts (distinct products ordered/returned/final)
- Quantity metrics (ordered, returned, net)
- Voucher and return flags
- Return type classification
- Cancellation status
- Per-customer order sequence (nth_order)
"""

import random
import pandas as pd
from datetime import timedelta

from . import config
from . import utils


def classify_return_type(row):
    """
    Classify return type based on order metrics.

    Args:
        row: Series with order metrics

    Returns:
        String: 'return_only', 'full', 'partial', 'none'
    """
    # return_only: total revenue is negative (more returns than orders)
    if row['total_amount'] < 0:
        return 'return_only'

    # full: all products returned (final distinct = 0)
    if row['distinct_products_final'] == 0 and row['distinct_products_original'] > 0:
        return 'full'

    # partial: some products returned
    if row['quantity_returned'] > 0:
        return 'partial'

    # none: no returns
    return 'none'


def aggregate_orders_from_items(order_items_df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate order_items into orders.

    Args:
        order_items_df: DataFrame with all order line items

    Returns:
        DataFrame with aggregated order data
    """
    print("Aggregating orders from line items...")

    # Filter original items (non-returns) for product counts
    original_items = order_items_df[~order_items_df['is_return']].copy()
    return_items = order_items_df[order_items_df['is_return']].copy()

    # --- Basic aggregations by order ---
    order_aggs = order_items_df.groupby('order_id').agg({
        'order_date': 'first',
        'order_datetime': 'first',
        'persona_id': 'first',
        'customer_id': 'first',
        'revenue_gross': 'sum',
        'revenue_net': 'sum',
        'margin_gross': 'sum',
        'margin_net': 'sum',
        'creation_tm': 'max',
    }).reset_index()

    order_aggs.columns = [
        'order_id', 'order_date', 'order_datetime', 'persona_id', 'customer_id',
        'total_amount', 'total_amount_net', 'total_margin_gross', 'total_margin_net',
        'creation_tm'
    ]

    # --- Product-specific metrics ---

    # Distinct products originally ordered
    original_products = original_items[original_items['item_type'] == 'product'].groupby('order_id').agg({
        'product_sku': lambda x: x.nunique()
    }).reset_index()
    original_products.columns = ['order_id', 'distinct_products_original']

    # Calculate net quantity by SKU to determine final products
    product_items = order_items_df[order_items_df['item_type'] == 'product'].copy()
    sku_net_qty = product_items.groupby(['order_id', 'product_sku']).agg({
        'product_quantity': 'sum'
    }).reset_index()

    # Returned products: SKUs with net_qty = 0 (fully returned)
    returned_products = sku_net_qty[sku_net_qty['product_quantity'] == 0].groupby('order_id').size().reset_index(name='distinct_products_returned')

    # Final products: SKUs with net_qty > 0 (kept)
    final_products = sku_net_qty[sku_net_qty['product_quantity'] > 0].groupby('order_id').size().reset_index(name='distinct_products_final')

    # --- Quantity metrics ---

    # Total quantity (net after returns)
    total_qty = product_items.groupby('order_id').agg({
        'product_quantity': 'sum'
    }).reset_index()
    total_qty.columns = ['order_id', 'total_quantity']

    # Quantity initially ordered (positive only)
    qty_ordered = original_items[original_items['item_type'] == 'product'].groupby('order_id').agg({
        'product_quantity': 'sum'
    }).reset_index()
    qty_ordered.columns = ['order_id', 'quantity_initially_ordered']

    # Quantity returned (absolute value of negative quantities)
    if len(return_items) > 0:
        qty_returned = return_items[return_items['item_type'] == 'product'].groupby('order_id').agg({
            'product_quantity': lambda x: abs(x.sum())
        }).reset_index()
        qty_returned.columns = ['order_id', 'quantity_returned']
    else:
        # No returns at all
        qty_returned = pd.DataFrame({'order_id': [], 'quantity_returned': []})

    # --- Voucher metrics ---

    voucher_items = order_items_df[order_items_df['item_type'] == 'voucher'].copy()
    if len(voucher_items) > 0:
        voucher_aggs = voucher_items.groupby('order_id').agg({
            'item_id': 'count'
        }).reset_index()
        voucher_aggs.columns = ['order_id', 'voucher_count']
        voucher_aggs['has_voucher'] = True
    else:
        voucher_aggs = pd.DataFrame({'order_id': [], 'voucher_count': [], 'has_voucher': []})

    # --- Return metrics ---

    if len(return_items) > 0:
        return_aggs = return_items.groupby('order_id').agg({
            'original_date': 'max'  # Last return date
        }).reset_index()
        return_aggs.columns = ['order_id', 'last_return_date']
        return_aggs['has_return'] = True
    else:
        return_aggs = pd.DataFrame({'order_id': [], 'last_return_date': [], 'has_return': []})

    # --- Shipping metrics ---

    shipping_items = order_items_df[order_items_df['item_type'] == 'shipping_cost'].copy()
    shipping_aggs = shipping_items.groupby('order_id').agg({
        'revenue_gross': 'sum',
        'revenue_net': 'sum'
    }).reset_index()
    shipping_aggs.columns = ['order_id', 'shipping_cost_gross', 'shipping_cost_net']

    # --- Product revenue/margin (excluding vouchers, fees, shipping) ---

    products_revenue = product_items.groupby('order_id').agg({
        'revenue_gross': 'sum',
        'revenue_net': 'sum',
        'margin_gross': 'sum',
        'margin_net': 'sum'
    }).reset_index()
    products_revenue.columns = [
        'order_id', 'products_revenue_gross', 'products_revenue_net',
        'products_margin_gross', 'products_margin_net'
    ]

    # --- Voucher revenue ---

    if len(voucher_items) > 0:
        vouchers_revenue = voucher_items.groupby('order_id').agg({
            'revenue_gross': 'sum',
            'revenue_net': 'sum'
        }).reset_index()
        vouchers_revenue.columns = ['order_id', 'vouchers_revenue_gross', 'vouchers_revenue_net']
    else:
        vouchers_revenue = pd.DataFrame({
            'order_id': [], 'vouchers_revenue_gross': [], 'vouchers_revenue_net': []
        })

    # --- Merge all aggregations ---

    orders = order_aggs.copy()

    # Merge product counts
    orders = orders.merge(original_products, on='order_id', how='left')
    orders = orders.merge(returned_products, on='order_id', how='left')
    orders = orders.merge(final_products, on='order_id', how='left')

    # Merge quantities
    orders = orders.merge(total_qty, on='order_id', how='left')
    orders = orders.merge(qty_ordered, on='order_id', how='left')
    orders = orders.merge(qty_returned, on='order_id', how='left')

    # Merge vouchers
    orders = orders.merge(voucher_aggs, on='order_id', how='left')

    # Merge returns
    orders = orders.merge(return_aggs, on='order_id', how='left')

    # Merge shipping
    orders = orders.merge(shipping_aggs, on='order_id', how='left')

    # Merge product revenue/margin
    orders = orders.merge(products_revenue, on='order_id', how='left')

    # Merge voucher revenue
    orders = orders.merge(vouchers_revenue, on='order_id', how='left')

    # --- Fill NULLs ---

    orders['distinct_products_original'] = orders['distinct_products_original'].fillna(0).astype(int)
    orders['distinct_products_returned'] = orders['distinct_products_returned'].fillna(0).astype(int)
    orders['distinct_products_final'] = orders['distinct_products_final'].fillna(0).astype(int)
    orders['total_quantity'] = orders['total_quantity'].fillna(0).astype(int)
    orders['quantity_initially_ordered'] = orders['quantity_initially_ordered'].fillna(0).astype(int)
    orders['quantity_returned'] = orders['quantity_returned'].fillna(0).astype(int)
    orders['voucher_count'] = orders['voucher_count'].fillna(0).astype(int)
    orders['has_voucher'] = orders['has_voucher'].fillna(False)
    orders['has_return'] = orders['has_return'].fillna(False)

    # Fill revenue/margin NULLs with 0.0
    for col in ['shipping_cost_gross', 'shipping_cost_net', 'products_revenue_gross',
                'products_revenue_net', 'products_margin_gross', 'products_margin_net',
                'vouchers_revenue_gross', 'vouchers_revenue_net']:
        orders[col] = orders[col].fillna(0.0)

    # --- Return rate calculation ---

    orders['return_rate'] = orders.apply(
        lambda row: utils.safe_divide(row['quantity_returned'], row['quantity_initially_ordered'], 0.0),
        axis=1
    )

    # --- Return type classification ---

    orders['return_type'] = orders.apply(classify_return_type, axis=1)

    # --- Cancellation status (5% random) ---

    orders['is_cancelled'] = orders['order_id'].apply(lambda x: random.random() < config.CANCELLATION_RATE)

    # Assign cancel reasons to cancelled orders
    orders['cancel_reason'] = orders['is_cancelled'].apply(
        lambda x: random.choice(config.CANCEL_REASONS) if x else None
    )

    # --- Calculate nth_order per customer ---

    # Sort by customer and order_date
    orders = orders.sort_values(['customer_id', 'order_date', 'order_id'])
    orders['nth_order'] = orders.groupby('customer_id').cumcount() + 1

    # --- Round currency values ---

    for col in ['total_amount', 'total_amount_net', 'total_margin_gross', 'total_margin_net',
                'shipping_cost_gross', 'shipping_cost_net', 'products_revenue_gross',
                'products_revenue_net', 'products_margin_gross', 'products_margin_net',
                'vouchers_revenue_gross', 'vouchers_revenue_net']:
        orders[col] = orders[col].apply(lambda x: round(x, 2))

    # Round return_rate to 4 decimals
    orders['return_rate'] = orders['return_rate'].apply(lambda x: round(x, 4))

    # --- Extract order_year and order_month ---
    orders['order_date'] = pd.to_datetime(orders['order_date'])
    orders['order_year'] = orders['order_date'].dt.strftime('%Y')
    orders['order_month'] = orders['order_date'].dt.strftime('%m')

    # --- Final column order ---

    final_columns = [
        'order_id',
        'order_date',
        'order_year',
        'order_month',
        'order_datetime',
        'persona_id',
        'customer_id',
        'total_amount',
        'total_amount_net',
        'total_margin_gross',
        'total_margin_net',
        'distinct_products_original',
        'distinct_products_returned',
        'distinct_products_final',
        'total_quantity',
        'quantity_initially_ordered',
        'quantity_returned',
        'has_voucher',
        'has_return',
        'last_return_date',
        'return_type',
        'return_rate',
        'is_cancelled',
        'cancel_reason',
        'voucher_count',
        'shipping_cost_gross',
        'shipping_cost_net',
        'products_revenue_gross',
        'products_revenue_net',
        'products_margin_gross',
        'products_margin_net',
        'vouchers_revenue_gross',
        'vouchers_revenue_net',
        'nth_order',
        'creation_tm',
    ]

    orders = orders[final_columns]

    print(f"✓ Aggregated {len(orders)} orders")
    print(f"  - With vouchers: {orders['has_voucher'].sum()} ({orders['has_voucher'].sum()/len(orders)*100:.1f}%)")
    print(f"  - With returns: {orders['has_return'].sum()} ({orders['has_return'].sum()/len(orders)*100:.1f}%)")
    print(f"  - Cancelled: {orders['is_cancelled'].sum()} ({orders['is_cancelled'].sum()/len(orders)*100:.1f}%)")
    print(f"  - Return types: {orders['return_type'].value_counts().to_dict()}")
    print(f"  - Avg order value: ${orders['total_amount'].mean():.2f}")

    return orders
