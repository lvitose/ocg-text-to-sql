# FAILURE filip.001__ocg24__agent__iter3

TIER: OCG-24   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 3   QUESTION ID: filip.001   DIFFICULTY: very_hard

QUESTION:
For each warehouse that fulfilled deliveries during 2025, return the total net revenue from delivered shipments originating there (looking at non-cancelled, non-returned line items only), the number of warehouse shifts worked at that location during 2025, the number of distinct workers who worked any shift there in 2025, and the average items picked per shift rounded to 2 decimals. Order from highest revenue to lowest.

GOLD SQL:
WITH ship_rev AS (
    SELECT sh.origin_warehouse,
           SUM(oi.revenue_net) AS total_revenue
    FROM shipments     sh
    JOIN g_orders      o  ON sh.order_id = o.order_id
    JOIN g_order_items oi ON oi.order_id = o.order_id
    WHERE sh.shipment_status = 'delivered'
      AND o.is_cancelled = FALSE AND oi.is_return = FALSE
      AND EXTRACT(YEAR FROM sh.actual_delivery_date) = 2025
    GROUP BY sh.origin_warehouse
),
shifts_2025 AS (
    SELECT warehouse_location,
           COUNT(*)                       AS n_shifts,
           COUNT(DISTINCT employee_id)    AS n_workers,
           ROUND(AVG(items_picked)::DOUBLE, 2) AS avg_items_picked_per_shift
    FROM warehouse_shifts
    WHERE EXTRACT(YEAR FROM shift_date) = 2025
    GROUP BY warehouse_location
)
SELECT sr.origin_warehouse              AS warehouse_location,
       ROUND(sr.total_revenue::DOUBLE, 2) AS total_revenue_2025,
       COALESCE(s.n_shifts, 0)          AS n_shifts,
       COALESCE(s.n_workers, 0)         AS n_workers,
       s.avg_items_picked_per_shift
FROM ship_rev sr
LEFT JOIN shifts_2025 s ON s.warehouse_location = sr.origin_warehouse
ORDER BY total_revenue_2025 DESC

SYSTEM SQL:
WITH warehouse_revenue AS (
    SELECT
        s.origin_warehouse,
        SUM(go.products_revenue_net) AS total_net_revenue
    FROM
        shipments AS s
    INNER JOIN
        g_orders AS go
        ON s.order_id = go.order_id
    WHERE
        s.shipment_status = 'delivered'
        AND EXTRACT(YEAR FROM s.actual_delivery_date) = 2025
        AND go.is_cancelled = FALSE
    GROUP BY
        s.origin_warehouse
),
warehouse_shifts_summary AS (
    SELECT
        ws.warehouse_location,
        COUNT(ws.shift_id) AS number_of_shifts,
        COUNT(DISTINCT ws.employee_id) AS number_of_distinct_workers,
        SUM(ws.items_picked) AS total_items_picked
    FROM
        warehouse_shifts AS ws
    WHERE
        EXTRACT(YEAR FROM ws.shift_date) = 2025
    GROUP BY
        ws.warehouse_location
)
SELECT
    wr.origin_warehouse,
    wr.total_net_revenue,
    wss.number_of_shifts,
    wss.number_of_distinct_workers,
    ROUND(CAST(wss.total_items_picked AS DOUBLE) / wss.number_of_shifts, 2) AS avg_items_picked_per_shift
FROM
    warehouse_revenue AS wr
INNER JOIN
    warehouse_shifts_summary AS wss
    ON wr.origin_warehouse = wss.warehouse_location
ORDER BY
    wr.total_net_revenue DESC;

COMPARATOR VERDICT: Mismatch: expected 3 rows, got 3 (0/3 rows matched)

GOLD RESULT (first rows):
columns: ['warehouse_location', 'total_revenue_2025', 'n_shifts', 'n_workers', 'avg_items_picked_per_shift']
['WH-ZURICH', '684805.22', '4405', '21', '93.14']
['WH-BERN', '339953.58', '4766', '24', '78.03']
['WH-BASEL', '190706.76', '4437', '20', '73.52']

SYSTEM RESULT (first rows):
columns: ['origin_warehouse', 'total_net_revenue', 'number_of_shifts', 'number_of_distinct_workers', 'avg_items_picked_per_shift']
['WH-ZURICH', '563649.7999999998', '4405', '21', '93.14']
['WH-BERN', '287038.8399999998', '4766', '24', '78.03']
['WH-BASEL', '152162.25', '4437', '20', '73.52']

