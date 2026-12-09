"""
Product properties generator for product_property_optimized table.

Generates key-value properties for each product:
- size: Category-specific sizes (S/M/L for clothing, shoe sizes, Standard/Compact/Large for electronics)
- material: Category-specific materials (Cotton, Aluminum, Wood, etc.)
- weight: Category-specific weights in grams

Each product gets 3 rows (one per property), resulting in ~1,800 rows for 600 products.
"""

import random
import pandas as pd
from datetime import datetime, timedelta

from . import config
from . import utils


def select_size_for_product(product_row):
    """
    Select appropriate size based on product category and title.

    Args:
        product_row: Product row from products DataFrame

    Returns:
        String size value
    """
    top_category = product_row['top_category_label']
    title = product_row['title'].lower()

    # Special handling for shoes/boots in Clothing category
    if top_category == 'Clothing' and any(keyword in title for keyword in ['shoe', 'boot', 'sandal', 'sneaker']):
        return random.choice(config.SHOE_SIZES)

    # Regular category-based sizes
    sizes = config.SIZE_OPTIONS.get(top_category, ['Standard', 'Medium', 'Large'])
    return random.choice(sizes)


def select_material_for_product(product_row):
    """
    Select appropriate material based on product category.

    Args:
        product_row: Product row from products DataFrame

    Returns:
        String material value
    """
    top_category = product_row['top_category_label']
    materials = config.MATERIAL_OPTIONS.get(top_category, ['Mixed', 'Composite', 'Standard'])
    return random.choice(materials)


def select_weight_for_product(product_row):
    """
    Select appropriate weight based on product category.

    Args:
        product_row: Product row from products DataFrame

    Returns:
        String weight value (e.g., "500g", "1.2kg")
    """
    top_category = product_row['top_category_label']
    weight_ranges = config.WEIGHT_RANGES.get(top_category, [(100, 1000)])

    # Pick a random range and generate weight within it
    min_weight, max_weight = random.choice(weight_ranges)
    weight_grams = random.randint(min_weight, max_weight)

    # Format: use kg if >= 1000g
    if weight_grams >= 1000:
        weight_kg = weight_grams / 1000.0
        return f"{weight_kg:.1f}kg"
    else:
        return f"{weight_grams}g"


def generate_product_properties(products_df: pd.DataFrame) -> pd.DataFrame:
    """
    Generate product properties in key-value format.

    For each product, creates 3 rows:
    - property_name='size'
    - property_name='material'
    - property_name='weight'

    Args:
        products_df: Products DataFrame

    Returns:
        DataFrame with product properties (3 rows per product)
    """
    print(f"Generating product properties for {len(products_df)} products...")

    properties = []
    base_timestamp = datetime.now()

    for idx, product in products_df.iterrows():
        # Generate timestamp (slight variation per product)
        property_ts = base_timestamp - timedelta(days=random.randint(0, 365))
        creation_tm = property_ts

        # Property 1: Size
        size_value = select_size_for_product(product)
        properties.append({
            'product_id': product['product_id'],
            'property_name': 'size',
            'property_value': size_value,
            'property_ts': property_ts,
            'creation_tm': creation_tm,
            'client_id': config.PROPERTY_CLIENT_ID,
            'src_sys_id': config.PROPERTY_SRC_SYS_ID,
            'group_id': product['group_id'] if pd.notna(product['group_id']) else '',
            'pg_products': 1  # Simplified - would need group aggregation for accurate count
        })

        # Property 2: Material
        material_value = select_material_for_product(product)
        properties.append({
            'product_id': product['product_id'],
            'property_name': 'material',
            'property_value': material_value,
            'property_ts': property_ts,
            'creation_tm': creation_tm,
            'client_id': config.PROPERTY_CLIENT_ID,
            'src_sys_id': config.PROPERTY_SRC_SYS_ID,
            'group_id': product['group_id'] if pd.notna(product['group_id']) else '',
            'pg_products': 1
        })

        # Property 3: Weight
        weight_value = select_weight_for_product(product)
        properties.append({
            'product_id': product['product_id'],
            'property_name': 'weight',
            'property_value': weight_value,
            'property_ts': property_ts,
            'creation_tm': creation_tm,
            'client_id': config.PROPERTY_CLIENT_ID,
            'src_sys_id': config.PROPERTY_SRC_SYS_ID,
            'group_id': product['group_id'] if pd.notna(product['group_id']) else '',
            'pg_products': 1
        })

    df = pd.DataFrame(properties)

    # Summary statistics
    print(f"✓ Generated {len(df)} property rows ({len(df)//len(products_df)} properties per product)")
    print(f"  - Size values: {df[df['property_name']=='size']['property_value'].nunique()} unique")
    print(f"  - Material values: {df[df['property_name']=='material']['property_value'].nunique()} unique")
    print(f"  - Weight values: {df[df['property_name']=='weight']['property_value'].nunique()} unique")

    # Show sample size distribution
    size_counts = df[df['property_name']=='size']['property_value'].value_counts().head(5)
    print(f"  - Top sizes: {size_counts.to_dict()}")

    return df
