"""
Loyalty program generators: loyalty_members, loyalty_transactions.
"""

import random
import uuid
from datetime import date, timedelta

import pandas as pd


TIERS = ['bronze', 'silver', 'gold', 'platinum']
TIER_THRESHOLDS = {'bronze': 0, 'silver': 500, 'gold': 2000, 'platinum': 5000}
REWARD_TYPES = ['discount', 'free_shipping', 'gift_card', 'product_sample', 'exclusive_access']
CHANNELS = ['online', 'store_zurich', 'store_bern', 'store_basel', 'app', 'system']
TXN_TYPES = ['earn', 'redeem', 'expire', 'adjust', 'bonus']


def generate_loyalty_members(customers_df, orders_df, start_date, end_date):
    """Generate loyalty memberships for ~60% of customers."""
    members = []
    customer_ids = customers_df['customer_id'].tolist()
    enrolled = random.sample(customer_ids, int(len(customer_ids) * 0.60))

    # Pre-compute annual spend per customer from orders
    orders_df = orders_df.copy()
    orders_df['order_date'] = pd.to_datetime(orders_df['order_date'])
    spend_2025 = (
        orders_df[
            (orders_df['order_date'].dt.year == 2025) &
            (orders_df['is_cancelled'] == False)
        ]
        .groupby('customer_id')['total_amount']
        .sum()
        .to_dict()
    )

    total_days = (end_date - start_date).days

    for cust_id in enrolled:
        member_id = f"LM-{len(members)+1:06d}"
        enrollment_offset = random.randint(0, total_days)
        enrollment_date = start_date + timedelta(days=enrollment_offset)

        annual_spend = float(spend_2025.get(cust_id, 0))

        # Determine tier from spend
        if annual_spend >= 5000:
            tier = 'platinum'
        elif annual_spend >= 2000:
            tier = 'gold'
        elif annual_spend >= 500:
            tier = 'silver'
        else:
            tier = 'bronze'

        lifetime_earned = int(annual_spend * random.uniform(0.8, 2.5))  # ~1 point per CHF + bonuses
        lifetime_redeemed = int(lifetime_earned * random.uniform(0.2, 0.7))
        expired = int(lifetime_earned * random.uniform(0.05, 0.15))
        balance = max(0, lifetime_earned - lifetime_redeemed - expired)

        # Status
        if random.random() < 0.08:
            status = 'inactive'
        elif random.random() < 0.02:
            status = 'suspended'
        else:
            status = 'active'

        tier_upgrade_date = None
        if tier in ('silver', 'gold', 'platinum'):
            tier_upgrade_date = (enrollment_date + timedelta(days=random.randint(60, 400))).strftime('%Y-%m-%d')

        members.append({
            'member_id': member_id,
            'customer_id': cust_id,
            'tier': tier,
            'points_balance': balance,
            'lifetime_points_earned': lifetime_earned,
            'lifetime_points_redeemed': lifetime_redeemed,
            'enrollment_date': enrollment_date.strftime('%Y-%m-%d'),
            'tier_upgrade_date': tier_upgrade_date,
            'tier_expiry_date': (date(2026, 12, 31)).strftime('%Y-%m-%d'),
            'status': status,
            'preferred_reward_type': random.choice(REWARD_TYPES),
            'referral_code': f"REF-{uuid.uuid4().hex[:8].upper()}",
            'opt_in_email': random.random() < 0.75,
            'opt_in_sms': random.random() < 0.40,
            'last_activity_date': (end_date - timedelta(days=random.randint(0, 120))).strftime('%Y-%m-%d'),
            'annual_spend_current_year': round(annual_spend, 2),
            'created_date': enrollment_date.strftime('%Y-%m-%d'),
            'last_modified_date': (end_date - timedelta(days=random.randint(0, 60))).strftime('%Y-%m-%d'),
        })

    return pd.DataFrame(members)


