# FAILURE luka.003__ocg24__agent__iter1

TIER: OCG-24   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 1   QUESTION ID: luka.003   DIFFICULTY: very_hard

QUESTION:
For customers whose first non-cancelled order was placed in 2024, what is the 12-month retention rate? Define retention as having at least one additional non-cancelled order within 365 days of the first. Return the cohort size, the number retained, and the retention rate rounded to 4 decimals.

GOLD SQL:
WITH first_order AS (
    SELECT customer_id, MIN(order_date) AS first_dt
    FROM g_orders
    WHERE customer_id IS NOT NULL AND is_cancelled = FALSE
    GROUP BY customer_id
),
cohort_2024 AS (
    SELECT * FROM first_order WHERE EXTRACT(YEAR FROM first_dt) = 2024
),
retained AS (
    SELECT c.customer_id
    FROM cohort_2024 c
    JOIN g_orders o ON o.customer_id = c.customer_id
    WHERE o.order_date  > c.first_dt
      AND o.order_date <= c.first_dt + INTERVAL '365 days'
      AND o.is_cancelled = FALSE
    GROUP BY c.customer_id
)
SELECT COUNT(*) FILTER (WHERE r.customer_id IS NOT NULL) AS retained,
       COUNT(*) AS cohort_size,
       ROUND(COUNT(*) FILTER (WHERE r.customer_id IS NOT NULL)::DOUBLE
             / NULLIF(COUNT(*), 0), 4) AS retention_rate
FROM cohort_2024 c
LEFT JOIN retained r ON r.customer_id = c.customer_id

SYSTEM SQL:
(empty — no SQL produced)

COMPARATOR VERDICT: SQL error: Empty or invalid SQL

GOLD RESULT (first rows):
columns: ['retained', 'cohort_size', 'retention_rate']
['251', '408', '0.6152']

SYSTEM RESULT (first rows):
n/a

TOOL CALLS MADE BY THE AGENT: none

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

=== Relevant Metrics (searched 4 concepts: ['customer non-cancelled order date', 'customer retention rate', 'retention cohort size', 'retained customer count']) ===
  0.997  [METRIC] brand_retention_rate = 100.0 * COUNT(DISTINCT customer_id) FILTER (WHERE customer placed 2+ distinct non-cancelled orders containing the brand) / NULLIF(COUNT(DISTINCT customer_id) FILTER (WHERE customer placed 1+ non-cancelled order containing the brand), 0)
         Customer-level retention rate per brand using the repeat-purchase definition: the percentage of cust
         filter: Both numerator and denominator restrict to non-cancelled orders (g_orders.is_cancelled = FALSE). Brand membership of an order is determined by: at least one product in the order belongs to the brand, mapped through g_order_items.product_sku → g_products.brand. Do NOT also filter g_order_items.is_return — a returned item still represents a buy event.
         note: Repeat-purchase definition (no time window — lifetime). Implementation: for each (customer_id, brand) pair count distinc
         uses: g_orders.customer_id, g_orders.order_id, g_orders.is_cancelled, g_order_items.order_id, g_order_items.product_sku, g_products.brand, g_products.sku

=== Relevant Columns ===
  0.902  supplier_purchase_orders.actual_delivery_date (STRING) — Date when the goods were actually received. NULL for orders that have not yet be
         values: 2025-03-25, 2024-11-28
  0.738  g_orders.cancel_reason (STRING) — Reason for cancellation from the source system, such as 'CUSTOMER', 'INVENTORY',
         values: FRAUD, INVENTORY
  0.556  g_customer_analytics.last_order_date (STRING) — Date of the customer's most recent purchase
         values: 2026-01-23, 2026-02-07
  0.502  g_customer_analytics.first_order_date (STRING) — Date of the customer's earliest purchase
         values: 2024-01-09, 2024-01-06
  0.46  g_order_items.order_date (STRING) — Date when the order was placed
         values: 2024-12-03, 2024-05-30

=== Exact Column Names (hit columns + PK/FK) ===
  g_customer_analytics: account_creation, address, avg_days_between_orders, avg_order_margin_gross, avg_order_margin_net, avg_order_size, avg_order_size_before_returns, avg_order_value_gross, avg_order_value_net, city, countryiso, customer_card, customer_id, customer_lifetime_days, customer_source, date_of_birth, days_since_last_order, email, emails, first_order_date, firstname, gender, is_active, is_repeat_customer, language, last_order_date, lastname, latitude, lifetime_margin_gross, lifetime_margin_net, lifetime_orders, lifetime_orders_regular, lifetime_orders_with_returns, lifetime_quantity, lifetime_quantity_ordered, lifetime_quantity_returned, lifetime_revenue_gross, lifetime_revenue_net, longitude, mobile_phone, order_dates, phone, primary_persona_id, region_cd, return_rate_percent, salutation, subscriber_id, verified_mobile_phone, zipcode
  g_order_items: creation_tm, customer_id, data_source_system, external_order_id, is_return, item_description, item_id, item_type, line_item_id, line_item_number, margin_gross, margin_net, order_date, order_datetime, order_id, order_month, order_sys_cd, order_year, original_date, persona_id, product_quantity, product_sku, product_total_list_price_gross, product_unit_discount_value, product_unit_list_price_gross, product_unit_sales_price_gross, revenue_gross, revenue_net, string_attributes, voucher_source
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  g_products: avg_order_price, avg_quantity_per_order, brand, color, current_discount_price, current_price, days_since_last_order, first_order_date, group_id, is_active, is_active_last_30_days, is_active_last_365_days, is_active_last_90_days, last_order_date, link, margin_rate, max_order_price, medium_category_id, medium_category_label, min_order_price, product_id, return_rate, sku, stock, sub_category_id, sub_category_label, supplier_id, title, top_category_id, top_category_label, total_margin_gross, total_margin_net, total_orders_count, total_quantity_ordered, total_quantity_returned, total_revenue_gross, total_revenue_net, unique_customers_count
  supplier_purchase_orders: actual_delivery_date, currency, expected_delivery_date, num_items, order_date, purchase_order_id, status, supplier_id, total_amount