TOOL CALLS MADE BY THE AGENT (2):
- suggest_query_plan({"question": "For each warehouse that fulfilled deliveries during 2025, return the total net revenue from delivered shipments originating there (looking at non-cancelled, non-returned line items only), the number of warehouse shifts worked at that location during 2025, the number of distinct workers who worked any shift there in 2025, and the average items picked per shift rounded to 2 decimals. Order from highest revenue to lowest."})
- validate_sql() [forced by harness]

GOLD COLUMNS NOT PRESENT IN THE SEED (computed): ['g_order_items.is_return', 'g_order_items.order_id', 'g_order_items.revenue_net']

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

=== Relevant Metrics (searched 4 concepts: ['total net revenue delivered shipments 2025', 'warehouse shifts worked 2025', 'distinct workers shifts 2025', 'average items picked per shift']) ===
  0.847  [METRIC] warehouse_productivity = SUM(warehouse_shifts.items_picked + warehouse_shifts.items_packed + warehouse_shifts.items_loaded) / NULLIF(SUM(warehouse_shifts.hours_worked), 0)
         Throughput per worker hour for warehouse operations — number of items handled (picked, packed, or lo
         filter: Filter by warehouse_shifts.warehouse_location for per-warehouse analysis; filter by shift_date range for period analysis
         note: Different role types contribute different items columns — pickers fill items_picked, packers fill items_packed. Per-empl
         uses: warehouse_shifts.items_picked, warehouse_shifts.items_packed, warehouse_shifts.items_loaded, warehouse_shifts.hours_worked, warehouse_shifts.warehouse_location

=== Relevant Columns ===
  0.999  warehouse_shifts.shift_date (STRING) — Date of the shift
         values: 2026-01-19, 2026-02-10
  0.999  warehouse_shifts.shift_start (STRING) — Timestamp when the shift started (actual clock-in time)
         values: 2025-11-27 06:00:00, 2025-11-25 06:00:00
  0.999  warehouse_shifts.shift_end (STRING) — Timestamp when the shift ended (actual clock-out time)
         values: 2025-11-27 14:00:00, 2025-11-25 14:00:00
  0.996  warehouse_shifts.items_picked (INT64) — Number of product units picked from shelves during the shift. Zero for non-picke
         values: 0, 86
  0.957  warehouse_shifts.hours_worked (FLOAT64) — Actual hours worked during the shift, including overtime
         values: 8, 11.8
  0.907  warehouse_shifts.overtime_hours (FLOAT64) — Portion of hours_worked that counts as overtime (beyond standard 8-hour day)
         values: 0, 3.8
  0.867  warehouse_shifts.shift_type (STRING) — Type of shift: 'morning' (06:00-14:00), 'afternoon' (14:00-22:00), 'night' (22:0
         values: morning, afternoon
  0.8  warehouse_shifts.items_packed (INT64) — Number of product units packed into shipment boxes during the shift. Zero for no
         values: 0, 148
  0.5  g_orders.products_revenue_net (FLOAT64) — Total net revenue from product line items only (excludes vouchers and shipping)
         values: 0, 23.62
  0.477  shipments.actual_delivery_date (STRING) — Date when the shipment was actually delivered to the customer. NULL if the shipm
         values: 2025-01-29, 2025-12-20

=== Value Matches ===
  "delivered" → supplier_purchase_orders.status — Current fulfillment status of the purchase order: 'delivered
  "delivered" → shipments.shipment_status — Final delivery outcome of the shipment: 'delivered' (success
  "delivered" → shipment_events.event_type — Type of tracking event in the delivery sequence: 'created' (
  "warehouse" → shipment_events.location_type — Category of the event location: 'warehouse' (origin facility

=== Exact Column Names (hit columns + PK/FK) ===
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  shipments: actual_delivery_date, carrier, carrier_cost, carrier_tracking_number, created_at, customer_id, destination_city, destination_country, destination_zipcode, estimated_delivery_date, items_count, order_id, origin_warehouse, package_count, shipment_id, shipment_status, shipping_cost, shipping_method, weight_kg
  warehouse_shifts: employee_id, errors_reported, hours_worked, items_loaded, items_packed, items_picked, overtime_hours, shift_date, shift_end, shift_id, shift_start, shift_type, warehouse_location

