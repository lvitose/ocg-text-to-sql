# FAILURE marko.015__ocg32__baseline__iter1

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: marko.015   DIFFICULTY: hard

QUESTION:
Show how the number of loyalty points a member has earned relates to their purchase frequency. Split all loyalty members into four equal-sized groups by lifetime points earned (quartiles, where Q1 is the lowest 25% and Q4 the highest 25%). For each quartile return the quartile rank (1 means lowest, 4 means highest), the number of members in that quartile, the minimum and maximum lifetime points earned within the quartile, and the average number of distinct non-cancelled orders per member in that quartile rounded to 2 decimals. Order from quartile 1 to quartile 4.

GOLD SQL:
WITH per_member AS (
    SELECT lm.customer_id, lm.lifetime_points_earned,
           COUNT(DISTINCT o.order_id) AS n_orders,
           NTILE(4) OVER (ORDER BY lm.lifetime_points_earned ASC) AS pts_quartile
    FROM loyalty_members lm
    LEFT JOIN g_orders o
        ON o.customer_id = lm.customer_id
       AND o.is_cancelled = FALSE
    GROUP BY lm.customer_id, lm.lifetime_points_earned
)
SELECT pts_quartile,
       COUNT(*) AS n_members,
       MIN(lifetime_points_earned) AS min_pts,
       MAX(lifetime_points_earned) AS max_pts,
       ROUND(AVG(n_orders)::DOUBLE, 2) AS avg_orders
FROM per_member
GROUP BY pts_quartile
ORDER BY pts_quartile

SYSTEM SQL:
WITH customer_lifetime_non_cancelled_orders AS (
    SELECT
        customer_id,
        COUNT(DISTINCT order_id) AS distinct_non_cancelled_orders_count
    FROM
        g_orders
    WHERE
        is_cancelled = FALSE
    GROUP BY
        customer_id
),
loyalty_members_with_order_counts AS (
    SELECT
        lm.customer_id,
        lm.lifetime_points_earned,
        COALESCE(clnco.distinct_non_cancelled_orders_count, 0) AS distinct_non_cancelled_orders_count
    FROM
        loyalty_members AS lm
    LEFT JOIN
        customer_lifetime_non_cancelled_orders AS clnco
        ON lm.customer_id = clnco.customer_id
),
loyalty_quartiles AS (
    SELECT
        customer_id,
        lifetime_points_earned,
        distinct_non_cancelled_orders_count,
        NTILE(4) OVER (ORDER BY lifetime_points_earned) AS quartile_rank
    FROM
        loyalty_members_with_order_counts
)
SELECT
    quartile_rank,
    COUNT(DISTINCT customer_id) AS number_of_members,
    MIN(lifetime_points_earned) AS min_lifetime_points_earned,
    MAX(lifetime_points_earned) AS max_lifetime_points_earned,
    ROUND(AVG(CAST(distinct_non_cancelled_orders_count AS DOUBLE)), 2) AS avg_distinct_non_cancelled_orders
FROM
    loyalty_quartiles
GROUP BY
    quartile_rank
ORDER BY
    quartile_rank;

COMPARATOR VERDICT: Ordered mismatch: 2/4 positional matches

GOLD RESULT (first rows):
columns: ['pts_quartile', 'n_members', 'min_pts', 'max_pts', 'avg_orders']
['1', '90', '-18', '0', '0.99']
['2', '90', '0', '331', '2.1']
['3', '90', '332', '2830', '3.54']
['4', '90', '2833', '44710', '12.82']

SYSTEM RESULT (first rows):
columns: ['quartile_rank', 'number_of_members', 'min_lifetime_points_earned', 'max_lifetime_points_earned', 'avg_distinct_non_cancelled_orders']
['1', '90', '-18', '0', '1.03']
['2', '90', '0', '331', '2.06']
['3', '90', '332', '2830', '3.54']
['4', '90', '2833', '44710', '12.82']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': True, 'issue': 'Schema validation errors:\n- DuckDB error: Catalog Error: Type with name FLOAT64 does not exist!'}, {'attempt': 2, 'validate_errors': False, 'issue': None}]
