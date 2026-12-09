"""
Suppliers generator for suppliers table and product-supplier assignment.

Generates supplier records and assigns supplier_id to products:
- ~25 suppliers across 6 countries (CH, DE, CN, IT, SE, US)
- Suppliers are mapped to product categories
- Each product gets a supplier_id based on its top_category_label
"""

import random
from datetime import date

import pandas as pd
from faker import Faker

from . import config
from . import utils

_faker = Faker()

# Hardcoded mapping from supplier name to country, based on company suffix conventions
SUPPLIER_COUNTRY_MAP = {
    'TechSource GmbH': 'DE',
    'Dragon Electronics Ltd': 'CN',
    'SmartParts AG': 'CH',
    'CircuitFlow Inc': 'US',
    'Alpine Textiles AG': 'CH',
    'Milano Fashion SRL': 'IT',
    'Nordic Fabrics AB': 'SE',
    'HomeGoods Europe GmbH': 'DE',
    'Nordic Home AB': 'SE',
    'GardenCraft CH': 'CH',
    'SportSupply AG': 'CH',
    'ActiveGear GmbH': 'DE',
    'MediaDistro GmbH': 'DE',
    'BookSource Ltd': 'US',
    'NaturaCare SRL': 'IT',
    'BioSupply AG': 'CH',
    'WellnessSource GmbH': 'DE',
    'PlayFactory GmbH': 'DE',
    'ToyWorld Ltd': 'CN',
}


def generate_suppliers():
    """
    Generate suppliers DataFrame (~25 rows).

    Flattens config.SUPPLIER_NAMES_BY_CATEGORY, assigns country from
    SUPPLIER_COUNTRY_MAP, and generates all supplier attributes.

    Returns:
        DataFrame with one row per supplier
    """
    print("Generating suppliers...")

    contract_start_min = date(2020, 1, 1)
    contract_start_max = date(2023, 12, 31)

    # Flatten category -> supplier names into (name, category) pairs
    all_suppliers = []
    for category, names in config.SUPPLIER_NAMES_BY_CATEGORY.items():
        for name in names:
            all_suppliers.append((name, category))

    rows = []
    for idx, (supplier_name, primary_category) in enumerate(all_suppliers, start=1):
        supplier_id = f"{config.SUPPLIER_PREFIX}-{idx:03d}"

        country = SUPPLIER_COUNTRY_MAP.get(supplier_name)
        if country is None:
            # Fallback: weighted random country for any unmapped name
            country = utils.weighted_choice(
                config.SUPPLIER_COUNTRIES, config.SUPPLIER_COUNTRY_WEIGHTS
            )

        city, zipcode = random.choice(config.SUPPLIER_CITIES[country])

        contact_name = _faker.name()
        contact_email = supplier_name.lower().replace(' ', '').replace('.', '') + '@example.com'

        payment_terms = utils.weighted_choice(
            config.SUPPLIER_PAYMENT_TERMS,
            config.SUPPLIER_PAYMENT_TERMS_WEIGHTS
        )

        lead_time_min, lead_time_max = config.SUPPLIER_LEAD_TIMES[country]
        lead_time_days = random.randint(lead_time_min, lead_time_max)

        mov_min, mov_max = config.SUPPLIER_MIN_ORDER_VALUES[country]
        min_order_value = round(random.uniform(mov_min, mov_max), 2)

        currency = config.SUPPLIER_CURRENCIES[country]

        supplier_rating = round(random.uniform(2.5, 5.0), 1)

        is_active = random.random() < config.SUPPLIER_ACTIVE_PCT

        contract_start_date = utils.random_date(contract_start_min, contract_start_max)

        if is_active:
            contract_end_date = None
        else:
            # Inactive: contract ended between start+1yr and END_DATE
            inactive_start = date(
                contract_start_date.year + 1,
                contract_start_date.month,
                contract_start_date.day
            )
            if inactive_start > config.END_DATE:
                inactive_start = config.END_DATE
            contract_end_date = utils.random_date(inactive_start, config.END_DATE)

        rows.append({
            'supplier_id': supplier_id,
            'supplier_name': supplier_name,
            'primary_category': primary_category,
            'country': country,
            'city': city,
            'zipcode': zipcode,
            'contact_name': contact_name,
            'contact_email': contact_email,
            'payment_terms': payment_terms,
            'lead_time_days': lead_time_days,
            'min_order_value': min_order_value,
            'currency': currency,
            'supplier_rating': supplier_rating,
            'is_active': is_active,
            'contract_start_date': contract_start_date,
            'contract_end_date': contract_end_date,
        })

    df = pd.DataFrame(rows)

    print(f"  Generated {len(df)} suppliers")
    print(f"  - Country distribution: {df['country'].value_counts().to_dict()}")
    print(f"  - Active suppliers: {df['is_active'].sum()} ({df['is_active'].mean() * 100:.0f}%)")
    print(f"  - Avg supplier rating: {df['supplier_rating'].mean():.2f}")
    print(f"  - Categories covered: {df['primary_category'].nunique()}")

    return df


def assign_suppliers_to_products(products_df, suppliers_df):
    """
    Assign a supplier_id to each product based on its top_category_label.

    Builds a dict of category -> list of supplier_ids, then for each product
    picks a random supplier from the matching category. Falls back to a random
    supplier across all categories if no match is found.

    Args:
        products_df: Products DataFrame (must have 'top_category_label' column)
        suppliers_df: Suppliers DataFrame (must have 'supplier_id' and
                      'primary_category' columns)

    Returns:
        products_df with 'supplier_id' column added
    """
    print("Assigning suppliers to products...")

    # Build category -> list of supplier_ids mapping
    category_suppliers = {}
    for _, row in suppliers_df.iterrows():
        cat = row['primary_category']
        if cat not in category_suppliers:
            category_suppliers[cat] = []
        category_suppliers[cat].append(row['supplier_id'])

    all_supplier_ids = suppliers_df['supplier_id'].tolist()

    def _pick_supplier(top_category_label):
        candidates = category_suppliers.get(top_category_label)
        if candidates:
            return random.choice(candidates)
        # Fallback: pick any supplier
        return random.choice(all_supplier_ids)

    products_df = products_df.copy()
    products_df['supplier_id'] = products_df['top_category_label'].apply(_pick_supplier)

    print(f"  Assigned supplier_id to {len(products_df)} products")
    print(f"  - Unique suppliers used: {products_df['supplier_id'].nunique()}")
    print(f"  - Supplier distribution: {products_df['supplier_id'].value_counts().head(5).to_dict()}")

    return products_df
