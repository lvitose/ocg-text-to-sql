# FAILURE filip.011__ocg32__baseline__iter2

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: filip.011   DIFFICULTY: very_hard

QUESTION:
Take the cohort of customers whose very first ever order was placed in 2024 (any time between January 1 and December 31 of that year, regardless of whether that first order ended up cancelled). For that cohort, count how many had enrolled as loyalty members on or before December 31, 2025, and of those members how many had reached the gold or platinum tier. Return — in this exact column order — the cohort size, the total number of loyalty members within the cohort, the member rate expressed as a percentage of the entire cohort (not of members), the number of top-tier (gold or platinum) members within the cohort, and the top-tier rate expressed as a percentage of the entire cohort (again, not of members — i.e., top-tier members divided by cohort size, not by total members). Round both rates to 2 decimal places.

GOLD SQL:
WITH cohort AS (
  SELECT customer_id
  FROM g_customer_analytics
  WHERE first_order_date BETWEEN DATE '2024-01-01' AND DATE '2024-12-31'
),
loyalty_status AS (
  SELECT c.customer_id,
         CASE WHEN lm.customer_id IS NOT NULL
               AND lm.enrollment_date <= DATE '2025-12-31'
              THEN 1 ELSE 0 END AS is_member,
         CASE WHEN lm.tier IN ('gold','platinum')
               AND lm.enrollment_date <= DATE '2025-12-31'
              THEN 1 ELSE 0 END AS is_top_tier
  FROM cohort c
  LEFT JOIN loyalty_members lm ON c.customer_id = lm.customer_id
)
SELECT COUNT(*) AS cohort_size,
       SUM(is_member) AS loyalty_members,
       ROUND(100.0 * SUM(is_member) / NULLIF(COUNT(*), 0), 2) AS member_rate_pct,
       SUM(is_top_tier) AS top_tier_members,
       ROUND(100.0 * SUM(is_top_tier) / NULLIF(COUNT(*), 0), 2) AS top_tier_rate_pct
FROM loyalty_status

SYSTEM SQL:
WITH cohort_2024 AS (
    -- Step 1: Identify the cohort of customers whose very first ever order was placed in 2024.
    -- nth_order = 1 ensures it's their first order.
    -- No filter on is_cancelled, as specified by "regardless of whether that first order ended up cancelled".
    SELECT DISTINCT customer_id
    FROM g_orders
    WHERE
        nth_order = 1
        AND EXTRACT(YEAR FROM order_date) = 2024
),
cohort_and_loyalty_info AS (
    -- Step 2: Join the cohort with loyalty_members to get their loyalty status.
    -- We are interested in members enrolled on or before December 31, 2025.
    SELECT
        c.customer_id,
        lm.tier,
        lm.enrollment_date,
        lm.tier_upgrade_date
    FROM cohort_2024 AS c
    LEFT JOIN loyalty_members AS lm
        ON c.customer_id = lm.customer_id
        -- Filter loyalty members to those who enrolled on or before the specified date.
        -- If a customer is not a loyalty member or enrolled after the date, lm.tier, lm.enrollment_date, etc. will be NULL.
        AND lm.enrollment_date <= '2025-12-31'
)
SELECT
    -- Cohort Size: Total number of unique customers identified in cohort_2024.
    COUNT(DISTINCT cl.customer_id) AS cohort_size,

    -- Total Loyalty Members within the Cohort: Customers from the cohort who enrolled as loyalty members
    -- on or before December 31, 2025.
    COUNT(DISTINCT CASE WHEN cl.enrollment_date IS NOT NULL THEN cl.customer_id END) AS total_loyalty_members,

    -- Member Rate: Percentage of the entire cohort who became loyalty members.
    -- Rounded to 2 decimal places.
    ROUND(
        100.0
        * COUNT(DISTINCT CASE WHEN cl.enrollment_date IS NOT NULL THEN cl.customer_id END)
        / NULLIF(COUNT(DISTINCT cl.customer_id), 0),
        2
    ) AS member_rate_percentage,

    -- Total Top-Tier Members within the Cohort: Loyalty members from the cohort who had reached
    -- 'gold' or 'platinum' tier on or before December 31, 2025.
    --
    -- Logic for "had reached gold or platinum tier on or before 2025-12-31":
    -- 1. The customer must be a loyalty member (cl.enrollment_date IS NOT NULL).
    -- 2. Their current tier (cl.tier) must be 'gold' or 'platinum'.
    -- 3. If they had an upgrade date (cl.tier_upgrade_date IS NOT NULL), that upgrade must have occurred
    --    on or before '2025-12-31'.
    -- 4. If they have no upgrade date (cl.tier_upgrade_date IS NULL) and their current tier is 'gold' or 'platinum',
    --    it implies they either enrolled at that tier or reached it without a specific upgrade record.
    --    In this case, the enrollment date is sufficient to confirm their status by the cutoff.
    COUNT(DISTINCT CASE
        WHEN
            cl.enrollment_date IS NOT NULL -- Ensure they are a loyalty member
            AND cl.tier IN ('gold', 'platinum')
            AND (
                cl.tier_upgrade_date IS NULL
                OR cl.tier_upgrade_date <= '2025-12-31'
            )
        THEN cl.customer_id
    END) AS total_top_tier_members,

    -- Top-Tier Rate: Percentage of the entire cohort who reached a top tier.
    -- Rounded to 2 decimal places.
    ROUND(
        100.0
        * COUNT(DISTINCT CASE
            WHEN
                cl.enrollment_date IS NOT NULL -- Ensure they are a loyalty member
                AND cl.tier IN ('gold', 'platinum')
                AND (
                    cl.tier_upgrade_date IS NULL
                    OR cl.tier_upgrade_date <= '2025-12-31'
                )
            THEN cl.customer_id
        END)
        / NULLIF(COUNT(DISTINCT cl.customer_id), 0),
        2
    ) AS top_tier_rate_percentage
FROM cohort_and_loyalty_info AS cl;

COMPARATOR VERDICT: Values differ: 3/5 matched

GOLD RESULT (first rows):
columns: ['cohort_size', 'loyalty_members', 'member_rate_pct', 'top_tier_members', 'top_tier_rate_pct']
['417', '237', '56.83', '75', '17.99']

SYSTEM RESULT (first rows):
columns: ['cohort_size', 'total_loyalty_members', 'member_rate_percentage', 'total_top_tier_members', 'top_tier_rate_percentage']
['417', '237', '56.83', '53', '12.71']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
