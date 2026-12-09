# FAILURE luka.027__ocg32__agent__iter1

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 1   QUESTION ID: luka.027   DIFFICULTY: hard

QUESTION:
Compare the return on advertising spend (ROAS) of the Google Ads channel and the Meta Ads channel in 2025. For each of the two channels, return the channel, the total ad spend, the total attributed revenue from non-cancelled orders, and the ROAS (attributed revenue divided by spend) rounded to 4 decimals. Round monetary values to 2 decimals. Order alphabetically by channel name.

GOLD SQL:
WITH spend_2025 AS (
    SELECT mc.channel, SUM(s.spend_amount) AS spend
    FROM campaign_daily_spend  s
    JOIN marketing_campaigns mc ON s.campaign_id = mc.campaign_id
    WHERE EXTRACT(YEAR FROM s.spend_date) = 2025
      AND mc.channel IN ('google_ads', 'meta_ads')
    GROUP BY mc.channel
),
revenue_2025 AS (
    SELECT mc.channel,
           SUM(o.total_amount * ca.attribution_weight) AS attributed_revenue
    FROM campaign_attributions ca
    JOIN marketing_campaigns mc ON ca.campaign_id = mc.campaign_id
    JOIN g_orders o ON ca.order_id = o.order_id
    WHERE EXTRACT(YEAR FROM o.order_date) = 2025
      AND o.is_cancelled = FALSE
      AND mc.channel IN ('google_ads', 'meta_ads')
    GROUP BY mc.channel
)
SELECT s.channel,
       ROUND(s.spend::DOUBLE, 2) AS spend,
       ROUND(COALESCE(r.attributed_revenue, 0)::DOUBLE, 2) AS attributed_revenue,
       ROUND((COALESCE(r.attributed_revenue, 0) / NULLIF(s.spend, 0))::DOUBLE, 4) AS roas
FROM spend_2025 s
LEFT JOIN revenue_2025 r ON r.channel = s.channel
ORDER BY s.channel

SYSTEM SQL:
WITH AdSpend AS (
    SELECT
        mc.channel,
        SUM(cds.spend_amount) AS total_spend
    FROM
        campaign_daily_spend AS cds
    JOIN
        marketing_campaigns AS mc
        ON cds.campaign_id = mc.campaign_id
    WHERE
        EXTRACT(YEAR FROM cds.spend_date) = 2025
        AND mc.channel IN ('google_ads', 'meta_ads')
    GROUP BY
        mc.channel
),
AttributedRevenue AS (
    SELECT
        mc.channel,
        SUM(go.total_amount * ca.attribution_weight) AS total_attributed_revenue
    FROM
        campaign_attributions AS ca
    JOIN
        g_orders AS go
        ON ca.order_id = go.order_id
    JOIN
        marketing_campaigns AS mc
        ON ca.campaign_id = mc.campaign_id
    WHERE
        EXTRACT(YEAR FROM ca.touchpoint_date) = 2025
        AND go.is_cancelled = FALSE
        AND mc.channel IN ('google_ads', 'meta_ads')
    GROUP BY
        mc.channel
)
SELECT
    ar.channel,
    ROUND(COALESCE(s.total_spend, 0), 2) AS total_ad_spend,
    ROUND(COALESCE(ar.total_attributed_revenue, 0), 2) AS total_attributed_revenue,
    ROUND(COALESCE(ar.total_attributed_revenue, 0) / NULLIF(COALESCE(s.total_spend, 0), 0), 4) AS roas
FROM
    AttributedRevenue AS ar
LEFT JOIN
    AdSpend AS s
    ON ar.channel = s.channel
ORDER BY
    ar.channel;

COMPARATOR VERDICT: Ordered mismatch: 0/2 positional matches

GOLD RESULT (first rows):
columns: ['channel', 'spend', 'attributed_revenue', 'roas']
['google_ads', '317172.41', '117078.64', '0.3691']
['meta_ads', '306199.17', '161773.17', '0.5283']

SYSTEM RESULT (first rows):
columns: ['channel', 'total_ad_spend', 'total_attributed_revenue', 'roas']
['google_ads', '317172.41', '115843.31', '0.3652']
['meta_ads', '306199.17', '166553.3', '0.5439']

