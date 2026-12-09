# FAILURE filip.001__ocg32__agent__iter2

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 2   QUESTION ID: filip.001   DIFFICULTY: very_hard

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
WITH revenue_by_warehouse AS (
    SELECT
        s.origin_warehouse,
        SUM(goi.revenue_gross) AS total_net_revenue
    FROM
        g_order_items AS goi
    JOIN
        g_orders AS go
    ON
        goi.order_id = go.order_id
    JOIN
        shipments AS s
    ON
        goi.order_id = s.order_id
    WHERE
        goi.item_type = 'product'
        AND go.is_cancelled = FALSE
        AND goi.is_return = FALSE
        AND s.shipment_status = 'delivered'
        AND STRFTIME(s.actual_delivery_date, '%Y') = '2025'
    GROUP BY
        s.origin_warehouse
),
shifts_by_warehouse AS (
    SELECT
        ws.warehouse_location,
        COUNT(ws.shift_id) AS number_of_shifts
    FROM
        warehouse_shifts AS ws
    WHERE
        STRFTIME(ws.shift_date, '%Y') = '2025'
    GROUP BY
        ws.warehouse_location
),
distinct_workers_by_warehouse AS (
    SELECT
        ws.warehouse_location,
        COUNT(DISTINCT ws.employee_id) AS number_of_distinct_workers
    FROM
        warehouse_shifts AS ws
    WHERE
        STRFTIME(ws.shift_date, '%Y') = '2025'
    GROUP BY
        ws.warehouse_location
),
avg_items_picked_by_warehouse AS (
    SELECT
        ws.warehouse_location,
        ROUND(AVG(ws.items_picked), 2) AS average_items_picked_per_shift
    FROM
        warehouse_shifts AS ws
    WHERE
        STRFTIME(ws.shift_date, '%Y') = '2025'
    GROUP BY
        ws.warehouse_location
)
SELECT
    r.origin_warehouse,
    r.total_net_revenue,
    sw.number_of_shifts,
    dww.number_of_distinct_workers,
    aipw.average_items_picked_per_shift
FROM
    revenue_by_warehouse AS r
LEFT JOIN
    shifts_by_warehouse AS sw
ON
    r.origin_warehouse = sw.warehouse_location
LEFT JOIN
    distinct_workers_by_warehouse AS dww
ON
    r.origin_warehouse = dww.warehouse_location
LEFT JOIN
    avg_items_picked_by_warehouse AS aipw
ON
    r.origin_warehouse = aipw.warehouse_location
ORDER BY
    r.total_net_revenue DESC;

COMPARATOR VERDICT: Mismatch: expected 3 rows, got 3 (0/3 rows matched)

GOLD RESULT (first rows):
columns: ['warehouse_location', 'total_revenue_2025', 'n_shifts', 'n_workers', 'avg_items_picked_per_shift']
['WH-ZURICH', '684805.22', '4405', '21', '93.14']
['WH-BERN', '339953.58', '4766', '24', '78.03']
['WH-BASEL', '190706.76', '4437', '20', '73.52']

SYSTEM RESULT (first rows):
columns: ['origin_warehouse', 'total_net_revenue', 'number_of_shifts', 'number_of_distinct_workers', 'average_items_picked_per_shift']
['WH-ZURICH', '734254.5300000005', '4405', '21', '93.14']
['WH-BERN', '364527.38999999984', '4766', '24', '78.03']
['WH-BASEL', '204320.69999999992', '4437', '20', '73.52']

