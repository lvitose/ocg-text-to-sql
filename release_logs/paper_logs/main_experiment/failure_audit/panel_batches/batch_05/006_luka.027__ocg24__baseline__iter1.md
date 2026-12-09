# FAILURE luka.027__ocg24__baseline__iter1

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: luka.027   DIFFICULTY: hard

QUESTION:
Compare the return on advertising spend (ROAS) of the Google Ads channel and the Meta Ads channel in 2025. For each of the two channels, return the channel, the total ad spend, the total attributed revenue from non-cancelled orders, and the ROAS (attributed revenue divided by spend) rounded to 4 decimals. Round monetary values to 2 decimals. Order alphabetically by channel name.

GOLD SQL:
WITH spend_2025 AS (
    SELECT mc.channel, SUM(s.spend_amount) AS spend
    FROM campaign_daily_spend  s
    JOIN marketing_campaigns mc ON s.campaign_id = mc.campaign_id
    WHERE EXTRACT(YEAR FROM s.spend_date) = 2025
      AND mc.channel IN ('google_ads', 'meta_ads')
    GROUP BY mc.channel
),
revenue_2025 AS (
    SELECT mc.channel,
           SUM(o.total_amount * ca.attribution_weight) AS attributed_revenue
    FROM campaign_attributions ca
    JOIN marketing_campaigns mc ON ca.campaign_id = mc.campaign_id
    JOIN g_orders o ON ca.order_id = o.order_id
    WHERE EXTRACT(YEAR FROM o.order_date) = 2025
      AND o.is_cancelled = FALSE
      AND mc.channel IN ('google_ads', 'meta_ads')
    GROUP BY mc.channel
)
SELECT s.channel,
       ROUND(s.spend::DOUBLE, 2) AS spend,
       ROUND(COALESCE(r.attributed_revenue, 0)::DOUBLE, 2) AS attributed_revenue,
       ROUND((COALESCE(r.attributed_revenue, 0) / NULLIF(s.spend, 0))::DOUBLE, 4) AS roas
FROM spend_2025 s
LEFT JOIN revenue_2025 r ON r.channel = s.channel
ORDER BY s.channel

SYSTEM SQL:
WITH SpendData AS (
    SELECT
        mc.channel,
        SUM(
            CASE
                -- If spend currency is CHF, use amount directly
                WHEN cds.spend_currency = 'CHF' THEN cds.spend_amount
                -- If spend currency is not CHF, convert to CHF using exchange rate
                -- Assumes that exchange rates are available for all spend dates and currencies
                ELSE cds.spend_amount * cer.rate
            END
        ) AS total_ad_spend_chf
    FROM campaign_daily_spend AS cds
    JOIN marketing_campaigns AS mc
        ON cds.campaign_id = mc.campaign_id
    LEFT JOIN currency_exchange_rates AS cer
        ON
            cds.spend_date = cer.rate_date
            AND cds.spend_currency = cer.from_currency
            AND cer.to_currency = 'CHF'
    WHERE
        EXTRACT(YEAR FROM cds.spend_date) = 2025
        AND mc.channel IN ('google_ads', 'meta_ads')
    GROUP BY
        mc.channel
),
AttributedRevenueData AS (
    SELECT
        mc.channel,
        SUM(go.total_amount * ca.attribution_weight) AS total_attributed_revenue
    FROM campaign_attributions AS ca
    JOIN g_orders AS go
        ON ca.order_id = go.order_id
    JOIN marketing_campaigns AS mc
        ON ca.campaign_id = mc.campaign_id
    WHERE
        EXTRACT(YEAR FROM ca.touchpoint_date) = 2025
        AND go.is_cancelled = FALSE -- Filter for non-cancelled orders
        AND mc.channel IN ('google_ads', 'meta_ads')
    GROUP BY
        mc.channel
)
SELECT
    sd.channel,
    ROUND(sd.total_ad_spend_chf, 2) AS total_ad_spend,
    ROUND(ard.total_attributed_revenue, 2) AS total_attributed_revenue,
    ROUND(ard.total_attributed_revenue / NULLIF(sd.total_ad_spend_chf, 0), 4) AS roas
FROM SpendData AS sd
JOIN AttributedRevenueData AS ard
    ON sd.channel = ard.channel
ORDER BY
    sd.channel;

COMPARATOR VERDICT: Ordered mismatch: 0/2 positional matches

GOLD RESULT (first rows):
columns: ['channel', 'spend', 'attributed_revenue', 'roas']
['google_ads', '317172.41', '117078.64', '0.3691']
['meta_ads', '306199.17', '161773.17', '0.5283']

SYSTEM RESULT (first rows):
columns: ['channel', 'total_ad_spend', 'total_attributed_revenue', 'roas']
['google_ads', '316013.61', '115843.31', '0.3666']
['meta_ads', '304697.79', '166553.3', '0.5466']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
