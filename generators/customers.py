"""
Customer generator for g_customer_analytics table.

Generates realistic customer profiles with:
- Demographics (name, email, address, etc.)
- Geographic data
- Segmentation flags (high_returner, loyal, one-time)
- Lifetime metrics (calculated after orders are generated)
"""

import random
from datetime import timedelta
import pandas as pd
from faker import Faker

from . import config
from . import utils

fake = Faker()


def generate_geographic_data(country_iso):
    """
    Generate realistic geographic data based on country.

    Args:
        country_iso: Country ISO code (US, CH, DE, GB)

    Returns:
        Dict with city, zipcode, latitude, longitude, region_cd
    """
    # Set Faker locale based on country
    if country_iso == 'CH':
        fake_local = Faker('de_CH')
        city = fake_local.city()
        zipcode = fake_local.postcode()
        # Swiss cantons
        region_cd = random.choice(['ZH', 'BE', 'LU', 'UR', 'SZ', 'OW', 'NW', 'GL', 'ZG', 'FR', 'SO', 'BS', 'BL', 'SH', 'AR', 'AI', 'SG', 'GR', 'AG', 'TG', 'TI', 'VD', 'VS', 'NE', 'GE', 'JU'])
        # Approximate Swiss coordinates
        latitude = round(random.uniform(45.8, 47.8), 6)
        longitude = round(random.uniform(5.9, 10.5), 6)

    elif country_iso == 'DE':
        fake_local = Faker('de_DE')
        city = fake_local.city()
        zipcode = fake_local.postcode()
        # German states (abbreviated)
        region_cd = random.choice(['BW', 'BY', 'BE', 'BB', 'HB', 'HH', 'HE', 'MV', 'NI', 'NW', 'RP', 'SL', 'SN', 'ST', 'SH', 'TH'])
        latitude = round(random.uniform(47.3, 54.9), 6)
        longitude = round(random.uniform(5.9, 15.0), 6)

    elif country_iso == 'GB':
        fake_local = Faker('en_GB')
        city = fake_local.city()
        zipcode = fake_local.postcode()
        # UK regions
        region_cd = random.choice(['ENG', 'SCT', 'WLS', 'NIR'])
        latitude = round(random.uniform(50.0, 58.6), 6)
        longitude = round(random.uniform(-7.6, 1.8), 6)

    else:  # US
        fake_local = Faker('en_US')
        city = fake_local.city()
        zipcode = fake_local.postcode()
        # US states (abbreviated)
        region_cd = fake_local.state_abbr()
        latitude = round(random.uniform(25.0, 49.0), 6)
        longitude = round(random.uniform(-125.0, -66.0), 6)

    return {
        'city': city,
        'zipcode': zipcode,
        'region_cd': region_cd,
        'latitude': latitude,
        'longitude': longitude
    }


def determine_customer_segment(customer_idx, num_customers):
    """
    Determine customer segment based on configured distributions.

    Args:
        customer_idx: Index of customer (for deterministic assignment)
        num_customers: Total number of customers

    Returns:
        Dict with segment flags
    """
    # Calculate segment boundaries
    num_high_returner = int(num_customers * config.HIGH_RETURNER_PCT)
    num_loyal = int(num_customers * config.LOYAL_CUSTOMER_PCT)
    num_one_time = int(num_customers * config.ONE_TIME_BUYER_PCT)

    is_high_returner = customer_idx < num_high_returner
    is_loyal = num_high_returner <= customer_idx < (num_high_returner + num_loyal)
    is_one_time = (num_high_returner + num_loyal) <= customer_idx < (num_high_returner + num_loyal + num_one_time)

    return {
        '_is_high_returner': is_high_returner,
        '_is_loyal': is_loyal,
        '_is_one_time': is_one_time
    }


