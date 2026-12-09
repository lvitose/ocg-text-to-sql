# FAILURE luka.002__ocg24__agent__iter3

TIER: OCG-24   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 3   QUESTION ID: luka.002   DIFFICULTY: hard

QUESTION:
For each carrier, looking only at shipments that were successfully delivered in 2025, compute the median and P90 delivery delay in days, where delay equals the actual delivery date minus the estimated delivery date. Restrict to carriers with at least 50 such shipments. Order by P90 delay descending. Round both delays to 2 decimals.

GOLD SQL:
SELECT carrier,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP
             (ORDER BY JULIAN(actual_delivery_date) - JULIAN(estimated_delivery_date))::DOUBLE, 2)
         AS p50_delay_days,
       ROUND(PERCENTILE_CONT(0.9) WITHIN GROUP
             (ORDER BY JULIAN(actual_delivery_date) - JULIAN(estimated_delivery_date))::DOUBLE, 2)
         AS p90_delay_days
FROM shipments
WHERE shipment_status = 'delivered'
  AND EXTRACT(YEAR FROM actual_delivery_date) = 2025
GROUP BY carrier
HAVING COUNT(*) >= 50
ORDER BY p90_delay_days DESC

SYSTEM SQL:
WITH DeliveredShipments2025 AS (
    SELECT
        carrier,
        CAST(actual_delivery_date AS DATE) AS actual_delivery_date_cast,
        CAST(estimated_delivery_date AS DATE) AS estimated_delivery_date_cast
    FROM
        shipments
    WHERE
        shipment_status = 'delivered'
        AND EXTRACT(YEAR FROM CAST(actual_delivery_date AS DATE)) = 2025
),
CalculatedDelays AS (
    SELECT
        carrier,
        actual_delivery_date_cast - estimated_delivery_date_cast AS delivery_delay_days
    FROM
        DeliveredShipments2025
    WHERE
        actual_delivery_date_cast IS NOT NULL AND estimated_delivery_date_cast IS NOT NULL
)
SELECT
    carrier,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY delivery_delay_days), 2) AS median_delivery_delay_days,
    ROUND(PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY delivery_delay_days), 2) AS p90_delivery_delay_days
FROM
    CalculatedDelays
GROUP BY
    carrier
HAVING
    COUNT(*) >= 50
ORDER BY
    p90_delivery_delay_days DESC;

COMPARATOR VERDICT: Ordered mismatch: 3/5 positional matches

GOLD RESULT (first rows):
columns: ['carrier', 'p50_delay_days', 'p90_delay_days']
['Swiss Post', '-2.0', '3.0']
['DPD', '-2.0', '3.0']
['DHL', '-2.0', '2.0']
['FedEx', '-2.0', '0.0']
['UPS', '-2.0', '0.0']

SYSTEM RESULT (first rows):
columns: ['carrier', 'median_delivery_delay_days', 'p90_delivery_delay_days']
['DPD', '-2.0', '3.0']
['Swiss Post', '-2.0', '3.0']
['DHL', '-2.0', '2.0']
['FedEx', '-2.0', '0.0']
['UPS', '-2.0', '0.0']

TOOL CALLS MADE BY THE AGENT (1):
- validate_sql({"sql": "\nWITH DeliveredShipments2025 AS (\n    SELECT\n        carrier,\n        CAST(actual_delivery_date AS DATE) AS actual_delivery_date_cast,\n        CAST(estimated_delivery_date AS DATE) AS estimated_delivery_date_cast\n    FROM\n        shipments\n    WHERE\n        shipment_status = 'delivered'\n        AND EXTRACT(YEAR FROM CAST(actual_delivery_date AS DATE)) = 2025\n),\nCalculatedDelays AS (\n    SELECT\n        carrier,\n        actual_delivery_date_cast - estimated_delivery_date_cast AS delivery_delay_days\n    FROM\n        DeliveredShipments2025\n    WHERE\n        actual_delivery_date_cast IS NOT NULL AND estimated_delivery_date_cast IS NOT NULL\n)\nSELECT\n    carrier,\n    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY delivery_delay_days), 2) AS median_delivery_delay_days,\n    ROUND(PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY delivery_delay_days), 2) AS p90_delivery_delay_days\nFROM\n    CalculatedDelays\nGROUP BY\n    carrier\nHAVING\n    COUNT(*) >= 50\nORDER BY\n    p90_delivery_delay_days DESC;\n"})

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

