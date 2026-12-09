# FAILURE ratko.027__ocg32__agent__iter3

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 3   QUESTION ID: ratko.027   DIFFICULTY: hard

QUESTION:
Of the CRM leads that converted during 2025 and produced a known customer, what fraction had at least one campaign attribution touchpoint recorded against that customer in the campaign attribution log? Return the total number of leads converted in 2025 that linked to a known customer, the number of those whose linked customer had any campaign attribution at all, and the overlap share rounded to 4 decimals.

GOLD SQL:
WITH conv_2025 AS (
    SELECT lead_id, converted_to_customer_id AS customer_id
    FROM crm_leads
    WHERE status = 'converted'
      AND EXTRACT(YEAR FROM converted_date) = 2025
      AND converted_to_customer_id IS NOT NULL
),
attributed AS (
    SELECT DISTINCT customer_id
    FROM campaign_attributions
    WHERE customer_id IS NOT NULL
)
SELECT COUNT(*) AS n_converted_leads_2025,
       COUNT(*) FILTER (WHERE a.customer_id IS NOT NULL) AS n_with_attribution,
       ROUND(COUNT(*) FILTER (WHERE a.customer_id IS NOT NULL)::DOUBLE
             / NULLIF(COUNT(*), 0), 4) AS attribution_overlap_share
FROM conv_2025 c
LEFT JOIN attributed a USING (customer_id)

SYSTEM SQL:
WITH converted_leads_2025 AS (
    SELECT
        converted_to_customer_id AS customer_id
    FROM
        crm_leads
    WHERE
        status = 'converted'
        AND converted_to_customer_id IS NOT NULL
        AND EXTRACT(YEAR FROM converted_date::DATE) = 2025
),
customers_with_attribution AS (
    SELECT DISTINCT
        customer_id
    FROM
        campaign_attributions
    WHERE
        customer_id IS NOT NULL
)
SELECT
    COUNT(DISTINCT cl.customer_id) AS total_converted_leads,
    COUNT(DISTINCT ca.customer_id) AS leads_with_attribution,
    ROUND(CAST(COUNT(DISTINCT ca.customer_id) AS DOUBLE) / COUNT(DISTINCT cl.customer_id), 4) AS overlap_share
FROM
    converted_leads_2025 AS cl
LEFT JOIN
    customers_with_attribution AS ca
ON
    cl.customer_id = ca.customer_id;

COMPARATOR VERDICT: Values differ: 1/3 matched

GOLD RESULT (first rows):
columns: ['n_converted_leads_2025', 'n_with_attribution', 'attribution_overlap_share']
['159', '109', '0.6855']

SYSTEM RESULT (first rows):
columns: ['total_converted_leads', 'leads_with_attribution', 'overlap_share']
['141', '97', '0.6879']

