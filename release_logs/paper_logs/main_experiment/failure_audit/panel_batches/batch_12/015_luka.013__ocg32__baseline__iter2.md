# FAILURE luka.013__ocg32__baseline__iter2

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: luka.013   DIFFICULTY: hard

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
WITH filtered_purchase_orders AS (
    SELECT
        po.purchase_order_id,
        CAST(po.order_date AS DATE) AS order_date,
        CAST(po.expected_delivery_date AS DATE) AS expected_delivery_date,
        CAST(po.actual_delivery_date AS DATE) AS actual_delivery_date,
        -- Flag for on-time delivery: 1 if actual_delivery_date is on or before expected_delivery_date, 0 otherwise
        CASE
            WHEN CAST(po.actual_delivery_date AS DATE) <= CAST(po.expected_delivery_date AS DATE) THEN 1
            ELSE 0
        END AS is_on_time_delivery,
        -- Calculate lead time in days (actual delivery date minus order date)
        DATE_DIFF('day', CAST(po.order_date AS DATE), CAST(po.actual_delivery_date AS DATE)) AS lead_time_days
    FROM
        supplier_purchase_orders AS po
    JOIN
        suppliers AS s
        ON po.supplier_id = s.supplier_id
    WHERE
        po.status = 'delivered'
        AND EXTRACT(YEAR FROM CAST(po.order_date AS DATE)) = 2025
        AND s.country = 'DE'
)
SELECT
    -- On-time delivery rate: percentage of orders that arrived on time
    ROUND(SUM(fpo.is_on_time_delivery) * 1.0 / COUNT(fpo.purchase_order_id), 4) AS on_time_delivery_rate,
    -- Total number of delivered purchase orders matching the criteria
    COUNT(fpo.purchase_order_id) AS total_delivered_purchase_orders,
    -- Median lead time in days
    ROUND(MEDIAN(fpo.lead_time_days), 2) AS median_lead_time_days
FROM
    filtered_purchase_orders AS fpo;

COMPARATOR VERDICT: Values differ: 1/3 matched

GOLD RESULT (first rows):
columns: ['n_delivered_pos', 'on_time_rate', 'median_lead_time_days']
['219', '0.5479', '11.0']

SYSTEM RESULT (first rows):
columns: ['on_time_delivery_rate', 'total_delivered_purchase_orders', 'median_lead_time_days']
['0.5479', '219', '11.0']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
