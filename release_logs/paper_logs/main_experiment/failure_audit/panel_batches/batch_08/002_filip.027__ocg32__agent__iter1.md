# FAILURE filip.027__ocg32__agent__iter1

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 1   QUESTION ID: filip.027   DIFFICULTY: very_hard

QUESTION:
For each device category, what was the session-level conversion rate from product view to purchase in 2025? A session counts as converted if it had at least one view_item event and at least one purchase event. Express the rate as a percentage rounded to 2 decimal places and order from highest conversion to lowest.

GOLD SQL:
WITH session_summary AS (
  SELECT session_id,
         MAX(device_category) AS device_category,
         MAX(CASE WHEN event_name = 'view_item' THEN 1 ELSE 0 END) AS had_view,
         MAX(CASE WHEN event_name = 'purchase'  THEN 1 ELSE 0 END) AS had_purchase
  FROM silver_google_events_mock
  WHERE EXTRACT(YEAR FROM event_timestamp) = 2025
  GROUP BY session_id
)
SELECT device_category,
       ROUND(100.0 * SUM(CASE WHEN had_view = 1 AND had_purchase = 1 THEN 1 ELSE 0 END)
             / NULLIF(SUM(had_view), 0), 2) AS view_to_purchase_pct
FROM session_summary
WHERE had_view = 1
GROUP BY device_category
ORDER BY view_to_purchase_pct DESC

SYSTEM SQL:
WITH sessions_with_view_item AS (
    SELECT DISTINCT
        session_id,
        device_category
    FROM
        silver_google_events_mock
    WHERE
        event_name = 'view_item'
        AND EXTRACT(YEAR FROM event_timestamp) = 2025
),
sessions_with_purchase AS (
    SELECT DISTINCT
        session_id,
        device_category
    FROM
        silver_google_events_mock
    WHERE
        event_name = 'purchase'
        AND EXTRACT(YEAR FROM event_timestamp) = 2025
),
converted_sessions AS (
    SELECT
        sv.device_category,
        COUNT(DISTINCT sv.session_id) AS converted_session_count
    FROM
        sessions_with_view_item AS sv
    INNER JOIN
        sessions_with_purchase AS sp
        ON sv.session_id = sp.session_id
        AND sv.device_category = sp.device_category
    GROUP BY
        sv.device_category
),
all_sessions AS (
    SELECT
        device_category,
        COUNT(DISTINCT session_id) AS total_session_count
    FROM
        silver_google_events_mock
    WHERE
        EXTRACT(YEAR FROM event_timestamp) = 2025
    GROUP BY
        device_category
)
SELECT
    al.device_category,
    ROUND(CAST(COALESCE(cs.converted_session_count, 0) AS DOUBLE) * 100 / al.total_session_count, 2) AS conversion_rate_percentage
FROM
    all_sessions AS al
LEFT JOIN
    converted_sessions AS cs
    ON al.device_category = cs.device_category
ORDER BY
    conversion_rate_percentage DESC;

COMPARATOR VERDICT: Ordered mismatch: 0/3 positional matches

GOLD RESULT (first rows):
columns: ['device_category', 'view_to_purchase_pct']
['mobile', '16.96']
['tablet', '16.26']
['desktop', '15.39']

SYSTEM RESULT (first rows):
columns: ['device_category', 'conversion_rate_percentage']
['mobile', '13.71']
['tablet', '12.48']
['desktop', '12.36']

TOOL CALLS MADE BY THE AGENT (2):
- get_table_columns({"table_name": "silver_google_events_mock"})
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
  0.996  silver_google_events_mock.device_category (STRING) — Type of device used for the interaction: 'desktop', 'mobile', or 'tablet'
         values: mobile, desktop
  0.991  g_order_items.order_year (INT64) — Year extracted from the order date as a string (e.g., '2025')
         values: 2025, 2024
  0.981  crm_opportunities.fiscal_year (INT64) — Fiscal year of the expected close date, e.g. '2025'
         values: 2025, 2024
  0.885  crm_quotes.last_modified_date (STRING) — Date of the most recent update to this quote
         values: 2025-11-04, 2024-10-15
  0.824  loyalty_members.last_activity_date (STRING) — Date of the most recent loyalty transaction (earn, redeem, or bonus)
         values: 2025-11-18, 2025-12-17
  0.791  employees.hire_date (STRING) — Date when the employee was hired
         values: 2025-04-16, 2022-10-05
  0.744  marketing_campaigns.start_date (STRING) — First date the campaign was active
         values: 2025-07-08, 2025-07-19
  0.735  crm_quotes.expiry_date (STRING) — Date after which the quote is no longer valid
         values: 2025-12-04, 2025-11-01

=== Value Matches ===
  "purchase" → silver_google_events_mock.event_name — Type of user interaction: 'page_view' (visited a page), 'vie
  "converted" → crm_leads.status — Current status in the lead lifecycle: 'new' (just created), 
  "express" → g_order_properties.shipping_method — Shipping method selected for the order: 'standard' (3-5 days
  "express" → shipments.shipping_method — Shipping speed selected for this shipment: 'standard' (3-5 b

=== Exact Column Names (hit columns + PK/FK) ===
  crm_opportunities: actual_close_date, amount, competitor_name, contract_term_months, created_by, created_date, currency, customer_id, days_in_pipeline, days_since_last_activity, deal_type, expected_close_date, fiscal_quarter, fiscal_year, forecast_category, has_open_activity, is_deleted, last_activity_date, last_modified_by, last_modified_date, last_referenced_date, lead_id, lead_source, loss_reason, next_step_description, opportunity_id, opportunity_name, owner_id, payment_terms, probability, record_type_id, sf_record_id, stage, system_modstamp
  crm_quotes: accepted_date, contact_email, contact_name, created_by, created_date, currency, customer_id, discount_amount, discount_percent, expiry_date, is_deleted, is_primary_quote, last_modified_date, notes, opportunity_id, owner_id, payment_terms, pdf_generated_url, quote_date, quote_id, quote_number, sent_date, sf_record_id, shipping_cost, status, subtotal, tax_amount, total_amount, valid_days, version_number
  employees: base_salary_annual, department, email, employee_id, employment_type, first_name, hire_date, last_name, manager_id, primary_location, role, salary_currency, termination_date
  g_order_items: creation_tm, customer_id, data_source_system, external_order_id, is_return, item_description, item_id, item_type, line_item_id, line_item_number, margin_gross, margin_net, order_date, order_datetime, order_id, order_month, order_sys_cd, order_year, original_date, persona_id, product_quantity, product_sku, product_total_list_price_gross, product_unit_discount_value, product_unit_list_price_gross, product_unit_sales_price_gross, revenue_gross, revenue_net, string_attributes, voucher_source
  loyalty_members: annual_spend_current_year, created_date, customer_id, enrollment_date, last_activity_date, last_modified_date, lifetime_points_earned, lifetime_points_redeemed, member_id, opt_in_email, opt_in_sms, points_balance, preferred_reward_type, referral_code, status, tier, tier_expiry_date, tier_upgrade_date
  marketing_campaigns: budget_currency, campaign_id, campaign_name, campaign_type, channel, end_date, owner_department, start_date, status, target_audience, total_budget
  silver_google_events_mock: customer_id, device_category, event_name, event_timestamp, product_sku, session_id, user_pseudo_id

