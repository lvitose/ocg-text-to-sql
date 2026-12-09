"""
CRM / Salesforce-style generators: crm_leads, crm_opportunities, crm_activities,
crm_quotes, crm_contracts, crm_pipeline_history.

Reads existing OCG data (g_customer_analytics, employees) and produces
realistic B2B sales pipeline data with proper FK integrity.
"""

import random
import uuid
from datetime import date, timedelta, datetime

import pandas as pd
from faker import Faker

_faker = Faker(['en_US', 'de_CH', 'fr_CH'])

INDUSTRIES = ['Technology', 'Retail', 'Manufacturing', 'Healthcare',
              'Financial Services', 'Education', 'Media', 'Hospitality']
COMPANY_SIZES = ['SMB', 'SMB', 'SMB', 'Mid-Market', 'Mid-Market', 'Enterprise']
LEAD_SOURCES = ['web', 'referral', 'event', 'partner', 'cold_call', 'social_media', 'trade_show']
LEAD_STATUSES = ['new', 'contacted', 'qualified', 'converted', 'lost', 'nurturing']
OPP_STAGES = ['prospecting', 'qualification', 'proposal', 'negotiation', 'closed_won', 'closed_lost']
DEAL_TYPES = ['new_business', 'new_business', 'new_business', 'upsell', 'renewal', 'cross_sell']
LOSS_REASONS = ['price', 'feature', 'timing', 'competitor', 'no_decision']
FORECAST_MAP = {'prospecting': 'pipeline', 'qualification': 'pipeline',
                'proposal': 'best_case', 'negotiation': 'commit',
                'closed_won': 'closed', 'closed_lost': 'closed'}
PROB_MAP = {'prospecting': 10, 'qualification': 25, 'proposal': 50,
            'negotiation': 75, 'closed_won': 100, 'closed_lost': 0}
ACTIVITY_TYPES = ['call', 'email', 'meeting', 'demo', 'follow_up', 'site_visit', 'webinar']
ACTIVITY_OUTCOMES = ['positive', 'neutral', 'negative', 'no_answer']
COUNTRIES = ['CH', 'DE', 'AT', 'FR', 'IT', 'US', 'GB']
RECORD_TYPES_LEAD = ['standard', 'partner_referred', 'marketing_qualified', 'sales_qualified']
UTM_SOURCES = ['google', 'facebook', 'linkedin', 'newsletter', 'direct', 'partner_site']
UTM_MEDIUMS = ['cpc', 'organic', 'social', 'email', 'referral']


def _sf_id():
    return ''.join(random.choices('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz', k=18))


def _sales_reps(employees_df):
    """Get employee_ids of sales reps and account managers."""
    return employees_df[
        employees_df['role'].isin(['sales_rep', 'account_manager', 'executive'])
    ]['employee_id'].tolist()


