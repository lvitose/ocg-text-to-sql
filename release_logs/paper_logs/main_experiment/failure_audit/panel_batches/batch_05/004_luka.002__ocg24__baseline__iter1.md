# FAILURE luka.002__ocg24__baseline__iter1

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: luka.002   DIFFICULTY: hard

QUESTION:
For each carrier, looking only at shipments that were successfully delivered in 2025, compute the median and P90 delivery delay in days, where delay equals the actual delivery date minus the estimated delivery date. Restrict to carriers with at least 50 such shipments. Order by P90 delay descending. Round both delays to 2 decimals.

GOLD SQL:
SELECT carrier,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP
             (ORDER BY JULIAN(actual_delivery_date) - JULIAN(estimated_delivery_date))::DOUBLE, 2)
         AS p50_delay_days,
       ROUND(PERCENTILE_CONT(0.9) WITHIN GROUP
             (ORDER BY JULIAN(actual_delivery_date) - JULIAN(estimated_delivery_date))::DOUBLE, 2)
         AS p90_delay_days
FROM shipments
WHERE shipment_status = 'delivered'
  AND EXTRACT(YEAR FROM actual_delivery_date) = 2025
GROUP BY carrier
HAVING COUNT(*) >= 50
ORDER BY p90_delay_days DESC

SYSTEM SQL:
WITH DeliveredShipments2025 AS (
    SELECT
        carrier,
        CAST(actual_delivery_date AS DATE) AS actual_delivery_date_casted,
        CAST(estimated_delivery_date AS DATE) AS estimated_delivery_date_casted
    FROM
        shipments
    WHERE
        shipment_status = 'delivered'
        AND EXTRACT(YEAR FROM CAST(actual_delivery_date AS DATE)) = 2025
        AND actual_delivery_date IS NOT NULL
        AND estimated_delivery_date IS NOT NULL
),
ShipmentDelays AS (
    SELECT
        carrier,
        (actual_delivery_date_casted - estimated_delivery_date_casted) AS delivery_delay_days
    FROM
        DeliveredShipments2025
),
CarrierDelayMetrics AS (
    SELECT
        carrier,
        COUNT(delivery_delay_days) AS delivered_shipments_count,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY delivery_delay_days) AS median_delay_days,
        PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY delivery_delay_days) AS p90_delay_days
    FROM
        ShipmentDelays
    GROUP BY
        carrier
    HAVING
        COUNT(delivery_delay_days) >= 50
)
SELECT
    carrier,
    ROUND(median_delay_days, 2) AS median_delivery_delay_days,
    ROUND(p90_delay_days, 2) AS p90_delivery_delay_days
FROM
    CarrierDelayMetrics
ORDER BY
    p90_delivery_delay_days DESC;

COMPARATOR VERDICT: Ordered mismatch: 3/5 positional matches

GOLD RESULT (first rows):
columns: ['carrier', 'p50_delay_days', 'p90_delay_days']
['Swiss Post', '-2.0', '3.0']
['DPD', '-2.0', '3.0']
['DHL', '-2.0', '2.0']
['FedEx', '-2.0', '0.0']
['UPS', '-2.0', '0.0']

SYSTEM RESULT (first rows):
columns: ['carrier', 'median_delivery_delay_days', 'p90_delivery_delay_days']
['Swiss Post', '-2.0', '3.0']
['DPD', '-2.0', '3.0']
['DHL', '-2.0', '2.0']
['UPS', '-2.0', '0.0']
['FedEx', '-2.0', '0.0']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
