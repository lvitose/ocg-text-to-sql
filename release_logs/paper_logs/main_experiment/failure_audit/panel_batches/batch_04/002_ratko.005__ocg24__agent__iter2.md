# FAILURE ratko.005__ocg24__agent__iter2

TIER: OCG-24   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 2   QUESTION ID: ratko.005   DIFFICULTY: hard

QUESTION:
For each store where customers placed non-cancelled orders during 2025, return — in this exact column order — the store name, the number of orders placed, and the average gross order value. Round the average gross order value to 2 decimals. Order rows from highest average to lowest.

GOLD SQL:
SELECT op.store,
       COUNT(*) AS n_orders,
       ROUND(AVG(o.total_amount)::DOUBLE, 2) AS avg_order_value_gross
FROM g_orders o
JOIN g_order_properties op USING (order_id)
WHERE EXTRACT(YEAR FROM o.order_date) = 2025
  AND o.is_cancelled = FALSE
GROUP BY op.store
ORDER BY avg_order_value_gross DESC

SYSTEM SQL:
WITH filtered_orders AS (
    SELECT
        order_id,
        total_amount
    FROM
        g_orders
    WHERE
        is_cancelled = FALSE
        AND EXTRACT(YEAR FROM order_date) = 2025
),
order_sources AS (
    SELECT DISTINCT
        order_id,
        data_source_system
    FROM
        g_order_items
),
joined_data AS (
    SELECT
        fo.order_id,
        fo.total_amount,
        os.data_source_system AS store_name
    FROM
        filtered_orders AS fo
    INNER JOIN
        order_sources AS os
        ON fo.order_id = os.order_id
)
SELECT
    store_name,
    COUNT(DISTINCT order_id) AS number_of_orders,
    ROUND(AVG(total_amount), 2) AS average_gross_order_value
FROM
    joined_data
GROUP BY
    store_name
ORDER BY
    average_gross_order_value DESC;

COMPARATOR VERDICT: Ordered mismatch: expected 5 rows, got 4 (0/4 positional matches)

GOLD RESULT (first rows):
columns: ['store', 'n_orders', 'avg_order_value_gross']
['online', '1222', '745.35']
['store_zurich', '85', '707.51']
['store_bern', '69', '699.18']
['store_basel', '36', '541.9']
['store_geneva', '22', '488.61']

SYSTEM RESULT (first rows):
columns: ['store_name', 'number_of_orders', 'average_gross_order_value']
['custom', '278', '854.26']
['shopify', '652', '841.73']
['erp', '1050', '801.24']
['magento', '1298', '764.67']

TOOL CALLS MADE BY THE AGENT (8):
- search_schema({"question": "store name", "top_k": 5.0})
- get_table_columns({"compact": false, "table_name": "g_orders"})
- get_table_columns({"compact": false, "table_name": "g_customer_analytics"})
- get_distinct_values({"table_name": "g_orders", "column_name": "data_source_system"})
- get_distinct_values({"table_name": "g_order_items", "column_name": "data_source_system"})
- explore({"entity": "g_orders"})
- find_join_path({"table_b": "g_order_items", "table_a": "g_orders"})
- validate_sql() [forced by harness]

GOLD COLUMNS NOT PRESENT IN THE SEED (computed): ['g_order_properties.order_id', 'g_order_properties.store']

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

