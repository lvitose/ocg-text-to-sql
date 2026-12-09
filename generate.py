#!/usr/bin/env python3
"""
Main orchestrator for generating gold layer mock data.

This script:
1. Generates products (g_products)
2. Generates customers (g_customer_analytics)
3. Generates order items (g_order_items)
4. Aggregates orders from order items (g_orders)
5. Generates order properties (g_order_properties)
6. Calculates product performance metrics
7. Calculates customer lifetime metrics
8. Exports all 5 tables to CSV files

Usage:
    python3 tools/generate_gold_mock_data.py [--products N] [--customers N] [--orders N]

Options:
    --products N    Number of products to generate (default: 600)
    --customers N   Number of customers to generate (default: 600)
    --orders N      Number of orders to generate (default: 2200)
    --output DIR    Output directory for CSV files (default: output)
"""

import sys
import os
import argparse
import csv
import random
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from generators import config
from generators import products
from generators import product_properties
from generators import customers
from generators import order_items
from generators import orders
from generators import order_properties
from generators import metrics
from generators import google_events
from generators import reviews
from generators import inventory
from generators import suppliers
from generators import purchase_orders
from generators import shipping


def export_to_csv(df, filename, output_dir='output'):
    """
    Export DataFrame to CSV with proper formatting for BigQuery.

    Args:
        df: DataFrame to export
        filename: Output filename (e.g., 'g_products.csv')
        output_dir: Output directory path
    """
    # Create output directory if needed
    os.makedirs(output_dir, exist_ok=True)

    filepath = os.path.join(output_dir, filename)

    # Export with proper CSV formatting
    df.to_csv(
        filepath,
        index=False,
        quoting=csv.QUOTE_NONNUMERIC,  # Quote strings but not numbers
        date_format='%Y-%m-%d',
        na_rep='',  # NULL values as empty strings
    )

    print(f"  → Exported to: {filepath}")
    print(f"     Rows: {len(df)}, Columns: {len(df.columns)}")

    return filepath