=== Relevant Metrics (searched 4 concepts: ['shipment carrier', 'shipment delivery dates status', 'median P90 delivery delay', 'carrier shipment count']) ===
  0.792  [METRIC] shipping_margin = SUM(shipments.shipping_cost - shipments.carrier_cost)
         Profit margin on shipping — the difference between what customers pay for shipping and what the comp
         note: shipping_cost is what the customer pays, carrier_cost is the actual logistics expense. A positive value means shipping i
         uses: shipments.shipping_cost, shipments.carrier_cost

=== Relevant Columns ===
  1.0  shipment_events.event_type (STRING) — Type of tracking event in the delivery sequence: 'created' (shipment initiated),
         values: at_sorting_hub, created
  1.0  shipments.shipment_status (STRING) — Final delivery outcome of the shipment: 'delivered' (successfully received by cu
         values: delivered, returned_to_sender
  0.999  shipments.actual_delivery_date (STRING) — Date when the shipment was actually delivered to the customer. NULL if the shipm
         values: 2025-01-29, 2025-12-20
  0.998  shipments.estimated_delivery_date (STRING) — Expected delivery date provided by the carrier at time of dispatch
         values: 2025-11-16, 2025-08-27
  0.997  shipments.carrier (STRING) — Name of the shipping carrier handling the delivery: 'Swiss Post', 'DHL', 'DPD', 
         values: DHL, Swiss Post
  0.992  shipments.carrier_tracking_number (STRING) — Tracking number assigned by the carrier for shipment tracking, with carrier-spec
         values: JJD899104712611, CH047267748942
  0.99  shipment_events.event_date (STRING) — Date portion of the event timestamp
         values: 2024-10-12, 2025-04-12
  0.983  supplier_purchase_orders.expected_delivery_date (STRING) — Estimated delivery date based on the supplier's lead time and the order date
         values: 2024-10-14, 2025-10-29
  0.97  shipment_events.event_timestamp (STRING) — Timestamp when this tracking event occurred. Events within a shipment are in chr
         values: 2024-10-12, 2025-04-12
  0.968  supplier_purchase_orders.actual_delivery_date (STRING) — Date when the goods were actually received. NULL for orders that have not yet be
         values: 2025-03-25, 2024-11-28
  0.965  shipments.package_count (INT64) — Number of physical packages in this shipment (1 to 3)
         values: 1, 2
  0.952  shipments.carrier_cost (FLOAT64) — Actual cost paid to the carrier for this shipment in CHF. Represents the company
         values: 7.38, 4.44
  0.924  warehouse_shifts.items_loaded (INT64) — Number of shipment boxes loaded onto carrier vehicles during the shift. Zero for
         values: 0, 61
  0.772  shipments.items_count (INT64) — Number of distinct product SKUs included in this shipment
         values: 2, 1

=== Value Matches ===
  "delivered" → supplier_purchase_orders.status — Current fulfillment status of the purchase order: 'delivered
  "delivered" → shipments.shipment_status — Final delivery outcome of the shipment: 'delivered' (success
  "delivered" → shipment_events.event_type — Type of tracking event in the delivery sequence: 'created' (

=== Exact Column Names (hit columns + PK/FK) ===
  shipment_events: event_date, event_id, event_timestamp, event_type, is_exception, location, location_type, notes, shipment_id
  shipments: actual_delivery_date, carrier, carrier_cost, carrier_tracking_number, created_at, customer_id, destination_city, destination_country, destination_zipcode, estimated_delivery_date, items_count, order_id, origin_warehouse, package_count, shipment_id, shipment_status, shipping_cost, shipping_method, weight_kg
  supplier_purchase_orders: actual_delivery_date, currency, expected_delivery_date, num_items, order_date, purchase_order_id, status, supplier_id, total_amount
  warehouse_shifts: employee_id, errors_reported, hours_worked, items_loaded, items_packed, items_picked, overtime_hours, shift_date, shift_end, shift_id, shift_start, shift_type, warehouse_location

