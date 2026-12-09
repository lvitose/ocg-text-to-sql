# FAILURE marko.021__ocg32__baseline__iter3

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: marko.021   DIFFICULTY: hard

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
WITH customers_in_martigny_with_age AS (
    SELECT
        customer_id,
        DATE_DIFF('year', CAST(date_of_birth AS DATE), CAST('2026-05-07' AS DATE)) AS age
    FROM g_customer_analytics
    WHERE
        city = 'Martigny'
        AND date_of_birth IS NOT NULL
),
customers_with_age_group AS (
    SELECT
        customer_id,
        CASE
            WHEN age >= 20 AND age < 30 THEN '20-30 years'
            WHEN age >= 30 AND age < 50 THEN '30-50 years'
            WHEN age >= 50 AND age < 70 THEN '50-70 years'
            WHEN age >= 70 THEN '70+ years'
            ELSE 'Other' -- Catches ages outside the specified buckets or negative ages if any
        END AS age_group_label
    FROM customers_in_martigny_with_age
    WHERE age >= 20 -- Ensure only customers aged 20 and above are considered for the defined groups
),
revenue_from_valid_orders AS (
    SELECT
        c.customer_id,
        c.age_group_label,
        o.total_amount,
        o.total_margin_gross
    FROM customers_with_age_group AS c
    INNER JOIN g_orders AS o
        ON c.customer_id = o.customer_id
    WHERE
        o.is_cancelled = FALSE
)
SELECT
    age_group_label,
    COUNT(DISTINCT customer_id) AS distinct_customers_count,
    ROUND(SUM(total_amount), 2) AS total_gross_revenue,
    ROUND(SUM(total_margin_gross), 2) AS total_gross_margin
FROM revenue_from_valid_orders
GROUP BY
    age_group_label
ORDER BY
    age_group_label ASC;

COMPARATOR VERDICT: Ordered mismatch: 0/2 positional matches

GOLD RESULT (first rows):
columns: ['age_group', 'n_customers', 'revenue_gross', 'margin_gross']
['30-50', '1', '11104.05', '4664.33']
['50-70', '1', '15391.94', '5823.07']

SYSTEM RESULT (first rows):
columns: ['age_group_label', 'distinct_customers_count', 'total_gross_revenue', 'total_gross_margin']
['30-50 years', '1', '11104.05', '4664.33']
['50-70 years', '1', '15391.94', '5823.07']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
