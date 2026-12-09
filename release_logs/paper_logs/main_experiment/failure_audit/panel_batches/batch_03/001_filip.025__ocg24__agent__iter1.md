# FAILURE filip.025__ocg24__agent__iter1

TIER: OCG-24   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 1   QUESTION ID: filip.025   DIFFICULTY: hard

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
WITH DeliveredPOs AS (
    SELECT
        supplier_id,
        purchase_order_id,
        CAST(actual_delivery_date AS DATE) AS actual_date,
        CAST(expected_delivery_date AS DATE) AS expected_date
    FROM
        supplier_purchase_orders
    WHERE
        status = 'delivered'
        AND actual_delivery_date IS NOT NULL
        AND expected_delivery_date IS NOT NULL
),
SupplierDeliveryStats AS (
    SELECT
        supplier_id,
        COUNT(purchase_order_id) AS total_delivered_pos,
        SUM(CASE WHEN actual_date <= expected_date THEN 1 ELSE 0 END) AS on_time_pos
    FROM
        DeliveredPOs
    GROUP BY
        supplier_id
    HAVING
        COUNT(purchase_order_id) >= 5
)
SELECT
    s.supplier_id,
    ROUND(CAST(s.on_time_pos AS DOUBLE) / s.total_delivered_pos * 100, 2) AS otif_rate_percent
FROM
    SupplierDeliveryStats AS s
ORDER BY
    otif_rate_percent DESC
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
columns: ['supplier_id', 'otif_rate_percent']
['SUP-002', '63.08']
['SUP-003', '61.64']
['SUP-005', '61.04']
['SUP-008', '60.0']
['SUP-001', '57.89']
... (10 rows in total)

TOOL CALLS MADE BY THE AGENT (3):
- explore({"entity": "supplier_purchase_orders"})
- get_distinct_values({"column_name": "status", "table_name": "supplier_purchase_orders"})
- validate_sql() [forced by harness]

GOLD COLUMNS NOT PRESENT IN THE SEED (computed): ['suppliers.supplier_name']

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

=== Relevant Metrics (searched 2 concepts: ['supplier delivered purchase order count', 'on-time-in-full delivery rate']) ===
  0.996  [METRIC] supplier_rejection_rate = 100.0 * SUM(CASE WHEN supplier_purchase_order_items.quality_status IN ('rejected', 'partial_reject') THEN supplier_purchase_order_items.quantity_ordered ELSE 0 END) / NULLIF(SUM(supplier_purchase_order_items.quantity_ordered), 0)
         Percentage of ordered units that were rejected or partially rejected during quality inspection. Meas
         filter: Only delivered POs: JOIN supplier_purchase_orders WHERE status = 'delivered'
         note: This is the quantity-weighted rejection rate (percentage of units, not line items). Use NULLIF to avoid division by zero
         uses: supplier_purchase_order_items.quality_status, supplier_purchase_order_items.quantity_ordered, supplier_purchase_orders.status

=== Relevant Columns ===
  0.999  supplier_purchase_order_items.quantity_received (FLOAT64) — Number of units actually received and counted at the warehouse. NULL for orders 
         values: 84, 138
  0.998  supplier_purchase_order_items.quantity_ordered (INT64) — Number of units ordered from the supplier. Purchase orders are typically bulk or
         values: 183, 110
  0.997  supplier_purchase_orders.total_amount (FLOAT64) — Total monetary value of the purchase order in the supplier's currency, calculate
         values: 3911.15, 4544.89
  0.992  supplier_purchase_orders.actual_delivery_date (STRING) — Date when the goods were actually received. NULL for orders that have not yet be
         values: 2025-03-25, 2024-11-28
  0.991  supplier_purchase_orders.supplier_id (STRING FK→suppliers.supplier_id) — Identifier of the supplier this purchase order was placed with
         values: SUP-001, SUP-002
  0.987  supplier_purchase_orders.expected_delivery_date (STRING) — Estimated delivery date based on the supplier's lead time and the order date
         values: 2024-10-14, 2025-10-29

=== Value Matches ===
  "delivered" → supplier_purchase_orders.status — Current fulfillment status of the purchase order: 'delivered
  "delivered" → shipments.shipment_status — Final delivery outcome of the shipment: 'delivered' (success
  "delivered" → shipment_events.event_type — Type of tracking event in the delivery sequence: 'created' (
  "purchase" → silver_google_events_mock.event_name — Type of user interaction: 'page_view' (visited a page), 'vie

=== Exact Column Names (hit columns + PK/FK) ===
  supplier_purchase_order_items: line_item_number, purchase_order_id, quality_status, quantity_ordered, quantity_received, sku, total_cost, unit_cost
  supplier_purchase_orders: actual_delivery_date, currency, expected_delivery_date, num_items, order_date, purchase_order_id, status, supplier_id, total_amount

