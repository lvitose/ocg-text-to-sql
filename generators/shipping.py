"""
Shipping generator for shipments and shipment_events tables.

Generates realistic shipping data with:
- Multiple shipments per order (12% of orders)
- Event-based tracking with realistic timing
- Different flows: normal, express, failed+retry, returned
- International shipments with customs clearance
- Carrier assignment based on shipping method affinity
"""

import random
import uuid
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

from . import config
from . import utils


def _select_carrier(shipping_method):
    """Select carrier based on shipping method affinity."""
    if shipping_method == 'pickup':
        return None
    affinity = config.CARRIER_METHOD_AFFINITY.get(shipping_method, config.CARRIERS)
    if affinity:
        return random.choice(affinity)
    return utils.weighted_choice(config.CARRIERS, config.CARRIER_WEIGHTS)


def _generate_tracking_number(carrier):
    """Generate a realistic tracking number for carrier."""
    prefix_map = {
        'Swiss Post': 'CH',
        'DHL': 'JJD',
        'DPD': 'DPD',
        'UPS': '1Z',
        'FedEx': 'FX',
    }
    prefix = prefix_map.get(carrier, 'TRK')
    digits = ''.join([str(random.randint(0, 9)) for _ in range(12)])
    return f"{prefix}{digits}"


def _select_flow(shipping_method, destination_country):
    """Select shipment event flow based on method and scenario."""
    if shipping_method in ('express', 'overnight'):
        # Express always uses express flow for the base
        roll = random.random()
        if roll < 0.95:
            return 'express'
        elif roll < 0.98:
            return 'failed_retry'
        else:
            return 'returned'
    else:
        roll = random.random()
        if roll < config.SHIPMENT_NORMAL_PCT:
            return 'normal'
        elif roll < config.SHIPMENT_NORMAL_PCT + config.SHIPMENT_FAILED_FIRST_PCT:
            return 'failed_retry'
        else:
            return 'returned'


def _get_event_flow(flow_type):
    """Get the ordered list of events for a flow type."""
    flows = {
        'normal': list(config.SHIPMENT_FLOW_NORMAL),
        'express': list(config.SHIPMENT_FLOW_EXPRESS),
        'failed_retry': list(config.SHIPMENT_FLOW_FAILED_RETRY),
        'returned': list(config.SHIPMENT_FLOW_RETURNED),
    }
    return flows[flow_type]


def _maybe_add_extra_events(events, destination_country):
    """Insert extra hub stops and customs clearance for international."""
    result = []
    for event in events:
        result.append(event)
        # After first at_sorting_hub, maybe add another hub stop
        if event == 'at_sorting_hub' and random.random() < config.SHIPMENT_EXTRA_HUB_CHANCE:
            result.append('at_sorting_hub')
        # After in_transit for international, add customs
        if event == 'in_transit' and destination_country in config.SHIPMENT_CUSTOMS_COUNTRIES:
            result.append('customs_clearance')
    return result


def _get_event_location(event_type, origin_warehouse, destination_country,
                        destination_city):
    """Determine location for an event."""
    location_type_map = {
        'created': ('warehouse', None),
        'picking': ('warehouse', None),
        'picked': ('warehouse', None),
        'packed': ('warehouse', None),
        'label_printed': ('warehouse', None),
        'handed_to_carrier': ('warehouse', None),
        'in_transit': ('in_transit', 'In Transit'),
        'at_sorting_hub': ('sorting_hub', None),
        'customs_clearance': ('customs', None),
        'out_for_delivery': ('local_hub', None),
        'delivered': ('destination', None),
        'delivery_attempted': ('destination', None),
        'failed_delivery': ('destination', None),
        'return_initiated': ('local_hub', None),
        'returned_to_sender': ('warehouse', None),
    }
    location_type, fixed_location = location_type_map.get(
        event_type, ('unknown', 'Unknown')
    )

    if fixed_location:
        return location_type, fixed_location

    warehouse_city = {
        'WH-ZURICH': 'Zurich', 'WH-BERN': 'Bern', 'WH-BASEL': 'Basel'
    }

    if location_type == 'warehouse':
        return location_type, warehouse_city.get(origin_warehouse, 'Zurich')
    elif location_type == 'sorting_hub':
        if destination_country in ('CH',):
            hubs = config.SORTING_HUBS.get('CH', ['Zurich Hub'])
        elif destination_country in ('DE',):
            hubs = config.SORTING_HUBS.get('DE', ['Frankfurt Hub'])
        else:
            hubs = config.SORTING_HUBS.get('intl', ['Leipzig Int. Hub'])
        return location_type, random.choice(hubs)
    elif location_type == 'customs':
        intl_hubs = config.SORTING_HUBS.get('intl', ['Zurich Airport Hub'])
        return location_type, random.choice(intl_hubs)
    elif location_type in ('local_hub', 'destination'):
        return location_type, destination_city
    else:
        return location_type, 'Unknown'


