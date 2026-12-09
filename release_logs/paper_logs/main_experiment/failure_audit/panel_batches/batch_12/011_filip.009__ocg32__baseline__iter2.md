# FAILURE filip.009__ocg32__baseline__iter2

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: filip.009   DIFFICULTY: very_hard

QUESTION:
For non-cancelled orders placed in 2025, segment customers by loyalty tier — including a non_member bucket for those without any loyalty enrollment — and return: customer count, order count, average order value in Swiss francs, and total revenue in Swiss francs per segment. Round monetary values to 2 decimal places and order from highest AOV to lowest.

GOLD SQL:
WITH customer_loyalty AS (
  SELECT go.customer_id,
         COALESCE(lm.tier, 'non_member') AS loyalty_tier,
         go.total_amount,
         go.order_id
  FROM g_orders go
  LEFT JOIN loyalty_members lm ON go.customer_id = lm.customer_id
  WHERE go.order_year = 2025
    AND go.is_cancelled = FALSE
)
SELECT loyalty_tier,
       COUNT(DISTINCT customer_id) AS customers,
       COUNT(DISTINCT order_id) AS orders,
       ROUND(SUM(total_amount) / NULLIF(COUNT(DISTINCT order_id), 0), 2) AS aov_chf,
       ROUND(SUM(total_amount), 2) AS total_revenue_chf
FROM customer_loyalty
GROUP BY loyalty_tier
ORDER BY aov_chf DESC

SYSTEM SQL:
WITH Orders2025 AS (
    SELECT
        order_id,
        customer_id,
        total_amount
    FROM
        g_orders
    WHERE
        EXTRACT(YEAR FROM order_date) = 2025
        AND is_cancelled = FALSE
),
CustomerLoyaltySegments AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.total_amount,
        COALESCE(lm.tier, 'non_member') AS loyalty_tier_segment
    FROM
        Orders2025 AS o
    LEFT JOIN
        g_customer_analytics AS gca ON o.customer_id = gca.customer_id
    LEFT JOIN
        loyalty_members AS lm ON gca.customer_id = lm.customer_id
)
SELECT
    loyalty_tier_segment,
    COUNT(DISTINCT customer_id) AS customer_count,
    COUNT(DISTINCT order_id) AS order_count,
    ROUND(SUM(total_amount), 2) AS total_revenue_chf,
    ROUND(SUM(total_amount) / COUNT(DISTINCT order_id), 2) AS average_order_value_chf
FROM
    CustomerLoyaltySegments
GROUP BY
    loyalty_tier_segment
ORDER BY
    average_order_value_chf DESC;

COMPARATOR VERDICT: Ordered mismatch: 0/5 positional matches

GOLD RESULT (first rows):
columns: ['loyalty_tier', 'customers', 'orders', 'aov_chf', 'total_revenue_chf']
['platinum', '41', '347', '1117.59', '387805.01']
['non_member', '164', '583', '720.37', '419975.49']
['gold', '47', '233', '689.14', '160570.06']
['silver', '62', '129', '484.93', '62556.36']
['bronze', '105', '142', '130.64', '18550.3']

SYSTEM RESULT (first rows):
columns: ['loyalty_tier_segment', 'customer_count', 'order_count', 'total_revenue_chf', 'average_order_value_chf']
['platinum', '41', '347', '387805.01', '1117.59']
['non_member', '164', '583', '419975.49', '720.37']
['gold', '47', '233', '160570.06', '689.14']
['silver', '62', '129', '62556.36', '484.93']
['bronze', '105', '142', '18550.3', '130.64']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
