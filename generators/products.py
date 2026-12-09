"""
Product catalog generator for g_products table.

Generates realistic product data with:
- Categories (top -> medium -> sub)
- Brands
- Pricing
- Stock levels
- Colors
- Performance metrics (calculated after orders are generated)
"""

import random
import pandas as pd
from faker import Faker

from . import config
from . import utils

fake = Faker()


def generate_product_title(category_info):
    """
    Generate a realistic product title based on category.

    Args:
        category_info: Dict with 'top', 'medium', 'sub' category names

    Returns:
        Product title string
    """
    top = category_info['top']
    sub = category_info['sub']

    # Category-specific title templates
    if top == 'Electronics':
        adjectives = ['Pro', 'Plus', 'Max', 'Ultra', 'Premium', 'Smart', 'Advanced']
        return f"{random.choice(adjectives)} {sub.replace('Gaming ', '').replace('Android ', '')}"

    elif top == 'Clothing':
        styles = ['Classic', 'Modern', 'Vintage', 'Casual', 'Sport', 'Premium']
        return f"{random.choice(styles)} {sub}"

    elif top == 'Home & Garden':
        qualities = ['Deluxe', 'Essential', 'Premium', 'Comfort', 'Modern', 'Classic']
        return f"{random.choice(qualities)} {sub}"

    elif top == 'Sports & Outdoors':
        types = ['Professional', 'Sport', 'Training', 'Adventure', 'Performance']
        return f"{random.choice(types)} {sub}"

    elif top == 'Books & Media':
        return f"{sub} Collection"

    elif top == 'Health & Beauty':
        qualities = ['Natural', 'Professional', 'Premium', 'Organic', 'Advanced']
        return f"{random.choice(qualities)} {sub}"

    elif top == 'Toys & Games':
        adjectives = ['Fun', 'Creative', 'Educational', 'Premium', 'Deluxe']
        return f"{random.choice(adjectives)} {sub}"

    return sub


def select_category_path():
    """
    Randomly select a full category path (top -> medium -> sub).

    Returns:
        Dict with 'top', 'medium', 'sub' category names
    """
    # Pick top category
    top_cat = random.choice(config.CATEGORIES['top'])

    # Pick medium category within top
    medium_options = config.CATEGORIES['medium'][top_cat]
    medium_cat = random.choice(medium_options)

    # Pick sub category within medium
    if medium_cat in config.CATEGORIES['sub']:
        sub_options = config.CATEGORIES['sub'][medium_cat]
        sub_cat = random.choice(sub_options)
    else:
        # Fallback if sub categories not defined
        sub_cat = medium_cat

    return {
        'top': top_cat,
        'medium': medium_cat,
        'sub': sub_cat
    }


def generate_products(num_products: int = config.NUM_PRODUCTS) -> pd.DataFrame:
    """
    Generate product catalog DataFrame.

    Args:
        num_products: Number of products to generate

    Returns:
        DataFrame with product data (performance metrics initially NULL)
    """
    print(f"Generating {num_products} products...")

    # Pre-generate category ID mappings
    top_cats, med_cats, sub_cats = utils.generate_category_ids()

    products = []

    # Pre-generate shared group_ids for product variants
    # 30% of products will share group_ids (variants of same product)
    num_shared_groups = int(num_products * 0.15)  # ~90 groups shared by ~180 products
    shared_group_ids = [utils.generate_uuid_short(config.GROUP_ID_PREFIX) for _ in range(num_shared_groups)]

    for i in range(num_products):
        # Select category path
        cat_path = select_category_path()
        top_cat = cat_path['top']
        med_cat = cat_path['medium']
        sub_cat = cat_path['sub']

        # Generate IDs
        sku = utils.generate_uuid_short(config.SKU_PREFIX, length=12)
        product_id = utils.generate_uuid_short(config.PRODUCT_ID_PREFIX, length=10)

        # All products get a group_id
        # 30% share a group_id with other products (variants)
        # 70% get their own unique group_id (standalone product)
        if random.random() < 0.3:
            group_id = random.choice(shared_group_ids)
        else:
            group_id = utils.generate_uuid_short(config.GROUP_ID_PREFIX)

        # Generate title and brand
        title = generate_product_title(cat_path)
        brand = random.choice(config.BRANDS[top_cat])

        # Stock level (weighted distribution)
        stock_ranges = config.STOCK_DISTRIBUTION
        range_choice = random.choices(
            stock_ranges,
            weights=[r[2] for r in stock_ranges],
            k=1
        )[0]
        stock = random.randint(range_choice[0], range_choice[1])

        # Pricing
        price_min, price_max = config.PRICE_RANGES[top_cat]
        current_price = round(random.uniform(price_min, price_max), 2)

        # 10% of products have discount price
        if random.random() < config.DISCOUNT_PRODUCT_PCT:
            discount_pct = random.uniform(config.DISCOUNT_PCT_MIN, config.DISCOUNT_PCT_MAX)
            current_discount_price = round(current_price * (1 - discount_pct), 2)
        else:
            current_discount_price = None

        # Product link
        link = f"/product/{sku}"

        # 90% active, 10% inactive
        is_active = 1 if random.random() < 0.9 else 0

        # 60% have color, 40% NULL
        color = random.choice(config.COLORS) if random.random() < 0.6 else None

        # Category IDs and labels
        top_cat_id = top_cats[top_cat]
        med_cat_id = med_cats[med_cat]
        sub_cat_id = sub_cats[sub_cat]

        products.append({
            # Identifiers
            'sku': sku,
            'product_id': product_id,
            'group_id': group_id,

            # Attributes
            'title': title,
            'brand': brand,
            'stock': stock,
            'current_price': current_price,
            'current_discount_price': current_discount_price,
            'link': link,
            'is_active': is_active,
            'color': color,

            # Categories
            'top_category_id': top_cat_id,
            'medium_category_id': med_cat_id,
            'sub_category_id': sub_cat_id,
            'top_category_label': top_cat,
            'medium_category_label': med_cat,
            'sub_category_label': sub_cat,

            # Performance metrics - initially NULL (calculated later)
            'total_orders_count': None,
            'total_quantity_ordered': None,
            'total_quantity_returned': None,
            'return_rate': None,
            'first_order_date': None,
            'last_order_date': None,
            'days_since_last_order': None,
            'total_revenue_gross': None,
            'total_revenue_net': None,
            'total_margin_gross': None,
            'total_margin_net': None,
            'margin_rate': None,
            'unique_customers_count': None,
            'avg_quantity_per_order': None,
            'is_active_last_30_days': None,
            'is_active_last_90_days': None,
            'is_active_last_365_days': None,
            'avg_order_price': None,
            'min_order_price': None,
            'max_order_price': None,
        })

    df = pd.DataFrame(products)
    print(f"✓ Generated {len(df)} products")
    return df