def generate_leads(customers_df, employees_df, start_date, end_date, n_leads=800):
    """Generate ~800 leads with ~40% conversion rate to customers."""
    leads = []
    sales_reps = _sales_reps(employees_df)
    customer_ids = customers_df['customer_id'].tolist()
    total_days = (end_date - start_date).days

    # Pre-assign which leads will convert (~40%)
    convert_indices = set(random.sample(range(n_leads), int(n_leads * 0.40)))

    for i in range(n_leads):
        lead_id = f"LEAD-{i+1:05d}"
        created_offset = random.randint(0, total_days)
        created_date = start_date + timedelta(days=created_offset)
        source = random.choice(LEAD_SOURCES)

        will_convert = i in convert_indices
        if will_convert:
            status = 'converted'
            converted_delay = random.randint(14, 90)
            converted_date = min(created_date + timedelta(days=converted_delay), end_date)
            converted_customer = random.choice(customer_ids)
        else:
            status = random.choices(
                ['new', 'contacted', 'qualified', 'lost', 'nurturing'],
                weights=[15, 20, 15, 35, 15]
            )[0]
            converted_date = None
            converted_customer = None

        score = random.randint(60, 95) if will_convert else random.randint(10, 70)
        is_deleted = random.random() < 0.02

        leads.append({
            'lead_id': lead_id,
            'first_name': _faker.first_name(),
            'last_name': _faker.last_name(),
            'email': _faker.email(),
            'company': _faker.company(),
            'title': random.choice(['CTO', 'Head of Procurement', 'VP Engineering',
                                     'Marketing Director', 'COO', 'Buyer', 'IT Manager',
                                     'Operations Lead', 'CFO', 'Product Manager']),
            'phone': _faker.phone_number(),
            'industry': random.choice(INDUSTRIES),
            'annual_revenue_estimate': round(random.uniform(500000, 50000000), 2),
            'company_size': random.choice(COMPANY_SIZES),
            'country': random.choice(COUNTRIES),
            'lead_source': source,
            'status': status,
            'lead_score': score,
            'owner_id': random.choice(sales_reps),
            'converted_date': converted_date.strftime('%Y-%m-%d') if converted_date else None,
            'converted_to_customer_id': converted_customer,
            'converted_opportunity_id': None,  # filled after opportunities generated
            'utm_source': random.choice(UTM_SOURCES) if source == 'web' else None,
            'utm_medium': random.choice(UTM_MEDIUMS) if source == 'web' else None,
            'utm_campaign': f"campaign_{random.randint(1,50):03d}" if source == 'web' else None,
            'sf_record_id': _sf_id(),
            'is_deleted': is_deleted,
            'record_type': random.choice(RECORD_TYPES_LEAD),
            'created_date': created_date.strftime('%Y-%m-%d'),
            'created_by': random.choice(sales_reps),
            'last_modified_date': (created_date + timedelta(days=random.randint(0, 30))).strftime('%Y-%m-%d'),
            'last_modified_by': random.choice(sales_reps),
            'email_bounced_date': (created_date + timedelta(days=random.randint(1, 10))).strftime('%Y-%m-%d') if random.random() < 0.05 else None,
            'photo_url': f"https://crm.ocg.ch/photos/{lead_id}.jpg" if random.random() < 0.3 else None,
        })

    return pd.DataFrame(leads)


def generate_opportunities(leads_df, customers_df, employees_df, start_date, end_date):
    """Generate opportunities from converted leads + some direct-created ones."""
    opps = []
    sales_reps = _sales_reps(employees_df)
    customer_ids = customers_df['customer_id'].tolist()
    converted_leads = leads_df[leads_df['status'] == 'converted'].to_dict('records')

    opp_counter = 0

    # Opportunities from converted leads (~320 from leads)
    for lead in converted_leads:
        opp_counter += 1
        opp_id = f"OPP-{opp_counter:05d}"
        created = pd.to_datetime(lead['converted_date']).date() if lead['converted_date'] else start_date + timedelta(days=random.randint(0, 200))

        # Stage progression — win rate ~60%
        will_win = random.random() < 0.60
        final_stage = 'closed_won' if will_win else 'closed_lost'
        cycle_days = random.randint(30, 120)
        close_date = min(created + timedelta(days=cycle_days), end_date)

        amount = round(random.uniform(5000, 50000), 2)
        deal_type = random.choice(DEAL_TYPES)

        opp = _build_opportunity(
            opp_id, lead['converted_to_customer_id'] or random.choice(customer_ids),
            final_stage, amount, deal_type, created, close_date, sales_reps,
            lead_id=lead['lead_id'], lead_source=lead['lead_source'],
            will_win=will_win
        )
        opps.append(opp)

    # Additional direct-created opportunities (~180 without leads)
    for _ in range(180):
        opp_counter += 1
        opp_id = f"OPP-{opp_counter:05d}"
        created = start_date + timedelta(days=random.randint(0, (end_date - start_date).days))
        will_win = random.random() < 0.55
        final_stage = 'closed_won' if will_win else 'closed_lost'

        # Some are still open (created recently)
        if (end_date - created).days < 60 and random.random() < 0.4:
            final_stage = random.choice(['prospecting', 'qualification', 'proposal', 'negotiation'])

        cycle_days = random.randint(30, 120) if 'closed' in final_stage else 0
        close_date = min(created + timedelta(days=cycle_days), end_date) if 'closed' in final_stage else None

        amount = round(random.uniform(5000, 50000), 2)
        opp = _build_opportunity(
            opp_id, random.choice(customer_ids), final_stage, amount,
            random.choice(DEAL_TYPES), created, close_date, sales_reps,
            will_win='closed_won' in final_stage if final_stage else False
        )
        opps.append(opp)

    opps_df = pd.DataFrame(opps)

    # Back-fill converted_opportunity_id on leads
    opp_from_lead = {o['lead_id']: o['opportunity_id'] for o in opps if o.get('lead_id')}
    leads_df = leads_df.copy()
    leads_df['converted_opportunity_id'] = leads_df['lead_id'].map(opp_from_lead)

    return opps_df, leads_df


