# FAILURE filip.016__ocg32__agent__iter3

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 3   QUESTION ID: filip.016   DIFFICULTY: hard

QUESTION:
For each marketing channel, compute the return on advertising spend (ROAS) in the fourth quarter of 2025, defined as total last-touch attributed revenue from non-cancelled orders placed in that quarter, divided by the total ad spend over the same quarter. For ad spend, count only those daily spend records that were already booked in Swiss francs; do not attempt to convert spend recorded in any other currency. Only return channels that have at least one CHF-denominated spend record in the quarter (i.e., skip channels whose entire quarterly spend is in non-CHF currencies). Round the ROAS to 2 decimal places and order from highest to lowest, breaking ties on ROAS by channel name alphabetically ascending.

GOLD SQL:
WITH channel_revenue AS (
  SELECT mc.channel,
         SUM(go.total_amount * ca.attribution_weight) AS attributed_revenue
  FROM campaign_attributions ca
  JOIN marketing_campaigns mc ON ca.campaign_id = mc.campaign_id
  JOIN g_orders go ON ca.order_id = go.order_id
  WHERE go.order_date BETWEEN DATE '2025-10-01' AND DATE '2025-12-31'
    AND go.is_cancelled = FALSE
    AND ca.attribution_type = 'last_touch'
  GROUP BY mc.channel
),
channel_spend AS (
  SELECT mc.channel,
         SUM(cs.spend_amount) AS total_spend_chf
  FROM campaign_daily_spend cs
  JOIN marketing_campaigns mc ON cs.campaign_id = mc.campaign_id
  WHERE cs.spend_date BETWEEN DATE '2025-10-01' AND DATE '2025-12-31'
    AND cs.spend_currency = 'CHF'
  GROUP BY mc.channel
)
SELECT cr.channel,
       ROUND(cr.attributed_revenue / NULLIF(cs.total_spend_chf, 0), 2) AS roas
FROM channel_revenue cr
JOIN channel_spend cs ON cr.channel = cs.channel
ORDER BY roas DESC, cr.channel ASC

SYSTEM SQL:
WITH
  q4_2025_revenue AS (
    SELECT
      ca.campaign_id,
      SUM(go.total_amount * ca.attribution_weight) AS attributed_revenue
    FROM
      g_orders AS go
      INNER JOIN campaign_attributions AS ca ON go.order_id = ca.order_id
    WHERE
      go.is_cancelled = FALSE
      AND CAST(go.order_date AS DATE) >= '2025-10-01'
      AND CAST(go.order_date AS DATE) <= '2025-12-31'
      AND ca.attribution_type = 'last_touch'
    GROUP BY
      ca.campaign_id
  ),
  q4_2025_chf_spend AS (
    SELECT
      cds.campaign_id,
      SUM(cds.spend_amount) AS chf_ad_spend
    FROM
      campaign_daily_spend AS cds
    WHERE
      CAST(cds.spend_date AS DATE) >= '2025-10-01'
      AND CAST(cds.spend_date AS DATE) <= '2025-12-31'
      AND cds.spend_currency = 'CHF'
    GROUP BY
      cds.campaign_id
  )
SELECT
  mc.channel,
  ROUND(
    SUM(COALESCE(qr.attributed_revenue, 0)) / NULLIF(SUM(qcs.chf_ad_spend), 0),
    2
  ) AS roas
FROM
  marketing_campaigns AS mc
  LEFT JOIN q4_2025_revenue AS qr ON mc.campaign_id = qr.campaign_id
  INNER JOIN q4_2025_chf_spend AS qcs ON mc.campaign_id = qcs.campaign_id
GROUP BY
  mc.channel
HAVING
  SUM(qcs.chf_ad_spend) IS NOT NULL
ORDER BY
  roas DESC,
  mc.channel ASC;

COMPARATOR VERDICT: Ordered mismatch: 2/3 positional matches

