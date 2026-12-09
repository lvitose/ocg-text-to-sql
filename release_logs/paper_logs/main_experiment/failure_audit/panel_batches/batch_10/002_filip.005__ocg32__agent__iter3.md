# FAILURE filip.005__ocg32__agent__iter3

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 3   QUESTION ID: filip.005   DIFFICULTY: hard

QUESTION:
For each marketing channel in 2025, compute the customer acquisition cost in Swiss francs, defined as total channel spend across the year (counting only the daily spend records that were already booked in Swiss francs; do not convert any other currency) divided by the number of distinct customers whose very first ever non-cancelled order took place in 2025 and was last-touch attributed to that channel. Return — in this exact column order — the channel, the number of newly-acquired customers attributed to that channel, and the customer acquisition cost in Swiss francs rounded to 2 decimal places. Order rows from lowest CAC to highest, breaking ties on CAC by channel name alphabetically ascending.

GOLD SQL:
WITH new_customers AS (
  SELECT mc.channel,
         COUNT(DISTINCT ca.customer_id) AS new_customer_count
  FROM campaign_attributions ca
  JOIN marketing_campaigns mc ON ca.campaign_id = mc.campaign_id
  JOIN g_orders go ON ca.order_id = go.order_id
  WHERE go.order_year = 2025
    AND go.nth_order = 1
    AND go.is_cancelled = FALSE
    AND ca.attribution_type = 'last_touch'
  GROUP BY mc.channel
),
channel_spend AS (
  SELECT mc.channel,
         SUM(cs.spend_amount) AS total_spend_chf
  FROM campaign_daily_spend cs
  JOIN marketing_campaigns mc ON cs.campaign_id = mc.campaign_id
  WHERE EXTRACT(YEAR FROM cs.spend_date) = 2025
    AND cs.spend_currency = 'CHF'
  GROUP BY mc.channel
)
SELECT nc.channel,
       nc.new_customer_count,
       ROUND(cs.total_spend_chf / NULLIF(nc.new_customer_count, 0), 2) AS cac_chf
FROM new_customers nc
JOIN channel_spend cs ON nc.channel = cs.channel
ORDER BY cac_chf ASC

SYSTEM SQL:
WITH
channel_spend_2025_chf AS (
    SELECT
        mc.channel,
        SUM(cds.spend_amount) AS total_spend_chf
    FROM
        campaign_daily_spend AS cds
    JOIN
        marketing_campaigns AS mc
        ON cds.campaign_id = mc.campaign_id
    WHERE
        EXTRACT(YEAR FROM CAST(cds.spend_date AS DATE)) = 2025
        AND cds.spend_currency = 'CHF'
    GROUP BY
        mc.channel
),
new_customers_2025_last_touch AS (
    SELECT
        mc.channel,
        COUNT(DISTINCT go.customer_id) AS new_customer_count
    FROM
        g_orders AS go
    JOIN
        campaign_attributions AS ca
        ON go.order_id = ca.order_id
    JOIN
        marketing_campaigns AS mc
        ON ca.campaign_id = mc.campaign_id
    WHERE
        go.nth_order = 1
        AND go.is_cancelled = FALSE
        AND EXTRACT(YEAR FROM CAST(go.order_date AS DATE)) = 2025
        AND ca.attribution_type = 'last_touch'
        AND ca.order_id IS NOT NULL -- Only consider attributed orders
    GROUP BY
        mc.channel
)
SELECT
    cs.channel,
    COALESCE(nc.new_customer_count, 0) AS newly_acquired_customers_count,
    ROUND(COALESCE(cs.total_spend_chf / NULLIF(nc.new_customer_count, 0), 0), 2) AS customer_acquisition_cost_chf
FROM
    channel_spend_2025_chf AS cs
LEFT JOIN
    new_customers_2025_last_touch AS nc
    ON cs.channel = nc.channel
ORDER BY
    customer_acquisition_cost_chf ASC,
    cs.channel ASC;

COMPARATOR VERDICT: Ordered mismatch: expected 6 rows, got 8 (0/6 positional matches)

GOLD RESULT (first rows):
columns: ['channel', 'new_customer_count', 'cac_chf']
['email', '1', '1459.09']
['display', '1', '6779.59']
['tiktok_ads', '2', '9598.31']
['organic_social', '2', '13485.15']
['meta_ads', '8', '32159.31']
... (6 rows in total)

