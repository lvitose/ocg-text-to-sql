# FAILURE marko.012__ocg32__agent__iter3

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 3   QUESTION ID: marko.012   DIFFICULTY: very_hard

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
WITH AttributedMargin AS (
    SELECT
        mc.target_audience,
        ROUND(SUM(go.total_margin_gross * ca.attribution_weight), 2) AS total_attributed_margin
    FROM
        campaign_attributions AS ca
    LEFT JOIN
        g_orders AS go ON ca.order_id = go.order_id
    INNER JOIN
        marketing_campaigns AS mc ON ca.campaign_id = mc.campaign_id
    WHERE
        go.is_cancelled = FALSE
        AND EXTRACT(YEAR FROM go.order_date) = 2025
        AND EXTRACT(YEAR FROM ca.touchpoint_date) = 2025
    GROUP BY
        mc.target_audience
),
CampaignSpend AS (
    SELECT
        mc.target_audience,
        ROUND(SUM(cds.spend_amount), 2) AS total_campaign_spend
    FROM
        campaign_daily_spend AS cds
    INNER JOIN
        marketing_campaigns AS mc ON cds.campaign_id = mc.campaign_id
    WHERE
        EXTRACT(YEAR FROM cds.spend_date) = 2025
    GROUP BY
        mc.target_audience
)
SELECT
    COALESCE(am.target_audience, cs.target_audience) AS target_audience,
    COALESCE(am.total_attributed_margin, 0.00) AS total_attributed_margin,
    COALESCE(cs.total_campaign_spend, 0.00) AS total_campaign_spend,
    ROUND(COALESCE(am.total_attributed_margin, 0.00) - COALESCE(cs.total_campaign_spend, 0.00), 2) AS profit
FROM
    AttributedMargin AS am
FULL OUTER JOIN
    CampaignSpend AS cs ON am.target_audience = cs.target_audience
ORDER BY
    profit DESC;

COMPARATOR VERDICT: Ordered mismatch: 2/7 positional matches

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
['new_customers', '14025.98', '26923.17', '-12897.19']
['geo_ch', '10847.06', '27253.15', '-16406.09']
['lapsed', '7111.51', '40969.78', '-33858.27']
['all', '11777.89', '73764.48', '-61986.59']
['geo_de', '57550.17', '165685.47', '-108135.3']
... (7 rows in total)

TOOL CALLS MADE BY THE AGENT (5):
- find_join_path({"table_b": "marketing_campaigns", "table_a": "campaign_attributions"})
- find_join_path({"table_b": "g_orders", "table_a": "campaign_attributions"})
- find_join_path({"table_b": "marketing_campaigns", "table_a": "campaign_daily_spend"})
- get_table_columns({"like": "%margin_gross%", "table_name": "g_orders"})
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

