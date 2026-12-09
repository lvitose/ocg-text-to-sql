"""
Inventory snapshots generator for inventory_snapshots table.

Generates weekly stock-level snapshots per SKU:
- Stock evolves over time: decreases from sales, increases from restocking
- Restock triggers when stock drops below threshold
- ~5% of snapshots are out-of-stock
- 3 warehouse locations with weighted distribution
"""

import random
from datetime import timedelta
import pandas as pd

from . import config
from . import utils


def _generate_snapshot_dates():
    """Generate weekly Monday dates for the snapshot period."""
    dates = []
    current = config.INVENTORY_SNAPSHOT_START
    while current <= config.INVENTORY_SNAPSHOT_END:
        dates.append(current)
        current += timedelta(weeks=1)
    return dates


def _calculate_weekly_sales(order_items_df, products_df):
    """
    Calculate units sold per SKU per week from order_items.

    Args:
        order_items_df: Order items DataFrame
        products_df: Products DataFrame

    Returns:
        Dict of {(sku, week_start_date): units_sold}
    """
    product_items = order_items_df[
        (order_items_df['item_type'] == 'product') &
        (~order_items_df['is_return'])
    ].copy()

    # Convert order_date to week start (Monday)
    product_items['order_date'] = pd.to_datetime(product_items['order_date'])
    product_items['week_start'] = (
        product_items['order_date'] - pd.to_timedelta(
            product_items['order_date'].dt.dayofweek, unit='D'
        )
    ).dt.date

    weekly = (
        product_items
        .groupby(['product_sku', 'week_start'])['product_quantity']
        .sum()
        .to_dict()
    )

    return weekly


def generate_inventory(products_df, order_items_df):
    """
    Generate weekly inventory snapshots DataFrame.

    For each product, simulates stock evolution week by week:
    1. Start with initial stock from g_products.stock
    2. Decrease by actual weekly sales from order_items
    3. Restock when below threshold
    4. Track out-of-stock events

    Args:
        products_df: Products DataFrame (needs 'sku', 'stock')
        order_items_df: Order items DataFrame

    Returns:
        DataFrame with inventory snapshots (~30,000 rows)
    """
    snapshot_dates = _generate_snapshot_dates()
    num_weeks = len(snapshot_dates)
    num_products = len(products_df)

    print(f"Generating inventory snapshots...")
    print(f"  {num_products} products x {num_weeks} weeks = ~{num_products * num_weeks} rows")

    # Pre-calculate weekly sales from actual order data
    weekly_sales = _calculate_weekly_sales(order_items_df, products_df)

    snapshots = []

    for _, product in products_df.iterrows():
        sku = product['sku']
        initial_stock = int(product['stock'])

        # Assign warehouse (fixed per product)
        warehouse = utils.weighted_choice(
            config.WAREHOUSES, config.WAREHOUSE_WEIGHTS
        )
        warehouse_detail = config.WAREHOUSE_DETAILS[warehouse]

        # Simulate stock week by week
        current_stock = initial_stock

        for snapshot_date in snapshot_dates:
            # Get actual sales for this week (from order_items)
            units_sold = weekly_sales.get((sku, snapshot_date), 0)

            # Add some random noise to sales (simulate returns, adjustments)
            if units_sold > 0:
                units_sold = max(0, units_sold + random.randint(-1, 1))
            else:
                # Small chance of a sale not captured in order_items
                units_sold = random.choices([0, 1, 2], weights=[0.85, 0.10, 0.05], k=1)[0]

            # Calculate stock after sales
            current_stock = max(0, current_stock - units_sold)

            # Check for restock
            units_received = 0
            threshold = int(initial_stock * config.RESTOCK_THRESHOLD_PCT)
            if current_stock <= threshold and random.random() < 0.7:
                # Restock
                restock_amount = int(
                    initial_stock * random.uniform(
                        config.RESTOCK_MULTIPLIER_MIN,
                        config.RESTOCK_MULTIPLIER_MAX
                    )
                )
                units_received = restock_amount
                current_stock += restock_amount

            is_out_of_stock = current_stock == 0

            snapshots.append({
                'snapshot_date': snapshot_date,
                'sku': sku,
                'stock_quantity': current_stock,
                'is_out_of_stock': is_out_of_stock,
                'units_sold_last_7_days': units_sold,
                'units_received_last_7_days': units_received,
                'warehouse_location': warehouse,
                'warehouse_name': warehouse_detail['name'],
                'warehouse_zipcode': warehouse_detail['zipcode'],
            })

    df = pd.DataFrame(snapshots)
    df['snapshot_date'] = pd.to_datetime(df['snapshot_date'])

    oos_pct = df['is_out_of_stock'].mean() * 100

    print(f"  Generated {len(df)} inventory snapshots")
    print(f"  - Unique SKUs: {df['sku'].nunique()}")
    print(f"  - Date range: {df['snapshot_date'].min().date()} to {df['snapshot_date'].max().date()}")
    print(f"  - Out-of-stock snapshots: {df['is_out_of_stock'].sum()} ({oos_pct:.1f}%)")
    print(f"  - Warehouse distribution: {df['warehouse_location'].value_counts().to_dict()}")
    print(f"  - Avg stock level: {df['stock_quantity'].mean():.0f}")

    return df
