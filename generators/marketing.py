"""
Marketing generators: marketing_campaigns, campaign_daily_spend, campaign_attributions.

Reads existing OCG silver_google_events_mock and g_orders to create realistic
multi-touch attribution chains linking web sessions → campaigns → conversions.
"""

import random
import uuid
from datetime import date, timedelta, datetime

import pandas as pd


CAMPAIGN_CHANNELS = {
    'google_ads':        {'platforms': ['google_search', 'google_display'], 'weight': 4},
    'meta_ads':          {'platforms': ['meta_facebook', 'meta_instagram'], 'weight': 3},
    'tiktok_ads':        {'platforms': ['tiktok'], 'weight': 1},
    'email':             {'platforms': ['email_sendgrid'], 'weight': 2},
    'display':           {'platforms': ['google_display'], 'weight': 1},
    'affiliate':         {'platforms': ['affiliate_network'], 'weight': 1},
    'organic_social':    {'platforms': ['organic_meta', 'organic_tiktok'], 'weight': 1},
    'direct_mail':       {'platforms': ['print'], 'weight': 1},
}

CAMPAIGN_TYPES = ['brand', 'performance', 'retargeting', 'newsletter', 'influencer']
TARGET_AUDIENCES = ['new_customers', 'lapsed', 'vip', 'b2b', 'geo_ch', 'geo_de', 'all']
OWNER_DEPTS = ['brand', 'performance', 'crm']

# Seasonal campaign names
CAMPAIGN_TEMPLATES = [
    'Spring Sale', 'Summer Collection', 'Back to School', 'Autumn Trends',
    'Black Friday', 'Cyber Week', 'Christmas Gifts', 'Winter Clearance',
    'Valentine Specials', 'Easter Promotion', 'Mothers Day', 'Fathers Day',
    'New Customer Welcome', 'VIP Exclusive', 'Retargeting Flash', 'Brand Awareness',
]


def generate_marketing_campaigns(start_date, end_date, n_campaigns=55):
    """~55 campaigns distributed over the data period."""
    campaigns = []
    total_days = (end_date - start_date).days

    for i in range(n_campaigns):
        channel = random.choices(
            list(CAMPAIGN_CHANNELS.keys()),
            weights=[c['weight'] for c in CAMPAIGN_CHANNELS.values()]
        )[0]

        # Random start within period
        days_offset = random.randint(0, total_days - 30)
        camp_start = start_date + timedelta(days=days_offset)
        duration = random.choice([7, 14, 14, 21, 30, 30, 45, 60])
        camp_end = min(camp_start + timedelta(days=duration), end_date)

        # Budget: varies by channel and type
        if channel in ('google_ads', 'meta_ads'):
            budget = round(random.uniform(5000, 50000), 2)
        elif channel == 'tiktok_ads':
            budget = round(random.uniform(3000, 20000), 2)
        elif channel == 'email':
            budget = round(random.uniform(500, 3000), 2)
        else:
            budget = round(random.uniform(1000, 15000), 2)

        campaign_id = f"CMP-{camp_start.strftime('%Y')}-{i+1:03d}"
        base_name = random.choice(CAMPAIGN_TEMPLATES)

        # Status depends on date
        today = date(2026, 2, 10)  # data cutoff — align with existing data
        if camp_end < today:
            status = 'completed'
        elif camp_start > today:
            status = random.choice(['draft', 'draft', 'active'])
        else:
            status = random.choice(['active', 'paused', 'completed'])

        campaigns.append({
            'campaign_id': campaign_id,
            'campaign_name': f"{base_name} {camp_start.year}",
            'campaign_type': random.choice(CAMPAIGN_TYPES),
            'channel': channel,
            'start_date': camp_start.strftime('%Y-%m-%d'),
            'end_date': camp_end.strftime('%Y-%m-%d'),
            'total_budget': budget,
            'budget_currency': random.choice(['CHF', 'CHF', 'CHF', 'EUR']),  # mostly CHF
            'target_audience': random.choice(TARGET_AUDIENCES),
            'status': status,
            'owner_department': random.choice(OWNER_DEPTS),
        })

    return pd.DataFrame(campaigns)


