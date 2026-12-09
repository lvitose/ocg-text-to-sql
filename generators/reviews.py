"""
Product reviews generator for product_reviews table.

Generates realistic customer reviews joined on group_id:
- Verified reviews derived from actual order_items purchases
- Unverified reviews for coverage
- Rating distribution varies by customer segment (high returners rate lower)
- One review per (customer_id, group_id) pair
"""

import random
import pandas as pd
from datetime import timedelta

from . import config
from . import utils


def _select_review_title(rating):
    """Select a review title appropriate for the rating."""
    if rating >= 4:
        return random.choice(config.REVIEW_TITLES_POSITIVE)
    elif rating == 3:
        return random.choice(config.REVIEW_TITLES_NEUTRAL)
    else:
        return random.choice(config.REVIEW_TITLES_NEGATIVE)


def _generate_review_text(rating, product_title):
    """Generate a short review body based on rating."""
    if rating >= 4:
        templates = [
            f"The {product_title} exceeded my expectations. Great value for the price.",
            f"Really happy with this {product_title}. Works perfectly.",
            f"Bought the {product_title} and it arrived quickly. Very pleased.",
            f"This {product_title} is exactly as described. Would buy again.",
            f"Solid quality {product_title}. Recommended for anyone looking for this.",
        ]
    elif rating == 3:
        templates = [
            f"The {product_title} is decent but nothing special.",
            f"Average {product_title}. Does what it's supposed to do.",
            f"The {product_title} is okay for the price point.",
            f"Mixed feelings about this {product_title}. Some pros, some cons.",
        ]
    else:
        templates = [
            f"Disappointed with the {product_title}. Quality is below expectations.",
            f"The {product_title} broke after a few uses. Not recommended.",
            f"Would not buy this {product_title} again. Poor value.",
            f"The {product_title} does not match the description at all.",
        ]
    return random.choice(templates)


def _generate_helpful_votes(rating):
    """Generate helpful votes - extreme ratings get more votes."""
    if rating in (1, 5):
        return random.randint(2, 50)
    elif rating in (2, 4):
        return random.randint(0, 20)
    else:
        return random.randint(0, 10)


