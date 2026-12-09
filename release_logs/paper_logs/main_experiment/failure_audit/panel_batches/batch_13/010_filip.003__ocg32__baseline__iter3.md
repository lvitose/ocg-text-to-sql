# FAILURE filip.003__ocg32__baseline__iter3

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: filip.003   DIFFICULTY: very_hard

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
    SELECT
        customer_id,
        member_id
    FROM
        loyalty_members
    WHERE
        tier = 'platinum'
),
member_2025_revenue AS (
    -- Calculate total net revenue from non-cancelled orders for platinum members in 2025
    -- g_orders.total_amount_net already accounts for returns, so no further filtering on returns needed at the order level.
    SELECT
        pm.customer_id,
        SUM(go.total_amount_net) AS total_net_revenue_2025
    FROM
        platinum_members AS pm
    INNER JOIN
        g_orders AS go
        ON pm.customer_id = go.customer_id
    WHERE
        go.is_cancelled = FALSE
        AND EXTRACT(YEAR FROM go.order_date) = 2025
    GROUP BY
        pm.customer_id
),
member_2025_redeem_value AS (
    -- Calculate total monetary value of points redeemed by platinum members in 2025
    SELECT
        pm.customer_id,
        SUM(lt.monetary_value) AS total_redeem_value_2025
    FROM
        platinum_members AS pm
    INNER JOIN
        loyalty_transactions AS lt
        ON pm.member_id = lt.member_id
    WHERE
        lt.transaction_type = 'redeem'
        AND EXTRACT(YEAR FROM lt.transaction_date) = 2025
    GROUP BY
        pm.customer_id
),
member_2025_categories AS (
    -- Calculate the number of distinct top-level product categories in their 2025 orders
    SELECT
        pm.customer_id,
        COUNT(DISTINCT gp.top_category_label) AS distinct_top_categories_2025
    FROM
        platinum_members AS pm
    INNER JOIN
        g_orders AS go
        ON pm.customer_id = go.customer_id
    INNER JOIN
        g_order_items AS goi
        ON go.order_id = goi.order_id
    INNER JOIN
        g_products AS gp
        ON goi.product_sku = gp.sku
    WHERE
        go.is_cancelled = FALSE
        AND EXTRACT(YEAR FROM go.order_date) = 2025
        AND goi.item_type = 'product' -- Ensure only product line items are considered for categories
    GROUP BY
        pm.customer_id
),
final_scores AS (
    SELECT
        pm.member_id,
        -- Coalesce with 0.0 to handle cases where a platinum member might not have 2025 orders or redemptions
        COALESCE(mr.total_net_revenue_2025, 0.0) AS order_revenue_2025,
        COALESCE(mrv.total_redeem_value_2025, 0.0) AS redeem_value_2025,
        COALESCE(mc.distinct_top_categories_2025, 0) AS distinct_top_categories_2025,
        (COALESCE(mr.total_net_revenue_2025, 0.0) + 0.5 * COALESCE(mrv.total_redeem_value_2025, 0.0)) AS composite_score_2025
    FROM
        platinum_members AS pm
    LEFT JOIN
        member_2025_revenue AS mr
        ON pm.customer_id = mr.customer_id
    LEFT JOIN
        member_2025_redeem_value AS mrv
        ON pm.customer_id = mrv.customer_id
    LEFT JOIN
        member_2025_categories AS mc
        ON pm.customer_id = mc.customer_id
)
SELECT
    fs.member_id,
    ROUND(fs.order_revenue_2025, 2) AS "2025_order_revenue_net",
    ROUND(fs.redeem_value_2025, 2) AS "2025_redeem_value",
    ROUND(fs.composite_score_2025, 2) AS "2025_composite_score",
    fs.distinct_top_categories_2025
FROM
    final_scores AS fs
ORDER BY
    fs.composite_score_2025 DESC
LIMIT 10;

COMPARATOR VERDICT: Mismatch: expected 10 rows, got 10 (3/10 rows matched)

GOLD RESULT (first rows):
columns: ['member_id', 'order_revenue_2025', 'redeem_value_2025', 'composite_score', 'n_distinct_categories']
['LM-000356', '22895.34', '0.0', '22895.34', '7']
['LM-000221', '17833.05', '0.0', '17833.05', '7']
['LM-000314', '15974.28', '0.0', '15974.28', '6']
['LM-000337', '13957.17', '0.0', '13957.17', '7']
['LM-000297', '13234.23', '0.0', '13234.23', '6']
... (10 rows in total)

SYSTEM RESULT (first rows):
columns: ['member_id', '2025_order_revenue_net', '2025_redeem_value', '2025_composite_score', 'distinct_top_categories_2025']
['LM-000356', '22891.45', '0.0', '22891.45', '7']
['LM-000314', '15889.26', '0.0', '15889.26', '6']
['LM-000337', '13663.46', '0.0', '13663.46', '7']
['LM-000165', '12948.71', '0.0', '12948.71', '7']
['LM-000101', '12779.42', '0.0', '12779.42', '7']
... (10 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