def _get_timing_hours(event_type, destination_country):
    """Get timing range in hours for an event type."""
    if event_type == 'at_sorting_hub' and destination_country not in ('CH', 'DE'):
        timing = config.SHIPMENT_EVENT_TIMING.get('at_sorting_hub_intl', (48, 168))
    else:
        timing = config.SHIPMENT_EVENT_TIMING.get(event_type, (1, 4))
    return timing


def generate_shipping(orders_df, order_properties_df, customers_df):
    """
    Generate shipments and shipment_events DataFrames.

    Args:
        orders_df: Orders DataFrame (order_id, customer_id, order_date, is_cancelled)
        order_properties_df: Order properties (order_id, shipping_method)
        customers_df: Customers (customer_id, country, city, zipcode)

    Returns:
        Tuple of (shipments_df, shipment_events_df)
    """
    print("Generating shipments and shipment events...")

    # Build lookups
    # Column is 'countryiso' in customers_df, normalize to 'country'
    cust_cols = customers_df.copy()
    if 'countryiso' in cust_cols.columns and 'country' not in cust_cols.columns:
        cust_cols = cust_cols.rename(columns={'countryiso': 'country'})
    customer_lookup = cust_cols.set_index('customer_id')[
        ['country', 'city', 'zipcode']
    ].to_dict('index')

    order_method = dict(zip(
        order_properties_df['order_id'],
        order_properties_df['shipping_method']
    ))

    # Filter out cancelled orders and pickup orders
    eligible_orders = orders_df[~orders_df['is_cancelled']].copy()

    all_shipments = []
    all_events = []

    for _, order in eligible_orders.iterrows():
        order_id = order['order_id']
        customer_id = order['customer_id']
        order_date = pd.Timestamp(order['order_date'])

        shipping_method = order_method.get(order_id, 'standard')
        if shipping_method == 'pickup':
            continue

        cust_info = customer_lookup.get(customer_id, {})
        dest_country = cust_info.get('country', 'CH')
        dest_city = cust_info.get('city', 'Unknown')
        dest_zip = cust_info.get('zipcode', '0000')

        # Determine number of shipments (12% get 2 shipments)
        num_shipments = 2 if random.random() < config.MULTI_SHIPMENT_PCT else 1

        for shipment_idx in range(num_shipments):
            shipment_id = utils.generate_uuid_short(config.SHIPMENT_PREFIX)

            # Select carrier
            carrier = _select_carrier(shipping_method)
            if carrier is None:
                continue
            tracking_number = _generate_tracking_number(carrier)

            # Select warehouse
            origin_warehouse = utils.weighted_choice(
                config.WAREHOUSES, config.WAREHOUSE_WEIGHTS
            )

            # Select flow
            flow_type = _select_flow(shipping_method, dest_country)
            event_flow = _get_event_flow(flow_type)
            event_flow = _maybe_add_extra_events(event_flow, dest_country)

            # Generate events with timestamps
            current_time = datetime.combine(order_date.date(), datetime.min.time())
            current_time += timedelta(hours=random.randint(8, 18))  # Business hours

            shipment_events = []
            for event_type in event_flow:
                timing = _get_timing_hours(event_type, dest_country)
                delay_hours = random.uniform(timing[0], timing[1])
                current_time += timedelta(hours=delay_hours)

                location_type, location = _get_event_location(
                    event_type, origin_warehouse, dest_country, dest_city
                )

                is_exception = event_type in (
                    'delivery_attempted', 'failed_delivery',
                    'return_initiated', 'returned_to_sender'
                )

                notes = None
                if event_type == 'delivery_attempted':
                    notes = random.choice(config.DELIVERY_FAILURE_NOTES)
                elif event_type == 'customs_clearance':
                    notes = 'Customs processing'
                elif event_type == 'returned_to_sender':
                    notes = 'Delivery failed after maximum attempts'

                event_id = utils.generate_uuid_short(config.SHIPMENT_EVENT_PREFIX)

                shipment_events.append({
                    'event_id': event_id,
                    'shipment_id': shipment_id,
                    'event_type': event_type,
                    'event_timestamp': current_time,
                    'event_date': current_time.date(),
                    'location': location,
                    'location_type': location_type,
                    'notes': notes,
                    'is_exception': is_exception,
                })

            all_events.extend(shipment_events)

            # Determine final status and dates
            last_event = event_flow[-1]
            last_timestamp = shipment_events[-1]['event_timestamp']

            # Estimated delivery: order_date + method-based estimate
            method_days = {'standard': (3, 7), 'express': (1, 3), 'overnight': (0, 1)}
            est_min, est_max = method_days.get(shipping_method, (3, 7))
            if dest_country not in ('CH',):
                est_min += 3
                est_max += 5
            estimated_delivery = order_date + timedelta(
                days=random.randint(est_min, est_max)
            )

            actual_delivery = None
            if last_event in ('delivered',):
                actual_delivery = last_timestamp.date()
            elif last_event == 'returned_to_sender':
                actual_delivery = None

            # Shipping and carrier costs
            shipping_cost = round(random.uniform(5.0, 15.0), 2)
            if shipping_method == 'express':
                shipping_cost = round(random.uniform(12.0, 25.0), 2)
            elif shipping_method == 'overnight':
                shipping_cost = round(random.uniform(20.0, 40.0), 2)

            cost_min, cost_max = config.CARRIER_COST_RATIO.get(
                carrier, (0.60, 0.80)
            )
            carrier_cost = round(shipping_cost * random.uniform(cost_min, cost_max), 2)

            # Weight and items
            items_count = max(1, num_shipments - shipment_idx)  # Split items
            if num_shipments == 1:
                items_count = random.randint(1, 5)
            weight_kg = round(random.uniform(0.3, 15.0), 2)
            package_count = 1 if weight_kg < 5 else random.randint(1, 3)

            all_shipments.append({
                'shipment_id': shipment_id,
                'order_id': order_id,
                'customer_id': customer_id,
                'carrier': carrier,
                'carrier_tracking_number': tracking_number,
                'shipping_method': shipping_method,
                'origin_warehouse': origin_warehouse,
                'destination_country': dest_country,
                'destination_city': dest_city,
                'destination_zipcode': dest_zip,
                'weight_kg': weight_kg,
                'package_count': package_count,
                'estimated_delivery_date': estimated_delivery.date(),
                'actual_delivery_date': actual_delivery,
                'shipping_cost': shipping_cost,
                'carrier_cost': carrier_cost,
                'shipment_status': last_event,
                'created_at': shipment_events[0]['event_timestamp'],
                'items_count': items_count,
            })

    shipments_df = pd.DataFrame(all_shipments)
    events_df = pd.DataFrame(all_events)

    shipments_df['estimated_delivery_date'] = pd.to_datetime(
        shipments_df['estimated_delivery_date']
    )
    shipments_df['actual_delivery_date'] = pd.to_datetime(
        shipments_df['actual_delivery_date']
    )
    events_df['event_timestamp'] = pd.to_datetime(events_df['event_timestamp'])
    events_df['event_date'] = pd.to_datetime(events_df['event_date'])

    # Stats
    status_dist = shipments_df['shipment_status'].value_counts().to_dict()
    carrier_dist = shipments_df['carrier'].value_counts().to_dict()
    delivered = shipments_df[shipments_df['shipment_status'] == 'delivered']
    on_time = 0
    if len(delivered) > 0:
        on_time = (
            delivered['actual_delivery_date'] <= delivered['estimated_delivery_date']
        ).mean() * 100

    print(f"  Generated {len(shipments_df)} shipments with {len(events_df)} events")
    print(f"  - Status distribution: {status_dist}")
    print(f"  - Carrier distribution: {carrier_dist}")
    print(f"  - Avg events per shipment: {len(events_df)/len(shipments_df):.1f}")
    print(f"  - On-time delivery rate: {on_time:.1f}%")
    print(f"  - Multi-shipment orders: {(shipments_df.groupby('order_id').size() > 1).sum()}")

    return shipments_df, events_df
