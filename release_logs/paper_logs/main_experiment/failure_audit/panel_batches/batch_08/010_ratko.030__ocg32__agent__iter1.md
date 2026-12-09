# FAILURE ratko.030__ocg32__agent__iter1

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 1   QUESTION ID: ratko.030   DIFFICULTY: very_hard

QUESTION:
Among customers whose first-ever order was placed in 2025 and was not cancelled, and who are listed in the loyalty_members table regardless of their current status (i.e., 'active', 'inactive', and 'suspended' all count as enrolled), compare those whose first order had at least one marketing attribution touchpoint against those whose first order had no attribution. For each of the two cohorts, return the cohort label as a string ('attributed' or 'non_attributed'), the number of customers, the average net revenue from that customer's non-cancelled orders whose order_date falls in the inclusive 366-day window from the first-order date through and including the day exactly 365 calendar days later (rounded to 2 decimals), and the total net revenue across the cohort over that same window (rounded to 2 decimals). Order rows alphabetically ascending by cohort label.

GOLD SQL:
WITH first_2025 AS (
    SELECT o.order_id, o.customer_id, o.order_date
    FROM g_orders o
    WHERE o.is_cancelled = FALSE
      AND o.nth_order = 1
      AND EXTRACT(YEAR FROM o.order_date) = 2025
      AND o.customer_id IS NOT NULL
),
loyal AS (
    SELECT DISTINCT customer_id
    FROM loyalty_members
    WHERE customer_id IS NOT NULL
),
attributed AS (
    SELECT DISTINCT order_id
    FROM campaign_attributions
    WHERE order_id IS NOT NULL
),
classified AS (
    SELECT f.customer_id,
           f.order_date AS first_dt,
           CASE WHEN a.order_id IS NOT NULL THEN 'attributed'
                ELSE 'non_attributed' END AS cohort
    FROM first_2025 f
    JOIN loyal l USING (customer_id)
    LEFT JOIN attributed a USING (order_id)
),
spend AS (
    SELECT c.cohort,
           c.customer_id,
           SUM(o.total_amount_net) AS net_12m_revenue
    FROM classified c
    JOIN g_orders o
      ON o.customer_id = c.customer_id
     AND o.order_date >= c.first_dt
     AND o.order_date <= c.first_dt + INTERVAL '365 days'
     AND o.is_cancelled = FALSE
    GROUP BY c.cohort, c.customer_id
)
SELECT cohort,
       COUNT(*) AS n_customers,
       ROUND(AVG(net_12m_revenue)::DOUBLE, 2) AS avg_12m_net_revenue,
       ROUND(SUM(net_12m_revenue)::DOUBLE, 2) AS total_12m_net_revenue
FROM spend
GROUP BY cohort
ORDER BY cohort

SYSTEM SQL:
WITH initial_customers AS (
    SELECT
        lm.customer_id,
        CAST(gca.first_order_date AS DATE) AS first_order_date,
        go.order_id AS first_order_id
    FROM
        loyalty_members AS lm
    INNER JOIN
        g_customer_analytics AS gca
        ON lm.customer_id = gca.customer_id
    INNER JOIN
        g_orders AS go
        ON lm.customer_id = go.customer_id
        AND CAST(gca.first_order_date AS DATE) = CAST(go.order_date AS DATE)
    WHERE
        EXTRACT(YEAR FROM CAST(gca.first_order_date AS DATE)) = 2025
        AND go.is_cancelled = FALSE
),
cohort_assignment AS (
    SELECT
        ic.customer_id,
        ic.first_order_date,
        ic.first_order_id,
        CASE
            WHEN ca_attr.attribution_id IS NOT NULL THEN 'attributed'
            ELSE 'non_attributed'
        END AS cohort_label
    FROM
        initial_customers AS ic
    LEFT JOIN
        campaign_attributions AS ca_attr
        ON ic.first_order_id = ca_attr.order_id
),
customer_366_day_revenue AS (
    SELECT
        cac.customer_id,
        cac.cohort_label,
        SUM(go.total_amount_net) AS customer_total_net_revenue_window
    FROM
        cohort_assignment AS cac
    INNER JOIN
        g_orders AS go
        ON cac.customer_id = go.customer_id
    WHERE
        go.is_cancelled = FALSE
        AND CAST(go.order_date AS DATE) >= cac.first_order_date
        AND CAST(go.order_date AS DATE) <= cac.first_order_date + INTERVAL '365 day'
    GROUP BY
        cac.customer_id,
        cac.cohort_label
)
SELECT
    cdr.cohort_label,
    COUNT(DISTINCT cdr.customer_id) AS number_of_customers,
    ROUND(AVG(cdr.customer_total_net_revenue_window), 2) AS average_net_revenue,
    ROUND(SUM(cdr.customer_total_net_revenue_window), 2) AS total_net_revenue
FROM
    customer_366_day_revenue AS cdr
GROUP BY
    cdr.cohort_label
