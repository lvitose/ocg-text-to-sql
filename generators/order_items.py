"""
Order items generator for g_order_items table.

This is the most complex generator - creates all line items:
- Product line items (with returns)
- Voucher line items (explicit + implicit)
- Additional fee line items
- Shipping line items

Maintains referential integrity with products and customers.
"""

import random
import numpy as np
from datetime import timedelta, datetime
import pandas as pd

from . import config
from . import utils

# Global line item accumulator
_all_line_items = []


def assign_customers_to_orders(customers_df, num_orders):
    """
    Assign customers to orders based on their segments.

    - Loyal customers get 10-25 orders
    - One-time buyers get exactly 1 order
    - Occasional buyers get 2-9 orders

    Args:
        customers_df: DataFrame of customers with segment flags
        num_orders: Target number of orders to generate

    Returns:
        List of tuples (customer_id, customer_row, num_orders_for_customer)
    """
    assignments = []

    loyal_customers = customers_df[customers_df['_is_loyal']].copy()
    one_time_customers = customers_df[customers_df['_is_one_time']].copy()
    occasional_customers = customers_df[~(customers_df['_is_loyal'] | customers_df['_is_one_time'])].copy()

    # Loyal customers: 10-25 orders each
    for _, customer in loyal_customers.iterrows():
        num_customer_orders = random.randint(10, 25)
        assignments.append((customer['customer_id'], customer, num_customer_orders))

    # One-time customers: exactly 1 order
    for _, customer in one_time_customers.iterrows():
        assignments.append((customer['customer_id'], customer, 1))

    # Occasional customers: 2-9 orders
    for _, customer in occasional_customers.iterrows():
        num_customer_orders = random.randint(2, 9)
        assignments.append((customer['customer_id'], customer, num_customer_orders))

    # Calculate total orders from assignments
    total_assigned_orders = sum(a[2] for a in assignments)

    print(f"  Assigned orders: {total_assigned_orders} (target: {num_orders})")

    # Adjust if needed by adding/removing from occasional customers
    if total_assigned_orders < num_orders:
        # Add more orders to random occasional customers
        deficit = num_orders - total_assigned_orders
        for _ in range(deficit):
            if len(occasional_customers) > 0:
                customer = occasional_customers.sample(1).iloc[0]
                assignments.append((customer['customer_id'], customer, 1))
    elif total_assigned_orders > num_orders:
        # Remove some orders from occasional customers (those with >2 orders)
        surplus = total_assigned_orders - num_orders
        # Filter assignments with >2 orders
        reducible = [i for i, a in enumerate(assignments) if a[2] > 2 and not a[1]['_is_loyal']]
        for _ in range(min(surplus, len(reducible))):
            if reducible:
                idx = random.choice(reducible)
                customer_id, customer, num = assignments[idx]
                assignments[idx] = (customer_id, customer, num - 1)

    return assignments


def generate_product_line_items(order_id, order_date, order_datetime, customer, products_df):
    """
    Generate product line items for an order.

    Args:
        order_id: Order ID
        order_date: Order date
        order_datetime: Order datetime
        customer: Customer row (Series)
        products_df: Products DataFrame

    Returns:
        List of product line item dicts
    """
    items = []

    # Number of products (Poisson λ=2.5, but clipped to 1-6)
    num_products = max(1, min(6, int(np.random.poisson(config.AVG_PRODUCTS_PER_ORDER))))

    # Sample products
    selected_products = products_df.sample(n=num_products)

    for _, product in selected_products.iterrows():
        # Quantity (weighted toward 1-2)
        quantity = random.choices(
            list(range(config.QUANTITY_MIN, config.QUANTITY_MAX + 1)),
            weights=config.QUANTITY_WEIGHTS,
            k=1
        )[0]

        # Pricing
        unit_sales_price = round(product['current_price'] * random.uniform(0.95, 1.05), 2)
        unit_list_price = round(unit_sales_price * 1.05, 2)  # 5% typical markup

        total_sales_price = round(unit_sales_price * quantity, 2)
        total_list_price = round(unit_list_price * quantity, 2)

        # Discount value
        unit_discount_value = round(unit_list_price - unit_sales_price, 2)

        # Revenue (gross and net)
        revenue_gross = total_sales_price
        revenue_net = utils.calculate_net_from_gross(revenue_gross)

        # Margin (30-50% of revenue)
        margin_rate = random.uniform(config.MARGIN_RATE_MIN, config.MARGIN_RATE_MAX)
        margin_gross = round(revenue_gross * margin_rate, 2)
        margin_net = utils.calculate_net_from_gross(margin_gross)

        items.append({
            'order_id': order_id,
            'order_date': order_date,
            'order_datetime': order_datetime,
            'original_date': order_date,  # Regular orders use order_date
            'persona_id': customer['primary_persona_id'],
            'customer_id': customer['customer_id'],
            'item_type': 'product',
            'item_id': product['product_id'],
            'item_description': f"Product - {product['title']}",
            'product_sku': product['sku'],
            'product_unit_sales_price_gross': unit_sales_price,
            'product_unit_list_price_gross': unit_list_price,
            'product_total_list_price_gross': total_list_price,
            'product_unit_discount_value': unit_discount_value,
            'product_quantity': quantity,
            'is_return': False,
            'revenue_gross': revenue_gross,
            'revenue_net': revenue_net,
            'margin_gross': margin_gross,
            'margin_net': margin_net,
            'voucher_source': None,
            'order_sys_cd': utils.weighted_choice(config.ORDER_SYS_CDS, config.ORDER_SYS_CD_WEIGHTS),
            'data_source_system': utils.weighted_choice(config.DATA_SOURCE_SYSTEMS, config.DATA_SOURCE_WEIGHTS),
            'string_attributes': None,
            'creation_tm': order_datetime + timedelta(seconds=random.randint(1, 300)),
            '_is_original': True  # Mark as original (for return generation)
        })

    return items


