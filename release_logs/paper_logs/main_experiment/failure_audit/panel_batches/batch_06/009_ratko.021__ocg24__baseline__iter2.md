# FAILURE ratko.021__ocg24__baseline__iter2

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: ratko.021   DIFFICULTY: very_hard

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
WITH
-- Step 1: Identify the first non-cancelled order date for each customer across their entire purchase history.
-- This handles cases where a customer's nth_order = 1 was cancelled, ensuring we look at their first *successful* purchase.
customer_first_valid_order_date AS (
    SELECT
        customer_id,
        MIN(CAST(order_date AS DATE)) AS first_valid_order_date
    FROM
        g_orders
    WHERE
        is_cancelled = FALSE
    GROUP BY
        customer_id
),
-- Step 2: Get the details of these identified first non-cancelled orders that were placed in 2025.
-- This CTE represents the population of "new customers acquired in 2025" based on their first valid order.
first_orders_2025_details AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.total_amount
    FROM
        g_orders AS o
    INNER JOIN
        customer_first_valid_order_date AS cfvod
        ON o.customer_id = cfvod.customer_id
        AND CAST(o.order_date AS DATE) = cfvod.first_valid_order_date
    WHERE
        EXTRACT(YEAR FROM CAST(o.order_date AS DATE)) = 2025
),
-- Step 3: Determine for each of these first orders if it had any marketing attribution.
-- We LEFT JOIN with campaign_attributions to find if an order was attributed.
-- The GROUP BY ensures each unique first order appears once, with a flag for attribution status.
first_orders_with_attribution_status AS (
    SELECT
        fo.customer_id,
        fo.order_id,
        fo.total_amount,
        -- Flag whether this order had any marketing attribution touchpoint
        MAX(CASE WHEN ca.order_id IS NOT NULL THEN TRUE ELSE FALSE END) AS is_attributed
    FROM
        first_orders_2025_details AS fo
    LEFT JOIN
        campaign_attributions AS ca
        ON fo.order_id = ca.order_id
    GROUP BY
        fo.customer_id,
        fo.order_id,
        fo.total_amount
)
-- Final SELECT to calculate the required comparison metrics.
SELECT
    COUNT(foas.order_id) FILTER (WHERE foas.is_attributed = TRUE) AS attributed_earliest_orders_count,
    COUNT(DISTINCT foas.customer_id) AS total_new_customers_acquired_in_2025,
    ROUND(AVG(foas.total_amount) FILTER (WHERE foas.is_attributed = TRUE), 2) AS avg_aov_attributed_earliest_orders,
    ROUND(AVG(foas.total_amount) FILTER (WHERE foas.is_attributed = FALSE), 2) AS avg_aov_non_attributed_earliest_orders
FROM
    first_orders_with_attribution_status AS foas;

COMPARATOR VERDICT: Values differ: 2/4 matched

GOLD RESULT (first rows):
columns: ['n_first_attributed', 'n_first_time_customers', 'avg_first_order_value_attributed', 'avg_first_order_value_non_attributed']
['68', '162', '586.79', '702.89']

SYSTEM RESULT (first rows):
columns: ['attributed_earliest_orders_count', 'total_new_customers_acquired_in_2025', 'avg_aov_attributed_earliest_orders', 'avg_aov_non_attributed_earliest_orders']
['68', '164', '586.79', '690.97']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
