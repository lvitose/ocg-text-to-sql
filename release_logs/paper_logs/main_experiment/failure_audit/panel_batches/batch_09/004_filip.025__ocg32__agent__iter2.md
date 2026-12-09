# FAILURE filip.025__ocg32__agent__iter2

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 2   QUESTION ID: filip.025   DIFFICULTY: hard

QUESTION:
Among suppliers with at least 5 delivered purchase orders, what is their on-time-in-full delivery rate — the percentage of delivered purchase orders where the actual delivery date was on or before the expected delivery date? Show the top 10 suppliers ranked from highest OTIF to lowest, rounded to 2 decimal places.

GOLD SQL:
WITH supplier_pos AS (
  SELECT s.supplier_name,
         po.purchase_order_id,
         CASE WHEN po.actual_delivery_date <= po.expected_delivery_date THEN 1 ELSE 0 END AS on_time
  FROM supplier_purchase_orders po
  JOIN suppliers s ON po.supplier_id = s.supplier_id
  WHERE po.status = 'delivered'
)
SELECT supplier_name,
       ROUND(100.0 * SUM(on_time) / NULLIF(COUNT(*), 0), 2) AS otif_rate_pct
FROM supplier_pos
GROUP BY supplier_name
HAVING COUNT(*) >= 5
ORDER BY otif_rate_pct DESC
LIMIT 10

SYSTEM SQL:
WITH delivered_purchase_orders AS (
    SELECT
        supplier_id,
        purchase_order_id,
        CAST(actual_delivery_date AS DATE) AS actual_delivery_date,
        CAST(expected_delivery_date AS DATE) AS expected_delivery_date
    FROM
        supplier_purchase_orders
    WHERE
        status = 'delivered'
        AND actual_delivery_date IS NOT NULL
        AND expected_delivery_date IS NOT NULL
),
otif_status AS (
    SELECT
        supplier_id,
        purchase_order_id,
        CASE
            WHEN actual_delivery_date <= expected_delivery_date THEN 1
            ELSE 0
        END AS is_on_time_in_full
    FROM
        delivered_purchase_orders
),
supplier_otif_metrics AS (
    SELECT
        supplier_id,
        COUNT(purchase_order_id) AS total_delivered_pos,
        SUM(is_on_time_in_full) AS on_time_delivered_pos
    FROM
        otif_status
    GROUP BY
        supplier_id
    HAVING
        COUNT(purchase_order_id) >= 5
)
SELECT
    s.supplier_name,
    sotif.total_delivered_pos,
    ROUND((CAST(sotif.on_time_delivered_pos AS FLOAT) / sotif.total_delivered_pos) * 100, 2) AS otif_delivery_rate_percent
FROM
    supplier_otif_metrics AS sotif
JOIN
    suppliers AS s
ON
    sotif.supplier_id = s.supplier_id
ORDER BY
    otif_delivery_rate_percent DESC
LIMIT 10;

COMPARATOR VERDICT: Ordered mismatch: 0/10 positional matches

GOLD RESULT (first rows):
columns: ['supplier_name', 'otif_rate_pct']
['Dragon Electronics Ltd', '63.08']
['SmartParts AG', '61.64']
['Alpine Textiles AG', '61.04']
['HomeGoods Europe GmbH', '60.0']
['TechSource GmbH', '57.89']
... (10 rows in total)

SYSTEM RESULT (first rows):
columns: ['supplier_name', 'total_delivered_pos', 'otif_delivery_rate_percent']
['Dragon Electronics Ltd', '65', '63.08000183105469']
['SmartParts AG', '73', '61.63999938964844']
['Alpine Textiles AG', '77', '61.040000915527344']
['HomeGoods Europe GmbH', '80', '60.0']
['TechSource GmbH', '76', '57.88999938964844']
... (10 rows in total)

TOOL CALLS MADE BY THE AGENT (2):
- get_table_columns({"compact": false, "table_name": "supplier_purchase_orders"})
- validate_sql() [forced by harness]

GOLD COLUMNS NOT PRESENT IN THE SEED (computed): ['suppliers.supplier_name']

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

