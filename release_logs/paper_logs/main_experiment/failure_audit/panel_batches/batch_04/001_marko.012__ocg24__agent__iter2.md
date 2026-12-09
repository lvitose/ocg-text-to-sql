# FAILURE marko.012__ocg24__agent__iter2

TIER: OCG-24   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 2   QUESTION ID: marko.012   DIFFICULTY: very_hard

QUESTION:
Which target audience reacts best to our marketing campaigns in 2025 in terms of profit, where profit is defined as the attributed margin from those campaigns minus the campaigns' total spend? For each target audience compute: the total attributed margin from non-cancelled orders during 2025 (each order's gross margin is apportioned across its campaign touchpoints using the attribution weight), the total campaign spend during 2025 (sum the spend amounts at face value, do not convert currencies), and the profit (margin minus spend). Round each monetary value to 2 decimals. Order from highest profit to lowest.

GOLD SQL:
WITH audience_margin AS (
    SELECT mc.target_audience,
           SUM(o.total_margin_gross * ca.attribution_weight) AS attributed_margin
    FROM campaign_attributions ca
    JOIN marketing_campaigns mc ON mc.campaign_id = ca.campaign_id
    JOIN g_orders o ON o.order_id = ca.order_id
    WHERE o.is_cancelled = FALSE
      AND EXTRACT(YEAR FROM o.order_date) = 2025
    GROUP BY mc.target_audience
),
audience_spend AS (
    SELECT mc.target_audience,
           SUM(cds.spend_amount) AS total_spend
    FROM campaign_daily_spend cds
    JOIN marketing_campaigns mc ON mc.campaign_id = cds.campaign_id
    WHERE EXTRACT(YEAR FROM cds.spend_date) = 2025
    GROUP BY mc.target_audience
)
SELECT am.target_audience,
       ROUND(am.attributed_margin::DOUBLE, 2) AS margin,
       ROUND(asp.total_spend::DOUBLE, 2) AS spend,
       ROUND((am.attributed_margin - asp.total_spend)::DOUBLE, 2) AS profit
FROM audience_margin am
JOIN audience_spend asp ON asp.target_audience = am.target_audience
ORDER BY profit DESC

SYSTEM SQL:
WITH attributed_margin_data AS (
    SELECT
        mc.target_audience,
        go.total_margin_gross,
        ca.attribution_weight
    FROM
        marketing_campaigns AS mc
    INNER JOIN
        campaign_attributions AS ca ON mc.campaign_id = ca.campaign_id
    INNER JOIN
        g_orders AS go ON ca.order_id = go.order_id
    WHERE
        go.is_cancelled = FALSE
        AND STRFTIME('%Y', go.order_date) = '2025'
),
campaign_spend_data AS (
    SELECT
        mc.target_audience,
        cds.spend_amount
    FROM
        marketing_campaigns AS mc
    INNER JOIN
        campaign_daily_spend AS cds ON mc.campaign_id = cds.campaign_id
    WHERE
        STRFTIME('%Y', cds.spend_date) = '2025'
)
SELECT
    amd.target_audience,
    ROUND(SUM(amd.total_margin_gross * amd.attribution_weight), 2) AS total_attributed_margin,
    ROUND(SUM(csd.spend_amount), 2) AS total_campaign_spend,
    ROUND(SUM(amd.total_margin_gross * amd.attribution_weight) - SUM(csd.spend_amount), 2) AS profit
FROM
    attributed_margin_data AS amd
INNER JOIN
    campaign_spend_data AS csd ON amd.target_audience = csd.target_audience
GROUP BY
    amd.target_audience
ORDER BY
    profit DESC;

COMPARATOR VERDICT: Ordered mismatch: 0/7 positional matches

GOLD RESULT (first rows):
columns: ['target_audience', 'margin', 'spend', 'profit']
['new_customers', '14248.44', '26923.17', '-12674.73']
['geo_ch', '10847.06', '27253.15', '-16406.09']
['lapsed', '7762.3', '40969.78', '-33207.48']
['all', '11922.73', '73764.48', '-61841.75']
['geo_de', '59339.68', '165685.47', '-106345.79']
... (7 rows in total)

SYSTEM RESULT (first rows):
columns: ['target_audience', 'total_attributed_margin', 'total_campaign_spend', 'profit']
['geo_ch', '1475200.63', '1226391.75', '248808.88']
['new_customers', '1795303.89', '2557701.15', '-762397.26']
['lapsed', '947000.28', '1843640.1', '-896639.82']
['all', '2026863.85', '7302683.52', '-5275819.67']
['geo_de', '23617192.87', '49042899.12', '-25425706.25']
... (7 rows in total)