def generate_return_line_items(product_items, customer, order_date):
    """
    Generate return line items for high returner customers.

    Args:
        product_items: List of original product line items
        customer: Customer row
        order_date: Original order date

    Returns:
        List of return line item dicts
    """
    returns = []

    if not customer['_is_high_returner']:
        # Normal customers: 10% return rate
        return_rate = config.RETURN_RATE_NORMAL
    else:
        # High returners: 65% return rate
        return_rate = config.RETURN_RATE_HIGH

    # Determine which products to return
    for item in product_items:
        if random.random() < return_rate:
            # Return this product
            return_date = order_date + timedelta(days=random.randint(
                config.RETURN_DELAY_MIN,
                config.RETURN_DELAY_MAX
            ))

            # Create return line item (negative quantity)
            returns.append({
                **item,  # Copy all fields
                'original_date': return_date,
                'product_quantity': -item['product_quantity'],
                'revenue_gross': -item['revenue_gross'],
                'revenue_net': -item['revenue_net'],
                'margin_gross': -item['margin_gross'],
                'margin_net': -item['margin_net'],
                'product_total_list_price_gross': -item['product_total_list_price_gross'],
                'is_return': True,
                'creation_tm': datetime.combine(return_date, datetime.min.time()) + timedelta(hours=random.randint(8, 18)),
                '_is_original': False
            })

    return returns


def generate_voucher_line_items(order_id, order_date, order_datetime, customer, products_revenue):
    """
    Generate voucher line items (explicit or implicit).

    Args:
        order_id: Order ID
        order_date: Order date
        order_datetime: Order datetime
        customer: Customer row
        products_revenue: Total revenue from products (for % calculation)

    Returns:
        List of voucher line item dicts
    """
    items = []

    # 40% of orders get vouchers
    if random.random() > config.VOUCHER_USAGE_PCT:
        return items

    # Decide explicit or implicit (60% explicit, 40% implicit)
    is_explicit = random.random() < 0.6

    voucher_amount = round(random.uniform(config.VOUCHER_AMOUNT_MIN, config.VOUCHER_AMOUNT_MAX), 2)
    revenue_gross = -voucher_amount  # Negative for discount
    revenue_net = utils.calculate_net_from_gross(revenue_gross)

    voucher_id = utils.generate_uuid_short(config.VOUCHER_PREFIX)

    items.append({
        'order_id': order_id,
        'order_date': order_date,
        'order_datetime': order_datetime,
        'original_date': order_date,
        'persona_id': customer['primary_persona_id'],
        'customer_id': customer['customer_id'],
        'item_type': 'voucher',
        'item_id': voucher_id,
        'item_description': 'Discount Voucher' if is_explicit else 'Implicit Discount',
        'product_sku': None,
        'product_unit_sales_price_gross': None,
        'product_unit_list_price_gross': None,
        'product_total_list_price_gross': None,
        'product_unit_discount_value': None,
        'product_quantity': None,
        'is_return': False,
        'revenue_gross': revenue_gross,
        'revenue_net': revenue_net,
        'margin_gross': revenue_gross,  # Vouchers count as margin impact
        'margin_net': revenue_net,
        'voucher_source': 'explicit' if is_explicit else 'implicit',
        'order_sys_cd': utils.weighted_choice(config.ORDER_SYS_CDS, config.ORDER_SYS_CD_WEIGHTS),
        'data_source_system': utils.weighted_choice(config.DATA_SOURCE_SYSTEMS, config.DATA_SOURCE_WEIGHTS),
        'string_attributes': None,
        'creation_tm': order_datetime + timedelta(seconds=random.randint(1, 60)),
        '_is_original': True
    })

    return items


