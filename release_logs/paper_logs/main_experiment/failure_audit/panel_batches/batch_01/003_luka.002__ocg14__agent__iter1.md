# FAILURE luka.002__ocg14__agent__iter1

TIER: OCG-14   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 1   QUESTION ID: luka.002   DIFFICULTY: hard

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
        CAST(actual_delivery_date AS DATE) AS actual_date,
        CAST(estimated_delivery_date AS DATE) AS estimated_date
    FROM
        shipments
    WHERE
        shipment_status = 'delivered'
        AND EXTRACT(YEAR FROM CAST(actual_delivery_date AS DATE)) = 2025
),
CalculatedDelays AS (
    SELECT
        carrier,
        actual_date - estimated_date AS delivery_delay_days
    FROM
        DeliveredShipments2025
),
CarrierDelays AS (
    SELECT
        carrier,
        ROUND(MEDIAN(delivery_delay_days), 2) AS median_delivery_delay,
        ROUND(PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY delivery_delay_days), 2) AS p90_delivery_delay,
        COUNT(*) AS number_of_shipments
    FROM
        CalculatedDelays
    GROUP BY
        carrier
    HAVING
        COUNT(*) >= 50
)
SELECT
    carrier,
    median_delivery_delay,
    p90_delivery_delay
FROM
    CarrierDelays
ORDER BY
    p90_delivery_delay DESC;

COMPARATOR VERDICT: Ordered mismatch: 3/5 positional matches

GOLD RESULT (first rows):
columns: ['carrier', 'p50_delay_days', 'p90_delay_days']
['DPD', '-2.0', '3.0']
['Swiss Post', '-2.0', '3.0']
['DHL', '-2.0', '2.0']
['UPS', '-2.0', '0.0']
['FedEx', '-2.0', '0.0']

SYSTEM RESULT (first rows):
columns: ['carrier', 'median_delivery_delay', 'p90_delivery_delay']
['DPD', '-2.0', '3.0']
['Swiss Post', '-2.0', '3.0']
['DHL', '-2.0', '2.0']
['FedEx', '-2.0', '0.0']
['UPS', '-2.0', '0.0']

TOOL CALLS MADE BY THE AGENT (4):
- get_table_columns({"like": "%delivery_date%", "table_name": "shipments"})
- get_table_columns({"like": "carrier%", "table_name": "shipments"})
- get_table_columns({"like": "shipment_status", "table_name": "shipments"})
- validate_sql() [forced by harness]

GOLD COLUMNS NOT PRESENT IN THE SEED (computed): none — every gold column was in the seed

RETRIEVAL SEED THE AGENT RECEIVED:
=== Database Overview ===
14 tables available:
  g_customer_analytics (49 cols, grain: customer_id) — Customer profile combining demographics, contact information, and life
  g_order_items (30 cols, grain: order_id + line_item_number) — Order line items including products, vouchers, shipping costs, and ret
  g_order_properties (10 cols, grain: order_id) — Order-level attributes and properties. One row per order containing pa
  g_orders (33 cols, grain: order_id) — Order-level summary with totals, quantities, returns, cancellations, a
  g_products (38 cols, grain: sku) — Product catalog with pricing, categories, stock levels, and lifetime p
  inventory_snapshots (9 cols, grain: snapshot_date + sku) — Weekly inventory snapshots per product SKU. Each row captures the stoc
  product_property_optimized (9 cols, grain: product_id + property_name) — Product attributes stored in a key-value format. Each product has mult
  product_reviews (11 cols, grain: review_id) — Customer product reviews at the product group level. Each row is one r
  shipment_events (9 cols, grain: event_id) — Chronological tracking event log for shipments. Each shipment progress
  shipments (19 cols, grain: shipment_id) — Physical shipments for customer orders. One order can be split into mu
  silver_google_events_mock (7 cols, grain: event_timestamp + user_pseudo_id + session_id + event_name) — Google Analytics 4 style web events tracking user behavior on the webs
  supplier_purchase_order_items (8 cols, grain: purchase_order_id + line_item_number) — Individual line items within supplier purchase orders. Each row repres
  supplier_purchase_orders (9 cols, grain: purchase_order_id) — Inbound purchase orders placed with suppliers to replenish inventory. 
  suppliers (16 cols, grain: supplier_id) — Supplier master data containing company information, contract terms, a

=== Relevant Columns ===
  1.0  shipments.shipment_status (STRING) — Final delivery outcome of the shipment: 'delivered' (successfully received by cu
         values: delivered, returned_to_sender
  0.995  shipments.actual_delivery_date (STRING) — Date when the shipment was actually delivered to the customer. NULL if the shipm
         values: 2025-01-29, 2025-12-20
  0.992  shipments.estimated_delivery_date (STRING) — Expected delivery date provided by the carrier at time of dispatch
         values: 2025-11-16, 2025-08-27
  0.973  shipments.carrier (STRING) — Name of the shipping carrier handling the delivery: 'Swiss Post', 'DHL', 'DPD', 
         values: DHL, Swiss Post
  0.965  shipments.package_count (INT64) — Number of physical packages in this shipment (1 to 3)
         values: 1, 2
  0.938  shipments.created_at (STRING) — Timestamp when the shipment record was created in the system
         values: 2024-10-12, 2025-04-12
  0.913  supplier_purchase_orders.expected_delivery_date (STRING) — Estimated delivery date based on the supplier's lead time and the order date
         values: 2024-10-14, 2025-10-29
  0.912  supplier_purchase_orders.actual_delivery_date (STRING) — Date when the goods were actually received. NULL for orders that have not yet be
         values: 2025-03-25, 2024-11-28
  0.881  shipment_events.event_timestamp (STRING) — Timestamp when this tracking event occurred. Events within a shipment are in chr
         values: 2024-10-12, 2025-04-12
  0.875  shipments.carrier_cost (FLOAT64) — Actual cost paid to the carrier for this shipment in CHF. Represents the company
         values: 7.38, 4.44
  0.851  shipments.carrier_tracking_number (STRING) — Tracking number assigned by the carrier for shipment tracking, with carrier-spec
         values: JJD899104712611, CH047267748942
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