def _build_opportunity(opp_id, customer_id, final_stage, amount, deal_type,
                       created, close_date, sales_reps, lead_id=None,
                       lead_source=None, will_win=False):
    owner = random.choice(sales_reps)
    created_dt = created if isinstance(created, date) else created.date() if hasattr(created, 'date') else created

    return {
        'opportunity_id': opp_id,
        'opportunity_name': f"{_faker.company()} - {random.choice(['Enterprise License', 'Platform Deal', 'Service Agreement', 'Product Bundle', 'Annual Subscription'])} {created_dt.year}",
        'customer_id': customer_id,
        'stage': final_stage,
        'amount': amount,
        'currency': random.choice(['CHF', 'CHF', 'CHF', 'EUR', 'USD']),
        'probability': PROB_MAP.get(final_stage, 50),
        'forecast_category': FORECAST_MAP.get(final_stage, 'pipeline'),
        'expected_close_date': (close_date or created_dt + timedelta(days=90)).strftime('%Y-%m-%d') if close_date or True else None,
        'actual_close_date': close_date.strftime('%Y-%m-%d') if close_date and 'closed' in final_stage else None,
        'deal_type': deal_type,
        'owner_id': owner,
        'lead_id': lead_id,
        'lead_source': lead_source or random.choice(LEAD_SOURCES),
        'competitor_name': random.choice([None, None, 'CompetitorA', 'CompetitorB', 'CompetitorC', 'Internal Solution']),
        'loss_reason': random.choice(LOSS_REASONS) if final_stage == 'closed_lost' else None,
        'next_step_description': random.choice([
            'Schedule demo with CTO', 'Send revised proposal', 'Negotiate pricing',
            'Technical evaluation', 'Legal review', 'Final sign-off', None
        ]) if 'closed' not in final_stage else None,
        'contract_term_months': random.choice([12, 12, 24, 36]) if deal_type != 'cross_sell' else None,
        'payment_terms': random.choice(['NET30', 'NET60', 'annual_upfront', 'quarterly']),
        'days_in_pipeline': (close_date - created_dt).days if close_date and 'closed' in final_stage else (date(2026, 2, 10) - created_dt).days,
        'days_since_last_activity': random.randint(0, 30),
        'sf_record_id': _sf_id(),
        'is_deleted': random.random() < 0.01,
        'record_type_id': random.choice(['standard', 'partner_deal', 'channel_deal']),
        'created_date': created_dt.strftime('%Y-%m-%d'),
        'created_by': owner,
        'last_modified_date': (created_dt + timedelta(days=random.randint(0, 60))).strftime('%Y-%m-%d'),
        'last_modified_by': owner,
        'system_modstamp': (created_dt + timedelta(days=random.randint(0, 60))).strftime('%Y-%m-%d %H:%M:%S'),
        'last_activity_date': (created_dt + timedelta(days=random.randint(0, 45))).strftime('%Y-%m-%d'),
        'fiscal_quarter': f"Q{(created_dt.month - 1) // 3 + 1}",
        'fiscal_year': str(created_dt.year),
        'has_open_activity': random.choice([True, False]),
        'last_referenced_date': (created_dt + timedelta(days=random.randint(0, 90))).strftime('%Y-%m-%d'),
    }