TOOL CALLS MADE BY THE AGENT (15):
- find_join_path({"table_a": "g_order_items", "table_b": "shipments"})
- get_table_columns({"only_keys": true, "table_name": "g_order_items"})
- get_table_columns({"only_keys": true, "table_name": "shipments"})
- get_distinct_values({"column_name": "item_type", "table_name": "g_order_items"})
- get_distinct_values({"column_name": "shipment_status", "table_name": "shipments"})
- get_column_details({"column_name": "actual_delivery_date", "table_name": "shipments"})
- get_column_details({"column_name": "shift_date", "table_name": "warehouse_shifts"})
- validate_sql() [forced by harness]
- post_check() [forced by harness] [issue: Schema validation errors:
- Column 'net_revenue_gross' does not exist in table 'g_order_items' — use revenue_gross inste]
- find_join_path({"table_a": "g_order_items", "table_b": "g_orders"})
- get_table_columns({"like": "%cancel%", "compact": true, "table_name": "g_orders"})
- validate_sql() [forced by harness]
- post_check() [forced by harness] [issue: Schema validation errors:
- Column 'number_of_shifts' does not exist in table 'shipments'
- Column 'warehouse_location' ]
- validate_sql({"sql": "\nWITH revenue_by_warehouse AS (\n    SELECT\n        s.origin_warehouse,\n        SUM(goi.revenue_gross) AS total_net_revenue\n    FROM\n        g_order_items AS goi\n    JOIN\n        g_orders AS go\n    ON\n        goi.order_id = go.order_id\n    JOIN\n        shipments AS s\n    ON\n        goi.order_id = s.order_id\n    WHERE\n        goi.item_type = 'product'\n        AND go.is_cancelled = FALSE\n        AND goi.is_return = FALSE\n        AND s.shipment_status = 'delivered'\n        AND STRFTIME(s.actual_delivery_date, '%Y') = '2025'\n    GROUP BY\n        s.origin_warehouse\n),\nshifts_by_warehouse AS (\n    SELECT\n        ws.warehouse_location,\n        COUNT(ws.shift_id) AS number_of_shifts\n    FROM\n        warehouse_shifts AS ws\n    WHERE\n        STRFTIME(ws.shift_date, '%Y') = '2025'\n    GROUP BY\n        ws.warehouse_location\n),\ndistinct_workers_by_warehouse AS (\n    SELECT\n        ws.warehouse_location,\n        COUNT(DISTINCT ws.employee_id) AS number_of_distinct_workers\n    FROM\n        warehouse_shifts AS ws\n    WHERE\n        STRFTIME(ws.shift_date, '%Y') = '2025'\n    GROUP BY\n        ws.warehouse_location\n),\navg_items_picked_by_warehouse AS (\n    SELECT\n        ws.warehouse_location,\n        ROUND(AVG(ws.items_picked), 2) AS average_items_picked_per_shift\n    FROM\n        warehouse_shifts AS ws\n    WHERE\n        STRFTIME(ws.shift_date, '%Y') = '2025'\n    GROUP BY\n        ws.warehouse_location\n)\nSELECT\n    r.origin_warehouse,\n    r.total_net_revenue,\n    sw.number_of_shifts,\n    dww.number_of_distinct_workers,\n    aipw.average_items_picked_per_shift\nFROM\n    revenue_by_warehouse AS r\nLEFT JOIN\n    shifts_by_warehouse AS sw\nON\n    r.origin_warehouse = sw.warehouse_location\nLEFT JOIN\n    distinct_workers_by_warehouse AS dww\nON\n    r.origin_warehouse = dww.warehouse_location\nLEFT JOIN\n    avg_items_picked_by_warehouse AS aipw\nON\n    r.origin_warehouse = aipw.warehouse_location\nORDER BY\n    r.total_net_revenue DESC;\n"})
- validate_sql() [forced by harness]

GOLD COLUMNS NOT PRESENT IN THE SEED (computed): ['g_order_items.is_return', 'g_order_items.order_id', 'g_order_items.revenue_net', 'g_orders.is_cancelled', 'g_orders.order_id']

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

=== Relevant Metrics (searched 4 concepts: ['warehouse delivered net revenue', 'warehouse shifts worked 2025', 'distinct warehouse workers 2025', 'average items picked per shift']) ===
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
  0.477  shipments.actual_delivery_date (STRING) — Date when the shipment was actually delivered to the customer. NULL if the shipm
         values: 2025-01-29, 2025-12-20

=== Value Matches ===
  "warehouse" → shipment_events.location_type — Category of the event location: 'warehouse' (origin facility
  "delivered" → supplier_purchase_orders.status — Current fulfillment status of the purchase order: 'delivered
  "delivered" → shipments.shipment_status — Final delivery outcome of the shipment: 'delivered' (success
  "delivered" → shipment_events.event_type — Type of tracking event in the delivery sequence: 'created' (

=== Exact Column Names (hit columns + PK/FK) ===
  shipments: actual_delivery_date, carrier, carrier_cost, carrier_tracking_number, created_at, customer_id, destination_city, destination_country, destination_zipcode, estimated_delivery_date, items_count, order_id, origin_warehouse, package_count, shipment_id, shipment_status, shipping_cost, shipping_method, weight_kg
  warehouse_shifts: employee_id, errors_reported, hours_worked, items_loaded, items_packed, items_picked, overtime_hours, shift_date, shift_end, shift_id, shift_start, shift_type, warehouse_location

