# FAILURE luka.013__ocg32__agent__iter2

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 2   QUESTION ID: luka.013   DIFFICULTY: hard

QUESTION:
Looking at all delivered purchase orders placed in 2025 from suppliers based in Germany, what was the on-time delivery rate (the share of delivered purchase orders that arrived on or before the expected delivery date)? Also include the total number of such delivered purchase orders and the median lead time in days (actual delivery date minus order date). Round the rate to 4 decimals and the median lead time to 2 decimals.

GOLD SQL:
SELECT COUNT(*) AS n_delivered_pos,
       ROUND(SUM(CASE WHEN po.actual_delivery_date <= po.expected_delivery_date
                      THEN 1 ELSE 0 END)::DOUBLE
             / NULLIF(COUNT(*), 0), 4) AS on_time_rate,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP
             (ORDER BY JULIAN(po.actual_delivery_date) - JULIAN(po.order_date))::DOUBLE, 2)
         AS median_lead_time_days
FROM supplier_purchase_orders po
JOIN suppliers s ON s.supplier_id = po.supplier_id
WHERE s.country = 'DE'
  AND po.status = 'delivered'
  AND EXTRACT(YEAR FROM po.order_date) = 2025

SYSTEM SQL:
WITH filtered_purchase_orders AS (
    SELECT
        spo.purchase_order_id,
        CAST(spo.order_date AS DATE) AS order_date,
        CAST(spo.expected_delivery_date AS DATE) AS expected_delivery_date,
        CAST(spo.actual_delivery_date AS DATE) AS actual_delivery_date,
        spo.status,
        s.country
    FROM
        supplier_purchase_orders AS spo
    JOIN
        suppliers AS s
        ON spo.supplier_id = s.supplier_id
    WHERE
        EXTRACT(YEAR FROM CAST(spo.order_date AS DATE)) = 2025
        AND spo.status = 'delivered'
        AND s.country = 'DE'
),
delivery_metrics AS (
    SELECT
        purchase_order_id,
        order_date,
        expected_delivery_date,
        actual_delivery_date,
        CASE
            WHEN actual_delivery_date <= expected_delivery_date THEN 1
            ELSE 0
        END AS is_on_time,
        actual_delivery_date - order_date AS lead_time_days
    FROM
        filtered_purchase_orders
)
SELECT
    ROUND(SUM(is_on_time) * 1.0 / COUNT(purchase_order_id), 4) AS on_time_delivery_rate,
    COUNT(purchase_order_id) AS total_delivered_purchase_orders,
    ROUND(MEDIAN(lead_time_days), 2) AS median_lead_time_days
FROM
    delivery_metrics;

COMPARATOR VERDICT: Values differ: 1/3 matched

GOLD RESULT (first rows):
columns: ['n_delivered_pos', 'on_time_rate', 'median_lead_time_days']
['219', '0.5479', '11.0']

SYSTEM RESULT (first rows):
columns: ['on_time_delivery_rate', 'total_delivered_purchase_orders', 'median_lead_time_days']
['0.5479', '219', '11.0']

