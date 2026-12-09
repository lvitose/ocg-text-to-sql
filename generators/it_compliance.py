"""
IT & Compliance generators: application_incidents, data_subject_requests.
"""

import random
import uuid
from datetime import date, timedelta, datetime

import pandas as pd


AFFECTED_SYSTEMS = [
    'checkout', 'product_search', 'payment', 'inventory',
    'shipping', 'email', 'auth', 'homepage', 'cart',
]

SEVERITIES = [
    ('sev1_critical', 0.08),
    ('sev2_major', 0.22),
    ('sev3_minor', 0.45),
    ('sev4_low', 0.25),
]

ROOT_CAUSE_CATEGORIES = [
    'deployment', 'database', 'third_party', 'network',
    'capacity', 'config_change', 'human_error',
]

ROOT_CAUSE_TEMPLATES = {
    'deployment': [
        'Bad release caused 500 errors on {system}',
        'Rolled back v{ver} after {system} regression',
        'Deployment introduced memory leak in {system}',
    ],
    'database': [
        'Slow query on {system} table caused timeouts',
        'Database replica lag spiked during {system} peak load',
        'Deadlock in {system} transaction isolation',
    ],
    'third_party': [
        '{system} depends on Stripe which had outage',
        'Google Maps API rate-limited our {system}',
        'Cloudflare issue affected {system} traffic',
    ],
    'network': [
        'AWS AZ network partition affected {system}',
        'DNS resolution failure for {system} backend',
    ],
    'capacity': [
        'Traffic spike exhausted {system} connection pool',
        '{system} disk filled up during log rotation',
    ],
    'config_change': [
        'Feature flag flip broke {system}',
        'Misconfigured {system} autoscaling caused instance churn',
    ],
    'human_error': [
        'Engineer accidentally dropped {system} table',
        'Wrong config pushed to {system} production',
    ],
}


def generate_application_incidents(employees_df, start_date, end_date, n_incidents=45):
    """~45 incidents over the data period, realistic distribution by severity."""
    incidents = []

    # Eligible commanders: engineers + managers
    commanders = employees_df[
        employees_df['role'].isin(['engineer', 'executive', 'warehouse_supervisor', 'data_analyst'])
    ]['employee_id'].tolist()

    total_days = (end_date - start_date).days

    for i in range(n_incidents):
        # Random timestamp within period
        offset_days = random.randint(0, total_days)
        incident_date = start_date + timedelta(days=offset_days)
        started_at = datetime.combine(incident_date, datetime.min.time()) + timedelta(
            hours=random.randint(0, 23), minutes=random.randint(0, 59)
        )

        # Severity
        sev_names = [s[0] for s in SEVERITIES]
        sev_weights = [s[1] for s in SEVERITIES]
        severity = random.choices(sev_names, weights=sev_weights)[0]

        # Duration depends on severity
        if severity == 'sev1_critical':
            duration_mins = random.randint(15, 180)
        elif severity == 'sev2_major':
            duration_mins = random.randint(30, 480)
        elif severity == 'sev3_minor':
            duration_mins = random.randint(10, 240)
        else:
            duration_mins = random.randint(5, 120)

        detected_delay_mins = random.randint(1, 25)
        detected_at = started_at + timedelta(minutes=detected_delay_mins)
        resolved_at = started_at + timedelta(minutes=duration_mins)

        affected = random.choice(AFFECTED_SYSTEMS)
        root_cause = random.choice(ROOT_CAUSE_CATEGORIES)
        summary_template = random.choice(ROOT_CAUSE_TEMPLATES[root_cause])
        summary = summary_template.format(system=affected, ver=random.randint(100, 500))

        # Orders and revenue impact only for sev1/sev2 affecting revenue-facing systems
        orders_impacted = 0
        revenue_impact = 0.0
        if severity in ('sev1_critical', 'sev2_major') and affected in ('checkout', 'payment', 'cart'):
            # Rough estimate: 5-30 orders/hour of normal traffic
            orders_lost = int((duration_mins / 60) * random.uniform(5, 30))
            orders_impacted = orders_lost
            revenue_impact = round(orders_lost * random.uniform(85, 150), 2)  # avg order ~100 CHF

        # Postmortem URL only for sev1/sev2
        postmortem_url = None
        if severity in ('sev1_critical', 'sev2_major'):
            postmortem_url = f"https://internal.ocg.ch/incidents/INC-{incident_date.year}-{i+1:04d}"

        commander_id = random.choice(commanders) if severity != 'sev4_low' else (random.choice(commanders) if random.random() < 0.3 else None)

        incidents.append({
            'incident_id': f"INC-{uuid.uuid4().hex[:10]}",
            'incident_number': f"INC-{incident_date.year}-{i+1:04d}",
            'affected_system': affected,
            'severity': severity,
            'started_at': started_at.strftime('%Y-%m-%d %H:%M:%S'),
            'detected_at': detected_at.strftime('%Y-%m-%d %H:%M:%S'),
            'resolved_at': resolved_at.strftime('%Y-%m-%d %H:%M:%S'),
            'duration_minutes': round(duration_mins, 1),
            'root_cause_category': root_cause,
            'root_cause_summary': summary,
            'incident_commander': commander_id,
            'orders_impacted': orders_impacted,
            'revenue_impact_chf': revenue_impact,
            'postmortem_url': postmortem_url,
        })

    return pd.DataFrame(incidents)