=== Relevant Metrics (searched 4 concepts: ['supplier delivered purchase order count', 'purchase order actual delivery date', 'purchase order expected delivery date', 'supplier on-time-in-full delivery rate']) ===
  0.996  [METRIC] supplier_rejection_rate = 100.0 * SUM(CASE WHEN supplier_purchase_order_items.quality_status IN ('rejected', 'partial_reject') THEN supplier_purchase_order_items.quantity_ordered ELSE 0 END) / NULLIF(SUM(supplier_purchase_order_items.quantity_ordered), 0)
         Percentage of ordered units that were rejected or partially rejected during quality inspection. Meas
         filter: Only delivered POs: JOIN supplier_purchase_orders WHERE status = 'delivered'
         note: This is the quantity-weighted rejection rate (percentage of units, not line items). Use NULLIF to avoid division by zero
         uses: supplier_purchase_order_items.quality_status, supplier_purchase_order_items.quantity_ordered, supplier_purchase_orders.status

=== Relevant Columns ===
  1.0  supplier_purchase_orders.actual_delivery_date (STRING) — Date when the goods were actually received. NULL for orders that have not yet be
         values: 2025-03-25, 2024-11-28
  1.0  supplier_purchase_orders.expected_delivery_date (STRING) — Estimated delivery date based on the supplier's lead time and the order date
         values: 2024-10-14, 2025-10-29
  1.0  supplier_purchase_orders.status (STRING) — Current fulfillment status of the purchase order: 'delivered', 'partially_delive
         values: delivered, partially_delivered
  0.999  supplier_purchase_order_items.quantity_received (FLOAT64) — Number of units actually received and counted at the warehouse. NULL for orders 
         values: 84, 138
  0.998  supplier_purchase_order_items.quantity_ordered (INT64) — Number of units ordered from the supplier. Purchase orders are typically bulk or
         values: 183, 110
  0.997  supplier_purchase_orders.total_amount (FLOAT64) — Total monetary value of the purchase order in the supplier's currency, calculate
         values: 3911.15, 4544.89
  0.996  supplier_purchase_orders.order_date (STRING) — Date when the purchase order was submitted to the supplier
         values: 2025-08-10, 2025-10-28
  0.991  supplier_purchase_orders.supplier_id (STRING FK→suppliers.supplier_id) — Identifier of the supplier this purchase order was placed with
         values: SUP-001, SUP-002
  0.99  shipments.actual_delivery_date (STRING) — Date when the shipment was actually delivered to the customer. NULL if the shipm
         values: 2025-01-29, 2025-12-20
  0.977  g_customer_analytics.first_order_date (STRING) — Date of the customer's earliest purchase
         values: 2024-01-09, 2024-01-06
  0.971  shipments.estimated_delivery_date (STRING) — Expected delivery date provided by the carrier at time of dispatch
         values: 2025-11-16, 2025-08-27
  0.935  g_customer_analytics.last_order_date (STRING) — Date of the customer's most recent purchase
         values: 2026-01-23, 2026-02-07

=== Value Matches ===
  "delivered" → supplier_purchase_orders.status — Current fulfillment status of the purchase order: 'delivered
  "delivered" → shipments.shipment_status — Final delivery outcome of the shipment: 'delivered' (success
  "delivered" → shipment_events.event_type — Type of tracking event in the delivery sequence: 'created' (
  "purchase" → silver_google_events_mock.event_name — Type of user interaction: 'page_view' (visited a page), 'vie

=== Exact Column Names (hit columns + PK/FK) ===
  g_customer_analytics: account_creation, address, avg_days_between_orders, avg_order_margin_gross, avg_order_margin_net, avg_order_size, avg_order_size_before_returns, avg_order_value_gross, avg_order_value_net, city, countryiso, customer_card, customer_id, customer_lifetime_days, customer_source, date_of_birth, days_since_last_order, email, emails, first_order_date, firstname, gender, is_active, is_repeat_customer, language, last_order_date, lastname, latitude, lifetime_margin_gross, lifetime_margin_net, lifetime_orders, lifetime_orders_regular, lifetime_orders_with_returns, lifetime_quantity, lifetime_quantity_ordered, lifetime_quantity_returned, lifetime_revenue_gross, lifetime_revenue_net, longitude, mobile_phone, order_dates, phone, primary_persona_id, region_cd, return_rate_percent, salutation, subscriber_id, verified_mobile_phone, zipcode
  shipments: actual_delivery_date, carrier, carrier_cost, carrier_tracking_number, created_at, customer_id, destination_city, destination_country, destination_zipcode, estimated_delivery_date, items_count, order_id, origin_warehouse, package_count, shipment_id, shipment_status, shipping_cost, shipping_method, weight_kg
  supplier_purchase_order_items: line_item_number, purchase_order_id, quality_status, quantity_ordered, quantity_received, sku, total_cost, unit_cost
  supplier_purchase_orders: actual_delivery_date, currency, expected_delivery_date, num_items, order_date, purchase_order_id, status, supplier_id, total_amount

