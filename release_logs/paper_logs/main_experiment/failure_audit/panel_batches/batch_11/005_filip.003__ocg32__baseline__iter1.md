# FAILURE filip.003__ocg32__baseline__iter1

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: filip.003   DIFFICULTY: very_hard

QUESTION:
Identify the top 10 platinum-tier loyalty members by a composite 2025 score defined as (their total net revenue from non-cancelled, non- returned orders in 2025) plus 0.5 times (the total monetary value of points they redeemed during 2025). Return the member identifier, the 2025 order revenue rounded to 2 decimals, the 2025 redeem value rounded to 2 decimals, the composite score rounded to 2 decimals, and the number of distinct top-level product categories that appeared in their 2025 orders. Order from highest composite score to lowest.

GOLD SQL:
WITH order_rev_2025 AS (
    SELECT o.customer_id,
           SUM(oi.revenue_net) AS order_revenue,
           COUNT(DISTINCT p.top_category_label) AS distinct_categories
    FROM g_order_items oi
    JOIN g_orders   o ON oi.order_id    = o.order_id
    JOIN g_products p ON oi.product_sku = p.sku
    WHERE o.is_cancelled = FALSE AND oi.is_return = FALSE
      AND EXTRACT(YEAR FROM o.order_date) = 2025
    GROUP BY o.customer_id
),
redeem_2025 AS (
    SELECT customer_id, SUM(monetary_value) AS redeem_value
    FROM loyalty_transactions
    WHERE transaction_type = 'redeem'
      AND EXTRACT(YEAR FROM transaction_date) = 2025
    GROUP BY customer_id
)
SELECT lm.member_id,
       ROUND(COALESCE(orev.order_revenue, 0)::DOUBLE, 2) AS order_revenue_2025,
       ROUND(COALESCE(rv.redeem_value,    0)::DOUBLE, 2) AS redeem_value_2025,
       ROUND((COALESCE(orev.order_revenue, 0)
              + 0.5 * COALESCE(rv.redeem_value, 0))::DOUBLE, 2) AS composite_score,
       COALESCE(orev.distinct_categories, 0) AS n_distinct_categories
FROM loyalty_members lm
LEFT JOIN order_rev_2025 orev ON orev.customer_id = lm.customer_id
LEFT JOIN redeem_2025    rv   ON rv.customer_id   = lm.customer_id
WHERE lm.tier = 'platinum'
ORDER BY composite_score DESC
LIMIT 10

SYSTEM SQL:
WITH platinum_members AS (
    -- Step 1: Identify all platinum-tier loyalty members
    SELECT
        customer_id,
        member_id
    FROM loyalty_members
    WHERE tier = 'platinum'
),
member_2025_revenue AS (
    -- Step 2: Calculate total net revenue from non-cancelled, non-returned orders in 2025
    -- "Non-returned orders" is interpreted as orders where has_return = FALSE.
    -- "Total net revenue" refers to the entire order's net value (products, shipping, vouchers),
    -- for orders that had no returns and were not cancelled.
    SELECT
        pm.customer_id,
        pm.member_id,
        SUM(go.total_amount_net) AS revenue_2025
    FROM platinum_members AS pm
    JOIN g_orders AS go
        ON pm.customer_id = go.customer_id
    WHERE
        go.is_cancelled = FALSE
        AND go.has_return = FALSE -- Filter for "non-returned orders"
        AND EXTRACT(YEAR FROM go.order_date) = 2025
    GROUP BY
        pm.customer_id,
        pm.member_id
),
member_2025_redeem_value AS (
    -- Step 3: Calculate the total monetary value of points redeemed during 2025
    -- Assuming loyalty_transactions.monetary_value is positive for 'redeem' transactions,
    -- representing the value received by the customer.
    SELECT
        pm.customer_id,
        pm.member_id,
        SUM(lt.monetary_value) AS redeem_value_2025
    FROM platinum_members AS pm
    JOIN loyalty_transactions AS lt
        ON pm.member_id = lt.member_id
    WHERE
        lt.transaction_type = 'redeem'
        AND EXTRACT(YEAR FROM lt.transaction_date) = 2025
    GROUP BY
        pm.customer_id,
        pm.member_id
),
member_2025_categories AS (
    -- Step 4: Calculate the number of distinct top-level product categories
    -- that appeared in their 2025 orders (non-cancelled only).
    SELECT
        pm.customer_id,
        pm.member_id,
        COUNT(DISTINCT gp.top_category_label) AS distinct_categories_2025
    FROM platinum_members AS pm
    JOIN g_orders AS go
        ON pm.customer_id = go.customer_id
    JOIN g_order_items AS goi
        ON go.order_id = goi.order_id
    JOIN g_products AS gp
        ON goi.product_sku = gp.sku
    WHERE
        go.is_cancelled = FALSE
        AND EXTRACT(YEAR FROM go.order_date) = 2025
        AND goi.item_type = 'product' -- Only count actual products for categories
    GROUP BY
        pm.customer_id,
        pm.member_id
)
-- Final SELECT to combine metrics, calculate composite score, and order results
SELECT
    pm.member_id,
    ROUND(COALESCE(mr.revenue_2025, 0), 2) AS revenue_2025,
    ROUND(COALESCE(mrv.redeem_value_2025, 0), 2) AS redeem_value_2025,
    ROUND(
        COALESCE(mr.revenue_2025, 0) + 0.5 * COALESCE(mrv.redeem_value_2025, 0),
        2
    ) AS composite_score_2025,
    COALESCE(mc.distinct_categories_2025, 0) AS distinct_top_level_categories_2025
FROM platinum_members AS pm
LEFT JOIN member_2025_revenue AS mr
    ON pm.customer_id = mr.customer_id AND pm.member_id = mr.member_id
LEFT JOIN member_2025_redeem_value AS mrv
    ON pm.customer_id = mrv.customer_id AND pm.member_id = mrv.member_id
LEFT JOIN member_2025_categories AS mc
    ON pm.customer_id = mc.customer_id AND pm.member_id = mc.member_id
ORDER BY
    composite_score_2025 DESC
LIMIT 10;

COMPARATOR VERDICT: Mismatch: expected 10 rows, got 10 (0/10 rows matched)

GOLD RESULT (first rows):
columns: ['member_id', 'order_revenue_2025', 'redeem_value_2025', 'composite_score', 'n_distinct_categories']
['LM-000356', '22895.34', '0.0', '22895.34', '7']
['LM-000221', '17833.05', '0.0', '17833.05', '7']
['LM-000314', '15974.28', '0.0', '15974.28', '6']
['LM-000337', '13957.17', '0.0', '13957.17', '7']
['LM-000297', '13234.23', '0.0', '13234.23', '6']
... (10 rows in total)

SYSTEM RESULT (first rows):
columns: ['member_id', 'revenue_2025', 'redeem_value_2025', 'composite_score_2025', 'distinct_top_level_categories_2025']
['LM-000356', '21360.63', '0.0', '21360.63', '7']
['LM-000314', '14222.21', '0.0', '14222.21', '6']
['LM-000337', '13313.64', '0.0', '13313.64', '7']
['LM-000101', '11901.38', '0.0', '11901.38', '7']
['LM-000133', '10552.78', '0.0', '10552.78', '6']
... (10 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
