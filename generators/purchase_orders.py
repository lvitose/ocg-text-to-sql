"""
Purchase orders generator for supplier_purchase_orders and supplier_purchase_order_items tables.

Generates purchase order records and associated line items:
- ~2000 purchase orders distributed across active/inactive suppliers
- ~6000 line items (Poisson lambda=3, clipped 1-8 per PO)
- Delivery dates, quantities received, and quality status based on PO status
"""

import random
from datetime import timedelta

import numpy as np
import pandas as pd

from . import config
from . import utils


def generate_purchase_orders(suppliers_df, products_df):
    """
    Generate supplier_purchase_orders and supplier_purchase_order_items DataFrames.

    Distributes POs proportionally across suppliers:
    - Active suppliers: ~90% of total POs
    - Inactive suppliers: ~10% of total POs (order dates before contract_end_date)

    Args:
        suppliers_df: Suppliers DataFrame (supplier_id, supplier_name, lead_time_days,
                      currency, is_active, primary_category, contract_end_date)
        products_df: Products DataFrame (sku, supplier_id, current_price, top_category_label)

    Returns:
        Tuple of (po_df, po_items_df) DataFrames
    """
    print(f"Generating {config.NUM_PURCHASE_ORDERS} purchase orders...")

    active_suppliers = suppliers_df[suppliers_df['is_active'] == True].copy()
    inactive_suppliers = suppliers_df[suppliers_df['is_active'] == False].copy()

    num_active_pos = int(config.NUM_PURCHASE_ORDERS * 0.90)
    num_inactive_pos = config.NUM_PURCHASE_ORDERS - num_active_pos

    # Build per-supplier PO counts via proportional distribution
    def _distribute_pos(supplier_subset, total_pos):
        """Distribute total_pos across suppliers roughly evenly with random variation."""
        n = len(supplier_subset)
        if n == 0:
            return {}
        base = total_pos // n
        remainder = total_pos - base * n
        counts = {sid: base for sid in supplier_subset['supplier_id']}
        # Distribute remainder randomly
        for sid in random.sample(list(counts.keys()), remainder):
            counts[sid] += 1
        return counts

    active_counts = _distribute_pos(active_suppliers, num_active_pos)
    inactive_counts = _distribute_pos(inactive_suppliers, num_inactive_pos)

    # Build a lookup: supplier_id -> supplier row
    supplier_lookup = suppliers_df.set_index('supplier_id').to_dict('index')

    # Build a lookup: supplier_id -> list of skus
    supplier_products = (
        products_df.groupby('supplier_id')['sku'].apply(list).to_dict()
    )
    all_skus = products_df['sku'].tolist()
    sku_price_lookup = products_df.set_index('sku')['current_price'].to_dict()

    po_rows = []
    po_item_rows = []

    def _make_po(supplier_id, supplier_row, order_date):
        """Create a single purchase order dict (without total_amount/num_items yet)."""
        date_str = order_date.strftime('%Y%m%d')
        uuid_part = utils.generate_uuid_short('', 8)
        po_id = f"{config.PURCHASE_ORDER_PREFIX}-{date_str}-{uuid_part}"

        lead_time = int(supplier_row.get('lead_time_days', 14))
        noise_days = random.randint(-2, 3)
        expected_delivery = order_date + timedelta(days=lead_time + noise_days)

        status = utils.weighted_choice(config.PO_STATUS_VALUES, config.PO_STATUS_WEIGHTS)

        if status in ('delivered', 'partially_delivered'):
            if random.random() < (1.0 - config.PO_LATE_DELIVERY_PCT):
                # On time or early
                delay = random.randint(-3, 2)
            else:
                # Late
                delay = random.randint(3, 10)
            actual_delivery = expected_delivery + timedelta(days=delay)
        else:
            actual_delivery = None

        currency = supplier_row.get('currency', 'USD')

        return {
            'purchase_order_id': po_id,
            'supplier_id': supplier_id,
            'order_date': order_date,
            'expected_delivery_date': expected_delivery,
            'actual_delivery_date': actual_delivery,
            'status': status,
            'currency': currency,
            'total_amount': 0.0,   # placeholder; updated after line items
            'num_items': 0,        # placeholder; updated after line items
        }

    def _make_line_items(po_id, status, supplier_id):
        """Create line item dicts for a single PO."""
        # Poisson sample for number of items, clipped 1-8
        num_items = int(np.clip(np.random.poisson(config.AVG_ITEMS_PER_PO), 1, 8))

        # Get product SKUs belonging to this supplier
        available_skus = supplier_products.get(supplier_id, [])
        if not available_skus:
            available_skus = all_skus  # fallback

        # Sample with replacement if catalog smaller than num_items
        if len(available_skus) >= num_items:
            chosen_skus = random.sample(available_skus, num_items)
        else:
            chosen_skus = random.choices(available_skus, k=num_items)

        items = []
        for line_num, sku in enumerate(chosen_skus, start=1):
            qty_ordered = random.randint(10, 200)
            retail_price = sku_price_lookup.get(sku, 10.0)
            cost_ratio = random.uniform(
                config.SUPPLIER_COST_RATIO_MIN, config.SUPPLIER_COST_RATIO_MAX
            )
            unit_cost = round(retail_price * cost_ratio, 2)
            total_cost = round(qty_ordered * unit_cost, 2)

            # Quantity received
            if status == 'delivered':
                if random.random() < 0.05:
                    # 5% defect: short shipment
                    qty_received = max(0, qty_ordered - random.randint(1, 5))
                else:
                    qty_received = qty_ordered
            elif status == 'partially_delivered':
                qty_received = int(qty_ordered * random.uniform(0.50, 0.90))
            else:
                # cancelled, pending, confirmed, in_transit
                qty_received = None

            # Quality status
            if qty_received is None:
                quality_status = 'pending'
            elif qty_received == qty_ordered:
                quality_status = utils.weighted_choice(
                    config.PO_QUALITY_VALUES, config.PO_QUALITY_WEIGHTS
                )
            else:
                quality_status = 'partial_reject'

            items.append({
                'purchase_order_id': po_id,
                'line_item_number': line_num,
                'sku': sku,
                'quantity_ordered': qty_ordered,
                'unit_cost': unit_cost,
                'total_cost': total_cost,
                'quantity_received': qty_received,
                'quality_status': quality_status,
            })

        return items

    # Generate POs for active suppliers
    for supplier_id, count in active_counts.items():
        supplier_row = supplier_lookup[supplier_id]
        for _ in range(count):
            order_date = utils.random_date(config.START_DATE, config.END_DATE)
            po = _make_po(supplier_id, supplier_row, order_date)
            items = _make_line_items(po['purchase_order_id'], po['status'], supplier_id)

            # Update total_amount and num_items on the PO
            po['total_amount'] = round(sum(it['total_cost'] for it in items), 2)
            po['num_items'] = len(items)

            po_rows.append(po)
            po_item_rows.extend(items)

    # Generate POs for inactive suppliers (order_date must be before contract_end_date)
    for supplier_id, count in inactive_counts.items():
        supplier_row = supplier_lookup[supplier_id]
        contract_end = supplier_row.get('contract_end_date')

        # Determine safe end date for inactive supplier
        if contract_end is not None:
            safe_end = contract_end
        else:
            safe_end = config.END_DATE

        # Ensure safe_end >= START_DATE
        if safe_end < config.START_DATE:
            safe_end = config.START_DATE

        for _ in range(count):
            order_date = utils.random_date(config.START_DATE, safe_end)
            po = _make_po(supplier_id, supplier_row, order_date)
            items = _make_line_items(po['purchase_order_id'], po['status'], supplier_id)

            po['total_amount'] = round(sum(it['total_cost'] for it in items), 2)
            po['num_items'] = len(items)

            po_rows.append(po)
            po_item_rows.extend(items)

    po_df = pd.DataFrame(po_rows)
    po_items_df = pd.DataFrame(po_item_rows)

    # Compute summary stats for the print statement
    status_dist = po_df['status'].value_counts().to_dict()
    avg_items = len(po_items_df) / len(po_df) if len(po_df) > 0 else 0.0
    avg_value = po_df['total_amount'].mean() if len(po_df) > 0 else 0.0

    print(f"  Generated {len(po_df)} purchase orders with {len(po_items_df)} line items")
    print(f"  - Status distribution: {status_dist}")
    print(f"  - Avg items per PO: {avg_items:.1f}")
    print(f"  - Avg PO value: {avg_value:.2f}")

    return po_df, po_items_df