GOLD RESULT (first rows):
columns: ['channel', 'roas']
['google_ads', '0.11']
['meta_ads', '0.06']
['organic_social', '0.06']

SYSTEM RESULT (first rows):
columns: ['channel', 'roas']
['google_ads', '0.08']
['meta_ads', '0.06']
['organic_social', '0.06']

TOOL CALLS MADE BY THE AGENT (13):
- find_join_path({"table_b": "campaign_attributions", "table_a": "g_orders"})
- find_join_path({"table_b": "marketing_campaigns", "table_a": "campaign_attributions"})
- find_join_path({"table_b": "marketing_campaigns", "table_a": "campaign_daily_spend"})
- get_table_columns({"only_keys": true, "table_name": "g_orders"})
- get_table_columns({"only_keys": true, "table_name": "campaign_attributions"})
- get_table_columns({"only_keys": true, "table_name": "campaign_daily_spend"})
- get_table_columns({"only_keys": true, "table_name": "marketing_campaigns"})
- get_column_details({"column_name": "order_date", "table_name": "g_orders"})
- get_column_details({"column_name": "spend_date", "table_name": "campaign_daily_spend"})
- get_column_details({"column_name": "spend_currency", "table_name": "campaign_daily_spend"})
- get_column_details({"column_name": "attribution_type", "table_name": "campaign_attributions"})
- get_column_details({"column_name": "channel", "table_name": "marketing_campaigns"})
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

=== Relevant Metrics (searched 3 concepts: ['marketing channel', 'last-touch non-cancelled revenue', 'ad spend Swiss francs']) ===
  0.642  [METRIC] return_on_ad_spend = SUM(g_orders.total_amount * campaign_attributions.attribution_weight) / NULLIF(SUM(campaign_daily_spend.spend_amount), 0)
         Return on Advertising Spend (ROAS) — the ratio of attributed revenue to ad spend. Industry standard 
         filter: Match attribution and spend windows to the same campaign_id
         note: Use attribution_weight to allocate fractional credit for multi-touch journeys. ROAS is computed per-campaign then aggreg
         uses: g_orders.total_amount, campaign_attributions.attribution_weight, campaign_attributions.order_id, campaign_daily_spend.spend_amount

=== Relevant Columns ===
  0.999  marketing_campaigns.channel (STRING) — Primary marketing channel: 'google_ads', 'meta_ads', 'tiktok_ads', 'email', 'dis
         values: google_ads, meta_ads

=== Value Matches ===
  "marketing" → employees.department — Organizational department: 'operations', 'customer_service',
  "last_touch" → campaign_attributions.attribution_type — Attribution model used to assign weight: 'first_touch', 'las
  "quarterly" → crm_opportunities.payment_terms — Proposed payment terms: 'NET30', 'NET60', 'annual_upfront', 
  "quarterly" → crm_quotes.payment_terms — Payment terms specified in the quote: 'NET30', 'NET60', 'ann
  "quarterly" → crm_contracts.billing_frequency — How often the customer is invoiced: 'monthly', 'quarterly', 
  "converted" → crm_leads.status — Current status in the lead lifecycle: 'new' (just created), 
  "OTHER" → g_orders.cancel_reason — Reason for cancellation from the source system, such as 'CUS
  "return_only" → g_orders.return_type — Classification of the return status: 'full' (all products re

=== Exact Column Names (hit columns + PK/FK) ===
  campaign_attributions: attribution_id, attribution_type, attribution_weight, campaign_id, customer_id, order_id, session_id, touchpoint_date, touchpoint_position, utm_campaign, utm_medium, utm_source
  campaign_daily_spend: campaign_id, clicks, impressions, platform, reported_conversions, spend_amount, spend_currency, spend_date
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  marketing_campaigns: budget_currency, campaign_id, campaign_name, campaign_type, channel, end_date, owner_department, start_date, status, target_audience, total_budget

