# FAILURE ratko.021__ocg32__agent__iter1

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 1   QUESTION ID: ratko.021   DIFFICULTY: very_hard

QUESTION:
Among customers whose very first order across their entire purchase history was placed in 2025 and was not cancelled, compare those whose earliest order had at least one marketing attribution touchpoint against those whose earliest order had no marketing attribution at all. Return the number of these earliest orders that were attributed, the total number of new customers acquired in 2025, the average gross order value of attributed earliest orders rounded to 2 decimals, and the average gross order value of non-attributed earliest orders rounded to 2 decimals.

GOLD SQL:
WITH first_order_2025 AS (
    SELECT o.order_id, o.customer_id, o.total_amount
    FROM g_orders o
    WHERE o.is_cancelled = FALSE
      AND o.nth_order = 1
      AND EXTRACT(YEAR FROM o.order_date) = 2025
      AND o.customer_id IS NOT NULL
),
attributed AS (
    SELECT DISTINCT order_id FROM campaign_attributions WHERE order_id IS NOT NULL
)
SELECT COUNT(*) FILTER (WHERE a.order_id IS NOT NULL) AS n_first_attributed,
       COUNT(*)                                          AS n_first_time_customers,
       ROUND(AVG(CASE WHEN a.order_id IS NOT NULL THEN f.total_amount END)::DOUBLE, 2)
           AS avg_first_order_value_attributed,
       ROUND(AVG(CASE WHEN a.order_id IS NULL    THEN f.total_amount END)::DOUBLE, 2)
           AS avg_first_order_value_non_attributed
FROM first_order_2025 f
LEFT JOIN attributed a USING (order_id)

SYSTEM SQL:
WITH first_orders_2025 AS (
    SELECT
        go.customer_id,
        go.order_id,
        go.total_amount
    FROM
        g_orders AS go
    WHERE
        go.is_cancelled = FALSE
        AND go.nth_order = 1
        AND EXTRACT(YEAR FROM go.order_date) = 2025
),
attributed_first_orders AS (
    SELECT
        fo.customer_id,
        fo.order_id,
        fo.total_amount,
        CASE
            WHEN ca.order_id IS NOT NULL THEN TRUE
            ELSE FALSE
        END AS is_attributed
    FROM
        first_orders_2025 AS fo
    LEFT JOIN
        campaign_attributions AS ca
        ON fo.order_id = ca.order_id
)
SELECT
    COUNT(CASE WHEN is_attributed = TRUE THEN order_id END) AS attributed_earliest_orders_count,
    COUNT(DISTINCT customer_id) AS total_new_customers_2025,
    ROUND(AVG(CASE WHEN is_attributed = TRUE THEN total_amount END), 2) AS avg_gross_value_attributed_orders,
    ROUND(AVG(CASE WHEN is_attributed = FALSE THEN total_amount END), 2) AS avg_gross_value_non_attributed_orders
FROM
    attributed_first_orders;

COMPARATOR VERDICT: Values differ: 2/4 matched

GOLD RESULT (first rows):
columns: ['n_first_attributed', 'n_first_time_customers', 'avg_first_order_value_attributed', 'avg_first_order_value_non_attributed']
['68', '162', '586.79', '702.89']

SYSTEM RESULT (first rows):
columns: ['attributed_earliest_orders_count', 'total_new_customers_2025', 'avg_gross_value_attributed_orders', 'avg_gross_value_non_attributed_orders']
['114', '162', '593.51', '702.89']

TOOL CALLS MADE BY THE AGENT (6):
- get_column_details({"table_name": "g_orders", "column_name": "nth_order"})
- get_column_details({"table_name": "g_orders", "column_name": "order_date"})
- get_column_details({"table_name": "g_orders", "column_name": "is_cancelled"})
- get_column_details({"table_name": "g_orders", "column_name": "total_amount"})
- get_column_details({"table_name": "campaign_attributions", "column_name": "order_id"})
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

