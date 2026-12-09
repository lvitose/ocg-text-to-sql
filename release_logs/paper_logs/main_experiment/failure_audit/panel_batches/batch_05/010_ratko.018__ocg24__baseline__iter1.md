# FAILURE ratko.018__ocg24__baseline__iter1

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: ratko.018   DIFFICULTY: very_hard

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
    SELECT
        cds.campaign_id,
        mc.campaign_name,
        SUM(cds.spend_amount * cer.rate) AS total_chf_spend
    FROM
        campaign_daily_spend AS cds
    JOIN
        marketing_campaigns AS mc
        ON cds.campaign_id = mc.campaign_id
    JOIN
        currency_exchange_rates AS cer
        ON cds.spend_date = cer.rate_date
        AND cds.spend_currency = cer.from_currency
        AND cer.to_currency = 'CHF'
    WHERE
        EXTRACT(YEAR FROM cds.spend_date) = 2025
    GROUP BY
        cds.campaign_id,
        mc.campaign_name
    HAVING
        -- Filter for campaigns with at least 5,000 CHF total spend
        SUM(cds.spend_amount * cer.rate) >= 5000
),
AttributedRevenue2025 AS (
    -- Calculate attributed revenue for each campaign from non-cancelled orders in 2025
    SELECT
        ca.campaign_id,
        SUM(go.total_amount * ca.attribution_weight) AS attributed_revenue
    FROM
        campaign_attributions AS ca
    JOIN
        g_orders AS go
        ON ca.order_id = go.order_id
    WHERE
        EXTRACT(YEAR FROM go.order_date) = 2025
        AND go.is_cancelled = FALSE
        AND ca.order_id IS NOT NULL -- Only consider actual attributed orders
    GROUP BY
        ca.campaign_id
)
SELECT
    cs.campaign_id,
    cs.campaign_name,
    ROUND(cs.total_chf_spend, 2) AS total_chf_spend,
    ROUND(ar.attributed_revenue, 2) AS attributed_revenue,
    ROUND(ar.attributed_revenue / cs.total_chf_spend, 4) AS return_on_ad_spend
FROM
    CampaignSpend2025 AS cs
JOIN
    AttributedRevenue2025 AS ar
    ON cs.campaign_id = ar.campaign_id
WHERE
    -- Ensure total spend is positive to avoid division by zero (already covered by HAVING >= 5000 but good for robustness)
    cs.total_chf_spend > 0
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
['CMP-2025-006', 'Easter Promotion 2025', '5701.0', '25679.38', '4.5044']
['CMP-2025-035', 'Spring Sale 2025', '10251.26', '8105.43', '0.7907']
['CMP-2025-049', 'Black Friday 2025', '39734.13', '18900.33', '0.4757']
['CMP-2025-010', 'Winter Clearance 2025', '12163.94', '5080.17', '0.4176']
['CMP-2025-023', 'Retargeting Flash 2025', '7689.19', '2884.04', '0.3751']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
