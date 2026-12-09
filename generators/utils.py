"""
Utility functions for mock data generation.
"""

import random
import uuid
from datetime import datetime, timedelta
from typing import List, Optional

from . import config


def generate_uuid_short(prefix: str = "", length: int = 8) -> str:
    """
    Generate a short UUID with optional prefix.

    Args:
        prefix: Prefix string (e.g., "SKU", "ORD")
        length: Number of UUID characters to use

    Returns:
        Formatted ID like "SKU-abc123de"
    """
    uuid_str = str(uuid.uuid4()).replace('-', '')[:length]
    if prefix:
        return f"{prefix}-{uuid_str}"
    return uuid_str


def random_date(start_date, end_date):
    """
    Generate a random date between start_date and end_date (inclusive).

    Args:
        start_date: datetime.date object
        end_date: datetime.date object

    Returns:
        Random datetime.date between start and end
    """
    days_between = (end_date - start_date).days
    random_days = random.randint(0, days_between)
    return start_date + timedelta(days=random_days)


def random_datetime(date_obj, hour_start=8, hour_end=22):
    """
    Generate a random datetime for a given date within business hours.

    Args:
        date_obj: datetime.date object
        hour_start: Earliest hour (default 8 AM)
        hour_end: Latest hour (default 10 PM)

    Returns:
        datetime object with random time
    """
    hour = random.randint(hour_start, hour_end)
    minute = random.randint(0, 59)
    second = random.randint(0, 59)
    return datetime.combine(date_obj, datetime.min.time()).replace(
        hour=hour, minute=minute, second=second
    )


def weighted_choice(choices: List, weights: List):
    """
    Make a weighted random choice from a list.

    Args:
        choices: List of choices
        weights: List of weights (must sum to 1.0)

    Returns:
        One randomly chosen element from choices
    """
    return random.choices(choices, weights=weights, k=1)[0]


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """
    Safely divide two numbers, returning default if denominator is zero.

    Args:
        numerator: Numerator value
        denominator: Denominator value
        default: Default value if division by zero (default 0.0)

    Returns:
        numerator / denominator or default
    """
    if denominator == 0 or denominator is None:
        return default
    return numerator / denominator


def round_currency(amount: float, decimals: int = 2) -> float:
    """
    Round a currency amount to specified decimal places.

    Args:
        amount: Amount to round
        decimals: Number of decimal places (default 2)

    Returns:
        Rounded amount
    """
    return round(amount, decimals)


def calculate_net_from_gross(gross_amount: float, tax_rate: float = config.TAX_RATE) -> float:
    """
    Calculate net amount from gross amount given tax rate.

    Args:
        gross_amount: Gross amount including tax
        tax_rate: Tax rate as decimal (e.g., 0.077 for 7.7%)

    Returns:
        Net amount excluding tax
    """
    return round_currency(gross_amount / (1 + tax_rate))


def days_since(date_obj, reference_date=None) -> int:
    """
    Calculate days since a given date.

    Args:
        date_obj: The past date
        reference_date: Reference date (default: today)

    Returns:
        Number of days
    """
    if reference_date is None:
        from datetime import date
        reference_date = date.today()
    return (reference_date - date_obj).days


def generate_category_ids():
    """
    Generate dictionaries mapping category names to IDs.

    Returns:
        Tuple of (top_cats, med_cats, sub_cats) dictionaries
    """
    top_cats = {}
    med_cats = {}
    sub_cats = {}

    # Top level categories
    for i, top_name in enumerate(config.CATEGORIES['top'], 1):
        top_cats[top_name] = f"{config.CATEGORY_TOP_PREFIX}-{i:02d}"

    # Medium level categories
    med_id = 1
    for top_name, medium_list in config.CATEGORIES['medium'].items():
        for med_name in medium_list:
            med_cats[med_name] = f"{config.CATEGORY_MED_PREFIX}-{med_id:02d}"
            med_id += 1

    # Sub level categories
    sub_id = 1
    for med_name, sub_list in config.CATEGORIES['sub'].items():
        for sub_name in sub_list:
            sub_cats[sub_name] = f"{config.CATEGORY_SUB_PREFIX}-{sub_id:03d}"
            sub_id += 1

    return top_cats, med_cats, sub_cats


def create_order_id(order_date, sequence: Optional[int] = None) -> str:
    """
    Create an order ID in format ORD-YYYYMMDD-uuid8.

    Args:
        order_date: Date of the order
        sequence: Optional sequence number (not used, for future)

    Returns:
        Order ID string
    """
    date_str = order_date.strftime('%Y%m%d')
    uuid_part = str(uuid.uuid4()).replace('-', '')[:8]
    return f"{config.ORDER_ID_PREFIX}-{date_str}-{uuid_part}"


def create_line_item_id(sequence: int, item_type: str, is_return: bool = False) -> str:
    """
    Create a line item ID with type-specific suffix.

    Format: {seq}{type_suffix}{r if return}
    Types: s=shipping, v=voucher, f=fee, p=product

    Args:
        sequence: Sequential number within item type
        item_type: One of 'product', 'voucher', 'additional_fee', 'shipping_cost'
        is_return: Whether this is a return line

    Returns:
        Line item ID like "1p", "2vr", "3s"
    """
    type_suffixes = {
        'product': 'p',
        'voucher': 'v',
        'additional_fee': 'f',
        'shipping_cost': 's'
    }
    suffix = type_suffixes.get(item_type, 'x')
    return_suffix = 'r' if is_return else ''
    return f"{sequence}{suffix}{return_suffix}"


def serialize_array_to_json(arr: List) -> str:
    """
    Serialize a Python list to JSON string for BigQuery ARRAY column.

    Args:
        arr: List to serialize

    Returns:
        JSON string representation
    """
    import json
    return json.dumps(arr)