ORDER BY
    cdr.cohort_label ASC;

COMPARATOR VERDICT: Ordered mismatch: 1/2 positional matches

GOLD RESULT (first rows):
columns: ['cohort', 'n_customers', 'avg_12m_net_revenue', 'total_12m_net_revenue']
['attributed', '39', '599.14', '23366.4']
['non_attributed', '61', '814.18', '49665.12']

SYSTEM RESULT (first rows):
columns: ['cohort_label', 'number_of_customers', 'average_net_revenue', 'total_net_revenue']
['attributed', '39', '974.57', '38008.14']
['non_attributed', '61', '814.18', '49665.12']

TOOL CALLS MADE BY THE AGENT (12):
- get_table_columns({"only_keys": true, "table_name": "g_customer_analytics"})
- get_table_columns({"only_keys": true, "table_name": "g_orders"})
- get_table_columns({"only_keys": true, "table_name": "loyalty_members"})
- get_table_columns({"only_keys": true, "table_name": "campaign_attributions"})
- find_join_path({"table_a": "loyalty_members", "table_b": "g_customer_analytics"})
- find_join_path({"table_a": "g_customer_analytics", "table_b": "g_orders"})
- find_join_path({"table_a": "g_orders", "table_b": "campaign_attributions"})
- get_column_details({"table_name": "g_customer_analytics", "column_name": "first_order_date"})
- get_column_details({"table_name": "g_orders", "column_name": "order_date"})
- get_column_details({"table_name": "g_orders", "column_name": "total_amount_net"})
- validate_sql({"sql": "\nWITH initial_customers AS (\n    SELECT\n        lm.customer_id,\n        CAST(gca.first_order_date AS DATE) AS first_order_date,\n        go.order_id AS first_order_id\n    FROM\n        loyalty_members AS lm\n    INNER JOIN\n        g_customer_analytics AS gca\n        ON lm.customer_id = gca.customer_id\n    INNER JOIN\n        g_orders AS go\n        ON lm.customer_id = go.customer_id\n        AND CAST(gca.first_order_date AS DATE) = CAST(go.order_date AS DATE)\n    WHERE\n        EXTRACT(YEAR FROM CAST(gca.first_order_date AS DATE)) = 2025\n        AND go.is_cancelled = FALSE\n),\ncohort_assignment AS (\n    SELECT\n        ic.customer_id,\n        ic.first_order_date,\n        ic.first_order_id,\n        CASE\n            WHEN ca.attribution_id IS NOT NULL THEN 'attributed'\n            ELSE 'non_attributed'\n        END AS cohort_label\n    FROM\n        initial_customers AS ic\n    LEFT JOIN\n        campaign_attributions AS ca\n        ON ic.first_order_id = ca.order_id\n),\ncustomer_366_day_revenue AS (\n    SELECT\n        ca.customer_id,\n        ca.cohort_label,\n        SUM(go.total_amount_net) AS customer_total_net_revenue_window\n    FROM\n        cohort_assignment AS ca\n    INNER JOIN\n        g_orders AS go\n        ON ca.customer_id = go.customer_id\n    WHERE\n        go.is_cancelled = FALSE\n        AND CAST(go.order_date AS DATE) >= ca.first_order_date\n        AND CAST(go.order_date AS DATE) <= ca.first_order_date + INTERVAL '365 day'\n    GROUP BY\n        ca.customer_id,\n        ca.cohort_label\n)\nSELECT\n    cd.cohort_label,\n    COUNT(DISTINCT cd.customer_id) AS number_of_customers,\n    ROUND(AVG(cd.customer_total_net_revenue_window), 2) AS average_net_revenue,\n    ROUND(SUM(cd.customer_total_net_revenue_window), 2) AS total_net_revenue\nFROM\n    customer_366_day_revenue AS cd\nGROUP BY\n    cd.cohort_label\nORDER BY\n    cd.cohort_label ASC;\n"})
- validate_sql({"sql": "\nWITH initial_customers AS (\n    SELECT\n        lm.customer_id,\n        CAST(gca.first_order_date AS DATE) AS first_order_date,\n        go.order_id AS first_order_id\n    FROM\n        loyalty_members AS lm\n    INNER JOIN\n        g_customer_analytics AS gca\n        ON lm.customer_id = gca.customer_id\n    INNER JOIN\n        g_orders AS go\n        ON lm.customer_id = go.customer_id\n        AND CAST(gca.first_order_date AS DATE) = CAST(go.order_date AS DATE)\n    WHERE\n        EXTRACT(YEAR FROM CAST(gca.first_order_date AS DATE)) = 2025\n        AND go.is_cancelled = FALSE\n),\ncohort_assignment AS (\n    SELECT\n        ic.customer_id,\n        ic.first_order_date,\n        ic.first_order_id,\n        CASE\n            WHEN ca_attr.attribution_id IS NOT NULL THEN 'attributed'\n            ELSE 'non_attributed'\n        END AS cohort_label\n    FROM\n        initial_customers AS ic\n    LEFT JOIN\n        campaign_attributions AS ca_attr\n        ON ic.first_order_id = ca_attr.order_id\n),\ncustomer_366_day_revenue AS (\n    SELECT\n        cac.customer_id,\n        cac.cohort_label,\n        SUM(go.total_amount_net) AS customer_total_net_revenue_window\n    FROM\n        cohort_assignment AS cac\n    INNER JOIN\n        g_orders AS go\n        ON cac.customer_id = go.customer_id\n    WHERE\n        go.is_cancelled = FALSE\n        AND CAST(go.order_date AS DATE) >= cac.first_order_date\n        AND CAST(go.order_date AS DATE) <= cac.first_order_date + INTERVAL '365 day'\n    GROUP BY\n        cac.customer_id,\n        cac.cohort_label\n)\nSELECT\n    cdr.cohort_label,\n    COUNT(DISTINCT cdr.customer_id) AS number_of_customers,\n    ROUND(AVG(cdr.customer_total_net_revenue_window), 2) AS average_net_revenue,\n    ROUND(SUM(cdr.customer_total_net_revenue_window), 2) AS total_net_revenue\nFROM\n    customer_366_day_revenue AS cdr\nGROUP BY\n    cdr.cohort_label\nORDER BY\n    cdr.cohort_label ASC;\n"})