TOOL CALLS MADE BY THE AGENT (7):
- find_join_path({"table_a": "supplier_purchase_orders", "table_b": "suppliers"})
- get_column_details({"column_name": "order_date", "table_name": "supplier_purchase_orders"})
- get_column_details({"column_name": "expected_delivery_date", "table_name": "supplier_purchase_orders"})
- get_column_details({"column_name": "actual_delivery_date", "table_name": "supplier_purchase_orders"})
- get_column_details({"column_name": "status", "table_name": "supplier_purchase_orders"})
- get_column_details({"column_name": "country", "table_name": "suppliers"})
- validate_sql({"sql": "WITH filtered_purchase_orders AS (\n    SELECT\n        spo.purchase_order_id,\n        CAST(spo.order_date AS DATE) AS order_date,\n        CAST(spo.expected_delivery_date AS DATE) AS expected_delivery_date,\n        CAST(spo.actual_delivery_date AS DATE) AS actual_delivery_date,\n        spo.status,\n        s.country\n    FROM\n        supplier_purchase_orders AS spo\n    JOIN\n        suppliers AS s\n        ON spo.supplier_id = s.supplier_id\n    WHERE\n        EXTRACT(YEAR FROM CAST(spo.order_date AS DATE)) = 2025\n        AND spo.status = 'delivered'\n        AND s.country = 'DE'\n),\ndelivery_metrics AS (\n    SELECT\n        purchase_order_id,\n        order_date,\n        expected_delivery_date,\n        actual_delivery_date,\n        CASE\n            WHEN actual_delivery_date <= expected_delivery_date THEN 1\n            ELSE 0\n        END AS is_on_time,\n        actual_delivery_date - order_date AS lead_time_days\n    FROM\n        filtered_purchase_orders\n)\nSELECT\n    ROUND(SUM(is_on_time) * 1.0 / COUNT(purchase_order_id), 4) AS on_time_delivery_rate,\n    COUNT(purchase_order_id) AS total_delivered_purchase_orders,\n    ROUND(MEDIAN(lead_time_days), 2) AS median_lead_time_days\nFROM\n    delivery_metrics;"})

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
  1.0  supplier_purchase_orders.order_date (STRING) — Date when the purchase order was submitted to the supplier
         values: 2025-08-10, 2025-10-28
  0.999  supplier_purchase_orders.expected_delivery_date (STRING) — Estimated delivery date based on the supplier's lead time and the order date
         values: 2024-10-14, 2025-10-29
  0.999  supplier_purchase_orders.actual_delivery_date (STRING) — Date when the goods were actually received. NULL for orders that have not yet be
         values: 2025-03-25, 2024-11-28
  0.999  g_customer_analytics.last_order_date (STRING) — Date of the customer's most recent purchase
         values: 2026-01-23, 2026-02-07
  0.997  g_orders.order_date (STRING) — Date when the order was placed
         values: 2024-05-30, 2025-02-14
  0.996  g_customer_analytics.first_order_date (STRING) — Date of the customer's earliest purchase
         values: 2024-01-09, 2024-01-06
  0.996  suppliers.lead_time_days (INT64) — Average number of days between placing a purchase order and receiving the goods.
         values: 10, 7
  0.995  g_order_properties.order_date (STRING) — Date when the order was placed
         values: 2024-05-30, 2025-02-14
  0.976  supplier_purchase_orders.status (STRING) — Current fulfillment status of the purchase order: 'delivered', 'partially_delive
         values: delivered, partially_delivered

=== Value Matches ===
  "purchase" → silver_google_events_mock.event_name — Type of user interaction: 'page_view' (visited a page), 'vie
  "delivered" → supplier_purchase_orders.status — Current fulfillment status of the purchase order: 'delivered
  "delivered" → shipments.shipment_status — Final delivery outcome of the shipment: 'delivered' (success
  "delivered" → shipment_events.event_type — Type of tracking event in the delivery sequence: 'created' (
  "one_time" → crm_contracts.billing_frequency — How often the customer is invoiced: 'monthly', 'quarterly', 

=== Exact Column Names (hit columns + PK/FK) ===
  g_customer_analytics: account_creation, address, avg_days_between_orders, avg_order_margin_gross, avg_order_margin_net, avg_order_size, avg_order_size_before_returns, avg_order_value_gross, avg_order_value_net, city, countryiso, customer_card, customer_id, customer_lifetime_days, customer_source, date_of_birth, days_since_last_order, email, emails, first_order_date, firstname, gender, is_active, is_repeat_customer, language, last_order_date, lastname, latitude, lifetime_margin_gross, lifetime_margin_net, lifetime_orders, lifetime_orders_regular, lifetime_orders_with_returns, lifetime_quantity, lifetime_quantity_ordered, lifetime_quantity_returned, lifetime_revenue_gross, lifetime_revenue_net, longitude, mobile_phone, order_dates, phone, primary_persona_id, region_cd, return_rate_percent, salutation, subscriber_id, verified_mobile_phone, zipcode
  g_order_properties: currency_code, external_order_id, language, order_date, order_id, order_sys_cd, payment_method, shipping_description, shipping_method, store
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  supplier_purchase_orders: actual_delivery_date, currency, expected_delivery_date, num_items, order_date, purchase_order_id, status, supplier_id, total_amount
  suppliers: city, contact_email, contact_name, contract_end_date, contract_start_date, country, currency, is_active, lead_time_days, min_order_value, payment_terms, primary_category, supplier_id, supplier_name, supplier_rating, zipcode

