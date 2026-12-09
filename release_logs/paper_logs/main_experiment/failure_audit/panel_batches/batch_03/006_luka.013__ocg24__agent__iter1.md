# FAILURE luka.013__ocg24__agent__iter1

TIER: OCG-24   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 1   QUESTION ID: luka.013   DIFFICULTY: hard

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
WITH filtered_pos AS (
    SELECT
        po.purchase_order_id,
        CAST(po.order_date AS DATE) AS order_date,
        CAST(po.actual_delivery_date AS DATE) AS actual_delivery_date,
        CAST(po.expected_delivery_date AS DATE) AS expected_delivery_date,
        (CAST(po.actual_delivery_date AS DATE) - CAST(po.order_date AS DATE)) AS lead_time_days,
        (CAST(po.actual_delivery_date AS DATE) <= CAST(po.expected_delivery_date AS DATE)) AS is_on_time_delivery
    FROM
        supplier_purchase_orders AS po
    JOIN
        suppliers AS s ON po.supplier_id = s.supplier_id
    WHERE
        EXTRACT(YEAR FROM CAST(po.order_date AS DATE)) = 2025
        AND po.status = 'delivered'
        AND s.country = 'DE'
)
SELECT
    ROUND(SUM(CASE WHEN is_on_time_delivery THEN 1 ELSE 0 END) * 1.0 / COUNT(*), 4) AS on_time_delivery_rate,
    COUNT(purchase_order_id) AS total_delivered_purchase_orders,
    ROUND(MEDIAN(lead_time_days), 2) AS median_lead_time_days
FROM
    filtered_pos;

COMPARATOR VERDICT: Values differ: 1/3 matched

GOLD RESULT (first rows):
columns: ['n_delivered_pos', 'on_time_rate', 'median_lead_time_days']
['219', '0.5479', '11.0']

SYSTEM RESULT (first rows):
columns: ['on_time_delivery_rate', 'total_delivered_purchase_orders', 'median_lead_time_days']
['0.5479', '219', '11.0']

TOOL CALLS MADE BY THE AGENT (6):
- find_join_path({"table_b": "suppliers", "table_a": "supplier_purchase_orders"})
- get_distinct_values({"column_name": "country", "table_name": "suppliers"})
- get_column_details({"column_name": "order_date", "table_name": "supplier_purchase_orders"})
- get_column_details({"column_name": "actual_delivery_date", "table_name": "supplier_purchase_orders"})
- get_column_details({"column_name": "expected_delivery_date", "table_name": "supplier_purchase_orders"})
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

=== Relevant Metrics (searched 5 concepts: ['purchase order supplier Germany', 'purchase order order date', 'purchase order delivery status', 'on-time delivery rate', 'delivery lead time days']) ===
  0.987  [METRIC] supplier_rejection_rate = 100.0 * SUM(CASE WHEN supplier_purchase_order_items.quality_status IN ('rejected', 'partial_reject') THEN supplier_purchase_order_items.quantity_ordered ELSE 0 END) / NULLIF(SUM(supplier_purchase_order_items.quantity_ordered), 0)
         Percentage of ordered units that were rejected or partially rejected during quality inspection. Meas
         filter: Only delivered POs: JOIN supplier_purchase_orders WHERE status = 'delivered'
         note: This is the quantity-weighted rejection rate (percentage of units, not line items). Use NULLIF to avoid division by zero
         uses: supplier_purchase_order_items.quality_status, supplier_purchase_order_items.quantity_ordered, supplier_purchase_orders.status

