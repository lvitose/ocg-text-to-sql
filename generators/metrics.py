"""
Metrics calculators for updating products and customers with lifetime metrics.

After orders and order_items are generated, we calculate and populate:
- Product performance metrics (total orders, revenue, margin, return rate, etc.)
- Customer lifetime metrics (lifetime orders, revenue, margin, avg order value, etc.)
"""

import pandas as pd
from datetime import date

from . import config
from . import utils


def calculate_product_metrics(products_df: pd.DataFrame, order_items_df: pd.DataFrame,
                               orders_df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate and populate product performance metrics.

    Args:
        products_df: Products DataFrame (with NULL metrics initially)
        order_items_df: Order items DataFrame
        orders_df: Orders DataFrame

    Returns:
        Updated products DataFrame with calculated metrics
    """
    print("Calculating product performance metrics...")

    products = products_df.copy()

    # Filter product line items only (exclude vouchers, fees, shipping)
    product_items = order_items_df[order_items_df['item_type'] == 'product'].copy()

    if len(product_items) == 0:
        print("  ⚠ No product items found - skipping metrics calculation")
        return products

    # --- Per-product aggregations ---

    # Group by SKU
    sku_metrics = product_items.groupby('product_sku').agg({
        'order_id': lambda x: x.nunique(),  # Distinct orders
        'product_quantity': [
            lambda x: x[x > 0].sum(),  # Quantity ordered (positive only)
            lambda x: abs(x[x < 0].sum())  # Quantity returned (negative as positive)
        ],
        'revenue_gross': 'sum',
        'revenue_net': 'sum',
        'margin_gross': 'sum',
        'margin_net': 'sum',
        'customer_id': lambda x: x.nunique(),  # Unique customers
        'order_date': ['min', 'max'],  # First and last order date
    }).reset_index()

    # Flatten multi-level columns
    sku_metrics.columns = [
        'sku', 'total_orders_count', 'total_quantity_ordered', 'total_quantity_returned',
        'total_revenue_gross', 'total_revenue_net', 'total_margin_gross', 'total_margin_net',
        'unique_customers_count', 'first_order_date', 'last_order_date'
    ]

    # --- Calculate derived metrics ---

    # Return rate
    sku_metrics['return_rate'] = sku_metrics.apply(
        lambda row: utils.safe_divide(row['total_quantity_returned'], row['total_quantity_ordered'], 0.0),
        axis=1
    )

    # Days since last order
    reference_date = pd.Timestamp(config.END_DATE)
    sku_metrics['days_since_last_order'] = sku_metrics['last_order_date'].apply(
        lambda x: (reference_date - x).days if pd.notna(x) else None
    )

    # Margin rate
    sku_metrics['margin_rate'] = sku_metrics.apply(
        lambda row: utils.safe_divide(row['total_margin_gross'], row['total_revenue_gross'], 0.0),
        axis=1
    )

    # Average quantity per order
    sku_metrics['avg_quantity_per_order'] = sku_metrics.apply(
        lambda row: utils.safe_divide(row['total_quantity_ordered'], row['total_orders_count'], 0.0),
        axis=1
    )

    # --- Activity flags (last 30/90/365 days) ---

    sku_metrics['is_active_last_30_days'] = sku_metrics['days_since_last_order'].apply(
        lambda x: 1 if (pd.notna(x) and x <= 30) else 0
    )
    sku_metrics['is_active_last_90_days'] = sku_metrics['days_since_last_order'].apply(
        lambda x: 1 if (pd.notna(x) and x <= 90) else 0
    )
    sku_metrics['is_active_last_365_days'] = sku_metrics['days_since_last_order'].apply(
        lambda x: 1 if (pd.notna(x) and x <= 365) else 0
    )

    # --- Price statistics per product (from line items) ---

    # Calculate unit price (revenue_gross / quantity) for each line item
    product_items_with_price = product_items[product_items['product_quantity'] > 0].copy()
    product_items_with_price['unit_price'] = (
        product_items_with_price['revenue_gross'] / product_items_with_price['product_quantity']
    )

    price_stats = product_items_with_price.groupby('product_sku').agg({
        'unit_price': ['mean', 'min', 'max']
    }).reset_index()
    price_stats.columns = ['sku', 'avg_order_price', 'min_order_price', 'max_order_price']

    # --- Merge price stats into sku_metrics ---

    sku_metrics = sku_metrics.merge(price_stats, on='sku', how='left')

    # --- Round currency and rate values ---

    for col in ['total_revenue_gross', 'total_revenue_net', 'total_margin_gross', 'total_margin_net',
                'avg_order_price', 'min_order_price', 'max_order_price']:
        sku_metrics[col] = sku_metrics[col].apply(lambda x: round(x, 2) if pd.notna(x) else None)

    for col in ['return_rate', 'margin_rate']:
        sku_metrics[col] = sku_metrics[col].apply(lambda x: round(x, 4) if pd.notna(x) else None)

    sku_metrics['avg_quantity_per_order'] = sku_metrics['avg_quantity_per_order'].apply(
        lambda x: round(x, 2) if pd.notna(x) else None
    )

    # --- Merge metrics into products DataFrame ---

    # Drop old NULL metric columns
    metric_cols = [
        'total_orders_count', 'total_quantity_ordered', 'total_quantity_returned', 'return_rate',
        'first_order_date', 'last_order_date', 'days_since_last_order', 'total_revenue_gross',
        'total_revenue_net', 'total_margin_gross', 'total_margin_net', 'margin_rate',
        'unique_customers_count', 'avg_quantity_per_order', 'is_active_last_30_days',
        'is_active_last_90_days', 'is_active_last_365_days', 'avg_order_price',
        'min_order_price', 'max_order_price'
    ]

    products = products.drop(columns=metric_cols, errors='ignore')

    # Merge calculated metrics
    products = products.merge(sku_metrics, on='sku', how='left')

    # Fill NULLs for products with no orders
    products['total_orders_count'] = products['total_orders_count'].fillna(0).astype(int)
    products['total_quantity_ordered'] = products['total_quantity_ordered'].fillna(0).astype(int)
    products['total_quantity_returned'] = products['total_quantity_returned'].fillna(0).astype(int)
    products['unique_customers_count'] = products['unique_customers_count'].fillna(0).astype(int)
    products['is_active_last_30_days'] = products['is_active_last_30_days'].fillna(0).astype(int)
    products['is_active_last_90_days'] = products['is_active_last_90_days'].fillna(0).astype(int)
    products['is_active_last_365_days'] = products['is_active_last_365_days'].fillna(0).astype(int)

    print(f"✓ Calculated metrics for {len(products)} products")
    print(f"  - Products with orders: {(products['total_orders_count'] > 0).sum()}")
    print(f"  - Avg orders per product: {products['total_orders_count'].mean():.1f}")
    print(f"  - Products active last 90 days: {products['is_active_last_90_days'].sum()}")

    return products


def calculate_customer_metrics(customers_df: pd.DataFrame, orders_df: pd.DataFrame,
                                order_items_df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate and populate customer lifetime metrics.

    Args:
        customers_df: Customers DataFrame (with NULL metrics initially)
        orders_df: Orders DataFrame
        order_items_df: Order items DataFrame

    Returns:
        Updated customers DataFrame with calculated metrics
    """
    print("Calculating customer lifetime metrics...")

    customers = customers_df.copy()

    if len(orders_df) == 0:
        print("  ⚠ No orders found - skipping metrics calculation")
        return customers

    # --- Per-customer order aggregations ---

    customer_orders = orders_df.groupby('customer_id').agg({
        'order_id': 'count',  # Lifetime orders
        'total_amount': 'sum',  # Lifetime revenue gross
        'total_amount_net': 'sum',  # Lifetime revenue net
        'total_margin_gross': 'sum',  # Lifetime margin gross
        'total_margin_net': 'sum',  # Lifetime margin net
        'total_quantity': 'sum',  # Net quantity after returns
        'quantity_initially_ordered': 'sum',  # Quantity ordered
        'quantity_returned': 'sum',  # Quantity returned
        'order_date': ['min', 'max', list],  # First, last, all order dates
        'has_return': 'sum',  # Count of orders with returns
    }).reset_index()

    # Flatten multi-level columns
    customer_orders.columns = [
        'customer_id', 'lifetime_orders', 'lifetime_revenue_gross', 'lifetime_revenue_net',
        'lifetime_margin_gross', 'lifetime_margin_net', 'lifetime_quantity',
        'lifetime_quantity_ordered', 'lifetime_quantity_returned',
        'first_order_date', 'last_order_date', 'order_dates', 'lifetime_orders_with_returns'
    ]

    # --- Calculate derived metrics ---

    # Lifetime orders regular (without returns)
    customer_orders['lifetime_orders_regular'] = (
        customer_orders['lifetime_orders'] - customer_orders['lifetime_orders_with_returns']
    )

    # Average order value
    customer_orders['avg_order_value_gross'] = customer_orders.apply(
        lambda row: utils.safe_divide(row['lifetime_revenue_gross'], row['lifetime_orders'], 0.0),
        axis=1
    )
    customer_orders['avg_order_value_net'] = customer_orders.apply(
        lambda row: utils.safe_divide(row['lifetime_revenue_net'], row['lifetime_orders'], 0.0),
        axis=1
    )

    # Average order margin
    customer_orders['avg_order_margin_gross'] = customer_orders.apply(
        lambda row: utils.safe_divide(row['lifetime_margin_gross'], row['lifetime_orders'], 0.0),
        axis=1
    )
    customer_orders['avg_order_margin_net'] = customer_orders.apply(
        lambda row: utils.safe_divide(row['lifetime_margin_net'], row['lifetime_orders'], 0.0),
        axis=1
    )

    # Average order size (quantity)
    customer_orders['avg_order_size'] = customer_orders.apply(
        lambda row: utils.safe_divide(row['lifetime_quantity'], row['lifetime_orders'], 0.0),
        axis=1
    )
    customer_orders['avg_order_size_before_returns'] = customer_orders.apply(
        lambda row: utils.safe_divide(row['lifetime_quantity_ordered'], row['lifetime_orders'], 0.0),
        axis=1
    )

    # Customer lifetime days
    customer_orders['customer_lifetime_days'] = customer_orders.apply(
        lambda row: (row['last_order_date'] - row['first_order_date']).days
                    if pd.notna(row['first_order_date']) and pd.notna(row['last_order_date'])
                    else 0,
        axis=1
    )

    # Average days between orders (only for repeat customers)
    customer_orders['avg_days_between_orders'] = customer_orders.apply(
        lambda row: utils.safe_divide(row['customer_lifetime_days'], row['lifetime_orders'] - 1, None)
                    if row['lifetime_orders'] > 1 else None,
        axis=1
    )

    # Days since last order
    reference_date = pd.Timestamp(config.END_DATE)
    customer_orders['days_since_last_order'] = customer_orders['last_order_date'].apply(
        lambda x: (reference_date - x).days if pd.notna(x) else None
    )

    # Is active (last 90 days)
    customer_orders['is_active'] = customer_orders['days_since_last_order'].apply(
        lambda x: 1 if (pd.notna(x) and x <= 90) else 0
    )

    # Is repeat customer
    customer_orders['is_repeat_customer'] = customer_orders['lifetime_orders'].apply(
        lambda x: 1 if x > 1 else 0
    )

    # Return rate percent
    customer_orders['return_rate_percent'] = customer_orders.apply(
        lambda row: utils.safe_divide(row['lifetime_quantity_returned'], row['lifetime_quantity_ordered'], 0.0) * 100,
        axis=1
    )

    # Convert order_dates list to JSON string
    customer_orders['order_dates'] = customer_orders['order_dates'].apply(
        lambda dates: utils.serialize_array_to_json([d.strftime('%Y-%m-%d') for d in dates])
    )

    # --- Round currency and rate values ---

    for col in ['lifetime_revenue_gross', 'lifetime_revenue_net', 'lifetime_margin_gross',
                'lifetime_margin_net', 'avg_order_value_gross', 'avg_order_value_net',
                'avg_order_margin_gross', 'avg_order_margin_net']:
        customer_orders[col] = customer_orders[col].apply(lambda x: round(x, 2) if pd.notna(x) else None)

    for col in ['avg_order_size', 'avg_order_size_before_returns', 'avg_days_between_orders', 'return_rate_percent']:
        customer_orders[col] = customer_orders[col].apply(lambda x: round(x, 1) if pd.notna(x) else None)

    # --- Merge metrics into customers DataFrame ---

    # Drop old NULL metric columns
    metric_cols = [
        'lifetime_orders', 'lifetime_orders_regular', 'lifetime_orders_with_returns',
        'lifetime_quantity', 'lifetime_quantity_ordered', 'lifetime_quantity_returned',
        'lifetime_revenue_gross', 'lifetime_revenue_net', 'lifetime_margin_gross', 'lifetime_margin_net',
        'avg_order_value_gross', 'avg_order_value_net', 'avg_order_margin_gross', 'avg_order_margin_net',
        'avg_order_size', 'avg_order_size_before_returns', 'first_order_date', 'last_order_date',
        'order_dates', 'customer_lifetime_days', 'avg_days_between_orders', 'days_since_last_order',
        'is_active', 'is_repeat_customer', 'return_rate_percent'
    ]

    customers = customers.drop(columns=metric_cols, errors='ignore')

    # Merge calculated metrics
    customers = customers.merge(customer_orders, on='customer_id', how='left')

    # Fill NULLs for customers with no orders (shouldn't happen in practice)
    customers['lifetime_orders'] = customers['lifetime_orders'].fillna(0).astype(int)
    customers['lifetime_orders_regular'] = customers['lifetime_orders_regular'].fillna(0).astype(int)
    customers['lifetime_orders_with_returns'] = customers['lifetime_orders_with_returns'].fillna(0).astype(int)
    customers['lifetime_quantity'] = customers['lifetime_quantity'].fillna(0).astype(int)
    customers['lifetime_quantity_ordered'] = customers['lifetime_quantity_ordered'].fillna(0).astype(int)
    customers['lifetime_quantity_returned'] = customers['lifetime_quantity_returned'].fillna(0).astype(int)
    customers['is_active'] = customers['is_active'].fillna(0).astype(int)
    customers['is_repeat_customer'] = customers['is_repeat_customer'].fillna(0).astype(int)
    customers['customer_lifetime_days'] = customers['customer_lifetime_days'].fillna(0).astype(int)

    print(f"✓ Calculated metrics for {len(customers)} customers")
    print(f"  - Customers with orders: {(customers['lifetime_orders'] > 0).sum()}")
    print(f"  - Avg lifetime orders: {customers['lifetime_orders'].mean():.1f}")
    print(f"  - Repeat customers: {customers['is_repeat_customer'].sum()} ({customers['is_repeat_customer'].sum()/len(customers)*100:.1f}%)")
    print(f"  - Active customers (90d): {customers['is_active'].sum()} ({customers['is_active'].sum()/len(customers)*100:.1f}%)")
    print(f"  - Avg return rate: {customers['return_rate_percent'].mean():.1f}%")

    return customers