def generate_shipping_line_item(order_id, order_date, order_datetime, customer):
    """
    Generate shipping line item.

    Args:
        order_id: Order ID
        order_date: Order date
        order_datetime: Order datetime
        customer: Customer row

    Returns:
        Dict for shipping line item
    """
    shipping_cost = round(random.uniform(config.SHIPPING_COST_MIN, config.SHIPPING_COST_MAX), 2)
    shipping_margin = round(random.uniform(config.SHIPPING_MARGIN_MIN, config.SHIPPING_MARGIN_MAX), 2)

    revenue_gross = shipping_cost
    revenue_net = utils.calculate_net_from_gross(revenue_gross)
    margin_gross = shipping_margin
    margin_net = utils.calculate_net_from_gross(margin_gross)

    shipping_method = utils.weighted_choice(config.SHIPPING_METHODS, config.SHIPPING_METHOD_WEIGHTS)

    return {
        'order_id': order_id,
        'order_date': order_date,
        'order_datetime': order_datetime,
        'original_date': order_date,
        'persona_id': customer['primary_persona_id'],
        'customer_id': customer['customer_id'],
        'item_type': 'shipping_cost',
        'item_id': order_id,  # Shipping uses order_id as item_id
        'item_description': config.SHIPPING_DESCRIPTIONS[shipping_method],
        'product_sku': None,
        'product_unit_sales_price_gross': None,
        'product_unit_list_price_gross': None,
        'product_total_list_price_gross': None,
        'product_unit_discount_value': None,
        'product_quantity': None,
        'is_return': False,
        'revenue_gross': revenue_gross,
        'revenue_net': revenue_net,
        'margin_gross': margin_gross,
        'margin_net': margin_net,
        'voucher_source': None,
        'order_sys_cd': utils.weighted_choice(config.ORDER_SYS_CDS, config.ORDER_SYS_CD_WEIGHTS),
        'data_source_system': utils.weighted_choice(config.DATA_SOURCE_SYSTEMS, config.DATA_SOURCE_WEIGHTS),
        'string_attributes': None,
        'creation_tm': order_datetime + timedelta(seconds=random.randint(1, 60)),
        '_is_original': True
    }


def generate_order_items(products_df, customers_df, num_orders: int = config.NUM_ORDERS) -> pd.DataFrame:
    """
    Generate all order line items.

    Args:
        products_df: Products DataFrame
        customers_df: Customers DataFrame
        num_orders: Target number of orders

    Returns:
        DataFrame with all line items
    """
    print(f"Generating {num_orders} orders with line items...")

    # Assign customers to orders
    customer_assignments = assign_customers_to_orders(customers_df, num_orders)

    all_items = []
    order_count = 0

    for customer_id, customer, num_customer_orders in customer_assignments:
        for _ in range(num_customer_orders):
            order_count += 1

            # Generate order ID and date
            order_date = utils.random_date(config.START_DATE, config.END_DATE)
            order_datetime = utils.random_datetime(order_date)
            order_id = utils.create_order_id(order_date, order_count)

            # Generate product line items
            product_items = generate_product_line_items(order_id, order_date, order_datetime, customer, products_df)

            # Calculate products revenue for voucher calculation
            products_revenue = sum(item['revenue_gross'] for item in product_items)

            # Generate vouchers
            voucher_items = generate_voucher_line_items(order_id, order_date, order_datetime, customer, products_revenue)

            # Generate shipping
            shipping_item = generate_shipping_line_item(order_id, order_date, order_datetime, customer)

            # Combine all items for this order
            order_items = product_items + voucher_items + [shipping_item]

            # Generate returns
            return_items = generate_return_line_items(product_items, customer, order_date)

            # Add all items
            all_items.extend(order_items)
            all_items.extend(return_items)

    # Convert to DataFrame
    df = pd.DataFrame(all_items)

    # Assign line_item_number and line_item_id
    df = df.sort_values(['order_id', 'item_type', 'is_return', 'item_id'])

    # Priority order: shipping → vouchers → fees → products
    type_priority = {'shipping_cost': 1, 'voucher': 2, 'additional_fee': 3, 'product': 4}
    df['_type_priority'] = df['item_type'].map(type_priority)
    df = df.sort_values(['order_id', '_type_priority', 'is_return', 'creation_tm'])

    # Assign line_item_number (sequential within order)
    df['line_item_number'] = df.groupby('order_id').cumcount() + 1

    # Assign line_item_id (type-specific sequence within each order).
    # Note: previously this used `df.groupby('order_id', group_keys=False).apply(...)`,
    # but pandas 3.0 changed `include_groups` to default False so `order_id`
    # was being dropped from each group's apply input. Vectorized form below
    # avoids the deprecation entirely and works on any pandas version.
    df['_seq'] = df.groupby(['order_id', 'item_type']).cumcount() + 1
    df['line_item_id'] = df.apply(
        lambda row: utils.create_line_item_id(row['_seq'], row['item_type'], row['is_return']),
        axis=1
    )

    # Convert order_date to datetime if needed
    df['order_date'] = pd.to_datetime(df['order_date'])

    # Extract order_year and order_month
    df['order_year'] = df['order_date'].dt.strftime('%Y')
    df['order_month'] = df['order_date'].dt.strftime('%m')

    # Clean up temporary columns
    df = df.drop(columns=['_is_original', '_type_priority', '_seq'])

    print(f"✓ Generated {order_count} orders with {len(df)} line items")
    print(f"  - Products: {len(df[df['item_type']=='product'])}")
    print(f"  - Returns: {len(df[df['is_return']==True])}")
    print(f"  - Vouchers: {len(df[df['item_type']=='voucher'])}")
    print(f"  - Shipping: {len(df[df['item_type']=='shipping_cost'])}")

    return df