def generate_loyalty_transactions(members_df, orders_df, start_date, end_date):
    """Generate point transactions: earns from orders + bonuses + redeems + expirations."""
    transactions = []
    txn_counter = 0

    member_lookup = dict(zip(members_df['customer_id'], members_df['member_id']))
    member_customers = set(members_df['customer_id'].tolist())

    # 1. Earn transactions from orders (1 point per CHF spent)
    orders_df = orders_df.copy()
    orders_df['order_date'] = pd.to_datetime(orders_df['order_date'])

    for _, order in orders_df.iterrows():
        cust_id = order['customer_id']
        if cust_id not in member_customers:
            continue
        if order.get('is_cancelled', False):
            continue

        member_id = member_lookup[cust_id]
        amount = float(order['total_amount'])
        points = int(amount)  # 1 point per CHF

        if points <= 0:
            continue

        txn_counter += 1
        transactions.append({
            'transaction_id': f"LT-{txn_counter:08d}",
            'member_id': member_id,
            'customer_id': cust_id,
            'order_id': order['order_id'],
            'transaction_type': 'earn',
            'points_amount': points,
            'monetary_value': round(amount, 2),
            'description': f"Purchase earn (Order {order['order_id']})",
            'transaction_date': order['order_date'].strftime('%Y-%m-%d'),
            'channel': random.choice(['online', 'online', 'online', 'app', 'store_zurich', 'store_bern']),
            'store_location': None,
            'campaign_id': None,
            'points_balance_after': None,  # would need running total
            'created_date': order['order_date'].strftime('%Y-%m-%d'),
            'is_deleted': False,
        })

    # 2. Bonus transactions (~1 per member: birthday, tier upgrade, welcome)
    for _, member in members_df.iterrows():
        bonus_types = [
            ('Birthday bonus', random.randint(100, 500)),
            ('Welcome enrollment bonus', random.randint(200, 1000)),
        ]
        if member['tier'] in ('gold', 'platinum'):
            bonus_types.append(('Tier upgrade bonus', random.randint(500, 2000)))

        for desc, points in random.sample(bonus_types, min(len(bonus_types), random.randint(1, 2))):
            txn_counter += 1
            bonus_date = pd.to_datetime(member['enrollment_date']) + timedelta(days=random.randint(1, 365))
            transactions.append({
                'transaction_id': f"LT-{txn_counter:08d}",
                'member_id': member['member_id'],
                'customer_id': member['customer_id'],
                'order_id': None,
                'transaction_type': 'bonus',
                'points_amount': points,
                'monetary_value': round(points * 0.01, 2),
                'description': desc,
                'transaction_date': bonus_date.strftime('%Y-%m-%d'),
                'channel': 'system',
                'store_location': None,
                'campaign_id': None,
                'points_balance_after': None,
                'created_date': bonus_date.strftime('%Y-%m-%d'),
                'is_deleted': False,
            })

    # 3. Redeem transactions (~30% of members redeem at least once)
    redeemers = members_df.sample(frac=0.30)
    for _, member in redeemers.iterrows():
        n_redeems = random.randint(1, 3)
        for _ in range(n_redeems):
            txn_counter += 1
            points = -random.randint(200, 2000)
            redeem_date = pd.to_datetime(member['enrollment_date']) + timedelta(days=random.randint(30, 600))
            transactions.append({
                'transaction_id': f"LT-{txn_counter:08d}",
                'member_id': member['member_id'],
                'customer_id': member['customer_id'],
                'order_id': None,
                'transaction_type': 'redeem',
                'points_amount': points,
                'monetary_value': round(abs(points) * 0.01, 2),
                'description': random.choice(['Discount redemption', 'Free shipping redemption', 'Gift card redemption']),
                'transaction_date': redeem_date.strftime('%Y-%m-%d'),
                'channel': random.choice(['online', 'app', 'store_zurich']),
                'store_location': random.choice([None, 'store_zurich', 'store_bern']) if random.random() < 0.3 else None,
                'campaign_id': None,
                'points_balance_after': None,
                'created_date': redeem_date.strftime('%Y-%m-%d'),
                'is_deleted': False,
            })

    # 4. Expiration transactions (~10% of members have expired points)
    expirers = members_df.sample(frac=0.10)
    for _, member in expirers.iterrows():
        txn_counter += 1
        points = -random.randint(100, 800)
        transactions.append({
            'transaction_id': f"LT-{txn_counter:08d}",
            'member_id': member['member_id'],
            'customer_id': member['customer_id'],
            'order_id': None,
            'transaction_type': 'expire',
            'points_amount': points,
            'monetary_value': round(abs(points) * 0.01, 2),
            'description': 'Points expiration (24-month policy)',
            'transaction_date': (end_date - timedelta(days=random.randint(0, 90))).strftime('%Y-%m-%d'),
            'channel': 'system',
            'store_location': None,
            'campaign_id': None,
            'points_balance_after': None,
            'created_date': (end_date - timedelta(days=random.randint(0, 90))).strftime('%Y-%m-%d'),
            'is_deleted': False,
        })

    return pd.DataFrame(transactions)
