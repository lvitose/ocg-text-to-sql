# FAILURE ratko.018__ocg32__baseline__iter3

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: ratko.018   DIFFICULTY: very_hard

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
WITH campaign_spend_2025 AS (
    SELECT
        cds.campaign_id,
        SUM(
            CASE
                -- If spend currency is CHF, use amount directly
                WHEN cds.spend_currency = 'CHF' THEN cds.spend_amount
                -- Otherwise, join with exchange rates to convert to CHF
                -- If no rate is found for a non-CHF currency, assume 0 for spend contribution
                WHEN cer_spend.rate IS NOT NULL THEN cds.spend_amount * cer_spend.rate
                ELSE 0
            END
        ) AS total_chf_spend
    FROM
        campaign_daily_spend AS cds
    LEFT JOIN
        currency_exchange_rates AS cer_spend
        ON STRFTIME(cds.spend_date, '%Y-%m-%d') = STRFTIME(cer_spend.rate_date, '%Y-%m-%d')
        AND cds.spend_currency = cer_spend.from_currency
        AND cer_spend.to_currency = 'CHF'
    WHERE
        EXTRACT(YEAR FROM CAST(cds.spend_date AS DATE)) = 2025
    GROUP BY
        cds.campaign_id
),
campaign_attributed_revenue_2025 AS (
    SELECT
        ca.campaign_id,
        SUM(
            o.total_amount
            * ca.attribution_weight
            * (
                CASE
                    -- If order currency is CHF, use 1.0 multiplier
                    WHEN op.currency_code = 'CHF' THEN 1.0
                    -- Otherwise, join with exchange rates to convert to CHF
                    -- If no rate is found for a non-CHF currency, assume 0 for revenue contribution
                    WHEN cer_revenue.rate IS NOT NULL THEN cer_revenue.rate
                    ELSE 0
                END
            )
        ) AS attributed_revenue
    FROM
        campaign_attributions AS ca
    INNER JOIN
        g_orders AS o
        ON ca.order_id = o.order_id
    INNER JOIN
        g_order_properties AS op
        ON o.order_id = op.order_id
    LEFT JOIN
        currency_exchange_rates AS cer_revenue
        ON STRFTIME(o.order_date, '%Y-%m-%d') = STRFTIME(cer_revenue.rate_date, '%Y-%m-%d')
        AND op.currency_code = cer_revenue.from_currency
        AND cer_revenue.to_currency = 'CHF'
    WHERE
        EXTRACT(YEAR FROM CAST(o.order_date AS DATE)) = 2025
        AND o.is_cancelled = FALSE
    GROUP BY
        ca.campaign_id
)
SELECT
    m.campaign_id,
    m.campaign_name,
    ROUND(cs.total_chf_spend, 2) AS total_chf_spend,
    ROUND(COALESCE(car.attributed_revenue, 0), 2) AS attributed_revenue,
    ROUND(COALESCE(car.attributed_revenue, 0) / NULLIF(cs.total_chf_spend, 0), 4) AS return_on_spend
FROM
    marketing_campaigns AS m
INNER JOIN
    campaign_spend_2025 AS cs
    ON m.campaign_id = cs.campaign_id
LEFT JOIN
    campaign_attributed_revenue_2025 AS car
    ON m.campaign_id = car.campaign_id
WHERE
    cs.total_chf_spend >= 5000
ORDER BY
    return_on_spend DESC,
    m.campaign_id ASC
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
['CMP-2025-006', 'Easter Promotion 2025', '5701.0', '25455.81', '4.4651']
['CMP-2025-003', 'Easter Promotion 2025', '8153.85', '22187.9', '2.7212']
['CMP-2025-015', 'Summer Collection 2025', '11242.1', '25235.53', '2.2447']
['CMP-2024-005', 'Retargeting Flash 2024', '6779.59', '15115.62', '2.2296']
['CMP-2024-008', 'Summer Collection 2024', '19196.63', '28138.0', '1.4658']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