def generate_campaign_daily_spend(campaigns_df):
    """Daily spend per (campaign, platform) during campaign active dates."""
    spends = []
    for _, campaign in campaigns_df.iterrows():
        if campaign['status'] in ('draft', 'cancelled'):
            continue

        start = pd.to_datetime(campaign['start_date']).date()
        end = pd.to_datetime(campaign['end_date']).date()
        duration_days = max((end - start).days, 1)
        budget = float(campaign['total_budget'])

        platforms = CAMPAIGN_CHANNELS[campaign['channel']]['platforms']

        # Distribute budget across active days and platforms with some randomness
        daily_budget = budget / duration_days
        per_platform_budget = daily_budget / len(platforms)

        current = start
        while current <= end:
            for platform in platforms:
                # Daily spend varies ±30% around the mean
                spend = round(per_platform_budget * random.uniform(0.7, 1.3), 2)

                # CPM benchmarks
                if 'search' in platform:
                    cpc = random.uniform(0.4, 2.0)
                    clicks = int(spend / cpc) if cpc > 0 else 0
                    impressions = clicks * random.randint(20, 60)  # CTR ~2-5%
                elif 'display' in platform or 'meta' in platform or 'tiktok' in platform:
                    cpm = random.uniform(3.0, 15.0)
                    impressions = int(spend / cpm * 1000)
                    clicks = int(impressions * random.uniform(0.005, 0.02))  # CTR 0.5-2%
                elif 'email' in platform:
                    impressions = int(spend * random.uniform(500, 2000))  # emails sent
                    clicks = int(impressions * random.uniform(0.01, 0.05))  # CTR 1-5%
                else:
                    impressions = int(spend * random.uniform(100, 500))
                    clicks = int(impressions * random.uniform(0.005, 0.03))

                reported_conversions = int(clicks * random.uniform(0.01, 0.08))

                spends.append({
                    'spend_date': current.strftime('%Y-%m-%d'),
                    'campaign_id': campaign['campaign_id'],
                    'platform': platform,
                    'impressions': impressions,
                    'clicks': clicks,
                    'spend_amount': spend,
                    'spend_currency': campaign['budget_currency'],
                    'reported_conversions': reported_conversions,
                })

            current += timedelta(days=1)

    return pd.DataFrame(spends)


