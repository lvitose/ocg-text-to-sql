# FAILURE ratko.030__ocg32__agent__iter3

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 3   QUESTION ID: ratko.030   DIFFICULTY: very_hard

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
WITH LoyaltyCustomers AS (
    SELECT DISTINCT
        customer_id
    FROM
        loyalty_members
),
FirstOrders2025 AS (
    SELECT
        go.customer_id,
        go.order_id AS first_order_id,
        go.order_date AS first_order_date,
        ROW_NUMBER() OVER (PARTITION BY go.customer_id ORDER BY go.order_date ASC) as rn
    FROM
        g_orders AS go
    JOIN
        LoyaltyCustomers AS lc
        ON go.customer_id = lc.customer_id
    WHERE
        EXTRACT(YEAR FROM go.order_date) = 2025
        AND go.is_cancelled = FALSE
),
CustomerFirstOrderAttribution AS (
    SELECT
        fo.customer_id,
        fo.first_order_id,
        fo.first_order_date,
        CASE
            WHEN EXISTS (
                SELECT 1
                FROM campaign_attributions ca
                WHERE ca.order_id = fo.first_order_id
            ) THEN 'attributed'
            ELSE 'non_attributed'
        END AS cohort_label
    FROM
        FirstOrders2025 AS fo
    WHERE
        fo.rn = 1
),
CustomerRevenueWindow AS (
    SELECT
        cfoa.customer_id,
        cfoa.cohort_label,
        go.order_id,
        go.order_date,
        go.total_amount_net,
        cfoa.first_order_date,
        cfoa.first_order_date + INTERVAL '365 day' AS revenue_window_end
    FROM
        CustomerFirstOrderAttribution AS cfoa
    JOIN
        g_orders AS go
        ON cfoa.customer_id = go.customer_id
    WHERE
        go.is_cancelled = FALSE
        AND go.order_date BETWEEN cfoa.first_order_date AND (cfoa.first_order_date + INTERVAL '365 day')
),
CohortAggregates AS (
    SELECT
        crw.customer_id,
        crw.cohort_label,
        SUM(crw.total_amount_net) AS customer_total_net_revenue
    FROM
        CustomerRevenueWindow AS crw
    GROUP BY
        crw.customer_id,
        crw.cohort_label
)
SELECT
    caa.cohort_label,
    COUNT(DISTINCT caa.customer_id) AS number_of_customers,
    ROUND(AVG(caa.customer_total_net_revenue), 2) AS average_net_revenue,
    ROUND(SUM(caa.customer_total_net_revenue), 2) AS total_net_revenue
FROM
    CohortAggregates AS caa
GROUP BY
    caa.cohort_label
ORDER BY
    caa.cohort_label ASC;

COMPARATOR VERDICT: Ordered mismatch: 0/2 positional matches

GOLD RESULT (first rows):
columns: ['cohort', 'n_customers', 'avg_12m_net_revenue', 'total_12m_net_revenue']
['attributed', '39', '599.14', '23366.4']
['non_attributed', '61', '814.18', '49665.12']

SYSTEM RESULT (first rows):
columns: ['cohort_label', 'number_of_customers', 'average_net_revenue', 'total_net_revenue']
['attributed', '98', '2219.57', '217517.93']
['non_attributed', '157', '2622.42', '411720.41']

TOOL CALLS MADE BY THE AGENT (6):
- find_join_path({"table_b": "g_orders", "table_a": "loyalty_members"})
- find_join_path({"table_b": "campaign_attributions", "table_a": "g_orders"})
- get_table_columns({"only_keys": false, "like": "%order_date%|%is_cancelled%|%total_amount_net%|%customer_id%|%order_id%|%nth_order%", "table_name": "g_orders"})
- get_table_columns({"only_keys": false, "like": "%customer_id%|%status%", "table_name": "loyalty_members"})
- get_table_columns({"only_keys": false, "like": "%order_id%|%attribution_id%", "table_name": "campaign_attributions"})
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

