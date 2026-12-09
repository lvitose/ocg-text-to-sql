"""Schema metadata: tier membership, business areas, table descriptions.

Single source of truth for which tables belong to which tier and business
area. Used by the schema browser, tier validation, and progress dashboard.
"""

import os
from typing import Any

import yaml
import streamlit as st


REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))


# Schema tiers — nested. A question with min_schema_size=14 runs on all 3.
SCHEMA_TABLES: dict[int, list[str]] = {
    14: [
        'g_orders', 'g_order_items', 'g_order_properties', 'g_products',
        'g_customer_analytics', 'product_property_optimized',
        'silver_google_events_mock', 'product_reviews', 'inventory_snapshots',
        'suppliers', 'supplier_purchase_orders', 'supplier_purchase_order_items',
        'shipments', 'shipment_events',
    ],
}
SCHEMA_TABLES[24] = SCHEMA_TABLES[14] + [
    'payment_transactions', 'currency_exchange_rates', 'gl_entries',
    'marketing_campaigns', 'campaign_daily_spend', 'campaign_attributions',
    'employees', 'warehouse_shifts', 'application_incidents',
    'data_subject_requests',
]
SCHEMA_TABLES[32] = SCHEMA_TABLES[24] + [
    'crm_leads', 'crm_opportunities', 'crm_activities', 'crm_quotes',
    'crm_contracts', 'crm_pipeline_history', 'loyalty_members',
    'loyalty_transactions',
]


# What each extension adds — used by tier inference and quota labels.
EXTENSION_24_ONLY: list[str] = sorted(set(SCHEMA_TABLES[24]) - set(SCHEMA_TABLES[14]))
EXTENSION_32_ONLY: list[str] = sorted(set(SCHEMA_TABLES[32]) - set(SCHEMA_TABLES[24]))


# Business areas — used as filters in the schema browser.
BUSINESS_AREAS: dict[str, list[str]] = {
    'Core commerce': [
        'g_orders', 'g_order_items', 'g_order_properties', 'g_products',
        'g_customer_analytics', 'product_property_optimized',
    ],
    'Suppliers': [
        'suppliers', 'supplier_purchase_orders', 'supplier_purchase_order_items',
    ],
    'Fulfilment & inventory': [
        'shipments', 'shipment_events', 'inventory_snapshots',
    ],
    'Reviews & web events': [
        'product_reviews', 'silver_google_events_mock',
    ],
    'Marketing': [
        'marketing_campaigns', 'campaign_daily_spend', 'campaign_attributions',
    ],
    'Finance': [
        'payment_transactions', 'currency_exchange_rates', 'gl_entries',
    ],
    'HR & operations': [
        'employees', 'warehouse_shifts', 'application_incidents',
        'data_subject_requests',
    ],
    'CRM': [
        'crm_leads', 'crm_opportunities', 'crm_activities', 'crm_quotes',
        'crm_contracts', 'crm_pipeline_history',
    ],
    'Loyalty': [
        'loyalty_members', 'loyalty_transactions',
    ],
}


def table_to_area(table: str) -> str | None:
    """Return the business area name for a table, or None if unknown."""
    for area, tables in BUSINESS_AREAS.items():
        if table in tables:
            return area
    return None


def table_min_tier(table: str) -> int | None:
    """Return the smallest tier in which `table` first appears, or None if not present."""
    if table in SCHEMA_TABLES[14]:
        return 14
    if table in SCHEMA_TABLES[24]:
        return 24
    if table in SCHEMA_TABLES[32]:
        return 32
    return None


@st.cache_data
def load_table_descriptions() -> dict[str, Any]:
    """Read schema/table_descriptions.yaml — table & column descriptions."""
    path = os.path.join(REPO_ROOT, 'schema', 'table_descriptions.yaml')
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return yaml.safe_load(f) or {}


@st.cache_data
def load_relationships() -> dict[str, Any]:
    """Read schema/relationships.yaml — FK + grain metadata per table."""
    path = os.path.join(REPO_ROOT, 'schema', 'relationships.yaml')
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return yaml.safe_load(f) or {}


@st.cache_data
def load_metrics() -> dict[str, Any]:
    """Read schema/metrics.yaml — named business metrics."""
    path = os.path.join(REPO_ROOT, 'schema', 'metrics.yaml')
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return yaml.safe_load(f) or {}


def tier_badge(tier: int) -> str:
    """Markdown-friendly tier badge for table cells."""
    colors = {14: '🟢', 24: '🟡', 32: '🔵'}
    return f"{colors.get(tier, '⚪')} OCG-{tier}"