=== Relevant Metrics (searched 5 concepts: ['target audience', 'campaign attributed margin', 'total campaign spend', 'campaign profit', 'non-cancelled orders']) ===
  0.992  [METRIC] brand_retention_rate = 100.0 * COUNT(DISTINCT customer_id) FILTER (WHERE customer placed 2+ distinct non-cancelled orders containing the brand) / NULLIF(COUNT(DISTINCT customer_id) FILTER (WHERE customer placed 1+ non-cancelled order containing the brand), 0)
         Customer-level retention rate per brand using the repeat-purchase definition: the percentage of cust
         filter: Both numerator and denominator restrict to non-cancelled orders (g_orders.is_cancelled = FALSE). Brand membership of an order is determined by: at least one product in the order belongs to the brand, mapped through g_order_items.product_sku → g_products.brand. Do NOT also filter g_order_items.is_return — a returned item still represents a buy event.
         note: Repeat-purchase definition (no time window — lifetime). Implementation: for each (customer_id, brand) pair count distinc
         uses: g_orders.customer_id, g_orders.order_id, g_orders.is_cancelled, g_order_items.order_id, g_order_items.product_sku, g_products.brand, g_products.sku
  0.988  [METRIC] return_on_ad_spend = SUM(g_orders.total_amount * campaign_attributions.attribution_weight) / NULLIF(SUM(campaign_daily_spend.spend_amount), 0)
         Return on Advertising Spend (ROAS) — the ratio of attributed revenue to ad spend. Industry standard 
         filter: Match attribution and spend windows to the same campaign_id
         note: Use attribution_weight to allocate fractional credit for multi-touch journeys. ROAS is computed per-campaign then aggreg
         uses: g_orders.total_amount, campaign_attributions.attribution_weight, campaign_attributions.order_id, campaign_daily_spend.spend_amount
  0.985  [METRIC] brand_conversion_rate = 100.0 * COUNT(DISTINCT customer_id) FILTER (WHERE customer showed intent for brand AND customer also has a non-cancelled order containing a product of that brand) / NULLIF(COUNT(DISTINCT customer_id) FILTER (WHERE customer showed intent for brand), 0)
         Customer-level conversion rate per brand: the percentage of customers who first showed intent for a 
         filter: Intent events: event_name IN ('view_item', 'add_to_cart') in silver_google_events_mock with customer_id IS NOT NULL and product_sku IS NOT NULL. Purchases: g_orders.is_cancelled = FALSE (cancellation removes the buy event; returns do not). Brand mapping: g_products.brand via product_sku.
         note: Implementation typically uses two CTEs: brand_intent (DISTINCT customer_id, brand from filtered events JOIN g_products o
         uses: silver_google_events_mock.customer_id, silver_google_events_mock.event_name, silver_google_events_mock.product_sku, g_orders.customer_id, g_orders.is_cancelled, g_order_items.order_id, g_order_items.product_sku, g_products.brand, g_products.sku
  0.974  [METRIC] customer_acquisition_cost = SUM(campaign_daily_spend.spend_amount) / NULLIF(COUNT(DISTINCT CASE WHEN g_orders.nth_order = 1 THEN campaign_attributions.customer_id END), 0)
         Customer Acquisition Cost (CAC) — the average cost to acquire one new customer via marketing. Comput
         filter: Match spend window to first-order window; consider only attributed orders (campaign_attributions.order_id IS NOT NULL)
         note: Only count NEW customers (nth_order = 1). For cohort-specific CAC, group by first_order_date month.
         uses: campaign_daily_spend.spend_amount, campaign_attributions.customer_id, g_orders.nth_order
  0.707  [METRIC] order_count = COUNT(DISTINCT g_orders.order_id)
         Total number of orders placed by customers. Each order is counted once regardless of how many items 
         filter: Exclude cancelled orders: WHERE g_orders.is_cancelled = FALSE
         note: Always use COUNT(DISTINCT order_id) rather than COUNT(*) when joining with other tables to avoid double-counting from on
         uses: g_orders.order_id, g_orders.is_cancelled

=== Relevant Columns ===
  0.994  marketing_campaigns.target_audience (STRING) — Intended audience segment: 'new_customers', 'lapsed' (inactive customers), 'vip'
         values: geo_de, b2b
  0.991  campaign_daily_spend.spend_amount (FLOAT64) — Amount spent in spend_currency for that day, platform, and campaign
         values: 208.63, 71.89
  0.956  marketing_campaigns.total_budget (FLOAT64) — Total budget allocated to the campaign in the budget currency
         values: 1504.66, 1136.82
  0.932  g_orders.cancel_reason (STRING) — Reason for cancellation from the source system, such as 'CUSTOMER', 'INVENTORY',
         values: FRAUD, INVENTORY
  0.896  g_orders.is_cancelled (BOOLEAN) — TRUE if the order was cancelled. FALSE for accounts without cancellation trackin
         values: False, True
  0.817  campaign_daily_spend.clicks (INT64) — Number of clicks the ads received
         values: 450, 297
  0.776  campaign_daily_spend.reported_conversions (INT64) — Number of conversions as reported by the platform itself. These are typically in
         values: 4, 5
  0.769  g_orders.nth_order (INT64) — Sequential order number for this customer across all their orders, including can
         values: 1, 2
  0.682  supplier_purchase_orders.actual_delivery_date (STRING) — Date when the goods were actually received. NULL for orders that have not yet be
         values: 2025-03-25, 2024-11-28
  0.529  campaign_daily_spend.spend_date (STRING PK) — Date for which spend is reported
         values: 2025-08-20, 2025-08-21
  0.506  campaign_attributions.campaign_id (STRING FK→marketing_campaigns.campaign_id) — Identifier of the marketing campaign attributed

=== Value Matches ===
  "marketing" → employees.department — Organizational department: 'operations', 'customer_service',
  "weight" → product_property_optimized.property_name — Name of the product attribute, such as 'size', 'material', o
  "converted" → crm_leads.status — Current status in the lead lifecycle: 'new' (just created), 
  "order" → gl_entries.source_document_type — Type of source document that triggered this entry: 'order' (

=== Exact Column Names (hit columns + PK/FK) ===
  campaign_attributions: attribution_id, attribution_type, attribution_weight, campaign_id, customer_id, order_id, session_id, touchpoint_date, touchpoint_position, utm_campaign, utm_medium, utm_source
  campaign_daily_spend: campaign_id, clicks, impressions, platform, reported_conversions, spend_amount, spend_currency, spend_date
  g_order_items: creation_tm, customer_id, data_source_system, external_order_id, is_return, item_description, item_id, item_type, line_item_id, line_item_number, margin_gross, margin_net, order_date, order_datetime, order_id, order_month, order_sys_cd, order_year, original_date, persona_id, product_quantity, product_sku, product_total_list_price_gross, product_unit_discount_value, product_unit_list_price_gross, product_unit_sales_price_gross, revenue_gross, revenue_net, string_attributes, voucher_source
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  g_products: avg_order_price, avg_quantity_per_order, brand, color, current_discount_price, current_price, days_since_last_order, first_order_date, group_id, is_active, is_active_last_30_days, is_active_last_365_days, is_active_last_90_days, last_order_date, link, margin_rate, max_order_price, medium_category_id, medium_category_label, min_order_price, product_id, return_rate, sku, stock, sub_category_id, sub_category_label, supplier_id, title, top_category_id, top_category_label, total_margin_gross, total_margin_net, total_orders_count, total_quantity_ordered, total_quantity_returned, total_revenue_gross, total_revenue_net, unique_customers_count
  marketing_campaigns: budget_currency, campaign_id, campaign_name, campaign_type, channel, end_date, owner_department, start_date, status, target_audience, total_budget
  silver_google_events_mock: customer_id, device_category, event_name, event_timestamp, product_sku, session_id, user_pseudo_id
  supplier_purchase_orders: actual_delivery_date, currency, expected_delivery_date, num_items, order_date, purchase_order_id, status, supplier_id, total_amount