=== Relevant Metrics (searched 5 concepts: ['customer first order 2025', 'order cancellation status', 'loyalty member status', 'marketing attribution touchpoint', 'customer net revenue 366-day']) ===
  0.985  [METRIC] loyalty_redemption_ratio = SUM(loyalty_members.lifetime_points_redeemed) / NULLIF(SUM(loyalty_members.lifetime_points_earned), 0)
         Ratio of total lifetime loyalty points redeemed to total lifetime loyalty points earned across the m
         filter: No global filter; for tier-level or status-level breakdowns, GROUP BY loyalty_members.tier or filter loyalty_members.status = 'active' as needed
         note: Computed as a sum-over-sum (not an average of per-member ratios) to weight by member point volume. For per-tier comparis
         uses: loyalty_members.lifetime_points_redeemed, loyalty_members.lifetime_points_earned
  0.542  [METRIC] order_count = COUNT(DISTINCT g_orders.order_id)
         Total number of orders placed by customers. Each order is counted once regardless of how many items 
         filter: Exclude cancelled orders: WHERE g_orders.is_cancelled = FALSE
         note: Always use COUNT(DISTINCT order_id) rather than COUNT(*) when joining with other tables to avoid double-counting from on
         uses: g_orders.order_id, g_orders.is_cancelled

