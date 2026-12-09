# FAILURE marko.021__ocg14__baseline__iter1

TIER: OCG-14   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: marko.021   DIFFICULTY: hard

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
WITH customer_age_groups AS (
    SELECT
        ca.customer_id,
        ca.city,
        DATE_DIFF('year', CAST(ca.date_of_birth AS DATE), '2026-05-07') AS age_at_reference_date,
        CASE
            WHEN DATE_DIFF('year', CAST(ca.date_of_birth AS DATE), '2026-05-07') >= 20 AND DATE_DIFF('year', CAST(ca.date_of_birth AS DATE), '2026-05-07') < 30 THEN '20-30 years'
            WHEN DATE_DIFF('year', CAST(ca.date_of_birth AS DATE), '2026-05-07') >= 30 AND DATE_DIFF('year', CAST(ca.date_of_birth AS DATE), '2026-05-07') < 50 THEN '30-50 years'
            WHEN DATE_DIFF('year', CAST(ca.date_of_birth AS DATE), '2026-05-07') >= 50 AND DATE_DIFF('year', CAST(ca.date_of_birth AS DATE), '2026-05-07') < 70 THEN '50-70 years'
            WHEN DATE_DIFF('year', CAST(ca.date_of_birth AS DATE), '2026-05-07') >= 70 THEN '70+ years'
            ELSE 'Unknown Age Group' -- Catches customers outside defined ranges or with NULL DOB
        END AS age_group_label
    FROM
        g_customer_analytics AS ca
    WHERE
        ca.city = 'Martigny'
),
customer_order_summary AS (
    SELECT
        o.customer_id,
        o.total_amount AS order_revenue_gross,
        o.total_margin_gross AS order_margin_gross
    FROM
        g_orders AS o
    WHERE
        o.is_cancelled = FALSE
)
SELECT
    cag.age_group_label,
    COUNT(DISTINCT cag.customer_id) AS distinct_customers,
    ROUND(SUM(cos.order_revenue_gross), 2) AS total_gross_revenue,
    ROUND(SUM(cos.order_margin_gross), 2) AS total_gross_margin
FROM
    customer_age_groups AS cag
JOIN
    customer_order_summary AS cos
    ON cag.customer_id = cos.customer_id
WHERE
    cag.age_group_label != 'Unknown Age Group' -- Filter out any customers who did not fit into specified age buckets
GROUP BY
    cag.age_group_label
HAVING
    SUM(cos.order_revenue_gross) > 0 -- Only include age groups that generated actual revenue
ORDER BY
    -- Explicitly order age groups for correct logical sequence
    CASE cag.age_group_label
        WHEN '20-30 years' THEN 1
        WHEN '30-50 years' THEN 2
        WHEN '50-70 years' THEN 3
        WHEN '70+ years' THEN 4
        ELSE 99
    END ASC;

COMPARATOR VERDICT: Ordered mismatch: 0/2 positional matches

GOLD RESULT (first rows):
columns: ['age_group', 'n_customers', 'revenue_gross', 'margin_gross']
['30-50', '1', '11104.05', '4664.33']
['50-70', '1', '15391.94', '5823.07']

SYSTEM RESULT (first rows):
columns: ['age_group_label', 'distinct_customers', 'total_gross_revenue', 'total_gross_margin']
['30-50 years', '1', '11104.05', '4664.33']
['50-70 years', '1', '15391.94', '5823.07']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