=== Relevant Metrics (searched 4 concepts: ['customer first order 2025 not cancelled', 'marketing attribution touchpoint', 'gross order value', 'new customer order count']) ===
  0.965  [METRIC] customer_acquisition_cost = SUM(campaign_daily_spend.spend_amount) / NULLIF(COUNT(DISTINCT CASE WHEN g_orders.nth_order = 1 THEN campaign_attributions.customer_id END), 0)
         Customer Acquisition Cost (CAC) — the average cost to acquire one new customer via marketing. Comput
         filter: Match spend window to first-order window; consider only attributed orders (campaign_attributions.order_id IS NOT NULL)
         note: Only count NEW customers (nth_order = 1). For cohort-specific CAC, group by first_order_date month.
         uses: campaign_daily_spend.spend_amount, campaign_attributions.customer_id, g_orders.nth_order
  0.949  [METRIC] order_count = COUNT(DISTINCT g_orders.order_id)
         Total number of orders placed by customers. Each order is counted once regardless of how many items 
         filter: Exclude cancelled orders: WHERE g_orders.is_cancelled = FALSE
         note: Always use COUNT(DISTINCT order_id) rather than COUNT(*) when joining with other tables to avoid double-counting from on
         uses: g_orders.order_id, g_orders.is_cancelled
  0.729  [METRIC] brand_retention_rate = 100.0 * COUNT(DISTINCT customer_id) FILTER (WHERE customer placed 2+ distinct non-cancelled orders containing the brand) / NULLIF(COUNT(DISTINCT customer_id) FILTER (WHERE customer placed 1+ non-cancelled order containing the brand), 0)
         Customer-level retention rate per brand using the repeat-purchase definition: the percentage of cust
         filter: Both numerator and denominator restrict to non-cancelled orders (g_orders.is_cancelled = FALSE). Brand membership of an order is determined by: at least one product in the order belongs to the brand, mapped through g_order_items.product_sku → g_products.brand. Do NOT also filter g_order_items.is_return — a returned item still represents a buy event.
         note: Repeat-purchase definition (no time window — lifetime). Implementation: for each (customer_id, brand) pair count distinc
         uses: g_orders.customer_id, g_orders.order_id, g_orders.is_cancelled, g_order_items.order_id, g_order_items.product_sku, g_products.brand, g_products.sku
  0.507  [METRIC] brand_conversion_rate = 100.0 * COUNT(DISTINCT customer_id) FILTER (WHERE customer showed intent for brand AND customer also has a non-cancelled order containing a product of that brand) / NULLIF(COUNT(DISTINCT customer_id) FILTER (WHERE customer showed intent for brand), 0)
         Customer-level conversion rate per brand: the percentage of customers who first showed intent for a 
         filter: Intent events: event_name IN ('view_item', 'add_to_cart') in silver_google_events_mock with customer_id IS NOT NULL and product_sku IS NOT NULL. Purchases: g_orders.is_cancelled = FALSE (cancellation removes the buy event; returns do not). Brand mapping: g_products.brand via product_sku.
         note: Implementation typically uses two CTEs: brand_intent (DISTINCT customer_id, brand from filtered events JOIN g_products o
         uses: silver_google_events_mock.customer_id, silver_google_events_mock.event_name, silver_google_events_mock.product_sku, g_orders.customer_id, g_orders.is_cancelled, g_order_items.order_id, g_order_items.product_sku, g_products.brand, g_products.sku

=== Relevant Columns ===
  0.999  g_customer_analytics.avg_order_value_gross (FLOAT64) — Average gross order value including tax, calculated as lifetime_revenue_gross di
         values: 839.02, 920.18
  0.998  g_orders.total_amount (FLOAT64) — Total order amount gross including tax, calculated as the sum of all line item r
         values: 10.8, 29
  0.998  g_orders.total_margin_gross (FLOAT64) — Total gross margin for the order, calculated as the sum of all line item margin_
         values: 2.63, 3.61
  0.996  g_customer_analytics.avg_order_margin_gross (FLOAT64) — Average gross margin per order
         values: 4.83, 2.54
  0.994  campaign_attributions.touchpoint_position (INT64) — Position of this touchpoint in the customer journey: 1 for the first interaction
         values: 1, 2
  0.992  g_orders.products_revenue_gross (FLOAT64) — Total gross revenue from product line items only (excludes vouchers and shipping
         values: 0, 25.44
  0.991  campaign_attributions.touchpoint_date (STRING) — Date of the touchpoint interaction
         values: 2025-06-14, 2025-04-02
  0.989  g_order_items.revenue_gross (FLOAT64) — Gross revenue contribution of this line item including tax. Positive for purchas
         values: 7.27, 6.88
  0.989  g_orders.shipping_cost_gross (FLOAT64) — Gross shipping cost charged to the customer including tax
         values: 6.88, 7.27
  0.987  campaign_attributions.attribution_weight (FLOAT64) — Fractional weight assigned to this touchpoint under the chosen attribution model
         values: 1, 0
  0.983  campaign_attributions.order_id (STRING FK→g_orders.order_id) — Identifier of the order this touchpoint contributed to. NULL for pre-purchase to
  0.978  campaign_attributions.session_id (STRING FK→silver_google_events_mock.session_id) — Identifier of the web session where the touchpoint occurred
  0.938  supplier_purchase_orders.actual_delivery_date (STRING) — Date when the goods were actually received. NULL for orders that have not yet be
         values: 2025-03-25, 2024-11-28
  0.936  campaign_attributions.attribution_type (STRING) — Attribution model used to assign weight: 'first_touch', 'last_touch', 'linear' (
         values: first_touch, time_decay
  0.933  campaign_attributions.customer_id (STRING FK→g_customer_analytics.customer_id) — Unified customer identifier if the session was logged in. NULL for anonymous tou
  0.866  g_orders.cancel_reason (STRING) — Reason for cancellation from the source system, such as 'CUSTOMER', 'INVENTORY',
         values: FRAUD, INVENTORY
  0.847  g_orders.nth_order (INT64) — Sequential order number for this customer across all their orders, including can
         values: 1, 2
  0.842  g_products.unique_customers_count (INT64) — Number of distinct customers who have ordered this product at least once
         values: 12, 13
  0.84  g_customer_analytics.first_order_date (STRING) — Date of the customer's earliest purchase
         values: 2024-01-09, 2024-01-06
  0.805  g_customer_analytics.customer_lifetime_days (INT64) — Number of days between the customer's first and last order. 0 if the customer ha
         values: 0, 740
  0.755  g_customer_analytics.lifetime_orders (INT64) — Total number of orders the customer has placed across all time
         values: 1, 2
  0.555  g_products.first_order_date (STRING) — Date of the earliest order that included this product
         values: 2024-01-09, 2024-01-14
  0.485  g_customer_analytics.days_since_last_order (FLOAT64) — Number of days since the customer's most recent purchase, indicating recency
         values: 18, 3

=== Value Matches ===
  "cancelled" → supplier_purchase_orders.status — Current fulfillment status of the purchase order: 'delivered
  "cancelled" → crm_activities.status — Completion status: 'completed' (done), 'scheduled' (upcoming
  "marketing" → employees.department — Organizational department: 'operations', 'customer_service',
  "new_customers" → marketing_campaigns.target_audience — Intended audience segment: 'new_customers', 'lapsed' (inacti
  "purchase" → silver_google_events_mock.event_name — Type of user interaction: 'page_view' (visited a page), 'vie

=== Exact Column Names (hit columns + PK/FK) ===
  campaign_attributions: attribution_id, attribution_type, attribution_weight, campaign_id, customer_id, order_id, session_id, touchpoint_date, touchpoint_position, utm_campaign, utm_medium, utm_source
  campaign_daily_spend: campaign_id, clicks, impressions, platform, reported_conversions, spend_amount, spend_currency, spend_date
  g_customer_analytics: account_creation, address, avg_days_between_orders, avg_order_margin_gross, avg_order_margin_net, avg_order_size, avg_order_size_before_returns, avg_order_value_gross, avg_order_value_net, city, countryiso, customer_card, customer_id, customer_lifetime_days, customer_source, date_of_birth, days_since_last_order, email, emails, first_order_date, firstname, gender, is_active, is_repeat_customer, language, last_order_date, lastname, latitude, lifetime_margin_gross, lifetime_margin_net, lifetime_orders, lifetime_orders_regular, lifetime_orders_with_returns, lifetime_quantity, lifetime_quantity_ordered, lifetime_quantity_returned, lifetime_revenue_gross, lifetime_revenue_net, longitude, mobile_phone, order_dates, phone, primary_persona_id, region_cd, return_rate_percent, salutation, subscriber_id, verified_mobile_phone, zipcode
  g_order_items: creation_tm, customer_id, data_source_system, external_order_id, is_return, item_description, item_id, item_type, line_item_id, line_item_number, margin_gross, margin_net, order_date, order_datetime, order_id, order_month, order_sys_cd, order_year, original_date, persona_id, product_quantity, product_sku, product_total_list_price_gross, product_unit_discount_value, product_unit_list_price_gross, product_unit_sales_price_gross, revenue_gross, revenue_net, string_attributes, voucher_source
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  g_products: avg_order_price, avg_quantity_per_order, brand, color, current_discount_price, current_price, days_since_last_order, first_order_date, group_id, is_active, is_active_last_30_days, is_active_last_365_days, is_active_last_90_days, last_order_date, link, margin_rate, max_order_price, medium_category_id, medium_category_label, min_order_price, product_id, return_rate, sku, stock, sub_category_id, sub_category_label, supplier_id, title, top_category_id, top_category_label, total_margin_gross, total_margin_net, total_orders_count, total_quantity_ordered, total_quantity_returned, total_revenue_gross, total_revenue_net, unique_customers_count
  silver_google_events_mock: customer_id, device_category, event_name, event_timestamp, product_sku, session_id, user_pseudo_id
  supplier_purchase_orders: actual_delivery_date, currency, expected_delivery_date, num_items, order_date, purchase_order_id, status, supplier_id, total_amount