def main():
    """Main orchestrator function."""

    # Parse command-line arguments
    parser = argparse.ArgumentParser(description='Generate gold layer mock data')
    parser.add_argument('--products', type=int, default=config.NUM_PRODUCTS,
                        help=f'Number of products (default: {config.NUM_PRODUCTS})')
    parser.add_argument('--customers', type=int, default=config.NUM_CUSTOMERS,
                        help=f'Number of customers (default: {config.NUM_CUSTOMERS})')
    parser.add_argument('--orders', type=int, default=config.NUM_ORDERS,
                        help=f'Number of orders (default: {config.NUM_ORDERS})')
    parser.add_argument('--output', type=str, default='output',
                        help='Output directory (default: output)')

    args = parser.parse_args()

    # Set global random seed for reproducibility
    random.seed(42)
    import numpy as np
    np.random.seed(42)

    print("=" * 80)
    print("GOLD LAYER MOCK DATA GENERATION")
    print("=" * 80)
    print(f"Configuration:")
    print(f"  Products: {args.products}")
    print(f"  Customers: {args.customers}")
    print(f"  Orders: {args.orders}")
    print(f"  Date Range: {config.START_DATE} to {config.END_DATE}")
    print(f"  Output: {args.output}/")
    print()

    start_time = datetime.now()

    # ========================================================================
    # Phase 1: Generate Products
    # ========================================================================

    print("=" * 80)
    print("PHASE 1: GENERATING PRODUCTS")
    print("=" * 80)
    products_df = products.generate_products(num_products=args.products)
    print()

    # ========================================================================
    # Phase 1.5: Generate Suppliers & Assign to Products
    # ========================================================================

    print("=" * 80)
    print("PHASE 1.5: GENERATING SUPPLIERS & ASSIGNING TO PRODUCTS")
    print("=" * 80)
    suppliers_df = suppliers.generate_suppliers()
    products_df = suppliers.assign_suppliers_to_products(products_df, suppliers_df)
    print()

    # ========================================================================
    # Phase 2: Generate Product Properties
    # ========================================================================

    print("=" * 80)
    print("PHASE 2: GENERATING PRODUCT PROPERTIES")
    print("=" * 80)
    product_properties_df = product_properties.generate_product_properties(products_df=products_df)
    print()

    # ========================================================================
    # Phase 3: Generate Customers
    # ========================================================================

    print("=" * 80)
    print("PHASE 3: GENERATING CUSTOMERS")
    print("=" * 80)
    customers_df = customers.generate_customers(num_customers=args.customers)
    print()

    # ========================================================================
    # Phase 4: Generate Order Items
    # ========================================================================

    print("=" * 80)
    print("PHASE 4: GENERATING ORDER ITEMS")
    print("=" * 80)
    order_items_df = order_items.generate_order_items(
        products_df=products_df,
        customers_df=customers_df,
        num_orders=args.orders
    )
    print()

    # ========================================================================
    # Phase 5: Aggregate Orders
    # ========================================================================

    print("=" * 80)
    print("PHASE 5: AGGREGATING ORDERS")
    print("=" * 80)
    orders_df = orders.aggregate_orders_from_items(order_items_df=order_items_df)
    print()

    # ========================================================================
    # Phase 6: Generate Order Properties
    # ========================================================================

    print("=" * 80)
    print("PHASE 6: GENERATING ORDER PROPERTIES")
    print("=" * 80)
    order_properties_df = order_properties.generate_order_properties(orders_df=orders_df)
    print()

    # ========================================================================
    # Phase 7: Calculate Product Metrics
    # ========================================================================

    print("=" * 80)
    print("PHASE 7: CALCULATING PRODUCT METRICS")
    print("=" * 80)
    products_df = metrics.calculate_product_metrics(
        products_df=products_df,
        order_items_df=order_items_df,
        orders_df=orders_df
    )
    print()

    # ========================================================================
    # Phase 8: Calculate Customer Metrics
    # ========================================================================

    print("=" * 80)
    print("PHASE 8: CALCULATING CUSTOMER METRICS")
    print("=" * 80)
    customers_df = metrics.calculate_customer_metrics(
        customers_df=customers_df,
        orders_df=orders_df,
        order_items_df=order_items_df
    )
    print()

    # ========================================================================
    # Phase 8.5: Generate Google Analytics Events
    # ========================================================================

    print("=" * 80)
    print("PHASE 8.5: GENERATING GOOGLE ANALYTICS EVENTS")
    print("=" * 80)
    google_events_df = google_events.generate_google_events(
        customers_df=customers_df,
        products_df=products_df,
        order_items_df=order_items_df
    )
    print()

    # ========================================================================
    # Phase 8.6: Generate Product Reviews
    # ========================================================================

    print("=" * 80)
    print("PHASE 8.6: GENERATING PRODUCT REVIEWS")
    print("=" * 80)
    reviews_df = reviews.generate_reviews(
        products_df=products_df,
        customers_df=customers_df,
        order_items_df=order_items_df
    )
    print()

    # ========================================================================
    # Phase 8.7: Generate Inventory Snapshots
    # ========================================================================

    print("=" * 80)
    print("PHASE 8.7: GENERATING INVENTORY SNAPSHOTS")
    print("=" * 80)
    inventory_df = inventory.generate_inventory(
        products_df=products_df,
        order_items_df=order_items_df
    )
    print()

    # ========================================================================
    # Phase 8.8: Generate Purchase Orders
    # ========================================================================

    print("=" * 80)
    print("PHASE 8.8: GENERATING SUPPLIER PURCHASE ORDERS")
    print("=" * 80)
    purchase_orders_df, purchase_order_items_df = purchase_orders.generate_purchase_orders(
        suppliers_df=suppliers_df,
        products_df=products_df
    )
    print()

    # ========================================================================
    # Phase 8.9: Generate Shipments & Events
    # ========================================================================

    print("=" * 80)
    print("PHASE 8.9: GENERATING SHIPMENTS & SHIPMENT EVENTS")
    print("=" * 80)
    shipments_df, shipment_events_df = shipping.generate_shipping(
        orders_df=orders_df,
        order_properties_df=order_properties_df,
        customers_df=customers_df
    )
    print()

    # ========================================================================
    # Phase 9: Remove Internal Columns
    # ========================================================================

    print("=" * 80)
    print("PHASE 9: CLEANING UP")
    print("=" * 80)

    # Remove internal columns from customers (segment flags)
    internal_cols = ['_is_high_returner', '_is_loyal', '_is_one_time']
    customers_df = customers_df.drop(columns=internal_cols, errors='ignore')
    print("  ✓ Removed internal segment flags from customers")
    print()

    # ========================================================================
    # Phase 10: Export to CSV
    # ========================================================================

    print("=" * 80)
    print("PHASE 10: EXPORTING TO CSV")
    print("=" * 80)

    export_to_csv(products_df, 'g_products.csv', args.output)
    export_to_csv(product_properties_df, 'product_property_optimized.csv', args.output)
    export_to_csv(customers_df, 'g_customer_analytics.csv', args.output)
    export_to_csv(order_items_df, 'g_order_items.csv', args.output)
    export_to_csv(orders_df, 'g_orders.csv', args.output)
    export_to_csv(order_properties_df, 'g_order_properties.csv', args.output)
    export_to_csv(google_events_df, 'silver_google_events_mock.csv', args.output)
    export_to_csv(reviews_df, 'product_reviews.csv', args.output)
    export_to_csv(inventory_df, 'inventory_snapshots.csv', args.output)
    export_to_csv(suppliers_df, 'suppliers.csv', args.output)
    export_to_csv(purchase_orders_df, 'supplier_purchase_orders.csv', args.output)
    export_to_csv(purchase_order_items_df, 'supplier_purchase_order_items.csv', args.output)
    export_to_csv(shipments_df, 'shipments.csv', args.output)
    export_to_csv(shipment_events_df, 'shipment_events.csv', args.output)
    print()

    # ========================================================================
    # Summary
    # ========================================================================

    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()

    print("=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print(f"Duration: {duration:.1f} seconds")
    print()
    print(f"Generated datasets:")
    print(f"  - g_products:                {len(products_df):>6,} rows")
    print(f"  - product_property_optimized: {len(product_properties_df):>6,} rows")
    print(f"  - g_customer_analytics:      {len(customers_df):>6,} rows")
    print(f"  - g_order_items:             {len(order_items_df):>6,} rows")
    print(f"  - g_orders:                  {len(orders_df):>6,} rows")
    print(f"  - g_order_properties:        {len(order_properties_df):>6,} rows")
    print(f"  - silver_google_events_mock: {len(google_events_df):>6,} rows")
    print(f"  - product_reviews:           {len(reviews_df):>6,} rows")
    print(f"  - inventory_snapshots:       {len(inventory_df):>6,} rows")
    print(f"  - suppliers:                 {len(suppliers_df):>6,} rows")
    print(f"  - supplier_purchase_orders:  {len(purchase_orders_df):>6,} rows")
    print(f"  - supplier_purchase_order_items: {len(purchase_order_items_df):>6,} rows")
    print(f"  - shipments:                 {len(shipments_df):>6,} rows")
    print(f"  - shipment_events:           {len(shipment_events_df):>6,} rows")
    print()
    print(f"Output directory: {args.output}/")
    print()
    print("Next steps:")
    print("  1. Review CSV files in output directory")
    print("  2. Load to BigQuery: bash tools/load_gold_mock_data.sh")
    print("  3. Validate: python3 tools/validate_gold_mock_data.py")
    print()


if __name__ == "__main__":
    main()
