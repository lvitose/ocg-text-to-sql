# FAILURE ratko.005__ocg32__agent__iter3

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 3   QUESTION ID: ratko.005   DIFFICULTY: hard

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
WITH StoreOrders AS (
    SELECT
        gop.store AS store_name,
        go.order_id,
        go.total_amount
    FROM
        g_orders AS go
    JOIN
        g_order_properties AS gop
        ON go.order_id = gop.order_id
    WHERE
        go.is_cancelled = FALSE
        AND EXTRACT(YEAR FROM go.order_date) = 2025
        AND gop.store <> 'online'
)
SELECT
    store_name,
    COUNT(DISTINCT order_id) AS number_of_orders,
    ROUND(AVG(total_amount), 2) AS average_gross_order_value
FROM
    StoreOrders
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
['store_zurich', '85', '707.51']
['store_bern', '69', '699.18']
['store_basel', '36', '541.9']
['store_geneva', '22', '488.61']

TOOL CALLS MADE BY THE AGENT (4):
- search_schema({"question": "store name", "types": "['column']"})
- get_table_columns({"compact": false, "table_name": "g_orders"})
- find_join_path({"table_b": "g_order_properties", "table_a": "g_orders"})
- validate_sql() [forced by harness]

GOLD COLUMNS NOT PRESENT IN THE SEED (computed): ['g_order_properties.order_id', 'g_order_properties.store']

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

=== Relevant Metrics (searched 4 concepts: ['store name', 'number of customer orders', 'average gross order value', 'non-cancelled order year 2025']) ===
  0.997  [METRIC] average_order_value = SUM(g_orders.total_amount) / COUNT(DISTINCT g_orders.order_id)
         Average gross revenue per order (AOV). A key e-commerce metric indicating how much customers spend p
         filter: Exclude cancelled orders: WHERE g_orders.is_cancelled = FALSE
         note: This is revenue-weighted AOV. For customer-level AOV, use g_customer_analytics.avg_order_value_gross which is pre-calcul
         uses: g_orders.total_amount, g_orders.order_id, g_orders.is_cancelled
  0.924  [METRIC] order_count = COUNT(DISTINCT g_orders.order_id)
         Total number of orders placed by customers. Each order is counted once regardless of how many items 
         filter: Exclude cancelled orders: WHERE g_orders.is_cancelled = FALSE
         note: Always use COUNT(DISTINCT order_id) rather than COUNT(*) when joining with other tables to avoid double-counting from on
         uses: g_orders.order_id, g_orders.is_cancelled
  0.819  [METRIC] brand_retention_rate = 100.0 * COUNT(DISTINCT customer_id) FILTER (WHERE customer placed 2+ distinct non-cancelled orders containing the brand) / NULLIF(COUNT(DISTINCT customer_id) FILTER (WHERE customer placed 1+ non-cancelled order containing the brand), 0)
         Customer-level retention rate per brand using the repeat-purchase definition: the percentage of cust
         filter: Both numerator and denominator restrict to non-cancelled orders (g_orders.is_cancelled = FALSE). Brand membership of an order is determined by: at least one product in the order belongs to the brand, mapped through g_order_items.product_sku → g_products.brand. Do NOT also filter g_order_items.is_return — a returned item still represents a buy event.
         note: Repeat-purchase definition (no time window — lifetime). Implementation: for each (customer_id, brand) pair count distinc
         uses: g_orders.customer_id, g_orders.order_id, g_orders.is_cancelled, g_order_items.order_id, g_order_items.product_sku, g_products.brand, g_products.sku