TOOL CALLS MADE BY THE AGENT (5):
- get_table_columns({"compact": false, "table_name": "crm_leads"})
- get_table_columns({"compact": false, "table_name": "campaign_attributions"})
- validate_sql() [forced by harness]
- post_check() [forced by harness] [issue: Schema validation errors:
- DuckDB error: Binder Error: No function matches the given name and argument types 'substr(DA]
- validate_sql() [forced by harness]

GOLD COLUMNS NOT PRESENT IN THE SEED (computed): none — every gold column was in the seed

RETRIEVAL SEED THE AGENT RECEIVED:
=== Database Overview ===
32 tables available:
  application_incidents (14 cols, grain: incident_id) — Production application incidents tracking system outages, degradations
  campaign_attributions (12 cols, grain: attribution_id) — Multi-touch attribution linking web sessions and orders to marketing c
  campaign_daily_spend (8 cols, grain: spend_date + campaign_id + platform) — Daily advertising spend per campaign per platform. One row per (campai
  crm_activities (22 cols, grain: activity_id) — Sales activities logged by representatives, including calls, emails, m
  crm_contracts (29 cols, grain: contract_id) — Signed contracts and service agreements with customers. Each contract 
  crm_leads (30 cols, grain: lead_id) — Sales leads representing potential customers before conversion. Each l
  crm_opportunities (34 cols, grain: opportunity_id) — Sales opportunities representing active deals in the pipeline. Each op
  crm_pipeline_history (12 cols, grain: history_id) — Historical record of stage changes for sales opportunities. Each row c
  crm_quotes (30 cols, grain: quote_id) — Formal price quotes generated for sales opportunities. Each quote cont
  currency_exchange_rates (5 cols, grain: rate_date + from_currency + to_currency) — Daily foreign exchange rates used to convert amounts between currencie
  data_subject_requests (13 cols, grain: request_id) — Data subject requests submitted by customers under GDPR (European Unio
  employees (13 cols, grain: employee_id) — Company employees including warehouse workers, customer support agents
  g_customer_analytics (49 cols, grain: customer_id) — Customer profile combining demographics, contact information, and life
  g_order_items (30 cols, grain: order_id + line_item_number) — Order line items including products, vouchers, shipping costs, and ret
  g_order_properties (10 cols, grain: order_id) — Order-level attributes and properties. One row per order containing pa
  g_orders (33 cols, grain: order_id) — Order-level summary with totals, quantities, returns, cancellations, a
  g_products (38 cols, grain: sku) — Product catalog with pricing, categories, stock levels, and lifetime p
  gl_entries (12 cols, grain: entry_id) — General ledger entries implementing double-entry bookkeeping. Each bus
  inventory_snapshots (9 cols, grain: snapshot_date + sku) — Weekly inventory snapshots per product SKU. Each row captures the stoc
  loyalty_members (18 cols, grain: member_id) — Customer loyalty program membership. Each row represents one customer'
  loyalty_transactions (15 cols, grain: transaction_id) — Point transactions in the loyalty program. Each row represents one eve
  marketing_campaigns (11 cols, grain: campaign_id) — Marketing campaign master data. Each row represents one campaign run b
  payment_transactions (13 cols, grain: transaction_id) — Payment processor transactions for customer orders. Each order can hav
  product_property_optimized (9 cols, grain: product_id + property_name) — Product attributes stored in a key-value format. Each product has mult
  product_reviews (11 cols, grain: review_id) — Customer product reviews at the product group level. Each row is one r
  shipment_events (9 cols, grain: event_id) — Chronological tracking event log for shipments. Each shipment progress
  shipments (19 cols, grain: shipment_id) — Physical shipments for customer orders. One order can be split into mu
  silver_google_events_mock (7 cols, grain: event_timestamp + user_pseudo_id + session_id + event_name) — Google Analytics 4 style web events tracking user behavior on the webs
  supplier_purchase_order_items (8 cols, grain: purchase_order_id + line_item_number) — Individual line items within supplier purchase orders. Each row repres
  supplier_purchase_orders (9 cols, grain: purchase_order_id) — Inbound purchase orders placed with suppliers to replenish inventory. 
  suppliers (16 cols, grain: supplier_id) — Supplier master data containing company information, contract terms, a
  warehouse_shifts (13 cols, grain: shift_id) — Shift schedule and work log for warehouse staff. Each row represents o

=== Relevant Columns ===
  1.0  crm_leads.status (STRING) — Current status in the lead lifecycle: 'new' (just created), 'contacted' (first o
         values: converted, lost
  0.999  crm_leads.converted_date (STRING) — Date when the lead was converted to a customer and/or opportunity. NULL if not y
         values: 2026-02-10, 2026-02-09
  0.999  campaign_attributions.touchpoint_position (INT64) — Position of this touchpoint in the customer journey: 1 for the first interaction
         values: 1, 2
  0.998  campaign_attributions.customer_id (STRING FK→g_customer_analytics.customer_id) — Unified customer identifier if the session was logged in. NULL for anonymous tou
  0.994  campaign_attributions.touchpoint_date (STRING) — Date of the touchpoint interaction
         values: 2025-06-14, 2025-04-02
  0.988  campaign_attributions.order_id (STRING FK→g_orders.order_id) — Identifier of the order this touchpoint contributed to. NULL for pre-purchase to
  0.983  campaign_attributions.session_id (STRING FK→silver_google_events_mock.session_id) — Identifier of the web session where the touchpoint occurred
  0.981  crm_leads.created_date (STRING) — Date when the lead record was first created in the CRM system
         values: 2024-11-08, 2025-01-08
  0.981  campaign_attributions.attribution_weight (FLOAT64) — Fractional weight assigned to this touchpoint under the chosen attribution model
         values: 1, 0
  0.935  crm_leads.converted_to_customer_id (STRING FK→g_customer_analytics.customer_id) — Customer identifier created upon lead conversion. NULL if not converted
  0.906  campaign_attributions.attribution_type (STRING) — Attribution model used to assign weight: 'first_touch', 'last_touch', 'linear' (
         values: first_touch, time_decay
  0.905  crm_leads.email_bounced_date (STRING) — Date when an email sent to this lead bounced back as undeliverable. NULL if no b
         values: 2026-01-20, 2024-08-04
  0.754  crm_opportunities.opportunity_name (STRING) — Descriptive name of the deal, typically including the customer name and product/
         values: Crevoisier - Product Bundle 2024, Boillat - Annual Subscription 2025
  0.645  crm_leads.converted_opportunity_id (STRING FK→crm_opportunities.opportunity_id) — Opportunity identifier created upon lead conversion. NULL if not converted
  0.571  crm_leads.lead_score (INT64) — Numeric score from 0 to 100 indicating the lead's likelihood to convert, based o
         values: 64, 63
  0.556  crm_leads.created_by (STRING) — Identifier of the user who created this lead record
         values: EMP-00103, EMP-00108

=== Value Matches ===
  "converted" → crm_leads.status — Current status in the lead lifecycle: 'new' (just created), 
  "product" → g_order_items.item_type — Type of line item: 'product' (purchased items), 'voucher' (d

=== Exact Column Names (hit columns + PK/FK) ===
  campaign_attributions: attribution_id, attribution_type, attribution_weight, campaign_id, customer_id, order_id, session_id, touchpoint_date, touchpoint_position, utm_campaign, utm_medium, utm_source
  crm_leads: annual_revenue_estimate, company, company_size, converted_date, converted_opportunity_id, converted_to_customer_id, country, created_by, created_date, email, email_bounced_date, first_name, industry, is_deleted, last_modified_by, last_modified_date, last_name, lead_id, lead_score, lead_source, owner_id, phone, photo_url, record_type, sf_record_id, status, title, utm_campaign, utm_medium, utm_source
  crm_opportunities: actual_close_date, amount, competitor_name, contract_term_months, created_by, created_date, currency, customer_id, days_in_pipeline, days_since_last_activity, deal_type, expected_close_date, fiscal_quarter, fiscal_year, forecast_category, has_open_activity, is_deleted, last_activity_date, last_modified_by, last_modified_date, last_referenced_date, lead_id, lead_source, loss_reason, next_step_description, opportunity_id, opportunity_name, owner_id, payment_terms, probability, record_type_id, sf_record_id, stage, system_modstamp