def generate_reviews(products_df, customers_df, order_items_df,
                     num_reviews=config.NUM_REVIEWS):
    """
    Generate product reviews DataFrame.

    Reviews are at the group_id level. ~80% are verified purchases
    (derived from actual order_items), ~20% are unverified.

    Args:
        products_df: Products DataFrame (must have group_id for all rows)
        customers_df: Customers DataFrame
        order_items_df: Order items DataFrame
        num_reviews: Target number of reviews

    Returns:
        DataFrame with product reviews
    """
    print(f"Generating {num_reviews} product reviews...")

    # Build group_id -> product info lookup
    # Pick one representative product per group for title generation
    group_products = products_df.groupby('group_id').first().reset_index()
    group_to_title = dict(zip(group_products['group_id'], group_products['title']))

    # Build sku -> group_id mapping
    sku_to_group = dict(zip(products_df['sku'], products_df['group_id']))

    # Build customer segment lookup
    high_returner_ids = set()
    if '_is_high_returner' in customers_df.columns:
        high_returner_ids = set(
            customers_df[customers_df['_is_high_returner']]['customer_id']
        )
    elif 'return_rate_percent' in customers_df.columns:
        high_returner_ids = set(
            customers_df[customers_df['return_rate_percent'] > 40]['customer_id']
        )

    # --- Step 1: Build verified purchase pairs ---
    product_items = order_items_df[
        (order_items_df['item_type'] == 'product') &
        (~order_items_df['is_return'])
    ].copy()

    product_items['group_id'] = product_items['product_sku'].map(sku_to_group)

    # Deduplicate to one pair per (customer_id, group_id), keep first purchase
    purchase_pairs = (
        product_items
        .sort_values('order_date')
        .groupby(['customer_id', 'group_id'])
        .agg(
            sku=('product_sku', 'first'),
            purchase_date=('order_date', 'first')
        )
        .reset_index()
    )

    print(f"  Found {len(purchase_pairs)} unique (customer, group) purchase pairs")

    # --- Step 2: Sample verified reviews ---
    num_verified = int(num_reviews * config.VERIFIED_PURCHASE_PCT)
    num_unverified = num_reviews - num_verified

    if len(purchase_pairs) >= num_verified:
        verified_sample = purchase_pairs.sample(n=num_verified)
    else:
        verified_sample = purchase_pairs
        num_unverified = num_reviews - len(verified_sample)
        print(f"  Warning: only {len(verified_sample)} purchase pairs available, "
              f"increasing unverified to {num_unverified}")

    # --- Step 3: Generate verified reviews ---
    reviews = []
    used_pairs = set()

    for _, row in verified_sample.iterrows():
        customer_id = row['customer_id']
        group_id = row['group_id']
        pair_key = (customer_id, group_id)

        if pair_key in used_pairs:
            continue
        used_pairs.add(pair_key)

        is_high_returner = customer_id in high_returner_ids
        if is_high_returner:
            rating = utils.weighted_choice(
                config.RATING_VALUES_HIGH_RETURNER,
                config.RATING_WEIGHTS_HIGH_RETURNER
            )
        else:
            rating = utils.weighted_choice(
                config.RATING_VALUES,
                config.RATING_WEIGHTS
            )

        purchase_date = pd.Timestamp(row['purchase_date'])
        review_delay = timedelta(days=random.randint(
            config.REVIEW_DELAY_MIN, config.REVIEW_DELAY_MAX
        ))
        review_date = (purchase_date + review_delay).date()

        if review_date > config.END_DATE:
            review_date = config.END_DATE

        product_title = group_to_title.get(group_id, 'product')

        reviews.append({
            'review_id': utils.generate_uuid_short(config.REVIEW_PREFIX),
            'group_id': group_id,
            'customer_id': customer_id,
            'sku': row['sku'],
            'rating': rating,
            'review_title': _select_review_title(rating),
            'review_text': _generate_review_text(rating, product_title),
            'review_date': review_date,
            'verified_purchase': True,
            'helpful_votes': _generate_helpful_votes(rating),
            'unhelpful_votes': random.randint(0, 3),
        })

    # --- Step 4: Generate unverified reviews ---
    all_group_ids = products_df['group_id'].unique().tolist()
    all_customer_ids = customers_df['customer_id'].tolist()

    unverified_count = 0
    attempts = 0
    max_attempts = num_unverified * 5

    while unverified_count < num_unverified and attempts < max_attempts:
        attempts += 1
        customer_id = random.choice(all_customer_ids)
        group_id = random.choice(all_group_ids)
        pair_key = (customer_id, group_id)

        if pair_key in used_pairs:
            continue
        used_pairs.add(pair_key)

        is_high_returner = customer_id in high_returner_ids
        if is_high_returner:
            rating = utils.weighted_choice(
                config.RATING_VALUES_HIGH_RETURNER,
                config.RATING_WEIGHTS_HIGH_RETURNER
            )
        else:
            rating = utils.weighted_choice(
                config.RATING_VALUES,
                config.RATING_WEIGHTS
            )

        review_date = utils.random_date(config.START_DATE, config.END_DATE)
        product_title = group_to_title.get(group_id, 'product')

        reviews.append({
            'review_id': utils.generate_uuid_short(config.REVIEW_PREFIX),
            'group_id': group_id,
            'customer_id': customer_id,
            'sku': None,
            'rating': rating,
            'review_title': _select_review_title(rating),
            'review_text': _generate_review_text(rating, product_title),
            'review_date': review_date,
            'verified_purchase': False,
            'helpful_votes': _generate_helpful_votes(rating),
            'unhelpful_votes': random.randint(0, 3),
        })
        unverified_count += 1

    df = pd.DataFrame(reviews)
    df['review_date'] = pd.to_datetime(df['review_date'])

    print(f"  Generated {len(df)} reviews")
    print(f"  - Verified: {df['verified_purchase'].sum()}")
    print(f"  - Unverified: {(~df['verified_purchase']).sum()}")
    print(f"  - Avg rating: {df['rating'].mean():.2f}")
    print(f"  - Rating distribution: {df['rating'].value_counts().sort_index().to_dict()}")
    print(f"  - Unique groups reviewed: {df['group_id'].nunique()}")
    print(f"  - Unique customers reviewing: {df['customer_id'].nunique()}")

    return df