=== Relevant Columns ===
  1.0  supplier_purchase_orders.status (STRING) — Current fulfillment status of the purchase order: 'delivered', 'partially_delive
         values: delivered, partially_delivered
  1.0  g_orders.cancel_reason (STRING) — Reason for cancellation from the source system, such as 'CUSTOMER', 'INVENTORY',
         values: FRAUD, INVENTORY
  1.0  loyalty_members.status (STRING) — Membership status: 'active' (enrolled and participating), 'inactive' (no activit
         values: active, inactive
  0.998  g_customer_analytics.first_order_date (STRING) — Date of the customer's earliest purchase
         values: 2024-01-09, 2024-01-06
  0.996  loyalty_members.tier_expiry_date (STRING) — Date when the current tier status expires and will be re-evaluated based on rece
         values: 2026-12-31
  0.994  campaign_attributions.touchpoint_position (INT64) — Position of this touchpoint in the customer journey: 1 for the first interaction
         values: 1, 2
  0.991  campaign_attributions.touchpoint_date (STRING) — Date of the touchpoint interaction
         values: 2025-06-14, 2025-04-02
  0.987  campaign_attributions.attribution_weight (FLOAT64) — Fractional weight assigned to this touchpoint under the chosen attribution model
         values: 1, 0
  0.983  campaign_attributions.order_id (STRING FK→g_orders.order_id) — Identifier of the order this touchpoint contributed to. NULL for pre-purchase to
  0.982  loyalty_members.member_id (STRING PK) — Unique identifier for the loyalty membership, formatted as LM-NNNNNN
  0.979  loyalty_members.customer_id (STRING FK→g_customer_analytics.customer_id) — Identifier of the customer who holds this membership
  0.978  campaign_attributions.session_id (STRING FK→silver_google_events_mock.session_id) — Identifier of the web session where the touchpoint occurred
  0.963  g_customer_analytics.last_order_date (STRING) — Date of the customer's most recent purchase
         values: 2026-01-23, 2026-02-07
  0.952  loyalty_members.referral_code (STRING) — Unique referral code assigned to this member for refer-a-friend promotions
         values: REF-4C7D2ADF, REF-3F6E0CC1
  0.951  loyalty_transactions.member_id (STRING FK→loyalty_members.member_id) — Identifier of the loyalty membership this transaction belongs to
  0.936  campaign_attributions.attribution_type (STRING) — Attribution model used to assign weight: 'first_touch', 'last_touch', 'linear' (
         values: first_touch, time_decay
  0.933  campaign_attributions.customer_id (STRING FK→g_customer_analytics.customer_id) — Unified customer identifier if the session was logged in. NULL for anonymous tou
  0.925  g_products.first_order_date (STRING) — Date of the earliest order that included this product
         values: 2024-01-09, 2024-01-14
  0.907  loyalty_members.enrollment_date (STRING) — Date when the customer first enrolled in the loyalty program
         values: 2024-10-21, 2025-04-21
  0.833  g_orders.is_cancelled (BOOLEAN) — TRUE if the order was cancelled. FALSE for accounts without cancellation trackin
         values: False, True
  0.826  g_orders.nth_order (INT64) — Sequential order number for this customer across all their orders, including can
         values: 1, 2
  0.778  supplier_purchase_orders.order_date (STRING) — Date when the purchase order was submitted to the supplier
         values: 2025-08-10, 2025-10-28
  0.633  g_customer_analytics.customer_lifetime_days (INT64) — Number of days between the customer's first and last order. 0 if the customer ha
         values: 0, 740
  0.567  supplier_purchase_orders.expected_delivery_date (STRING) — Estimated delivery date based on the supplier's lead time and the order date
         values: 2024-10-14, 2025-10-29

=== Value Matches ===
  "marketing" → employees.department — Organizational department: 'operations', 'customer_service',
  "cancelled" → supplier_purchase_orders.status — Current fulfillment status of the purchase order: 'delivered
  "cancelled" → crm_activities.status — Completion status: 'completed' (done), 'scheduled' (upcoming
  "active" → crm_contracts.status — Contract lifecycle status: 'draft' (not yet signed), 'active
  "active" → loyalty_members.status — Membership status: 'active' (enrolled and participating), 'i
  "CUSTOMER" → g_orders.cancel_reason — Reason for cancellation from the source system, such as 'CUS

=== Exact Column Names (hit columns + PK/FK) ===
  campaign_attributions: attribution_id, attribution_type, attribution_weight, campaign_id, customer_id, order_id, session_id, touchpoint_date, touchpoint_position, utm_campaign, utm_medium, utm_source
  g_customer_analytics: account_creation, address, avg_days_between_orders, avg_order_margin_gross, avg_order_margin_net, avg_order_size, avg_order_size_before_returns, avg_order_value_gross, avg_order_value_net, city, countryiso, customer_card, customer_id, customer_lifetime_days, customer_source, date_of_birth, days_since_last_order, email, emails, first_order_date, firstname, gender, is_active, is_repeat_customer, language, last_order_date, lastname, latitude, lifetime_margin_gross, lifetime_margin_net, lifetime_orders, lifetime_orders_regular, lifetime_orders_with_returns, lifetime_quantity, lifetime_quantity_ordered, lifetime_quantity_returned, lifetime_revenue_gross, lifetime_revenue_net, longitude, mobile_phone, order_dates, phone, primary_persona_id, region_cd, return_rate_percent, salutation, subscriber_id, verified_mobile_phone, zipcode
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  g_products: avg_order_price, avg_quantity_per_order, brand, color, current_discount_price, current_price, days_since_last_order, first_order_date, group_id, is_active, is_active_last_30_days, is_active_last_365_days, is_active_last_90_days, last_order_date, link, margin_rate, max_order_price, medium_category_id, medium_category_label, min_order_price, product_id, return_rate, sku, stock, sub_category_id, sub_category_label, supplier_id, title, top_category_id, top_category_label, total_margin_gross, total_margin_net, total_orders_count, total_quantity_ordered, total_quantity_returned, total_revenue_gross, total_revenue_net, unique_customers_count
  loyalty_members: annual_spend_current_year, created_date, customer_id, enrollment_date, last_activity_date, last_modified_date, lifetime_points_earned, lifetime_points_redeemed, member_id, opt_in_email, opt_in_sms, points_balance, preferred_reward_type, referral_code, status, tier, tier_expiry_date, tier_upgrade_date
  loyalty_transactions: campaign_id, channel, created_date, customer_id, description, is_deleted, member_id, monetary_value, order_id, points_amount, points_balance_after, store_location, transaction_date, transaction_id, transaction_type
  supplier_purchase_orders: actual_delivery_date, currency, expected_delivery_date, num_items, order_date, purchase_order_id, status, supplier_id, total_amount