def generate_activities(leads_df, opportunities_df, customers_df, employees_df):
    """Generate ~3000 sales activities across leads and opportunities."""
    activities = []
    sales_reps = _sales_reps(employees_df)
    customer_ids = customers_df['customer_id'].tolist()

    act_counter = 0

    # Activities on opportunities (~80% of total)
    for _, opp in opportunities_df.iterrows():
        n_acts = random.randint(3, 12)
        opp_created = pd.to_datetime(opp['created_date']).date()
        for j in range(n_acts):
            act_counter += 1
            act_date = opp_created + timedelta(days=random.randint(0, 90))
            act_type = random.choices(ACTIVITY_TYPES, weights=[25, 30, 20, 10, 10, 3, 2])[0]
            duration = {'call': random.randint(10, 45), 'email': random.randint(5, 15),
                        'meeting': random.randint(30, 60), 'demo': random.randint(45, 90),
                        'follow_up': random.randint(5, 20), 'site_visit': random.randint(60, 180),
                        'webinar': random.randint(30, 60)}.get(act_type, 15)

            activities.append({
                'activity_id': f"ACT-{act_counter:06d}",
                'activity_type': act_type,
                'subject': f"{act_type.replace('_', ' ').title()} - {opp['opportunity_name'][:40]}",
                'description': _faker.sentence(),
                'related_to_type': 'opportunity',
                'related_to_id': opp['opportunity_id'],
                'owner_id': opp['owner_id'],
                'activity_date': act_date.strftime('%Y-%m-%d'),
                'start_time': f"{act_date} {random.randint(8,17):02d}:{random.choice(['00','15','30','45'])}:00",
                'end_time': None,
                'duration_minutes': duration,
                'status': random.choices(['completed', 'scheduled', 'cancelled', 'no_show'], weights=[70, 15, 10, 5])[0],
                'priority': random.choices(['high', 'normal', 'low'], weights=[15, 70, 15])[0],
                'outcome': random.choice(ACTIVITY_OUTCOMES) if random.random() < 0.8 else None,
                'is_deleted': False,
                'created_date': act_date.strftime('%Y-%m-%d'),
                'created_by': opp['owner_id'],
                'last_modified_date': act_date.strftime('%Y-%m-%d'),
                'reminder_set': random.random() < 0.3,
                'reminder_datetime': None,
                'is_recurring': random.random() < 0.05,
                'call_recording_url': f"https://calls.ocg.ch/rec/{act_counter}.mp3" if act_type == 'call' and random.random() < 0.6 else None,
            })

    # Activities on leads (~20%)
    for _, lead in leads_df.sample(frac=0.3).iterrows():
        act_counter += 1
        created = pd.to_datetime(lead['created_date']).date()
        activities.append({
            'activity_id': f"ACT-{act_counter:06d}",
            'activity_type': random.choice(['call', 'email', 'email', 'follow_up']),
            'subject': f"Lead outreach - {lead['company'][:30]}",
            'description': _faker.sentence(),
            'related_to_type': 'lead',
            'related_to_id': lead['lead_id'],
            'owner_id': lead['owner_id'],
            'activity_date': (created + timedelta(days=random.randint(1, 14))).strftime('%Y-%m-%d'),
            'start_time': None,
            'end_time': None,
            'duration_minutes': random.randint(5, 30),
            'status': 'completed',
            'priority': 'normal',
            'outcome': random.choice(ACTIVITY_OUTCOMES),
            'is_deleted': False,
            'created_date': created.strftime('%Y-%m-%d'),
            'created_by': lead['owner_id'],
            'last_modified_date': created.strftime('%Y-%m-%d'),
            'reminder_set': False,
            'reminder_datetime': None,
            'is_recurring': False,
            'call_recording_url': None,
        })

    return pd.DataFrame(activities)