SYSTEM RESULT (first rows):
columns: ['channel', 'newly_acquired_customers_count', 'customer_acquisition_cost_chf']
['affiliate', '0', '0.0']
['direct_mail', '0', '0.0']
['email', '1', '1459.09']
['display', '1', '6779.59']
['tiktok_ads', '2', '9598.31']
... (8 rows in total)

TOOL CALLS MADE BY THE AGENT (8):
- get_table_columns({"table_name": "campaign_daily_spend"})
- get_table_columns({"table_name": "marketing_campaigns"})
- get_table_columns({"table_name": "g_orders"})
- get_table_columns({"table_name": "campaign_attributions"})
- find_join_path({"table_b": "marketing_campaigns", "table_a": "campaign_daily_spend"})
- find_join_path({"table_b": "campaign_attributions", "table_a": "g_orders"})
- find_join_path({"table_b": "marketing_campaigns", "table_a": "campaign_attributions"})
- validate_sql() [forced by harness]

GOLD COLUMNS NOT PRESENT IN THE SEED (computed): ['g_orders.order_year']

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

=== Relevant Metrics (searched 4 concepts: ['marketing channel', 'channel spend Swiss francs 2025', 'newly acquired customer count 2025', 'customer acquisition cost']) ===
  1.0  [METRIC] customer_acquisition_cost = SUM(campaign_daily_spend.spend_amount) / NULLIF(COUNT(DISTINCT CASE WHEN g_orders.nth_order = 1 THEN campaign_attributions.customer_id END), 0)
         Customer Acquisition Cost (CAC) — the average cost to acquire one new customer via marketing. Comput
         filter: Match spend window to first-order window; consider only attributed orders (campaign_attributions.order_id IS NOT NULL)
         note: Only count NEW customers (nth_order = 1). For cohort-specific CAC, group by first_order_date month.
         uses: campaign_daily_spend.spend_amount, campaign_attributions.customer_id, g_orders.nth_order

=== Relevant Columns ===
  0.999  marketing_campaigns.channel (STRING) — Primary marketing channel: 'google_ads', 'meta_ads', 'tiktok_ads', 'email', 'dis
         values: google_ads, meta_ads
  0.928  supplier_purchase_order_items.unit_cost (FLOAT64) — Cost per unit paid to the supplier, representing the wholesale acquisition cost 
         values: 27.91, 17.75
  0.525  g_customer_analytics.last_order_date (STRING) — Date of the customer's most recent purchase
         values: 2026-01-23, 2026-02-07

=== Value Matches ===
  "marketing" → employees.department — Organizational department: 'operations', 'customer_service',
  "converted" → crm_leads.status — Current status in the lead lifecycle: 'new' (just created), 
  "OTHER" → g_orders.cancel_reason — Reason for cancellation from the source system, such as 'CUS
  "last_touch" → campaign_attributions.attribution_type — Attribution model used to assign weight: 'first_touch', 'las

=== Exact Column Names (hit columns + PK/FK) ===
  campaign_attributions: attribution_id, attribution_type, attribution_weight, campaign_id, customer_id, order_id, session_id, touchpoint_date, touchpoint_position, utm_campaign, utm_medium, utm_source
  campaign_daily_spend: campaign_id, clicks, impressions, platform, reported_conversions, spend_amount, spend_currency, spend_date
  g_customer_analytics: account_creation, address, avg_days_between_orders, avg_order_margin_gross, avg_order_margin_net, avg_order_size, avg_order_size_before_returns, avg_order_value_gross, avg_order_value_net, city, countryiso, customer_card, customer_id, customer_lifetime_days, customer_source, date_of_birth, days_since_last_order, email, emails, first_order_date, firstname, gender, is_active, is_repeat_customer, language, last_order_date, lastname, latitude, lifetime_margin_gross, lifetime_margin_net, lifetime_orders, lifetime_orders_regular, lifetime_orders_with_returns, lifetime_quantity, lifetime_quantity_ordered, lifetime_quantity_returned, lifetime_revenue_gross, lifetime_revenue_net, longitude, mobile_phone, order_dates, phone, primary_persona_id, region_cd, return_rate_percent, salutation, subscriber_id, verified_mobile_phone, zipcode
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  marketing_campaigns: budget_currency, campaign_id, campaign_name, campaign_type, channel, end_date, owner_department, start_date, status, target_audience, total_budget
  supplier_purchase_order_items: line_item_number, purchase_order_id, quality_status, quantity_ordered, quantity_received, sku, total_cost, unit_cost

