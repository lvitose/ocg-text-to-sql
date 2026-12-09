# FAILURE luka.013__ocg32__agent__iter3

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 3   QUESTION ID: luka.013   DIFFICULTY: hard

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
        CAST(spo.order_date AS DATE) AS order_date,
        CAST(spo.expected_delivery_date AS DATE) AS expected_delivery_date,
        CAST(spo.actual_delivery_date AS DATE) AS actual_delivery_date,
        spo.purchase_order_id
    FROM
        supplier_purchase_orders AS spo
    JOIN
        suppliers AS s ON spo.supplier_id = s.supplier_id
    WHERE
        s.country = 'DE'
        AND STRFTIME(CAST(spo.order_date AS DATE), '%Y') = '2025'
        AND spo.status = 'delivered'
),
calculated_metrics AS (
    SELECT
        purchase_order_id,
        CASE
            WHEN actual_delivery_date <= expected_delivery_date THEN 1
            ELSE 0
        END AS is_on_time_delivery,
        DATE_DIFF('day', order_date, actual_delivery_date) AS lead_time_days
    FROM
        filtered_purchase_orders
)
SELECT
    ROUND(AVG(is_on_time_delivery), 4) AS on_time_delivery_rate,
    COUNT(purchase_order_id) AS total_delivered_pos,
    ROUND(MEDIAN(lead_time_days), 2) AS median_lead_time_days
FROM
    calculated_metrics;

COMPARATOR VERDICT: Values differ: 1/3 matched

GOLD RESULT (first rows):
columns: ['n_delivered_pos', 'on_time_rate', 'median_lead_time_days']
['219', '0.5479', '11.0']

SYSTEM RESULT (first rows):
columns: ['on_time_delivery_rate', 'total_delivered_pos', 'median_lead_time_days']
['0.5479', '219', '11.0']

TOOL CALLS MADE BY THE AGENT (7):
- find_join_path({"table_b": "suppliers", "table_a": "supplier_purchase_orders"})
- get_distinct_values({"column_name": "country", "table_name": "suppliers"})
- get_column_details({"column_name": "order_date", "table_name": "supplier_purchase_orders"})
- get_column_details({"column_name": "expected_delivery_date", "table_name": "supplier_purchase_orders"})
- get_column_details({"column_name": "actual_delivery_date", "table_name": "supplier_purchase_orders"})
- get_column_details({"column_name": "status", "table_name": "supplier_purchase_orders"})
- validate_sql() [forced by harness]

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
  1.0  supplier_purchase_orders.status (STRING) — Current fulfillment status of the purchase order: 'delivered', 'partially_delive
         values: delivered, partially_delivered
  0.992  supplier_purchase_orders.total_amount (FLOAT64) — Total monetary value of the purchase order in the supplier's currency, calculate
         values: 3911.15, 4544.89
  0.977  supplier_purchase_order_items.quantity_ordered (INT64) — Number of units ordered from the supplier. Purchase orders are typically bulk or
         values: 183, 110
  0.971  supplier_purchase_orders.expected_delivery_date (STRING) — Estimated delivery date based on the supplier's lead time and the order date
         values: 2024-10-14, 2025-10-29
  0.971  supplier_purchase_orders.actual_delivery_date (STRING) — Date when the goods were actually received. NULL for orders that have not yet be
         values: 2025-03-25, 2024-11-28
  0.914  supplier_purchase_order_items.quantity_received (FLOAT64) — Number of units actually received and counted at the warehouse. NULL for orders 
         values: 84, 138
  0.906  supplier_purchase_orders.order_date (STRING) — Date when the purchase order was submitted to the supplier
         values: 2025-08-10, 2025-10-28
  0.887  supplier_purchase_order_items.total_cost (FLOAT64) — Total cost for this line item, calculated as quantity_ordered multiplied by unit
         values: 2442, 2606.1
  0.81  suppliers.lead_time_days (INT64) — Average number of days between placing a purchase order and receiving the goods.
         values: 10, 7

=== Value Matches ===
  "delivered" → supplier_purchase_orders.status — Current fulfillment status of the purchase order: 'delivered
  "delivered" → shipments.shipment_status — Final delivery outcome of the shipment: 'delivered' (success
  "delivered" → shipment_events.event_type — Type of tracking event in the delivery sequence: 'created' (
  "purchase" → silver_google_events_mock.event_name — Type of user interaction: 'page_view' (visited a page), 'vie
  "one_time" → crm_contracts.billing_frequency — How often the customer is invoiced: 'monthly', 'quarterly', 

=== Exact Column Names (hit columns + PK/FK) ===
  supplier_purchase_order_items: line_item_number, purchase_order_id, quality_status, quantity_ordered, quantity_received, sku, total_cost, unit_cost
  supplier_purchase_orders: actual_delivery_date, currency, expected_delivery_date, num_items, order_date, purchase_order_id, status, supplier_id, total_amount
  suppliers: city, contact_email, contact_name, contract_end_date, contract_start_date, country, currency, is_active, lead_time_days, min_order_value, payment_terms, primary_category, supplier_id, supplier_name, supplier_rating, zipcode