def generate_customers(num_customers: int = config.NUM_CUSTOMERS) -> pd.DataFrame:
    """
    Generate customer DataFrame.

    Args:
        num_customers: Number of customers to generate

    Returns:
        DataFrame with customer data (lifetime metrics initially NULL)
    """
    print(f"Generating {num_customers} customers...")

    customers = []

    for i in range(num_customers):
        # Determine segment
        segment = determine_customer_segment(i, num_customers)

        # Generate basic identity
        first_name = fake.first_name()
        last_name = fake.last_name()
        email = f"{first_name.lower()}.{last_name.lower()}{random.randint(1, 999)}@example.com"

        # 70% registered, 30% guest
        is_registered = random.random() < 0.7
        customer_source = 'registered' if is_registered else 'guest'

        # Subscriber ID for registered users
        subscriber_id = utils.generate_uuid_short(config.CUSTOMER_PREFIX) if is_registered else None

        # Persona ID (always present)
        primary_persona_id = utils.generate_uuid_short(config.PERSONA_PREFIX)

        # Emails array (usually just one email)
        emails = [email]

        # Gender
        gender = utils.weighted_choice(config.GENDERS, config.GENDER_WEIGHTS)

        # Date of birth (age 18-80)
        age = random.randint(config.AGE_MIN, config.AGE_MAX)
        date_of_birth = config.END_DATE - timedelta(days=age * 365)

        # Account creation date (random within date range)
        if is_registered:
            account_creation = utils.random_date(config.START_DATE, config.END_DATE)
        else:
            account_creation = None

        # Phone numbers
        phone = fake.phone_number()
        mobile_phone = phone if random.random() < 0.7 else None

        # Geographic data
        country_iso = utils.weighted_choice(config.COUNTRIES, config.COUNTRY_WEIGHTS)
        geo_data = generate_geographic_data(country_iso)

        street = fake.street_address()

        customers.append({
            # Identifiers
            'customer_id': email,  # Email is PK
            'subscriber_id': subscriber_id,
            'primary_persona_id': primary_persona_id,
            'emails': utils.serialize_array_to_json(emails),
            'customer_source': customer_source,

            # Demographics
            'firstname': first_name,
            'lastname': last_name,
            'gender': gender,
            'date_of_birth': date_of_birth,
            'account_creation': account_creation,
            'phone': phone,
            'mobile_phone': mobile_phone,

            # Address
            'street': street,
            'city': geo_data['city'],
            'zipcode': geo_data['zipcode'],
            'countryiso': country_iso,
            'latitude': geo_data['latitude'],
            'longitude': geo_data['longitude'],
            'region_cd': geo_data['region_cd'],

            # Lifetime metrics - initially NULL (calculated later)
            'lifetime_orders': None,
            'lifetime_orders_regular': None,
            'lifetime_orders_with_returns': None,
            'lifetime_quantity': None,
            'lifetime_quantity_ordered': None,
            'lifetime_quantity_returned': None,
            'lifetime_revenue_gross': None,
            'lifetime_revenue_net': None,
            'lifetime_margin_gross': None,
            'lifetime_margin_net': None,
            'avg_order_value_gross': None,
            'avg_order_value_net': None,
            'avg_order_margin_gross': None,
            'avg_order_margin_net': None,
            'avg_order_size': None,
            'avg_order_size_before_returns': None,
            'first_order_date': None,
            'last_order_date': None,
            'order_dates': None,  # JSON array
            'customer_lifetime_days': None,
            'avg_days_between_orders': None,
            'days_since_last_order': None,
            'is_active': None,
            'is_repeat_customer': None,
            'return_rate_percent': None,

            # Internal segment flags (not exported to CSV)
            '_is_high_returner': segment['_is_high_returner'],
            '_is_loyal': segment['_is_loyal'],
            '_is_one_time': segment['_is_one_time'],
        })

    df = pd.DataFrame(customers)
    print(f"✓ Generated {len(df)} customers")
    print(f"  - High returners: {df['_is_high_returner'].sum()} ({df['_is_high_returner'].sum()/len(df)*100:.1f}%)")
    print(f"  - Loyal customers: {df['_is_loyal'].sum()} ({df['_is_loyal'].sum()/len(df)*100:.1f}%)")
    print(f"  - One-time buyers: {df['_is_one_time'].sum()} ({df['_is_one_time'].sum()/len(df)*100:.1f}%)")

    return df
