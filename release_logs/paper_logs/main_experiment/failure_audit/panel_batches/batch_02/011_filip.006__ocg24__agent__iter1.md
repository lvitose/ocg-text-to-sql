# FAILURE filip.006__ocg24__agent__iter1

TIER: OCG-24   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 1   QUESTION ID: filip.006   DIFFICULTY: very_hard

QUESTION:
Group customers into acquisition cohorts by the calendar month of their very first ever order, restricting to customers whose first ever order was placed in 2024. For each such monthly cohort, return — in this exact column order — (a) the cohort size, defined as the number of distinct new customers acquired in that month; (b) the implied per-customer customer acquisition cost in Swiss francs, computed as the total ad spend in that calendar month (counting only daily spend records already booked in Swiss francs, not converted from other currencies) divided by the cohort size; (c) the cumulative gross margin those customers generated through the end of 2025 from non-cancelled orders, summed across the entire cohort; and (d) the payback ratio, computed on a per-customer basis as the cumulative gross margin divided by the cohort size (per-customer lifetime margin) and then divided by the per-customer acquisition cost. Express the cohort month as the first day of that month (e.g., the January 2024 cohort appears as 2024-01-01). Round CAC, margin, and ratio to 2 decimal places, and order chronologically ascending by cohort month.

GOLD SQL:
WITH cohort_size AS (
  SELECT CAST(DATE_TRUNC('month', first_order_date) AS DATE) AS cohort_month,
         COUNT(DISTINCT customer_id) AS new_customers
  FROM g_customer_analytics
  WHERE first_order_date BETWEEN DATE '2024-01-01' AND DATE '2024-12-31'
  GROUP BY 1
),
cohort_margin AS (
  SELECT CAST(DATE_TRUNC('month', ga.first_order_date) AS DATE) AS cohort_month,
         SUM(o.total_margin_gross) AS cum_margin
  FROM g_customer_analytics ga
  JOIN g_orders o ON o.customer_id = ga.customer_id
  WHERE ga.first_order_date BETWEEN DATE '2024-01-01' AND DATE '2024-12-31'
    AND o.is_cancelled = FALSE
    AND o.order_date <= DATE '2025-12-31'
  GROUP BY 1
),
cohort_spend AS (
  SELECT CAST(DATE_TRUNC('month', spend_date) AS DATE) AS cohort_month,
         SUM(spend_amount) AS total_spend_chf
  FROM campaign_daily_spend
  WHERE spend_date BETWEEN DATE '2024-01-01' AND DATE '2024-12-31'
    AND spend_currency = 'CHF'
  GROUP BY 1
)
SELECT cs.cohort_month,
       csize.new_customers,
       ROUND(cs.total_spend_chf / NULLIF(csize.new_customers, 0), 2) AS cac_chf,
       ROUND(cm.cum_margin, 2) AS cum_margin_thru_2025_chf,
       ROUND(cm.cum_margin / NULLIF(cs.total_spend_chf, 0), 2) AS payback_ratio
FROM cohort_size csize
JOIN cohort_margin cm ON cm.cohort_month = csize.cohort_month
JOIN cohort_spend cs ON cs.cohort_month = csize.cohort_month
ORDER BY cs.cohort_month

SYSTEM SQL:
WITH first_orders_2024 AS (
    -- Identify the first non-cancelled order date for each customer
    -- and filter for those whose first order was in 2024.
    SELECT
        customer_id,
        MIN(order_date) AS first_order_date
    FROM
        g_orders
    WHERE
        is_cancelled = FALSE
    GROUP BY
        customer_id
    HAVING
        EXTRACT(YEAR FROM MIN(order_date)) = 2024
),
cohort_data AS (
    -- Calculate the size of each monthly acquisition cohort.
    SELECT
        strftime('%Y-%m-01', first_order_date) AS cohort_month,
        COUNT(DISTINCT customer_id) AS cohort_size
    FROM
        first_orders_2024
    GROUP BY
        1
),
monthly_ad_spend AS (
    -- Calculate the total ad spend in CHF for each month in 2024.
    SELECT
        strftime('%Y-%m-01', spend_date) AS ad_month,
        SUM(spend_amount) AS total_ad_spend_chf
    FROM
        campaign_daily_spend
    WHERE
        spend_currency = 'CHF'
        AND EXTRACT(YEAR FROM spend_date) = 2024
    GROUP BY
        1
),
cohort_cumulative_margins AS (
    -- Calculate the cumulative gross margin for each cohort.
    -- This sums products_margin_gross from non-cancelled orders placed by customers
    -- in that cohort, up to the end of 2025.
    SELECT
        strftime('%Y-%m-01', fo.first_order_date) AS cohort_month,
        SUM(go.products_margin_gross) AS cumulative_gross_margin
    FROM
        first_orders_2024 AS fo
    JOIN
        g_orders AS go
        ON fo.customer_id = go.customer_id
    WHERE
        go.is_cancelled = FALSE
        AND go.order_date <= '2025-12-31'
    GROUP BY
        1
)
SELECT
    cd.cohort_month,
    cd.cohort_size,
    ROUND(mas.total_ad_spend_chf / NULLIF(cd.cohort_size, 0), 2) AS per_customer_cac,
    ROUND(ccm.cumulative_gross_margin, 2) AS cumulative_gross_margin,
    ROUND(ccm.cumulative_gross_margin / NULLIF(mas.total_ad_spend_chf, 0), 2) AS payback_ratio
