"""
Order properties generator for g_order_properties table.

Generates one row per order with order-level attributes:
- Store location
- Payment method
- Shipping method
- Language
- Currency
- Order system code
- Shipping description
"""

import random
import pandas as pd

from . import config
from . import utils


def generate_order_properties(orders_df: pd.DataFrame) -> pd.DataFrame:
    """
    Generate order properties for each order.

    Args:
        orders_df: Orders DataFrame

    Returns:
        DataFrame with order properties (one row per order)
    """
    print(f"Generating order properties for {len(orders_df)} orders...")

    properties = []

    for _, order in orders_df.iterrows():
        # Store (85% online, 10% store_zurich, 5% store_bern)
        store = utils.weighted_choice(config.STORES, config.STORE_WEIGHTS)

        # Payment method (weighted distribution)
        payment_method = utils.weighted_choice(config.PAYMENT_METHODS, config.PAYMENT_METHOD_WEIGHTS)

        # Shipping method (weighted distribution)
        shipping_method = utils.weighted_choice(config.SHIPPING_METHODS, config.SHIPPING_METHOD_WEIGHTS)

        # Language (based on customer country - approximate)
        # For simplicity, we'll use weighted distribution
        language = utils.weighted_choice(config.LANGUAGES, config.LANGUAGE_WEIGHTS)

        # Currency (based on customer country - approximate)
        currency_code = utils.weighted_choice(config.CURRENCY_CODES, config.CURRENCY_WEIGHTS)

        # Order system code (should match what's in order_items, but we'll generate independently)
        order_sys_cd = utils.weighted_choice(config.ORDER_SYS_CDS, config.ORDER_SYS_CD_WEIGHTS)

        # Shipping description (based on shipping method)
        shipping_description = config.SHIPPING_DESCRIPTIONS[shipping_method]

        properties.append({
            'order_id': order['order_id'],
            'order_date': order['order_date'],
            'store': store,
            'payment_method': payment_method,
            'shipping_method': shipping_method,
            'language': language,
            'currency_code': currency_code,
            'order_sys_cd': order_sys_cd,
            'shipping_description': shipping_description,
        })

    df = pd.DataFrame(properties)

    print(f"✓ Generated {len(df)} order property rows")
    print(f"  - Stores: {df['store'].value_counts().to_dict()}")
    print(f"  - Payment methods: {df['payment_method'].value_counts().to_dict()}")
    print(f"  - Shipping methods: {df['shipping_method'].value_counts().to_dict()}")

    return df