=== Relevant Columns ===
  1.0  supplier_purchase_orders.order_date (STRING) — Date when the purchase order was submitted to the supplier
         values: 2025-08-10, 2025-10-28
  1.0  supplier_purchase_orders.status (STRING) — Current fulfillment status of the purchase order: 'delivered', 'partially_delive
         values: delivered, partially_delivered
  0.999  supplier_purchase_orders.actual_delivery_date (STRING) — Date when the goods were actually received. NULL for orders that have not yet be
         values: 2025-03-25, 2024-11-28
  0.999  supplier_purchase_orders.expected_delivery_date (STRING) — Estimated delivery date based on the supplier's lead time and the order date
         values: 2024-10-14, 2025-10-29
  0.998  g_customer_analytics.first_order_date (STRING) — Date of the customer's earliest purchase
         values: 2024-01-09, 2024-01-06
  0.995  g_customer_analytics.last_order_date (STRING) — Date of the customer's most recent purchase
         values: 2026-01-23, 2026-02-07
  0.992  g_orders.order_date (STRING) — Date when the order was placed
         values: 2024-05-30, 2025-02-14
  0.988  g_order_items.order_date (STRING) — Date when the order was placed
         values: 2024-12-03, 2024-05-30
  0.98  suppliers.lead_time_days (INT64) — Average number of days between placing a purchase order and receiving the goods.
         values: 10, 7
  0.971  supplier_purchase_order_items.quality_status (STRING) — Result of the quality inspection upon receiving goods: 'accepted' (all units pas
         values: accepted, pending
  0.919  supplier_purchase_order_items.quantity_ordered (INT64) — Number of units ordered from the supplier. Purchase orders are typically bulk or
         values: 183, 110
  0.844  supplier_purchase_orders.purchase_order_id (STRING PK) — Unique identifier for the purchase order, formatted as PO-YYYYMMDD-xxxxxxxx
  0.828  supplier_purchase_orders.supplier_id (STRING FK→suppliers.supplier_id) — Identifier of the supplier this purchase order was placed with
         values: SUP-001, SUP-002
  0.816  supplier_purchase_orders.total_amount (FLOAT64) — Total monetary value of the purchase order in the supplier's currency, calculate
         values: 3911.15, 4544.89
  0.793  supplier_purchase_order_items.quantity_received (FLOAT64) — Number of units actually received and counted at the warehouse. NULL for orders 
         values: 84, 138
  0.708  g_order_properties.shipping_description (STRING) — Human-readable description of the selected shipping method with estimated delive
         values: Standard Shipping (3-5 business days), Express Shipping (1-2 business days)
  0.67  supplier_purchase_order_items.total_cost (FLOAT64) — Total cost for this line item, calculated as quantity_ordered multiplied by unit
         values: 2442, 2606.1
  0.661  supplier_purchase_orders.currency (STRING) — Currency of the purchase order, matching the supplier's preferred currency
         values: EUR, CHF

=== Value Matches ===
  "purchase" → silver_google_events_mock.event_name — Type of user interaction: 'page_view' (visited a page), 'vie
  "delivered" → supplier_purchase_orders.status — Current fulfillment status of the purchase order: 'delivered
  "delivered" → shipments.shipment_status — Final delivery outcome of the shipment: 'delivered' (success
  "delivered" → shipment_events.event_type — Type of tracking event in the delivery sequence: 'created' (

=== Exact Column Names (hit columns + PK/FK) ===
  g_customer_analytics: account_creation, address, avg_days_between_orders, avg_order_margin_gross, avg_order_margin_net, avg_order_size, avg_order_size_before_returns, avg_order_value_gross, avg_order_value_net, city, countryiso, customer_card, customer_id, customer_lifetime_days, customer_source, date_of_birth, days_since_last_order, email, emails, first_order_date, firstname, gender, is_active, is_repeat_customer, language, last_order_date, lastname, latitude, lifetime_margin_gross, lifetime_margin_net, lifetime_orders, lifetime_orders_regular, lifetime_orders_with_returns, lifetime_quantity, lifetime_quantity_ordered, lifetime_quantity_returned, lifetime_revenue_gross, lifetime_revenue_net, longitude, mobile_phone, order_dates, phone, primary_persona_id, region_cd, return_rate_percent, salutation, subscriber_id, verified_mobile_phone, zipcode
  g_order_items: creation_tm, customer_id, data_source_system, external_order_id, is_return, item_description, item_id, item_type, line_item_id, line_item_number, margin_gross, margin_net, order_date, order_datetime, order_id, order_month, order_sys_cd, order_year, original_date, persona_id, product_quantity, product_sku, product_total_list_price_gross, product_unit_discount_value, product_unit_list_price_gross, product_unit_sales_price_gross, revenue_gross, revenue_net, string_attributes, voucher_source
  g_order_properties: currency_code, external_order_id, language, order_date, order_id, order_sys_cd, payment_method, shipping_description, shipping_method, store
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  supplier_purchase_order_items: line_item_number, purchase_order_id, quality_status, quantity_ordered, quantity_received, sku, total_cost, unit_cost
  supplier_purchase_orders: actual_delivery_date, currency, expected_delivery_date, num_items, order_date, purchase_order_id, status, supplier_id, total_amount
  suppliers: city, contact_email, contact_name, contract_end_date, contract_start_date, country, currency, is_active, lead_time_days, min_order_value, payment_terms, primary_category, supplier_id, supplier_name, supplier_rating, zipcode