FROM
    cohort_data AS cd
LEFT JOIN
    monthly_ad_spend AS mas
    ON cd.cohort_month = mas.ad_month
LEFT JOIN
    cohort_cumulative_margins AS ccm
    ON cd.cohort_month = ccm.cohort_month
ORDER BY
    cd.cohort_month ASC;

COMPARATOR VERDICT: Ordered mismatch: expected 11 rows, got 12 (1/11 positional matches)

GOLD RESULT (first rows):
columns: ['cohort_month', 'new_customers', 'cac_chf', 'cum_margin_thru_2025_chf', 'payback_ratio']
['2024-01-01', '88', '82.66', '308623.16', '42.43']
['2024-02-01', '59', '567.14', '149734.74', '4.47']
['2024-03-01', '46', '126.29', '107074.98', '18.43']
['2024-04-01', '32', '74.91', '50266.16', '20.97']
['2024-05-01', '43', '289.37', '42676.76', '3.43']
... (11 rows in total)

SYSTEM RESULT (first rows):
columns: ['cohort_month', 'cohort_size', 'per_customer_cac', 'cumulative_gross_margin', 'payback_ratio']
['2024-01-01', '84', '86.59', '291917.23', '40.13']
['2024-02-01', '57', '587.04', '163723.15', '4.89']
['2024-03-01', '47', '123.6', '105359.63', '18.14']
['2024-04-01', '32', '74.91', '50616.08', '21.12']
['2024-05-01', '41', '303.49', '49319.36', '3.96']
... (12 rows in total)

TOOL CALLS MADE BY THE AGENT (4):
- suggest_query_plan({"question": "Group customers into acquisition cohorts by the calendar month of their very first ever order, restricting to customers whose first ever order was placed in 2024. For each such monthly cohort, return \u2014 in this exact column order \u2014 (a) the cohort size, defined as the number of distinct new customers acquired in that month; (b) the implied per-customer customer acquisition cost in Swiss francs, computed as the total ad spend in that calendar month (counting only daily spend records already booked in Swiss francs, not converted from other currencies) divided by the cohort size; (c) the cumulative gross margin those customers generated through the end of 2025 from non-cancelled orders, summed across the entire cohort; and (d) the payback ratio, computed on a per-customer basis as the cumulative gross margin divided by the cohort size (per-customer lifetime margin) and then divided by the per-customer acquisition cost. Express the cohort month as the first day of that month (e.g., the January 2024 cohort appears as 2024-01-01). Round CAC, margin, and ratio to 2 decimal places, and order chronologically ascending by cohort month."})
- get_column_details({"column_name": "products_margin_gross", "table_name": "g_orders"})
- get_column_details({"column_name": "total_margin_gross", "table_name": "g_orders"})
- validate_sql({"sql": "\nWITH first_orders_2024 AS (\n    SELECT\n        customer_id,\n        MIN(order_date) AS first_order_date\n    FROM\n        g_orders\n    WHERE\n        is_cancelled = FALSE\n    GROUP BY\n        customer_id\n    HAVING\n        EXTRACT(YEAR FROM MIN(order_date)) = 2024\n),\ncohort_data AS (\n    SELECT\n        strftime('%Y-%m-01', first_order_date) AS cohort_month,\n        COUNT(DISTINCT customer_id) AS cohort_size\n    FROM\n        first_orders_2024\n    GROUP BY\n        1\n),\nmonthly_ad_spend AS (\n    SELECT\n        strftime('%Y-%m-01', spend_date) AS ad_month,\n        SUM(spend_amount) AS total_ad_spend_chf\n    FROM\n        campaign_daily_spend\n    WHERE\n        spend_currency = 'CHF'\n        AND EXTRACT(YEAR FROM spend_date) = 2024\n    GROUP BY\n        1\n),\ncohort_cumulative_margins AS (\n    SELECT\n        strftime('%Y-%m-01', fo.first_order_date) AS cohort_month,\n        SUM(go.products_margin_gross) AS cumulative_gross_margin\n    FROM\n        first_orders_2024 AS fo\n    JOIN\n        g_orders AS go\n        ON fo.customer_id = go.customer_id\n    WHERE\n        go.is_cancelled = FALSE\n        AND go.order_date <= '2025-12-31'\n    GROUP BY\n        1\n)\nSELECT\n    cd.cohort_month,\n    cd.cohort_size,\n    ROUND(mas.total_ad_spend_chf / NULLIF(cd.cohort_size, 0), 2) AS per_customer_cac,\n    ROUND(ccm.cumulative_gross_margin, 2) AS cumulative_gross_margin,\n    ROUND(\n        (ccm.cumulative_gross_margin / NULLIF(cd.cohort_size, 0)) / NULLIF(mas.total_ad_spend_chf / NULLIF(cd.cohort_size, 0), 0), 2\n    ) AS payback_ratio\nFROM\n    cohort_data AS cd\nLEFT JOIN\n    monthly_ad_spend AS mas\n    ON cd.cohort_month = mas.ad_month\nLEFT JOIN\n    cohort_cumulative_margins AS ccm\n    ON cd.cohort_month = ccm.cohort_month\nORDER BY\n    cd.cohort_month ASC;\n"})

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

