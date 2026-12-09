"""
Generate mock GA4-like events for the demo dataset.

Produces silver_google_events_mock with columns:
- event_timestamp (TIMESTAMP)
- customer_id (STRING, nullable)
- user_pseudo_id (STRING)
- session_id (STRING)
- event_name (STRING)
- device_category (STRING)
- product_sku (STRING, nullable)

Uses existing customers_df and products_df for referential integrity.
"""

import hashlib
import random
from datetime import date, datetime, timedelta, timezone

import pandas as pd

from . import config

# ============================================================================
# GA-SPECIFIC CONFIG
# ============================================================================

SESSIONS_PER_CUSTOMER_RANGE = (5, 30)
ANONYMOUS_SESSION_PCT = 0.30

DEVICE_CATEGORIES = ['mobile', 'desktop', 'tablet']
DEVICE_WEIGHTS = [0.50, 0.35, 0.15]

EVENT_NAMES = [
    'page_view', 'view_item', 'add_to_cart', 'remove_from_cart',
    'view_cart', 'begin_checkout', 'add_shipping_info',
    'add_payment_info', 'purchase', 'search'
]

# Funnel probabilities
P_SEARCH = 0.20
P_VIEW_ITEM = 0.80
P_ADD_TO_CART = 0.45
P_REMOVE_FROM_CART = 0.10
P_BEGIN_CHECKOUT = 0.55
P_PURCHASE = 0.65


def _stable_pseudo_id(customer_id):
    """Generate a stable user_pseudo_id from customer_id."""
    h = hashlib.sha1(str(customer_id).encode('utf-8')).hexdigest()
    return f"u_{h[:16]}"


def _make_session_id(rng, session_date):
    """Generate a session ID."""
    return f"s_{session_date.strftime('%Y%m%d')}_{rng.randint(100000, 999999)}"


def _random_datetime_on_date(rng, d):
    """Generate a random datetime during business-ish hours on a given date."""
    hour = rng.choices(range(24), weights=[
        1, 1, 1, 1, 1, 1, 2, 3, 5, 6, 7, 7,
        6, 6, 6, 7, 7, 8, 8, 7, 5, 4, 3, 2
    ])[0]
    minute = rng.randint(0, 59)
    second = rng.randint(0, 59)
    return datetime(d.year, d.month, d.day, hour, minute, second, tzinfo=timezone.utc)


def _generate_session(rng, session_date, customer_id, user_pseudo_id,
                       device_category, product_skus):
    """Generate events for a single session following the e-commerce funnel."""
    session_id = _make_session_id(rng, session_date)
    t = _random_datetime_on_date(rng, session_date)
    step_sec = rng.randint(5, 60)

    rows = []

    def add_event(event_name, sku=None):
        nonlocal t
        rows.append({
            'event_timestamp': t.strftime('%Y-%m-%dT%H:%M:%SZ'),
            'customer_id': customer_id,
            'user_pseudo_id': user_pseudo_id,
            'session_id': session_id,
            'event_name': event_name,
            'device_category': device_category,
            'product_sku': sku or '',
        })
        t += timedelta(seconds=rng.randint(5, step_sec))

    # Determine funnel progression
    did_search = rng.random() < P_SEARCH
    did_view_item = rng.random() < P_VIEW_ITEM
    did_add_to_cart = did_view_item and rng.random() < P_ADD_TO_CART
    did_remove = did_add_to_cart and rng.random() < P_REMOVE_FROM_CART
    did_checkout = did_add_to_cart and rng.random() < P_BEGIN_CHECKOUT
    did_purchase = did_checkout and rng.random() < P_PURCHASE

    # Pick a product for this session
    sku = rng.choice(product_skus) if product_skus else None

    # Generate events in funnel order
    add_event('page_view')

    if did_search:
        add_event('search')

    if did_view_item:
        add_event('view_item', sku)

    if did_add_to_cart:
        add_event('add_to_cart', sku)

        if did_remove:
            add_event('remove_from_cart', sku)

        add_event('view_cart', sku)

        if did_checkout:
            add_event('begin_checkout', sku)
            add_event('add_shipping_info', sku)
            add_event('add_payment_info', sku)

            if did_purchase:
                add_event('purchase', sku)

    return rows


def generate_google_events(customers_df, products_df, order_items_df):
    """
    Generate mock Google Analytics events.

    Args:
        customers_df: DataFrame with customer_id column
        products_df: DataFrame with sku column
        order_items_df: DataFrame with order data (for linking purchases)

    Returns:
        DataFrame with GA events
    """
    print("  Generating Google Analytics mock events...")

    rng = random.Random(42)

    customer_ids = customers_df['customer_id'].tolist()
    product_skus = products_df['sku'].tolist()

    # Date range from config
    start = config.START_DATE
    end = config.END_DATE

    all_rows = []
    total_days = (end - start).days

    for cust_id in customer_ids:
        user_pseudo_id = _stable_pseudo_id(cust_id)
        num_sessions = rng.randint(*SESSIONS_PER_CUSTOMER_RANGE)

        for _ in range(num_sessions):
            # Random date in range
            day_offset = rng.randint(0, total_days)
            session_date = start + timedelta(days=day_offset)

            # Device for this session
            device = rng.choices(DEVICE_CATEGORIES, weights=DEVICE_WEIGHTS)[0]

            # Anonymous session? (no customer_id)
            is_anonymous = rng.random() < ANONYMOUS_SESSION_PCT
            cid = '' if is_anonymous else cust_id

            events = _generate_session(
                rng, session_date, cid, user_pseudo_id,
                device, product_skus
            )
            all_rows.extend(events)

    # Sort by timestamp
    all_rows.sort(key=lambda r: r['event_timestamp'])

    df = pd.DataFrame(all_rows)

    # Stats
    total_events = len(df)
    total_sessions = df['session_id'].nunique()
    auth_sessions = df[df['customer_id'] != '']['session_id'].nunique()
    event_counts = df['event_name'].value_counts()

    print(f"  ✓ Generated {total_events:,} events across {total_sessions:,} sessions")
    print(f"    Authenticated sessions: {auth_sessions:,} ({auth_sessions/total_sessions*100:.0f}%)")
    print(f"    Event breakdown:")
    for ev in EVENT_NAMES:
        cnt = event_counts.get(ev, 0)
        print(f"      {ev}: {cnt:,}")

    return df