GOLD COLUMNS NOT PRESENT IN THE SEED (computed): ['campaign_attributions.order_id']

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
  0.999  loyalty_members.enrollment_date (STRING) — Date when the customer first enrolled in the loyalty program
         values: 2024-10-21, 2025-04-21
  0.989  loyalty_members.tier_upgrade_date (STRING) — Date of the most recent tier upgrade. NULL if the customer has never been upgrad
         values: 2025-06-01, 2025-11-19
  0.983  loyalty_members.last_activity_date (STRING) — Date of the most recent loyalty transaction (earn, redeem, or bonus)
         values: 2025-11-18, 2025-12-17
  0.965  loyalty_members.created_date (STRING) — Date when the membership record was created
         values: 2024-10-21, 2025-04-21
  0.9199999999999999  g_orders.cancel_reason (STRING) — Reason for cancellation from the source system, such as 'CUSTOMER', 'INVENTORY',
         values: FRAUD, INVENTORY
  0.856  loyalty_transactions.transaction_date (STRING) — Date when the transaction occurred
         values: 2024-12-03, 2025-12-12
  0.854  g_customer_analytics.first_order_date (STRING) — Date of the customer's earliest purchase
         values: 2024-01-09, 2024-01-06
  0.79  loyalty_transactions.created_date (STRING) — Date when the transaction record was created
         values: 2024-12-03, 2025-08-28

=== Value Matches ===
  "marketing" → employees.department — Organizational department: 'operations', 'customer_service',
  "cancelled" → supplier_purchase_orders.status — Current fulfillment status of the purchase order: 'delivered
  "cancelled" → crm_activities.status — Completion status: 'completed' (done), 'scheduled' (upcoming
  "active" → crm_contracts.status — Contract lifecycle status: 'draft' (not yet signed), 'active
  "active" → loyalty_members.status — Membership status: 'active' (enrolled and participating), 'i
  "CUSTOMER" → g_orders.cancel_reason — Reason for cancellation from the source system, such as 'CUS

=== Exact Column Names (hit columns + PK/FK) ===
  g_customer_analytics: account_creation, address, avg_days_between_orders, avg_order_margin_gross, avg_order_margin_net, avg_order_size, avg_order_size_before_returns, avg_order_value_gross, avg_order_value_net, city, countryiso, customer_card, customer_id, customer_lifetime_days, customer_source, date_of_birth, days_since_last_order, email, emails, first_order_date, firstname, gender, is_active, is_repeat_customer, language, last_order_date, lastname, latitude, lifetime_margin_gross, lifetime_margin_net, lifetime_orders, lifetime_orders_regular, lifetime_orders_with_returns, lifetime_quantity, lifetime_quantity_ordered, lifetime_quantity_returned, lifetime_revenue_gross, lifetime_revenue_net, longitude, mobile_phone, order_dates, phone, primary_persona_id, region_cd, return_rate_percent, salutation, subscriber_id, verified_mobile_phone, zipcode
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  loyalty_members: annual_spend_current_year, created_date, customer_id, enrollment_date, last_activity_date, last_modified_date, lifetime_points_earned, lifetime_points_redeemed, member_id, opt_in_email, opt_in_sms, points_balance, preferred_reward_type, referral_code, status, tier, tier_expiry_date, tier_upgrade_date
  loyalty_transactions: campaign_id, channel, created_date, customer_id, description, is_deleted, member_id, monetary_value, order_id, points_amount, points_balance_after, store_location, transaction_date, transaction_id, transaction_type