=== Relevant Metrics (searched 4 concepts: ['customer acquisition cohort count 2024', 'customer acquisition cost Swiss francs', 'cumulative gross margin non-cancelled orders 2025', 'customer payback ratio']) ===
  0.655  [METRIC] customer_acquisition_cost = SUM(campaign_daily_spend.spend_amount) / NULLIF(COUNT(DISTINCT CASE WHEN g_orders.nth_order = 1 THEN campaign_attributions.customer_id END), 0)
         Customer Acquisition Cost (CAC) — the average cost to acquire one new customer via marketing. Comput
         filter: Match spend window to first-order window; consider only attributed orders (campaign_attributions.order_id IS NOT NULL)
         note: Only count NEW customers (nth_order = 1). For cohort-specific CAC, group by first_order_date month.
         uses: campaign_daily_spend.spend_amount, campaign_attributions.customer_id, g_orders.nth_order

=== Relevant Columns ===
  0.524  g_customer_analytics.lifetime_margin_gross (FLOAT64) — Cumulative gross profit margin from all orders
         values: 83.98, 401.87

=== Value Matches ===
  "restriction" → data_subject_requests.request_type — Type of request: 'access' (GDPR Art. 15 — send my data), 'er
  "completed" → marketing_campaigns.status — Current campaign state: 'draft', 'active', 'paused', 'comple
  "completed" → data_subject_requests.status — Current processing state: 'received', 'verified' (identity c
  "OTHER" → g_orders.cancel_reason — Reason for cancellation from the source system, such as 'CUS
  "express" → g_order_properties.shipping_method — Shipping method selected for the order: 'standard' (3-5 days
  "express" → shipments.shipping_method — Shipping speed selected for this shipment: 'standard' (3-5 b
  "order" → gl_entries.source_document_type — Type of source document that triggered this entry: 'order' (
  "new_customers" → marketing_campaigns.target_audience — Intended audience segment: 'new_customers', 'lapsed' (inacti

=== Exact Column Names (hit columns + PK/FK) ===
  campaign_attributions: attribution_id, attribution_type, attribution_weight, campaign_id, customer_id, order_id, session_id, touchpoint_date, touchpoint_position, utm_campaign, utm_medium, utm_source
  campaign_daily_spend: campaign_id, clicks, impressions, platform, reported_conversions, spend_amount, spend_currency, spend_date
  g_customer_analytics: account_creation, address, avg_days_between_orders, avg_order_margin_gross, avg_order_margin_net, avg_order_size, avg_order_size_before_returns, avg_order_value_gross, avg_order_value_net, city, countryiso, customer_card, customer_id, customer_lifetime_days, customer_source, date_of_birth, days_since_last_order, email, emails, first_order_date, firstname, gender, is_active, is_repeat_customer, language, last_order_date, lastname, latitude, lifetime_margin_gross, lifetime_margin_net, lifetime_orders, lifetime_orders_regular, lifetime_orders_with_returns, lifetime_quantity, lifetime_quantity_ordered, lifetime_quantity_returned, lifetime_revenue_gross, lifetime_revenue_net, longitude, mobile_phone, order_dates, phone, primary_persona_id, region_cd, return_rate_percent, salutation, subscriber_id, verified_mobile_phone, zipcode
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net

