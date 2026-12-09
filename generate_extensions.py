#!/usr/bin/env python3
"""
Non-destructive extension generator for OCG-24.

Reads existing OCG-14 CSVs (g_orders, g_order_items, etc.) from output/ and
generates 10 new tables covering Finance, Marketing, HR, IT without touching
the existing data. The new CSVs are written to the same output/ directory.

Run AFTER `python3 generate.py` has already produced OCG-14.

Usage:
    python3 generate_extensions.py [--output output/]
"""

import os
import sys
import argparse
import random
from datetime import datetime, date

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from generators import finance, marketing, hr_ops, it_compliance, crm, loyalty


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='output', help='Output directory (default: output)')
    parser.add_argument('--seed', type=int, default=42, help='Random seed for reproducibility')
    args = parser.parse_args()

    random.seed(args.seed)

    start_time = datetime.now()
    print("=" * 80)
    print("OCG-24 EXTENSION GENERATOR")
    print("=" * 80)
    print(f"Reading existing OCG-14 from {args.output}/")
    print()

    # Load existing CSVs
    existing = {}
    for table in ['g_orders', 'g_order_items', 'g_order_properties',
                  'g_customer_analytics', 'silver_google_events_mock']:
        path = os.path.join(args.output, f'{table}.csv')
        if not os.path.exists(path):
            print(f"ERROR: Required file not found: {path}")
            print("Run `python3 generate.py` first to produce OCG-14.")
            sys.exit(1)
        existing[table] = pd.read_csv(path)
        print(f"  loaded {table}: {len(existing[table]):>6,} rows")

    orders_df = existing['g_orders']
    order_items_df = existing['g_order_items']
    order_properties_df = existing['g_order_properties']
    customers_df = existing['g_customer_analytics']
    google_events_df = existing['silver_google_events_mock']

    # Determine the active date range from existing data
    start_date = pd.to_datetime(orders_df['order_date'].min()).date()
    end_date = pd.to_datetime(orders_df['order_date'].max()).date()
    print(f"\nData period: {start_date} to {end_date}")
    print()

    # =======================
    # FINANCE
    # =======================
    print("=" * 80)
    print("PHASE 1: FINANCE")
    print("=" * 80)

    print("  Generating currency_exchange_rates...")
    fx_df = finance.generate_currency_exchange_rates(start_date, end_date)
    print(f"    {len(fx_df):,} rate records")

    print("  Generating payment_transactions...")
    payments_df = finance.generate_payment_transactions(orders_df, order_properties_df)
    print(f"    {len(payments_df):,} transactions")

    print("  Generating gl_entries...")
    gl_df = finance.generate_gl_entries(orders_df, order_items_df, payments_df)
    print(f"    {len(gl_df):,} ledger entries")

    # =======================
    # MARKETING
    # =======================
    print("\n" + "=" * 80)
    print("PHASE 2: MARKETING")
    print("=" * 80)

    print("  Generating marketing_campaigns...")
    campaigns_df = marketing.generate_marketing_campaigns(start_date, end_date)
    print(f"    {len(campaigns_df):,} campaigns")

    print("  Generating campaign_daily_spend...")
    spend_df = marketing.generate_campaign_daily_spend(campaigns_df)
    print(f"    {len(spend_df):,} spend records")

    print("  Generating campaign_attributions...")
    attributions_df = marketing.generate_campaign_attributions(
        campaigns_df, orders_df, order_items_df, google_events_df
    )
    print(f"    {len(attributions_df):,} attribution records")

    # =======================
    # HR & OPS
    # =======================
    print("\n" + "=" * 80)
    print("PHASE 3: HR & OPERATIONS")
    print("=" * 80)

    print("  Generating employees...")
    employees_df = hr_ops.generate_employees()
    print(f"    {len(employees_df):,} employees")

    print("  Generating warehouse_shifts...")
    shifts_df = hr_ops.generate_warehouse_shifts(employees_df, start_date, end_date)
    print(f"    {len(shifts_df):,} shift records")

    # =======================
    # IT & COMPLIANCE
    # =======================
    print("\n" + "=" * 80)
    print("PHASE 4: IT & COMPLIANCE")
    print("=" * 80)

    print("  Generating application_incidents...")
    incidents_df = it_compliance.generate_application_incidents(employees_df, start_date, end_date)
    print(f"    {len(incidents_df):,} incidents")

    print("  Generating data_subject_requests...")
    dsr_df = it_compliance.generate_data_subject_requests(
        employees_df, customers_df, start_date, end_date
    )
    print(f"    {len(dsr_df):,} DSR records")

    # =======================
    # CRM / SALES
    # =======================
    print("\n" + "=" * 80)
    print("PHASE 5: CRM / SALES")
    print("=" * 80)

    print("  Generating crm_leads...")
    leads_df = crm.generate_leads(customers_df, employees_df, start_date, end_date)
    print(f"    {len(leads_df):,} leads")

    print("  Generating crm_opportunities...")
    opportunities_df, leads_df = crm.generate_opportunities(leads_df, customers_df, employees_df, start_date, end_date)
    print(f"    {len(opportunities_df):,} opportunities")

    print("  Generating crm_activities...")
    crm_activities_df = crm.generate_activities(leads_df, opportunities_df, customers_df, employees_df)
    print(f"    {len(crm_activities_df):,} activities")

    print("  Generating crm_quotes...")
    quotes_df = crm.generate_quotes(opportunities_df, customers_df, employees_df)
    print(f"    {len(quotes_df):,} quotes")

    print("  Generating crm_contracts...")
    contracts_df = crm.generate_contracts(opportunities_df, employees_df)
    print(f"    {len(contracts_df):,} contracts")

    print("  Generating crm_pipeline_history...")
    pipeline_df = crm.generate_pipeline_history(opportunities_df, employees_df)
    print(f"    {len(pipeline_df):,} pipeline history records")

    # =======================
    # LOYALTY PROGRAM
    # =======================
    print("\n" + "=" * 80)
    print("PHASE 6: LOYALTY PROGRAM")
    print("=" * 80)

    print("  Generating loyalty_members...")
    loyalty_members_df = loyalty.generate_loyalty_members(customers_df, orders_df, start_date, end_date)
    print(f"    {len(loyalty_members_df):,} members")

    print("  Generating loyalty_transactions...")
    loyalty_txns_df = loyalty.generate_loyalty_transactions(loyalty_members_df, orders_df, start_date, end_date)
    print(f"    {len(loyalty_txns_df):,} transactions")

    # =======================
    # EXPORT
    # =======================
    print("\n" + "=" * 80)
    print("PHASE 7: EXPORT")
    print("=" * 80)

    exports = [
        (fx_df, 'currency_exchange_rates.csv'),
        (payments_df, 'payment_transactions.csv'),
        (gl_df, 'gl_entries.csv'),
        (campaigns_df, 'marketing_campaigns.csv'),
        (spend_df, 'campaign_daily_spend.csv'),
        (attributions_df, 'campaign_attributions.csv'),
        (employees_df, 'employees.csv'),
        (shifts_df, 'warehouse_shifts.csv'),
        (incidents_df, 'application_incidents.csv'),
        (dsr_df, 'data_subject_requests.csv'),
        (leads_df, 'crm_leads.csv'),
        (opportunities_df, 'crm_opportunities.csv'),
        (crm_activities_df, 'crm_activities.csv'),
        (quotes_df, 'crm_quotes.csv'),
        (contracts_df, 'crm_contracts.csv'),
        (pipeline_df, 'crm_pipeline_history.csv'),
        (loyalty_members_df, 'loyalty_members.csv'),
        (loyalty_txns_df, 'loyalty_transactions.csv'),
    ]

    os.makedirs(args.output, exist_ok=True)
    for df, filename in exports:
        path = os.path.join(args.output, filename)
        df.to_csv(path, index=False)
        print(f"  wrote {filename:<35} {len(df):>7,} rows  →  {path}")

    # =======================
    # SUMMARY
    # =======================
    elapsed = (datetime.now() - start_time).total_seconds()
    print("\n" + "=" * 80)
    print("EXTENSION GENERATION COMPLETE")
    print("=" * 80)
    print(f"Duration: {elapsed:.1f} seconds")
    print(f"\nOCG-14 + 10 extension tables = OCG-24")
    print(f"\nNext steps:")
    print(f"  1. Rebuild knowledge graph: python3 build_knowledge_graph.py")
    print(f"  2. Regenerate embeddings (optional): python3 -c 'from rag.embeddings import ...'")
    print(f"  3. Run sanity check: python3 eval_exec.py --agent-only --limit 5")


if __name__ == '__main__':
    main()
