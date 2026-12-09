"""Shared constants for the OCG Text-to-SQL system.

Single source of truth for model names, thresholds, table mappings, and schema
size definitions. Import from here instead of hardcoding in individual modules.
"""

import os

# ---------------------------------------------------------------------------
# Dataset indirection
# ---------------------------------------------------------------------------
# When OCG_DATASET_DIR is set (absolute, or relative to the repo root), all
# config/ and output/ lookups resolve inside that directory instead of the
# repo root. Shared prompt files (instructions.md, tips.md, sql_principles.md)
# fall back to the repo config/ when the dataset does not override them.
# Without the env var, behavior is byte-identical to the original OCG setup.
REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATASET_DIR = os.environ.get('OCG_DATASET_DIR') or None
if DATASET_DIR and not os.path.isabs(DATASET_DIR):
    DATASET_DIR = os.path.join(REPO_DIR, DATASET_DIR)

BASE_DIR = DATASET_DIR or REPO_DIR


# Only these prompt files may fall back to the repo config/ in dataset mode;
# they are dataset-agnostic. Schema/benchmark files (table_descriptions.yaml,
# relationships.yaml, metrics.yaml, eval_questions.yaml, project.md, tips.md)
# must come from the dataset itself — silently pairing another dataset's
# schema with this dataset's CSVs would corrupt the experiment.
SHARED_CONFIG_FILES = {
    'instructions.md', 'sql_principles.md', 'tips_minimal.md', 'runtime.yaml',
}


def config_path(*parts):
    """Resolve a config file: dataset config/ first, repo config/ as fallback.

    In dataset mode the fallback is allowed only for SHARED_CONFIG_FILES;
    a dataset-specific file missing from the dataset raises instead of
    silently resolving to the OCG copy.
    """
    if DATASET_DIR:
        cand = os.path.join(DATASET_DIR, 'config', *parts)
        if os.path.exists(cand):
            return cand
        if os.path.join(*parts) not in SHARED_CONFIG_FILES:
            raise FileNotFoundError(
                f"Dataset {DATASET_DIR!r} has no config/{os.path.join(*parts)} "
                f"and this file may not fall back to the repo config/. "
                f"Add it to the dataset (or to SHARED_CONFIG_FILES if it is "
                f"truly dataset-agnostic)."
            )
    return os.path.join(REPO_DIR, 'config', *parts)


def output_path(*parts):
    """Resolve a path under the active dataset's output/ directory."""
    return os.path.join(BASE_DIR, 'output', *parts)


# ---------------------------------------------------------------------------
# Models & agent config
# ---------------------------------------------------------------------------
AGENT_MODEL = os.environ.get("AGENT_MODEL", "gemini-2.5-flash")
BASELINE_MODEL = os.environ.get("BASELINE_MODEL", "gemini-2.5-flash")
MAX_TOOL_ROUNDS = 10
MAX_AGENT_RETRIES = 3

# ---------------------------------------------------------------------------
# Evaluation tolerances
# ---------------------------------------------------------------------------
NUMERIC_TOLERANCE = 0.01   # 1% relative tolerance for numeric comparison
PCT_TOLERANCE = 0.05       # 5% wider tolerance for percentage/ratio conversion

# ---------------------------------------------------------------------------
# Table -> CSV filename mapping (all 32 tables)
# ---------------------------------------------------------------------------
TABLE_CSV_MAP = {
    # Core (14 tables)
    'g_orders': 'g_orders.csv',
    'g_order_items': 'g_order_items.csv',
    'g_order_properties': 'g_order_properties.csv',
    'g_products': 'g_products.csv',
    'product_property_optimized': 'product_property_optimized.csv',
    'g_customer_analytics': 'g_customer_analytics.csv',
    'silver_google_events_mock': 'silver_google_events_mock.csv',
    'product_reviews': 'product_reviews.csv',
    'inventory_snapshots': 'inventory_snapshots.csv',
    'suppliers': 'suppliers.csv',
    'supplier_purchase_orders': 'supplier_purchase_orders.csv',
    'supplier_purchase_order_items': 'supplier_purchase_order_items.csv',
    'shipments': 'shipments.csv',
    'shipment_events': 'shipment_events.csv',
    # Finance (3 tables)
    'payment_transactions': 'payment_transactions.csv',
    'currency_exchange_rates': 'currency_exchange_rates.csv',
    'gl_entries': 'gl_entries.csv',
    # Marketing (3 tables)
    'marketing_campaigns': 'marketing_campaigns.csv',
    'campaign_daily_spend': 'campaign_daily_spend.csv',
    'campaign_attributions': 'campaign_attributions.csv',
    # HR & Operations (2 tables)
    'employees': 'employees.csv',
    'warehouse_shifts': 'warehouse_shifts.csv',
    # IT & Compliance (2 tables)
    'application_incidents': 'application_incidents.csv',
    'data_subject_requests': 'data_subject_requests.csv',
    # CRM / Sales (6 tables)
    'crm_leads': 'crm_leads.csv',
    'crm_opportunities': 'crm_opportunities.csv',
    'crm_activities': 'crm_activities.csv',
    'crm_quotes': 'crm_quotes.csv',
    'crm_contracts': 'crm_contracts.csv',
    'crm_pipeline_history': 'crm_pipeline_history.csv',
    # Loyalty (2 tables)
    'loyalty_members': 'loyalty_members.csv',
    'loyalty_transactions': 'loyalty_transactions.csv',
}

# ---------------------------------------------------------------------------
# Schema size subsets (for --schema-size flag in eval_exec.py)
# ---------------------------------------------------------------------------
SCHEMA_TABLES = {
    14: ['g_orders', 'g_order_items', 'g_order_properties', 'g_products',
         'g_customer_analytics', 'product_property_optimized', 'silver_google_events_mock',
         'product_reviews', 'inventory_snapshots', 'suppliers',
         'supplier_purchase_orders', 'supplier_purchase_order_items',
         'shipments', 'shipment_events'],
}
SCHEMA_TABLES[24] = SCHEMA_TABLES[14] + [
    'payment_transactions', 'currency_exchange_rates', 'gl_entries',
    'marketing_campaigns', 'campaign_daily_spend', 'campaign_attributions',
    'employees', 'warehouse_shifts', 'application_incidents', 'data_subject_requests']
SCHEMA_TABLES[32] = SCHEMA_TABLES[24] + [
    'crm_leads', 'crm_opportunities', 'crm_activities', 'crm_quotes',
    'crm_contracts', 'crm_pipeline_history', 'loyalty_members', 'loyalty_transactions']

SCHEMA_METRICS = {
    14: ['revenue_gross', 'revenue_net', 'margin_gross', 'demand_value', 'return_value',
         'order_count', 'average_order_value', 'return_rate', 'shipping_margin', 'supplier_rejection_rate',
         'cart_abandonment_rate', 'brand_conversion_rate', 'brand_retention_rate'],
}
SCHEMA_METRICS[24] = SCHEMA_METRICS[14] + [
    'payment_processing_fees', 'return_on_ad_spend', 'customer_acquisition_cost',
    'warehouse_productivity', 'incident_revenue_impact', 'mean_time_to_resolve']
SCHEMA_METRICS[32] = SCHEMA_METRICS[24] + [
    'sales_win_rate', 'pipeline_velocity', 'quote_acceptance_rate',
    'loyalty_redemption_ratio']