=== Relevant Metrics (searched 3 concepts: ['store name', 'number of non-cancelled orders', 'average gross order value 2025']) ===
  0.919  [METRIC] brand_retention_rate = 100.0 * COUNT(DISTINCT customer_id) FILTER (WHERE customer placed 2+ distinct non-cancelled orders containing the brand) / NULLIF(COUNT(DISTINCT customer_id) FILTER (WHERE customer placed 1+ non-cancelled order containing the brand), 0)
         Customer-level retention rate per brand using the repeat-purchase definition: the percentage of cust
         filter: Both numerator and denominator restrict to non-cancelled orders (g_orders.is_cancelled = FALSE). Brand membership of an order is determined by: at least one product in the order belongs to the brand, mapped through g_order_items.product_sku → g_products.brand. Do NOT also filter g_order_items.is_return — a returned item still represents a buy event.
         note: Repeat-purchase definition (no time window — lifetime). Implementation: for each (customer_id, brand) pair count distinc
         uses: g_orders.customer_id, g_orders.order_id, g_orders.is_cancelled, g_order_items.order_id, g_order_items.product_sku, g_products.brand, g_products.sku
  0.653  [METRIC] order_count = COUNT(DISTINCT g_orders.order_id)
         Total number of orders placed by customers. Each order is counted once regardless of how many items 
         filter: Exclude cancelled orders: WHERE g_orders.is_cancelled = FALSE
         note: Always use COUNT(DISTINCT order_id) rather than COUNT(*) when joining with other tables to avoid double-counting from on
         uses: g_orders.order_id, g_orders.is_cancelled
  0.549  [METRIC] average_order_value = SUM(g_orders.total_amount) / COUNT(DISTINCT g_orders.order_id)
         Average gross revenue per order (AOV). A key e-commerce metric indicating how much customers spend p
         filter: Exclude cancelled orders: WHERE g_orders.is_cancelled = FALSE
         note: This is revenue-weighted AOV. For customer-level AOV, use g_customer_analytics.avg_order_value_gross which is pre-calcul
         uses: g_orders.total_amount, g_orders.order_id, g_orders.is_cancelled

=== Relevant Columns ===
  0.969  g_customer_analytics.avg_order_value_gross (FLOAT64) — Average gross order value including tax, calculated as lifetime_revenue_gross di
         values: 839.02, 920.18
  0.903  g_orders.nth_order (INT64) — Sequential order number for this customer across all their orders, including can
         values: 1, 2
  0.779  g_customer_analytics.avg_order_margin_gross (FLOAT64) — Average gross margin per order
         values: 4.83, 2.54
  0.654  g_orders.total_amount (FLOAT64) — Total order amount gross including tax, calculated as the sum of all line item r
         values: 10.8, 29
  0.578  g_orders.total_margin_gross (FLOAT64) — Total gross margin for the order, calculated as the sum of all line item margin_
         values: 2.63, 3.61

=== Exact Column Names (hit columns + PK/FK) ===
  g_customer_analytics: account_creation, address, avg_days_between_orders, avg_order_margin_gross, avg_order_margin_net, avg_order_size, avg_order_size_before_returns, avg_order_value_gross, avg_order_value_net, city, countryiso, customer_card, customer_id, customer_lifetime_days, customer_source, date_of_birth, days_since_last_order, email, emails, first_order_date, firstname, gender, is_active, is_repeat_customer, language, last_order_date, lastname, latitude, lifetime_margin_gross, lifetime_margin_net, lifetime_orders, lifetime_orders_regular, lifetime_orders_with_returns, lifetime_quantity, lifetime_quantity_ordered, lifetime_quantity_returned, lifetime_revenue_gross, lifetime_revenue_net, longitude, mobile_phone, order_dates, phone, primary_persona_id, region_cd, return_rate_percent, salutation, subscriber_id, verified_mobile_phone, zipcode
  g_order_items: creation_tm, customer_id, data_source_system, external_order_id, is_return, item_description, item_id, item_type, line_item_id, line_item_number, margin_gross, margin_net, order_date, order_datetime, order_id, order_month, order_sys_cd, order_year, original_date, persona_id, product_quantity, product_sku, product_total_list_price_gross, product_unit_discount_value, product_unit_list_price_gross, product_unit_sales_price_gross, revenue_gross, revenue_net, string_attributes, voucher_source
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  g_products: avg_order_price, avg_quantity_per_order, brand, color, current_discount_price, current_price, days_since_last_order, first_order_date, group_id, is_active, is_active_last_30_days, is_active_last_365_days, is_active_last_90_days, last_order_date, link, margin_rate, max_order_price, medium_category_id, medium_category_label, min_order_price, product_id, return_rate, sku, stock, sub_category_id, sub_category_label, supplier_id, title, top_category_id, top_category_label, total_margin_gross, total_margin_net, total_orders_count, total_quantity_ordered, total_quantity_returned, total_revenue_gross, total_revenue_net, unique_customers_count