=== Relevant Columns ===
  1.0  g_customer_analytics.avg_order_value_gross (FLOAT64) — Average gross order value including tax, calculated as lifetime_revenue_gross di
         values: 839.02, 920.18
  0.998  g_customer_analytics.avg_order_margin_gross (FLOAT64) — Average gross margin per order
         values: 4.83, 2.54
  0.996  g_customer_analytics.lifetime_orders (INT64) — Total number of orders the customer has placed across all time
         values: 1, 2
  0.995  g_orders.total_amount (FLOAT64) — Total order amount gross including tax, calculated as the sum of all line item r
         values: 10.8, 29
  0.993  g_orders.total_margin_gross (FLOAT64) — Total gross margin for the order, calculated as the sum of all line item margin_
         values: 2.63, 3.61
  0.986  g_customer_analytics.lifetime_orders_regular (INT64) — Number of orders that had no returns at all
         values: 1, 0
  0.982  g_customer_analytics.customer_lifetime_days (INT64) — Number of days between the customer's first and last order. 0 if the customer ha
         values: 0, 740
  0.98  g_orders.products_revenue_gross (FLOAT64) — Total gross revenue from product line items only (excludes vouchers and shipping
         values: 0, 25.44
  0.973  g_customer_analytics.avg_order_value_net (FLOAT64) — Average net order value excluding tax
         values: 854.39, 113.34
  0.971  g_customer_analytics.lifetime_orders_with_returns (INT64) — Number of orders that contained at least one returned item
         values: 0, 1
  0.965  g_orders.nth_order (INT64) — Sequential order number for this customer across all their orders, including can
         values: 1, 2
  0.961  supplier_purchase_orders.actual_delivery_date (STRING) — Date when the goods were actually received. NULL for orders that have not yet be
         values: 2025-03-25, 2024-11-28
  0.904  g_customer_analytics.avg_days_between_orders (FLOAT64) — Average number of days between consecutive orders, indicating purchase frequency
         values: 42.6, 36
  0.466  g_order_items.order_year (INT64) — Year extracted from the order date as a string (e.g., '2025')
         values: 2025, 2024

=== Exact Column Names (hit columns + PK/FK) ===
  g_customer_analytics: account_creation, address, avg_days_between_orders, avg_order_margin_gross, avg_order_margin_net, avg_order_size, avg_order_size_before_returns, avg_order_value_gross, avg_order_value_net, city, countryiso, customer_card, customer_id, customer_lifetime_days, customer_source, date_of_birth, days_since_last_order, email, emails, first_order_date, firstname, gender, is_active, is_repeat_customer, language, last_order_date, lastname, latitude, lifetime_margin_gross, lifetime_margin_net, lifetime_orders, lifetime_orders_regular, lifetime_orders_with_returns, lifetime_quantity, lifetime_quantity_ordered, lifetime_quantity_returned, lifetime_revenue_gross, lifetime_revenue_net, longitude, mobile_phone, order_dates, phone, primary_persona_id, region_cd, return_rate_percent, salutation, subscriber_id, verified_mobile_phone, zipcode
  g_order_items: creation_tm, customer_id, data_source_system, external_order_id, is_return, item_description, item_id, item_type, line_item_id, line_item_number, margin_gross, margin_net, order_date, order_datetime, order_id, order_month, order_sys_cd, order_year, original_date, persona_id, product_quantity, product_sku, product_total_list_price_gross, product_unit_discount_value, product_unit_list_price_gross, product_unit_sales_price_gross, revenue_gross, revenue_net, string_attributes, voucher_source
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  g_products: avg_order_price, avg_quantity_per_order, brand, color, current_discount_price, current_price, days_since_last_order, first_order_date, group_id, is_active, is_active_last_30_days, is_active_last_365_days, is_active_last_90_days, last_order_date, link, margin_rate, max_order_price, medium_category_id, medium_category_label, min_order_price, product_id, return_rate, sku, stock, sub_category_id, sub_category_label, supplier_id, title, top_category_id, top_category_label, total_margin_gross, total_margin_net, total_orders_count, total_quantity_ordered, total_quantity_returned, total_revenue_gross, total_revenue_net, unique_customers_count
  supplier_purchase_orders: actual_delivery_date, currency, expected_delivery_date, num_items, order_date, purchase_order_id, status, supplier_id, total_amount