def generate_data_subject_requests(employees_df, customers_df, start_date, end_date, n_requests=120):
    """GDPR / FADP requests from customers."""
    requests = []

    privacy_officers = employees_df[
        employees_df['role'].isin(['hr_specialist', 'finance_analyst', 'data_analyst', 'executive'])
    ]['employee_id'].tolist()

    request_types_weights = {
        'access': 45,          # most common — "send me my data"
        'erasure': 25,         # right to be forgotten
        'rectification': 15,   # correct my data
        'portability': 8,
        'objection': 5,
        'restriction': 2,
    }

    type_to_basis = {
        'access': 'gdpr_art_15',
        'erasure': 'gdpr_art_17',
        'rectification': 'gdpr_art_16',
        'portability': 'gdpr_art_20',
        'objection': 'gdpr_art_21',
        'restriction': 'gdpr_art_18',
    }

    customer_ids = customers_df['customer_id'].tolist()
    total_days = (end_date - start_date).days

    for _ in range(n_requests):
        offset_days = random.randint(0, total_days)
        submitted_date = start_date + timedelta(days=offset_days)
        submitted_at = datetime.combine(submitted_date, datetime.min.time()) + timedelta(
            hours=random.randint(8, 22)
        )

        req_type = random.choices(
            list(request_types_weights.keys()),
            weights=list(request_types_weights.values())
        )[0]

        # Legal basis — 90% GDPR, 8% Swiss FADP, 2% other
        basis_choice = random.choices(['gdpr', 'fadp', 'ccpa'], weights=[90, 8, 2])[0]
        if basis_choice == 'gdpr':
            legal_basis = type_to_basis[req_type]
        else:
            legal_basis = 'swiss_fadp' if basis_choice == 'fadp' else 'ccpa'

        # 85% verified customers, 15% anonymous
        if random.random() < 0.85 and customer_ids:
            customer_id = random.choice(customer_ids)
            # Fake email from customer data if possible
            cust_row = customers_df[customers_df['customer_id'] == customer_id].iloc[0]
            submitter_email = cust_row.get('email', f'customer_{customer_id}@example.com')
        else:
            customer_id = None
            submitter_email = f"anonymous_{uuid.uuid4().hex[:8]}@protonmail.com"

        # Due date: GDPR = 30 days
        due_date = submitted_date + timedelta(days=30)

        # Status progression
        days_since = (date.today() - submitted_date).days
        if days_since < 5:
            status = random.choice(['received', 'pending_verification'])
            completed_at = None
            records_affected = 0
            rejection_reason = None
        elif days_since < 30:
            status = random.choice(['verified', 'in_progress', 'in_progress'])
            completed_at = None
            records_affected = 0
            rejection_reason = None
        else:
            # Resolved one way or another
            outcome = random.choices(
                ['completed', 'completed', 'completed', 'rejected'],
                weights=[70, 15, 10, 5]
            )[0]
            status = outcome
            if status == 'completed':
                completed_days = random.randint(3, 28)
                completed_at = (submitted_at + timedelta(days=completed_days)).strftime('%Y-%m-%d %H:%M:%S')
                # Records affected depends on request type
                if req_type == 'access':
                    records_affected = random.randint(5, 80)
                elif req_type == 'erasure':
                    records_affected = random.randint(10, 150)
                elif req_type == 'rectification':
                    records_affected = random.randint(1, 5)
                else:
                    records_affected = random.randint(1, 20)
                rejection_reason = None
            else:
                completed_at = None
                records_affected = 0
                rejection_reason = random.choice([
                    'identity_not_verified', 'no_matching_data',
                    'legal_exception_applies', 'duplicate_request',
                ])

        requests.append({
            'request_id': f"DSR-{uuid.uuid4().hex[:10]}",
            'request_type': req_type,
            'legal_basis': legal_basis,
            'customer_id': customer_id,
            'submitter_email': submitter_email,
            'submitted_at': submitted_at.strftime('%Y-%m-%d %H:%M:%S'),
            'received_channel': random.choices(
                ['email', 'web_form', 'postal_mail', 'phone'],
                weights=[55, 35, 7, 3]
            )[0],
            'status': status,
            'due_date': due_date.strftime('%Y-%m-%d'),
            'completed_at': completed_at,
            'assigned_to': random.choice(privacy_officers),
            'rejection_reason': rejection_reason,
            'records_affected': records_affected,
        })

    return pd.DataFrame(requests)