def generate_quotes(opportunities_df, customers_df, employees_df):
    """Generate ~700 quotes for opportunities that reached proposal+ stage."""
    quotes = []
    sales_reps = _sales_reps(employees_df)
    qt_counter = 0

    quotable = opportunities_df[
        opportunities_df['stage'].isin(['proposal', 'negotiation', 'closed_won', 'closed_lost'])
    ]

    for _, opp in quotable.iterrows():
        n_versions = random.choices([1, 2, 3], weights=[60, 30, 10])[0]
        opp_created = pd.to_datetime(opp['created_date']).date()

        for v in range(n_versions):
            qt_counter += 1
            quote_date = opp_created + timedelta(days=random.randint(14, 60) + v * 7)
            amount = float(opp['amount']) * random.uniform(0.9, 1.1)
            discount = random.choice([0, 0, 5, 10, 15, 20])
            subtotal = round(amount, 2)
            discount_amt = round(subtotal * discount / 100, 2)
            tax = round((subtotal - discount_amt) * 0.077, 2)
            shipping = round(random.uniform(0, 200), 2) if random.random() < 0.3 else 0
            total = round(subtotal - discount_amt + tax + shipping, 2)

            # Status depends on stage
            if opp['stage'] == 'closed_won' and v == n_versions - 1:
                status = 'accepted'
                accepted_date = (quote_date + timedelta(days=random.randint(3, 21))).strftime('%Y-%m-%d')
            elif opp['stage'] == 'closed_lost':
                status = random.choice(['rejected', 'expired'])
                accepted_date = None
            else:
                status = random.choice(['draft', 'sent', 'sent'])
                accepted_date = None

            sent_date = (quote_date + timedelta(days=random.randint(0, 3))).strftime('%Y-%m-%d') if status != 'draft' else None

            quotes.append({
                'quote_id': f"QT-{qt_counter:05d}",
                'quote_number': f"Q-{quote_date.year}-{qt_counter:05d}",
                'opportunity_id': opp['opportunity_id'],
                'customer_id': opp['customer_id'],
                'subtotal': subtotal,
                'discount_percent': discount,
                'discount_amount': discount_amt,
                'tax_amount': tax,
                'shipping_cost': shipping,
                'total_amount': total,
                'currency': opp['currency'],
                'status': status,
                'quote_date': quote_date.strftime('%Y-%m-%d'),
                'sent_date': sent_date,
                'accepted_date': accepted_date,
                'expiry_date': (quote_date + timedelta(days=random.choice([30, 60, 90]))).strftime('%Y-%m-%d'),
                'valid_days': random.choice([30, 60, 90]),
                'version_number': v + 1,
                'is_primary_quote': v == n_versions - 1,
                'contact_name': _faker.name(),
                'contact_email': _faker.email(),
                'payment_terms': opp.get('payment_terms', 'NET30'),
                'notes': _faker.sentence() if random.random() < 0.3 else None,
                'owner_id': opp['owner_id'],
                'sf_record_id': _sf_id(),
                'is_deleted': False,
                'created_date': quote_date.strftime('%Y-%m-%d'),
                'last_modified_date': quote_date.strftime('%Y-%m-%d'),
                'created_by': opp['owner_id'],
                'pdf_generated_url': f"https://crm.ocg.ch/quotes/{qt_counter}.pdf" if status != 'draft' else None,
            })

    return pd.DataFrame(quotes)


