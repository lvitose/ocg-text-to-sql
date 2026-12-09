# FAILURE filip.027__ocg24__agent__iter1

TIER: OCG-24   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 1   QUESTION ID: filip.027   DIFFICULTY: very_hard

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
WITH sessions_2025 AS (
    SELECT
        session_id,
        device_category,
        event_name
    FROM
        silver_google_events_mock
    WHERE
        EXTRACT(YEAR FROM CAST(event_timestamp AS DATE)) = 2025
),
session_conversions AS (
    SELECT
        session_id,
        device_category,
        MAX(CASE WHEN event_name = 'view_item' THEN 1 ELSE 0 END) AS has_view_item,
        MAX(CASE WHEN event_name = 'purchase' THEN 1 ELSE 0 END) AS has_purchase
    FROM
        sessions_2025
    GROUP BY
        session_id,
        device_category
)
SELECT
    device_category,
    ROUND(
        (CAST(SUM(CASE WHEN has_view_item = 1 AND has_purchase = 1 THEN 1 ELSE 0 END) AS DOUBLE) * 100.0)
        / COUNT(session_id), 2
    ) AS conversion_rate_percentage
FROM
    session_conversions
GROUP BY
    device_category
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
- get_table_columns({"compact": false, "table_name": "silver_google_events_mock"})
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

=== Relevant Metrics (searched 4 concepts: ['device category', 'product view purchase conversion rate', 'product view and purchase events', 'session year 2025']) ===
  0.961  [METRIC] brand_conversion_rate = 100.0 * COUNT(DISTINCT customer_id) FILTER (WHERE customer showed intent for brand AND customer also has a non-cancelled order containing a product of that brand) / NULLIF(COUNT(DISTINCT customer_id) FILTER (WHERE customer showed intent for brand), 0)
         Customer-level conversion rate per brand: the percentage of customers who first showed intent for a 
         filter: Intent events: event_name IN ('view_item', 'add_to_cart') in silver_google_events_mock with customer_id IS NOT NULL and product_sku IS NOT NULL. Purchases: g_orders.is_cancelled = FALSE (cancellation removes the buy event; returns do not). Brand mapping: g_products.brand via product_sku.
         note: Implementation typically uses two CTEs: brand_intent (DISTINCT customer_id, brand from filtered events JOIN g_products o
         uses: silver_google_events_mock.customer_id, silver_google_events_mock.event_name, silver_google_events_mock.product_sku, g_orders.customer_id, g_orders.is_cancelled, g_order_items.order_id, g_order_items.product_sku, g_products.brand, g_products.sku

=== Relevant Columns ===
  1.0  silver_google_events_mock.event_name (STRING) — Type of user interaction: 'page_view' (visited a page), 'view_item' (viewed a pr
         values: page_view, view_item
  0.996  silver_google_events_mock.device_category (STRING) — Type of device used for the interaction: 'desktop', 'mobile', or 'tablet'
         values: mobile, desktop
  0.46  silver_google_events_mock.product_sku (STRING FK→g_products.sku) — Stock Keeping Unit of the product involved in the event. NULL for events not rel
         values: SKU-119b5eca1ae5, SKU-e5ca559f4f2e

=== Value Matches ===
  "purchase" → silver_google_events_mock.event_name — Type of user interaction: 'page_view' (visited a page), 'vie
  "express" → g_order_properties.shipping_method — Shipping method selected for the order: 'standard' (3-5 days
  "express" → shipments.shipping_method — Shipping speed selected for this shipment: 'standard' (3-5 b

=== Exact Column Names (hit columns + PK/FK) ===
  g_order_items: creation_tm, customer_id, data_source_system, external_order_id, is_return, item_description, item_id, item_type, line_item_id, line_item_number, margin_gross, margin_net, order_date, order_datetime, order_id, order_month, order_sys_cd, order_year, original_date, persona_id, product_quantity, product_sku, product_total_list_price_gross, product_unit_discount_value, product_unit_list_price_gross, product_unit_sales_price_gross, revenue_gross, revenue_net, string_attributes, voucher_source
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  g_products: avg_order_price, avg_quantity_per_order, brand, color, current_discount_price, current_price, days_since_last_order, first_order_date, group_id, is_active, is_active_last_30_days, is_active_last_365_days, is_active_last_90_days, last_order_date, link, margin_rate, max_order_price, medium_category_id, medium_category_label, min_order_price, product_id, return_rate, sku, stock, sub_category_id, sub_category_label, supplier_id, title, top_category_id, top_category_label, total_margin_gross, total_margin_net, total_orders_count, total_quantity_ordered, total_quantity_returned, total_revenue_gross, total_revenue_net, unique_customers_count
  silver_google_events_mock: customer_id, device_category, event_name, event_timestamp, product_sku, session_id, user_pseudo_id