def generate_campaign_attributions(campaigns_df, orders_df, order_items_df, google_events_df):
    """Multi-touch attribution: link sessions + orders to campaigns.

    About 40% of orders get attributed (rest are organic / direct / unknown).
    Each attributed order has 1-4 touchpoints over 1-30 days before purchase.
    """
    attributions = []

    # Filter to completed / active campaigns only (can't attribute to draft/cancelled)
    active = campaigns_df[campaigns_df['status'].isin(['active', 'completed', 'paused'])].copy()
    if active.empty:
        return pd.DataFrame()

    active['start_date'] = pd.to_datetime(active['start_date']).dt.date
    active['end_date'] = pd.to_datetime(active['end_date']).dt.date

    # Build a lookup of session_ids and their customer_ids from google events
    sessions_df = (
        google_events_df
        .groupby('session_id')
        .agg(
            customer_id=('customer_id', 'first'),
            session_start=('event_timestamp', 'min'),
        )
        .reset_index()
    )
    session_list = sessions_df.to_dict('records')

    # ~40% of orders get attributed
    attributed_orders = orders_df.sample(frac=0.4, random_state=42).to_dict('records')

    for order in attributed_orders:
        order_id = order['order_id']
        order_date = pd.to_datetime(order['order_date']).date()
        customer_id = order.get('customer_id')

        # Find campaigns active at order time
        candidate_campaigns = active[
            (active['start_date'] <= order_date) & (active['end_date'] >= order_date - timedelta(days=30))
        ]
        if candidate_campaigns.empty:
            continue

        # Pick 1-4 touchpoints across different campaigns
        n_touchpoints = random.choices([1, 2, 3, 4], weights=[50, 30, 15, 5])[0]
        picked = candidate_campaigns.sample(n=min(n_touchpoints, len(candidate_campaigns)))

        # Attribution model for this order
        attribution_type = random.choice(['first_touch', 'last_touch', 'linear', 'time_decay', 'position_based'])

        # Assign touchpoint dates (some before order, most recent ≤1 day before)
        touchpoint_count = len(picked)
        touchpoint_dates = sorted([
            order_date - timedelta(days=random.randint(0, 30))
            for _ in range(touchpoint_count)
        ])

        # Compute weights per model
        if attribution_type == 'first_touch':
            weights = [1.0] + [0.0] * (touchpoint_count - 1)
        elif attribution_type == 'last_touch':
            weights = [0.0] * (touchpoint_count - 1) + [1.0]
        elif attribution_type == 'linear':
            weights = [1.0 / touchpoint_count] * touchpoint_count
        elif attribution_type == 'time_decay':
            raw = [0.5 ** (touchpoint_count - 1 - i) for i in range(touchpoint_count)]
            total = sum(raw)
            weights = [w / total for w in raw]
        else:  # position_based
            if touchpoint_count == 1:
                weights = [1.0]
            elif touchpoint_count == 2:
                weights = [0.5, 0.5]
            else:
                weights = [0.4] + [0.2 / (touchpoint_count - 2)] * (touchpoint_count - 2) + [0.4]

        for i, ((_, campaign), touchpoint_date, weight) in enumerate(zip(picked.iterrows(), touchpoint_dates, weights)):
            # Find an actual session from google events near the touchpoint date (if possible)
            session_id = None
            # Simple random session from events for realism
            if session_list and random.random() < 0.7:  # 70% of attributions have real session
                candidate = random.choice(session_list)
                session_id = candidate['session_id']

            attributions.append({
                'attribution_id': f"ATTR-{uuid.uuid4().hex[:12]}",
                'session_id': session_id,
                'customer_id': customer_id,
                'order_id': order_id,
                'campaign_id': campaign['campaign_id'],
                'touchpoint_date': touchpoint_date.strftime('%Y-%m-%d'),
                'touchpoint_position': i + 1,
                'attribution_type': attribution_type,
                'attribution_weight': round(weight, 4),
                'utm_source': _utm_source(campaign['channel']),
                'utm_medium': _utm_medium(campaign['channel']),
                'utm_campaign': campaign['campaign_name'].lower().replace(' ', '_'),
            })

    # Plus some pre-purchase attributions (awareness touchpoints that didn't convert)
    for _ in range(int(len(attributed_orders) * 0.15)):
        session = random.choice(session_list) if session_list else None
        if not session:
            continue
        candidate_campaign = active.sample(n=1).iloc[0]
        attributions.append({
            'attribution_id': f"ATTR-{uuid.uuid4().hex[:12]}",
            'session_id': session['session_id'],
            'customer_id': session['customer_id'],
            'order_id': None,  # no conversion
            'campaign_id': candidate_campaign['campaign_id'],
            'touchpoint_date': pd.to_datetime(session['session_start']).strftime('%Y-%m-%d'),
            'touchpoint_position': 1,
            'attribution_type': 'first_touch',
            'attribution_weight': 1.0,
            'utm_source': _utm_source(candidate_campaign['channel']),
            'utm_medium': _utm_medium(candidate_campaign['channel']),
            'utm_campaign': candidate_campaign['campaign_name'].lower().replace(' ', '_'),
        })

    return pd.DataFrame(attributions)


def _utm_source(channel):
    mapping = {
        'google_ads': 'google',
        'meta_ads': 'facebook',
        'tiktok_ads': 'tiktok',
        'email': 'newsletter',
        'display': 'display_network',
        'affiliate': 'affiliate',
        'organic_social': 'organic_social',
        'direct_mail': 'direct_mail',
    }
    return mapping.get(channel, 'unknown')


def _utm_medium(channel):
    mapping = {
        'google_ads': 'cpc',
        'meta_ads': 'social',
        'tiktok_ads': 'social',
        'email': 'email',
        'display': 'cpm',
        'affiliate': 'referral',
        'organic_social': 'organic',
        'direct_mail': 'offline',
    }
    return mapping.get(channel, 'other')