def generate_contracts(opportunities_df, employees_df):
    """Generate ~300 contracts from won opportunities."""
    contracts = []
    sales_reps = _sales_reps(employees_df)
    ctr_counter = 0

    won = opportunities_df[opportunities_df['stage'] == 'closed_won']

    for _, opp in won.iterrows():
        if random.random() < 0.05:  # 5% of wins don't get a formal contract
            continue
        ctr_counter += 1
        close_date = pd.to_datetime(opp['actual_close_date']).date() if opp.get('actual_close_date') else pd.to_datetime(opp['created_date']).date() + timedelta(days=60)
        raw_term = opp.get('contract_term_months')
        term = int(raw_term) if pd.notna(raw_term) and raw_term else random.choice([12, 24])
        start = close_date + timedelta(days=random.randint(1, 14))
        end = start + timedelta(days=term * 30)
        value_annual = float(opp['amount'])
        value_total = round(value_annual * (term / 12), 2)

        # Status based on dates
        today = date(2026, 2, 10)
        if end < today:
            status = random.choice(['expired', 'renewed'])
        elif start > today:
            status = 'draft'
        else:
            status = 'active'

        contracts.append({
            'contract_id': f"CTR-{ctr_counter:05d}",
            'contract_number': f"C-{start.year}-{ctr_counter:05d}",
            'customer_id': opp['customer_id'],
            'opportunity_id': opp['opportunity_id'],
            'start_date': start.strftime('%Y-%m-%d'),
            'end_date': end.strftime('%Y-%m-%d'),
            'value_annual': round(value_annual, 2),
            'value_total': value_total,
            'currency': opp['currency'],
            'billing_frequency': random.choice(['monthly', 'quarterly', 'annual', 'one_time']),
            'status': status,
            # Draft contracts have not been signed — leave signing fields NULL.
            # Without this, "WHERE signed_date IS NOT NULL" silently includes
            # drafts and gives a different answer than "WHERE status != 'draft'",
            # producing benchmark ambiguity (multiple valid SQL solutions).
            'signed_date': close_date.strftime('%Y-%m-%d') if status != 'draft' else None,
            'signed_by_customer': _faker.name() if status != 'draft' else None,
            'signed_by_employee_id': opp['owner_id'] if status != 'draft' else None,
            'activated_date': start.strftime('%Y-%m-%d') if status != 'draft' else None,
            'auto_renew': random.random() < 0.6,
            'renewal_date': end.strftime('%Y-%m-%d') if status == 'active' else None,
            'renewal_term_months': term,
            'termination_notice_days': random.choice([30, 60, 90]),
            'billing_street': _faker.street_address(),
            'billing_city': _faker.city(),
            'billing_zip': _faker.postcode(),
            'billing_country': random.choice(['CH', 'DE', 'AT', 'FR']),
            'sf_record_id': _sf_id(),
            'is_deleted': False,
            'created_date': close_date.strftime('%Y-%m-%d'),
            'last_modified_date': close_date.strftime('%Y-%m-%d'),
            'created_by': opp['owner_id'],
            'special_terms': _faker.sentence() if random.random() < 0.15 else None,
        })

    return pd.DataFrame(contracts)


def generate_pipeline_history(opportunities_df, employees_df):
    """Generate ~2000 stage change records for pipeline velocity analysis."""
    history = []
    hist_counter = 0

    stage_order = ['prospecting', 'qualification', 'proposal', 'negotiation']

    for _, opp in opportunities_df.iterrows():
        final = opp['stage']
        created = pd.to_datetime(opp['created_date']).date()
        owner = opp['owner_id']

        # Determine how many stages this opp went through
        if final == 'closed_won':
            stages = stage_order + ['closed_won']
        elif final == 'closed_lost':
            exit_point = random.randint(1, len(stage_order))
            stages = stage_order[:exit_point] + ['closed_lost']
        else:
            idx = stage_order.index(final) if final in stage_order else 0
            stages = stage_order[:idx + 1]

        current_date = created
        prev_stage = None

        for stage in stages:
            hist_counter += 1
            days_in = random.randint(3, 25) if prev_stage else 0
            current_date = current_date + timedelta(days=days_in)

            history.append({
                'history_id': f"PH-{hist_counter:06d}",
                'opportunity_id': opp['opportunity_id'],
                'from_stage': prev_stage,
                'to_stage': stage,
                'changed_date': current_date.strftime('%Y-%m-%d'),
                'changed_by_id': owner,
                'days_in_previous_stage': days_in if prev_stage else None,
                'amount_at_change': float(opp['amount']) * random.uniform(0.85, 1.15),
                'probability_at_change': PROB_MAP.get(stage, 50),
                'sf_record_id': _sf_id(),
                'created_date': current_date.strftime('%Y-%m-%d'),
                'is_deleted': False,
            })
            prev_stage = stage

    return pd.DataFrame(history)
