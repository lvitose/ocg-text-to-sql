# FAILURE filip.022__ocg24__agent__iter1

TIER: OCG-24   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 1   QUESTION ID: filip.022   DIFFICULTY: hard

QUESTION:
Consider the inventory snapshot taken on 2025-12-01. For every product appearing in that snapshot, the inventory record already exposes the number of units sold by that product over the seven days leading up to the snapshot — use that pre-recorded seven-day sales count rather than recomputing it from the underlying order line items, so that the answer matches the rest of the inventory analytics pipeline. The average daily sales rate is that seven-day sales count divided by seven, and a product's days-of-cover is its current stock quantity divided by that average daily sales rate. Skip any product that recorded zero sales in those seven days. For each warehouse location, return the average days-of-cover across all eligible products at that warehouse, rounded to one decimal place, ordered from lowest cover to highest.

GOLD SQL:
SELECT warehouse_location,
       ROUND(AVG(stock_quantity / NULLIF(units_sold_last_7_days / 7.0, 0)), 1) AS avg_days_of_cover
FROM inventory_snapshots
WHERE snapshot_date = DATE '2025-12-01'
  AND units_sold_last_7_days > 0
GROUP BY warehouse_location
ORDER BY avg_days_of_cover ASC

SYSTEM SQL:
WITH product_coverage AS (
    SELECT
        warehouse_zipcode,
        sku,
        stock_quantity,
        units_sold_last_7_days,
        units_sold_last_7_days / 7.0 AS average_daily_sales_rate,
        stock_quantity / (units_sold_last_7_days / 7.0) AS days_of_cover
    FROM
        inventory_snapshots
    WHERE
        snapshot_date = '2025-12-01'
        AND units_sold_last_7_days > 0
)
SELECT
    warehouse_zipcode,
    ROUND(AVG(days_of_cover), 1) AS average_days_of_cover
FROM
    product_coverage
GROUP BY
    warehouse_zipcode
ORDER BY
    average_days_of_cover ASC;

COMPARATOR VERDICT: Ordered mismatch: 0/3 positional matches

GOLD RESULT (first rows):
columns: ['warehouse_location', 'avg_days_of_cover']
['WH-ZURICH', '1158.2']
['WH-BASEL', '1247.1']
['WH-BERN', '1315.8']

SYSTEM RESULT (first rows):
columns: ['warehouse_zipcode', 'average_days_of_cover']
['8005', '1158.2']
['4057', '1247.1']
['3014', '1315.8']

TOOL CALLS MADE BY THE AGENT (1):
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

=== Relevant Columns ===
  0.999  inventory_snapshots.snapshot_date (STRING PK) — Date of the inventory snapshot, always a Monday. Snapshots are taken weekly
         values: 2025-02-17, 2025-02-24
  0.96  g_products.stock (INT64) — Current inventory stock level (number of units available)
         values: 107, 60
  0.869  g_products.current_price (FLOAT64) — Current catalog list price of the product. This is the present-day price, not th
         values: 104.09, 20.64
  0.758  inventory_snapshots.units_sold_last_7_days (FLOAT64) — Number of units sold during the seven days preceding this snapshot
         values: 0, 1
  0.703  inventory_snapshots.is_out_of_stock (BOOLEAN) — TRUE when the stock quantity is zero, indicating the product is currently unavai
         values: False, True
  0.626  inventory_snapshots.units_received_last_7_days (INT64) — Number of units received from supplier restocking during the seven days precedin
         values: 0, 2
  0.602  inventory_snapshots.stock_quantity (FLOAT64) — Number of units in stock at the time of the snapshot. A value of 0 indicates an 
         values: 69, 55
  0.498  inventory_snapshots.warehouse_zipcode (INT64) — Swiss postal code of the warehouse location
         values: 8005, 3014
  0.455  g_customer_analytics.lifetime_quantity_ordered (INT64) — Total product quantity originally ordered before any returns
         values: 5, 2

=== Value Matches ===
  "INVENTORY" → g_orders.cancel_reason — Reason for cancellation from the source system, such as 'CUS
  "Inventory" → gl_entries.account_name — Human-readable name of the account, such as 'Product Revenue
  "inventory" → application_incidents.affected_system — Name of the impacted system or service: 'checkout', 'product
  "warehouse" → shipment_events.location_type — Category of the event location: 'warehouse' (origin facility
  "Bedding" → g_products.medium_category_label — Human-readable name of the mid-level category within the top
  "pending" → supplier_purchase_orders.status — Current fulfillment status of the purchase order: 'delivered
  "pending" → supplier_purchase_order_items.quality_status — Result of the quality inspection upon receiving goods: 'acce
  "pending" → payment_transactions.settlement_status — Current state of fund settlement: 'pending' (not yet settled
  "order" → gl_entries.source_document_type — Type of source document that triggered this entry: 'order' (
  "product" → g_order_items.item_type — Type of line item: 'product' (purchased items), 'voucher' (d

=== Exact Column Names (hit columns + PK/FK) ===
  g_customer_analytics: account_creation, address, avg_days_between_orders, avg_order_margin_gross, avg_order_margin_net, avg_order_size, avg_order_size_before_returns, avg_order_value_gross, avg_order_value_net, city, countryiso, customer_card, customer_id, customer_lifetime_days, customer_source, date_of_birth, days_since_last_order, email, emails, first_order_date, firstname, gender, is_active, is_repeat_customer, language, last_order_date, lastname, latitude, lifetime_margin_gross, lifetime_margin_net, lifetime_orders, lifetime_orders_regular, lifetime_orders_with_returns, lifetime_quantity, lifetime_quantity_ordered, lifetime_quantity_returned, lifetime_revenue_gross, lifetime_revenue_net, longitude, mobile_phone, order_dates, phone, primary_persona_id, region_cd, return_rate_percent, salutation, subscriber_id, verified_mobile_phone, zipcode
  g_products: avg_order_price, avg_quantity_per_order, brand, color, current_discount_price, current_price, days_since_last_order, first_order_date, group_id, is_active, is_active_last_30_days, is_active_last_365_days, is_active_last_90_days, last_order_date, link, margin_rate, max_order_price, medium_category_id, medium_category_label, min_order_price, product_id, return_rate, sku, stock, sub_category_id, sub_category_label, supplier_id, title, top_category_id, top_category_label, total_margin_gross, total_margin_net, total_orders_count, total_quantity_ordered, total_quantity_returned, total_revenue_gross, total_revenue_net, unique_customers_count
  inventory_snapshots: is_out_of_stock, sku, snapshot_date, stock_quantity, units_received_last_7_days, units_sold_last_7_days, warehouse_location, warehouse_name, warehouse_zipcode

