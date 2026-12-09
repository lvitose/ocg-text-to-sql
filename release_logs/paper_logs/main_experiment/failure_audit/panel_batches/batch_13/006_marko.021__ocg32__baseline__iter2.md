# FAILURE marko.021__ocg32__baseline__iter2

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: marko.021   DIFFICULTY: hard

QUESTION:
Provide an age-group breakdown of customers whose registered city is Martigny, restricted to age groups that actually generated revenue from non-cancelled orders. Group these customers into four age buckets — 20-30, 30-50, 50-70, and 70+ years (computed as of 2026-05-07) — using half-open intervals (20-30 means age ≥ 20 and age < 30; 30-50 means age ≥ 30 and age < 50; 50-70 means age ≥ 50 and age < 70; 70+ means age ≥ 70). For each populated group return the age group label, the number of distinct customers contributing orders, the total gross revenue from non-cancelled orders, and the total gross margin from non-cancelled orders. Round monetary values to 2 decimals. Order by age group ascending.

GOLD SQL:
WITH martigny_customers AS (
    SELECT customer_id,
           DATE_DIFF('year', date_of_birth, DATE '2026-05-07') AS age
    FROM g_customer_analytics
    WHERE city = 'Martigny'
      AND date_of_birth IS NOT NULL
),
bucketed AS (
    SELECT customer_id,
           CASE
               WHEN age >= 20 AND age < 30 THEN '20-30'
               WHEN age >= 30 AND age < 50 THEN '30-50'
               WHEN age >= 50 AND age < 70 THEN '50-70'
               WHEN age >= 70             THEN '70+'
           END AS age_group
    FROM martigny_customers
    WHERE age >= 20
)
SELECT b.age_group,
       COUNT(DISTINCT b.customer_id) AS n_customers,
       ROUND(SUM(o.total_amount)::DOUBLE, 2)        AS revenue_gross,
       ROUND(SUM(o.total_margin_gross)::DOUBLE, 2)  AS margin_gross
FROM bucketed b
JOIN g_orders o
    ON o.customer_id = b.customer_id
   AND o.is_cancelled = FALSE
GROUP BY b.age_group
ORDER BY b.age_group

SYSTEM SQL:
WITH customer_age_info AS (
    -- Calculate age for customers registered in Martigny
    SELECT
        customer_id,
        DATE_DIFF('year', CAST(date_of_birth AS DATE), '2026-05-07') AS age_at_reference_date
    FROM
        g_customer_analytics
    WHERE
        city = 'Martigny'
        AND date_of_birth IS NOT NULL -- Exclude customers with unknown birth dates
),
customer_with_age_group AS (
    -- Assign customers to specified age groups
    SELECT
        customer_id,
        CASE
            WHEN age_at_reference_date >= 20 AND age_at_reference_date < 30 THEN '20-30 years'
            WHEN age_at_reference_date >= 30 AND age_at_reference_date < 50 THEN '30-50 years'
            WHEN age_at_reference_date >= 50 AND age_at_reference_date < 70 THEN '50-70 years'
            WHEN age_at_reference_date >= 70 THEN '70+ years'
            ELSE 'Unknown Age Group' -- Catch-all for ages outside defined buckets or non-applicable
        END AS age_group_label
    FROM
        customer_age_info
    WHERE
        age_at_reference_date >= 20 -- Filter for minimum age as per the first bucket
),
relevant_orders AS (
    -- Join customers with their non-cancelled orders to get revenue and margin
    SELECT
        cag.age_group_label,
        o.customer_id,
        o.total_amount,
        o.total_margin_gross
    FROM
        g_orders AS o
    INNER JOIN
        customer_with_age_group AS cag
        ON o.customer_id = cag.customer_id
    WHERE
        o.is_cancelled = FALSE
)
-- Aggregate metrics by age group
SELECT
    age_group_label,
    COUNT(DISTINCT customer_id) AS number_of_customers,
    ROUND(SUM(total_amount), 2) AS total_gross_revenue,
    ROUND(SUM(total_margin_gross), 2) AS total_gross_margin
FROM
    relevant_orders
WHERE
    age_group_label != 'Unknown Age Group' -- Ensure only defined age groups are included
GROUP BY
    age_group_label
ORDER BY
    age_group_label ASC; -- Orders '20-30 years', '30-50 years', '50-70 years', '70+ years' naturally

COMPARATOR VERDICT: Ordered mismatch: 0/2 positional matches

GOLD RESULT (first rows):
columns: ['age_group', 'n_customers', 'revenue_gross', 'margin_gross']
['30-50', '1', '11104.05', '4664.33']
['50-70', '1', '15391.94', '5823.07']

SYSTEM RESULT (first rows):
columns: ['age_group_label', 'number_of_customers', 'total_gross_revenue', 'total_gross_margin']
['30-50 years', '1', '11104.05', '4664.33']
['50-70 years', '1', '15391.94', '5823.07']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
