# FAILURE ratko.018__ocg32__baseline__iter1

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: ratko.018   DIFFICULTY: very_hard

QUESTION:
Among campaigns whose total CHF spend during 2025 (summed across all daily-billed records for that year) was at least 5,000 Swiss Francs, which 5 had the highest return on advertising spend? Define return on advertising spend as the sum of attributed revenue from non-cancelled orders placed in 2025 divided by the total CHF spend in 2025, where each attribution touchpoint contributes its weight times the order's gross total. Return the campaign identifier, campaign name, the total CHF spend rounded to 2 decimals, the attributed revenue rounded to 2 decimals, and the return on spend rounded to 4 decimals. Order from highest return on spend down, breaking ties by campaign identifier ascending. Limit to 5.

GOLD SQL:
WITH spend_chf AS (
    SELECT s.campaign_id, SUM(s.spend_amount) AS spend
    FROM campaign_daily_spend s
    WHERE s.spend_currency = 'CHF'
      AND EXTRACT(YEAR FROM s.spend_date) = 2025
    GROUP BY s.campaign_id
    HAVING SUM(s.spend_amount) >= 5000
),
rev AS (
    SELECT ca.campaign_id,
           SUM(o.total_amount * ca.attribution_weight) AS attributed_revenue
    FROM campaign_attributions ca
    JOIN g_orders o ON ca.order_id = o.order_id
    WHERE EXTRACT(YEAR FROM o.order_date) = 2025
      AND o.is_cancelled = FALSE
    GROUP BY ca.campaign_id
)
SELECT mc.campaign_id,
       mc.campaign_name,
       ROUND(s.spend::DOUBLE, 2) AS spend_chf,
       ROUND(COALESCE(r.attributed_revenue, 0)::DOUBLE, 2) AS attributed_revenue,
       ROUND((COALESCE(r.attributed_revenue, 0) / NULLIF(s.spend, 0))::DOUBLE, 4)
           AS return_on_spend
FROM spend_chf s
JOIN marketing_campaigns mc USING (campaign_id)
LEFT JOIN rev r USING (campaign_id)
ORDER BY return_on_spend DESC, mc.campaign_id
LIMIT 5

SYSTEM SQL:
WITH campaign_spend_chf AS (
    -- Calculate total spend in CHF for each campaign in 2025
    SELECT
        cds.campaign_id,
        SUM(
            CASE
                -- If spend currency is already CHF, use the amount directly
                WHEN cds.spend_currency = 'CHF' THEN cds.spend_amount
                -- Otherwise, convert using the exchange rate
                ELSE cds.spend_amount * cer.rate
            END
        ) AS total_chf_spend
    FROM campaign_daily_spend AS cds
    LEFT JOIN currency_exchange_rates AS cer
        -- Join with exchange rates to convert foreign currencies to CHF
        ON cds.spend_currency = cer.from_currency
        AND 'CHF' = cer.to_currency
        AND cds.spend_date = cer.rate_date
    WHERE
        -- Filter for spend records in 2025
        EXTRACT(YEAR FROM CAST(cds.spend_date AS DATE)) = 2025
    GROUP BY
        cds.campaign_id
),
campaign_attributed_revenue AS (
    -- Calculate total attributed revenue in CHF for each campaign from non-cancelled 2025 orders
    SELECT
        ca.campaign_id,
        SUM(go.total_amount * ca.attribution_weight) AS attributed_revenue
    FROM campaign_attributions AS ca
    JOIN g_orders AS go
        ON ca.order_id = go.order_id
    WHERE
        -- Filter for orders placed in 2025 and not cancelled
        EXTRACT(YEAR FROM CAST(go.order_date AS DATE)) = 2025
        AND go.is_cancelled = FALSE
    GROUP BY
        ca.campaign_id
)
SELECT
    mc.campaign_id,
    mc.campaign_name,
    ROUND(csc.total_chf_spend, 2) AS total_chf_spend,
    ROUND(car.attributed_revenue, 2) AS attributed_revenue,
    ROUND(car.attributed_revenue / NULLIF(csc.total_chf_spend, 0), 4) AS return_on_spend
FROM marketing_campaigns AS mc
JOIN campaign_spend_chf AS csc
    ON mc.campaign_id = csc.campaign_id
JOIN campaign_attributed_revenue AS car
    ON mc.campaign_id = car.campaign_id
WHERE
    -- Filter for campaigns with total CHF spend of at least 5,000 CHF
    csc.total_chf_spend >= 5000
ORDER BY
    return_on_spend DESC,
    mc.campaign_id ASC
LIMIT 5;

COMPARATOR VERDICT: Ordered mismatch: 0/5 positional matches

GOLD RESULT (first rows):
columns: ['campaign_id', 'campaign_name', 'spend_chf', 'attributed_revenue', 'return_on_spend']
['CMP-2025-003', 'Easter Promotion 2025', '8153.85', '22422.25', '2.7499']
['CMP-2025-015', 'Summer Collection 2025', '11242.1', '25971.36', '2.3102']
['CMP-2024-005', 'Retargeting Flash 2024', '6779.59', '15321.69', '2.26']
['CMP-2024-008', 'Summer Collection 2024', '19196.63', '28420.88', '1.4805']
['CMP-2025-014', 'Autumn Trends 2025', '8399.48', '11576.11', '1.3782']

SYSTEM RESULT (first rows):
columns: ['campaign_id', 'campaign_name', 'total_chf_spend', 'attributed_revenue', 'return_on_spend']
['CMP-2025-006', 'Easter Promotion 2025', '5701.0', '25679.38', '4.5044']
['CMP-2025-003', 'Easter Promotion 2025', '8153.85', '22422.25', '2.7499']
['CMP-2025-015', 'Summer Collection 2025', '11242.1', '25971.36', '2.3102']
['CMP-2024-005', 'Retargeting Flash 2024', '6779.59', '15321.69', '2.26']
['CMP-2024-008', 'Summer Collection 2024', '19196.63', '28420.88', '1.4805']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
