# FAILURE ratko.018__ocg24__baseline__iter3

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: ratko.018   DIFFICULTY: very_hard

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
WITH CampaignSpend2025 AS (
    -- Calculate total CHF spend for each campaign in 2025
    -- and filter for campaigns with at least 5,000 CHF spend.
    SELECT
        cds.campaign_id,
        SUM(
            CASE
                -- If spend is already in CHF, use it directly
                WHEN cds.spend_currency = 'CHF' THEN cds.spend_amount
                -- If spend is in EUR, convert to CHF using the daily exchange rate
                WHEN cds.spend_currency = 'EUR' AND cer.rate IS NOT NULL THEN cds.spend_amount * cer.rate
                -- Fallback for unhandled currencies or missing rates - treat as 0 for spend calculation if rate is missing
                -- Although schema suggests only CHF/EUR for spend, so rate should be found for EUR.
                ELSE 0
            END
        ) AS total_chf_spend
    FROM
        campaign_daily_spend AS cds
    LEFT JOIN
        currency_exchange_rates AS cer
        ON CAST(cds.spend_date AS DATE) = cer.rate_date
        AND cds.spend_currency = cer.from_currency
        AND cer.to_currency = 'CHF'
    WHERE
        EXTRACT(YEAR FROM CAST(cds.spend_date AS DATE)) = 2025
    GROUP BY
        cds.campaign_id
    HAVING
        total_chf_spend >= 5000
),
AttributedRevenue2025 AS (
    -- Calculate total attributed revenue for each campaign from non-cancelled orders in 2025
    -- converting all order amounts to CHF.
    SELECT
        ca.campaign_id,
        SUM(
            -- Convert total_amount to CHF based on order_date and currency_code, then apply attribution_weight
            (
                CASE
                    -- If order currency is CHF, use total_amount directly
                    WHEN op.currency_code = 'CHF' THEN o.total_amount
                    -- If order currency is EUR, convert to CHF using the daily exchange rate
                    WHEN op.currency_code = 'EUR' AND cer_eur.rate IS NOT NULL THEN o.total_amount * cer_eur.rate
                    -- If order currency is USD, convert to CHF using the daily exchange rate
                    WHEN op.currency_code = 'USD' AND cer_usd.rate IS NOT NULL THEN o.total_amount * cer_usd.rate
                    -- Fallback for unhandled currencies or missing rates - treat as 0 for revenue contribution if rate is missing
                    ELSE 0
                END
            ) * ca.attribution_weight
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
        -- Join for EUR to CHF conversion for order revenue
        currency_exchange_rates AS cer_eur
        ON CAST(o.order_date AS DATE) = cer_eur.rate_date
        AND cer_eur.from_currency = 'EUR'
        AND cer_eur.to_currency = 'CHF'
        AND op.currency_code = 'EUR' -- Ensure this join only applies when the order currency is EUR
    LEFT JOIN
        -- Join for USD to CHF conversion for order revenue
        currency_exchange_rates AS cer_usd
        ON CAST(o.order_date AS DATE) = cer_usd.rate_date
        AND cer_usd.from_currency = 'USD'
        AND cer_usd.to_currency = 'CHF'
        AND op.currency_code = 'USD' -- Ensure this join only applies when the order currency is USD
    WHERE
        EXTRACT(YEAR FROM CAST(o.order_date AS DATE)) = 2025
        AND o.is_cancelled = FALSE
        AND ca.order_id IS NOT NULL -- Only consider attributions that led to a completed order
    GROUP BY
        ca.campaign_id
)
-- Combine spend and revenue to calculate ROAS
SELECT
    cs.campaign_id,
    mc.campaign_name,
    ROUND(cs.total_chf_spend, 2) AS total_chf_spend,
    ROUND(ar.attributed_revenue, 2) AS attributed_revenue,
    ROUND(ar.attributed_revenue / NULLIF(cs.total_chf_spend, 0), 4) AS return_on_ad_spend
FROM
    CampaignSpend2025 AS cs
INNER JOIN
    AttributedRevenue2025 AS ar
    ON cs.campaign_id = ar.campaign_id
INNER JOIN
    marketing_campaigns AS mc
    ON cs.campaign_id = mc.campaign_id
WHERE
    cs.total_chf_spend > 0 -- Ensure no division by zero, although the HAVING clause already enforces >= 5000
ORDER BY
    return_on_ad_spend DESC,
    cs.campaign_id ASC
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
columns: ['campaign_id', 'campaign_name', 'total_chf_spend', 'attributed_revenue', 'return_on_ad_spend']
['CMP-2025-006', 'Easter Promotion 2025', '5701.0', '25455.81', '4.4651']
['CMP-2025-003', 'Easter Promotion 2025', '8153.85', '22187.9', '2.7212']
['CMP-2025-015', 'Summer Collection 2025', '11242.1', '25235.53', '2.2447']
['CMP-2024-005', 'Retargeting Flash 2024', '6779.59', '15115.62', '2.2296']
['CMP-2024-008', 'Summer Collection 2024', '19196.63', '28138.0', '1.4658']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
