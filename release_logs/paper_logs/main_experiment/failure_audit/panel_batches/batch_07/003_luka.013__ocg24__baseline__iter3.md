# FAILURE luka.013__ocg24__baseline__iter3

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: luka.013   DIFFICULTY: hard

QUESTION:
Looking at all delivered purchase orders placed in 2025 from suppliers based in Germany, what was the on-time delivery rate (the share of delivered purchase orders that arrived on or before the expected delivery date)? Also include the total number of such delivered purchase orders and the median lead time in days (actual delivery date minus order date). Round the rate to 4 decimals and the median lead time to 2 decimals.

GOLD SQL:
SELECT COUNT(*) AS n_delivered_pos,
       ROUND(SUM(CASE WHEN po.actual_delivery_date <= po.expected_delivery_date
                      THEN 1 ELSE 0 END)::DOUBLE
             / NULLIF(COUNT(*), 0), 4) AS on_time_rate,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP
             (ORDER BY JULIAN(po.actual_delivery_date) - JULIAN(po.order_date))::DOUBLE, 2)
         AS median_lead_time_days
FROM supplier_purchase_orders po
JOIN suppliers s ON s.supplier_id = po.supplier_id
WHERE s.country = 'DE'
  AND po.status = 'delivered'
  AND EXTRACT(YEAR FROM po.order_date) = 2025

SYSTEM SQL:
WITH GermanyDeliveredPOs AS (
    SELECT
        spo.purchase_order_id,
        CAST(spo.order_date AS DATE) AS order_date,
        CAST(spo.expected_delivery_date AS DATE) AS expected_delivery_date,
        CAST(spo.actual_delivery_date AS DATE) AS actual_delivery_date
    FROM
        supplier_purchase_orders AS spo
    JOIN
        suppliers AS s
        ON spo.supplier_id = s.supplier_id
    WHERE
        EXTRACT(YEAR FROM CAST(spo.order_date AS DATE)) = 2025
        AND s.country = 'DE'
        AND spo.status = 'delivered'
        -- Ensure relevant date columns are not NULL for calculations,
        -- though 'delivered' status implies actual_delivery_date is not null.
        AND spo.expected_delivery_date IS NOT NULL
        AND spo.order_date IS NOT NULL
)
SELECT
    ROUND(
        1.0 * SUM(CASE WHEN po.actual_delivery_date <= po.expected_delivery_date THEN 1 ELSE 0 END)
        / COUNT(po.purchase_order_id),
        4
    ) AS on_time_delivery_rate,
    COUNT(po.purchase_order_id) AS total_delivered_purchase_orders,
    ROUND(
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY (po.actual_delivery_date - po.order_date)),
        2
    ) AS median_lead_time_days
FROM
    GermanyDeliveredPOs AS po;

COMPARATOR VERDICT: Values differ: 1/3 matched

GOLD RESULT (first rows):
columns: ['n_delivered_pos', 'on_time_rate', 'median_lead_time_days']
['219', '0.5479', '11.0']

SYSTEM RESULT (first rows):
columns: ['on_time_delivery_rate', 'total_delivered_purchase_orders', 'median_lead_time_days']
['0.5479', '219', '11.0']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