TOOL CALLS MADE BY THE AGENT (4):
- find_join_path({"table_a": "campaign_daily_spend", "table_b": "marketing_campaigns"})
- find_join_path({"table_a": "campaign_attributions", "table_b": "g_orders"})
- find_join_path({"table_a": "campaign_attributions", "table_b": "marketing_campaigns"})
- validate_sql({"sql": "\nWITH AdSpend AS (\n    SELECT\n        mc.channel,\n        SUM(cds.spend_amount) AS total_spend\n    FROM\n        campaign_daily_spend AS cds\n    JOIN\n        marketing_campaigns AS mc\n        ON cds.campaign_id = mc.campaign_id\n    WHERE\n        EXTRACT(YEAR FROM cds.spend_date) = 2025\n        AND mc.channel IN ('google_ads', 'meta_ads')\n    GROUP BY\n        mc.channel\n),\nAttributedRevenue AS (\n    SELECT\n        mc.channel,\n        SUM(go.total_amount * ca.attribution_weight) AS total_attributed_revenue\n    FROM\n        campaign_attributions AS ca\n    JOIN\n        g_orders AS go\n        ON ca.order_id = go.order_id\n    JOIN\n        marketing_campaigns AS mc\n        ON ca.campaign_id = mc.campaign_id\n    WHERE\n        EXTRACT(YEAR FROM ca.touchpoint_date) = 2025\n        AND go.is_cancelled = FALSE\n        AND mc.channel IN ('google_ads', 'meta_ads')\n    GROUP BY\n        mc.channel\n)\nSELECT\n    ar.channel,\n    ROUND(COALESCE(s.total_spend, 0), 2) AS total_ad_spend,\n    ROUND(COALESCE(ar.total_attributed_revenue, 0), 2) AS total_attributed_revenue,\n    ROUND(COALESCE(ar.total_attributed_revenue, 0) / NULLIF(COALESCE(s.total_spend, 0), 0), 4) AS roas\nFROM\n    AttributedRevenue AS ar\nLEFT JOIN\n    AdSpend AS s\n    ON ar.channel = s.channel\nORDER BY\n    ar.channel;\n"})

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

=== Relevant Metrics (searched 4 concepts: ['return on advertising spend', 'advertising channel name', 'total advertising spend', 'attributed revenue non-cancelled orders']) ===
  1.0  [METRIC] return_on_ad_spend = SUM(g_orders.total_amount * campaign_attributions.attribution_weight) / NULLIF(SUM(campaign_daily_spend.spend_amount), 0)
         Return on Advertising Spend (ROAS) — the ratio of attributed revenue to ad spend. Industry standard 
         filter: Match attribution and spend windows to the same campaign_id
         note: Use attribution_weight to allocate fractional credit for multi-touch journeys. ROAS is computed per-campaign then aggreg
         uses: g_orders.total_amount, campaign_attributions.attribution_weight, campaign_attributions.order_id, campaign_daily_spend.spend_amount
  0.842  [METRIC] customer_acquisition_cost = SUM(campaign_daily_spend.spend_amount) / NULLIF(COUNT(DISTINCT CASE WHEN g_orders.nth_order = 1 THEN campaign_attributions.customer_id END), 0)
         Customer Acquisition Cost (CAC) — the average cost to acquire one new customer via marketing. Comput
         filter: Match spend window to first-order window; consider only attributed orders (campaign_attributions.order_id IS NOT NULL)
         note: Only count NEW customers (nth_order = 1). For cohort-specific CAC, group by first_order_date month.
         uses: campaign_daily_spend.spend_amount, campaign_attributions.customer_id, g_orders.nth_order
  0.692  [METRIC] revenue_net = SUM(g_orders.total_amount_net)
         Total net revenue excluding tax from product sales, after accounting for returns and voucher discoun
         filter: Exclude cancelled orders: WHERE g_orders.is_cancelled = FALSE
         note: Net revenue removes the Swiss VAT (7.7%) from the gross amount. Use this for margin calculations and profitability analy
         uses: g_orders.total_amount_net, g_orders.is_cancelled
  0.539  [METRIC] revenue_gross = SUM(g_orders.total_amount)
         Total gross revenue including tax from product sales, after accounting for returns and voucher disco
         filter: Exclude cancelled orders: WHERE g_orders.is_cancelled = FALSE
         note: total_amount already includes voucher deductions and return adjustments. Do NOT subtract vouchers separately — they are 
         uses: g_orders.total_amount, g_orders.is_cancelled

=== Relevant Columns ===
  1.0  marketing_campaigns.channel (STRING) — Primary marketing channel: 'google_ads', 'meta_ads', 'tiktok_ads', 'email', 'dis
         values: google_ads, meta_ads
  0.454  campaign_daily_spend.clicks (INT64) — Number of clicks the ads received
         values: 450, 297

=== Value Matches ===
  "return_only" → g_orders.return_type — Classification of the return status: 'full' (all products re
  "google" → campaign_attributions.utm_source — UTM source parameter: 'google', 'facebook', 'tiktok', 'newsl
  "google" → crm_leads.utm_source — UTM source parameter from the lead's first website visit, us
  "google_ads" → marketing_campaigns.channel — Primary marketing channel: 'google_ads', 'meta_ads', 'tiktok

=== Exact Column Names (hit columns + PK/FK) ===
  campaign_attributions: attribution_id, attribution_type, attribution_weight, campaign_id, customer_id, order_id, session_id, touchpoint_date, touchpoint_position, utm_campaign, utm_medium, utm_source
  campaign_daily_spend: campaign_id, clicks, impressions, platform, reported_conversions, spend_amount, spend_currency, spend_date
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  marketing_campaigns: budget_currency, campaign_id, campaign_name, campaign_type, channel, end_date, owner_department, start_date, status, target_audience, total_budget