TOOL CALLS MADE BY THE AGENT (11):
- find_join_path({"table_b": "campaign_attributions", "table_a": "marketing_campaigns"})
- find_join_path({"table_b": "g_orders", "table_a": "campaign_attributions"})
- find_join_path({"table_b": "campaign_daily_spend", "table_a": "marketing_campaigns"})
- get_column_details({"table_name": "g_orders", "column_name": "total_margin_gross"})
- get_column_details({"table_name": "g_orders", "column_name": "order_date"})
- get_column_details({"table_name": "g_orders", "column_name": "is_cancelled"})
- get_column_details({"table_name": "campaign_attributions", "column_name": "attribution_weight"})
- get_column_details({"table_name": "campaign_daily_spend", "column_name": "spend_amount"})
- get_column_details({"table_name": "campaign_daily_spend", "column_name": "spend_date"})
- get_column_details({"table_name": "marketing_campaigns", "column_name": "target_audience"})
- validate_sql() [forced by harness]

GOLD COLUMNS NOT PRESENT IN THE SEED (computed): none — every gold column was in the seed

RETRIEVAL SEED THE AGENT RECEIVED:
=== Database Overview ===
24 tables available:
  application_incidents (14 cols, grain: incident_id) — Production application incidents tracking system outages, degradations
  campaign_attributions (12 cols, grain: attribution_id) — Multi-touch attribution linking web sessions and orders to marketing c
  campaign_daily_spend (8 cols, grain: spend_date + campaign_id + platform) — Daily advertising spend per campaign per platform. One row per (campai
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

=== Relevant Metrics (searched 4 concepts: ['target audience', 'attributed margin', 'campaign spend', 'campaign profit']) ===
  0.993  [METRIC] return_on_ad_spend = SUM(g_orders.total_amount * campaign_attributions.attribution_weight) / NULLIF(SUM(campaign_daily_spend.spend_amount), 0)
         Return on Advertising Spend (ROAS) — the ratio of attributed revenue to ad spend. Industry standard 
         filter: Match attribution and spend windows to the same campaign_id
         note: Use attribution_weight to allocate fractional credit for multi-touch journeys. ROAS is computed per-campaign then aggreg
         uses: g_orders.total_amount, campaign_attributions.attribution_weight, campaign_attributions.order_id, campaign_daily_spend.spend_amount

=== Relevant Columns ===
  0.998  campaign_daily_spend.spend_amount (FLOAT64) — Amount spent in spend_currency for that day, platform, and campaign
         values: 208.63, 71.89
  0.996  campaign_daily_spend.campaign_id (STRING PK FK→marketing_campaigns.campaign_id) — Identifier of the campaign this spend belongs to
  0.995  campaign_daily_spend.platform (STRING PK) — Specific ad platform that billed the spend: 'google_search', 'google_display', '
         values: google_display, meta_facebook
  0.994  marketing_campaigns.target_audience (STRING) — Intended audience segment: 'new_customers', 'lapsed' (inactive customers), 'vip'
         values: geo_de, b2b
  0.994  campaign_daily_spend.spend_date (STRING PK) — Date for which spend is reported
         values: 2025-08-20, 2025-08-21
  0.992  campaign_daily_spend.spend_currency (STRING) — Currency in which spend was billed, typically 'CHF' or 'EUR'
         values: CHF, EUR
  0.988  campaign_daily_spend.clicks (INT64) — Number of clicks the ads received
         values: 450, 297

=== Value Matches ===
  "marketing" → employees.department — Organizational department: 'operations', 'customer_service',
  "weight" → product_property_optimized.property_name — Name of the product attribute, such as 'size', 'material', o
  "order" → gl_entries.source_document_type — Type of source document that triggered this entry: 'order' (

=== Exact Column Names (hit columns + PK/FK) ===
  campaign_attributions: attribution_id, attribution_type, attribution_weight, campaign_id, customer_id, order_id, session_id, touchpoint_date, touchpoint_position, utm_campaign, utm_medium, utm_source
  campaign_daily_spend: campaign_id, clicks, impressions, platform, reported_conversions, spend_amount, spend_currency, spend_date
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  marketing_campaigns: budget_currency, campaign_id, campaign_name, campaign_type, channel, end_date, owner_department, start_date, status, target_audience, total_budget

