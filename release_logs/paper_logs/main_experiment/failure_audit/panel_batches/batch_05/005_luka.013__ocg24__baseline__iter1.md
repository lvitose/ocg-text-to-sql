# FAILURE luka.013__ocg24__baseline__iter1

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: luka.013   DIFFICULTY: hard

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
WITH German_Delivered_POs AS (
    SELECT
        po.purchase_order_id,
        CAST(po.order_date AS DATE) AS order_date,
        CAST(po.expected_delivery_date AS DATE) AS expected_delivery_date,
        CAST(po.actual_delivery_date AS DATE) AS actual_delivery_date
    FROM
        supplier_purchase_orders AS po
    JOIN
        suppliers AS s ON po.supplier_id = s.supplier_id
    WHERE
        po.status = 'delivered'
        AND EXTRACT(YEAR FROM CAST(po.order_date AS DATE)) = 2025
        AND s.country = 'DE'
)
SELECT
    ROUND(
        SUM(CASE WHEN actual_delivery_date <= expected_delivery_date THEN 1 ELSE 0 END) * 100.0 / COUNT(DISTINCT purchase_order_id),
        4
    ) AS on_time_delivery_rate_percent,
    COUNT(DISTINCT purchase_order_id) AS total_delivered_purchase_orders,
    ROUND(
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY DATE_DIFF('day', order_date, actual_delivery_date)),
        2
    ) AS median_lead_time_days
FROM
    German_Delivered_POs;

COMPARATOR VERDICT: Values differ: 1/3 matched

GOLD RESULT (first rows):
columns: ['n_delivered_pos', 'on_time_rate', 'median_lead_time_days']
['219', '0.5479', '11.0']

SYSTEM RESULT (first rows):
columns: ['on_time_delivery_rate_percent', 'total_delivered_purchase_orders', 'median_lead_time_days']
['54.7945', '219', '11.0']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
