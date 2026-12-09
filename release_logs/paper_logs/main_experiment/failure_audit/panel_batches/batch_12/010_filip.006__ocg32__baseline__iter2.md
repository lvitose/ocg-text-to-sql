# FAILURE filip.006__ocg32__baseline__iter2

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: filip.006   DIFFICULTY: very_hard

QUESTION:
Group customers into acquisition cohorts by the calendar month of their very first ever order, restricting to customers whose first ever order was placed in 2024. For each such monthly cohort, return — in this exact column order — (a) the cohort size, defined as the number of distinct new customers acquired in that month; (b) the implied per-customer customer acquisition cost in Swiss francs, computed as the total ad spend in that calendar month (counting only daily spend records already booked in Swiss francs, not converted from other currencies) divided by the cohort size; (c) the cumulative gross margin those customers generated through the end of 2025 from non-cancelled orders, summed across the entire cohort; and (d) the payback ratio, computed on a per-customer basis as the cumulative gross margin divided by the cohort size (per-customer lifetime margin) and then divided by the per-customer acquisition cost. Express the cohort month as the first day of that month (e.g., the January 2024 cohort appears as 2024-01-01). Round CAC, margin, and ratio to 2 decimal places, and order chronologically ascending by cohort month.

GOLD SQL:
WITH cohort_size AS (
  SELECT CAST(DATE_TRUNC('month', first_order_date) AS DATE) AS cohort_month,
         COUNT(DISTINCT customer_id) AS new_customers
  FROM g_customer_analytics
  WHERE first_order_date BETWEEN DATE '2024-01-01' AND DATE '2024-12-31'
  GROUP BY 1
),
cohort_margin AS (
  SELECT CAST(DATE_TRUNC('month', ga.first_order_date) AS DATE) AS cohort_month,
         SUM(o.total_margin_gross) AS cum_margin
  FROM g_customer_analytics ga
  JOIN g_orders o ON o.customer_id = ga.customer_id
  WHERE ga.first_order_date BETWEEN DATE '2024-01-01' AND DATE '2024-12-31'
    AND o.is_cancelled = FALSE
    AND o.order_date <= DATE '2025-12-31'
  GROUP BY 1
),
cohort_spend AS (
  SELECT CAST(DATE_TRUNC('month', spend_date) AS DATE) AS cohort_month,
         SUM(spend_amount) AS total_spend_chf
  FROM campaign_daily_spend
  WHERE spend_date BETWEEN DATE '2024-01-01' AND DATE '2024-12-31'
    AND spend_currency = 'CHF'
  GROUP BY 1
)
SELECT cs.cohort_month,
       csize.new_customers,
       ROUND(cs.total_spend_chf / NULLIF(csize.new_customers, 0), 2) AS cac_chf,
       ROUND(cm.cum_margin, 2) AS cum_margin_thru_2025_chf,
       ROUND(cm.cum_margin / NULLIF(cs.total_spend_chf, 0), 2) AS payback_ratio
FROM cohort_size csize
JOIN cohort_margin cm ON cm.cohort_month = csize.cohort_month
JOIN cohort_spend cs ON cs.cohort_month = csize.cohort_month
ORDER BY cs.cohort_month

SYSTEM SQL:
WITH all_customer_first_orders AS (
    -- Identify the very first order date for each customer, regardless of cancellation status.
    -- The g_orders.nth_order = 1 column correctly identifies the absolute first order chronologically.
    SELECT
        o.customer_id,
        MIN(o.order_date) AS first_ever_order_date
    FROM g_orders AS o
    WHERE
        o.nth_order = 1
    GROUP BY
        o.customer_id
),
customer_cohorts AS (
    -- Restrict to customers whose very first order was placed in 2024 and define their acquisition cohort month.
    SELECT
        acfo.customer_id,
        acfo.first_ever_order_date,
        strftime('%Y-%m-01', acfo.first_ever_order_date) AS cohort_month
    FROM all_customer_first_orders AS acfo
    WHERE
        EXTRACT(YEAR FROM acfo.first_ever_order_date) = 2024
),
cohort_sizes AS (
    -- Calculate the cohort size: number of distinct new customers for each cohort month.
    SELECT
        cohort_month,
        COUNT(DISTINCT customer_id) AS cohort_size
    FROM customer_cohorts
    GROUP BY
        cohort_month
),
monthly_ad_spend_chf AS (
    -- Calculate the total ad spend (in CHF only, no conversion needed) for each month in 2024.
    SELECT
        strftime('%Y-%m-01', spend_date) AS spend_month,
        SUM(spend_amount) AS total_ad_spend_chf
    FROM campaign_daily_spend
    WHERE
        spend_currency = 'CHF'
        AND EXTRACT(YEAR FROM spend_date) = 2024
    GROUP BY
        spend_month
),
cohort_cumulative_margin AS (
    -- Calculate the cumulative gross margin for all customers in each cohort.
    -- This includes margin from all non-cancelled orders placed by these customers through the end of 2025.
    SELECT
        cc.cohort_month,
        SUM(o.total_margin_gross) AS cumulative_gross_margin
    FROM g_orders AS o
    JOIN customer_cohorts AS cc
        ON o.customer_id = cc.customer_id
    WHERE
        o.is_cancelled = FALSE -- Only include non-cancelled orders
        AND o.order_date <= '2025-12-31' -- Sum margin through the end of 2025
    GROUP BY
        cc.cohort_month
)
SELECT
    cs.cohort_month,
    cs.cohort_size,
    ROUND(ms.total_ad_spend_chf / NULLIF(cs.cohort_size, 0), 2) AS per_customer_cac_chf,
    ROUND(ccm.cumulative_gross_margin, 2) AS cumulative_gross_margin_chf,
    ROUND(
        (ccm.cumulative_gross_margin / NULLIF(cs.cohort_size, 0)) -- Per-customer lifetime margin
        / NULLIF((ms.total_ad_spend_chf / NULLIF(cs.cohort_size, 0)), 0), -- Per-customer acquisition cost
        2
    ) AS payback_ratio
FROM cohort_sizes AS cs
LEFT JOIN monthly_ad_spend_chf AS ms
    ON cs.cohort_month = ms.spend_month
LEFT JOIN cohort_cumulative_margin AS ccm
    ON cs.cohort_month = ccm.cohort_month
ORDER BY
    cs.cohort_month ASC;

COMPARATOR VERDICT: Ordered mismatch: expected 11 rows, got 12 (5/11 positional matches)

GOLD RESULT (first rows):
columns: ['cohort_month', 'new_customers', 'cac_chf', 'cum_margin_thru_2025_chf', 'payback_ratio']
['2024-01-01', '88', '82.66', '308623.16', '42.43']
['2024-02-01', '59', '567.14', '149734.74', '4.47']
['2024-03-01', '46', '126.29', '107074.98', '18.43']
['2024-04-01', '32', '74.91', '50266.16', '20.97']
['2024-05-01', '43', '289.37', '42676.76', '3.43']
... (11 rows in total)

SYSTEM RESULT (first rows):
columns: ['cohort_month', 'cohort_size', 'per_customer_cac_chf', 'cumulative_gross_margin_chf', 'payback_ratio']
['2024-01-01', '88', '82.66', '308623.16', '42.43']
['2024-02-01', '59', '567.14', '149734.74', '4.47']
['2024-03-01', '46', '126.29', '107074.98', '18.43']
['2024-04-01', '32', '74.91', '50266.16', '20.97']
['2024-05-01', '43', '289.37', '42676.76', '3.43']
... (12 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
