# FAILURE luka.027__ocg32__baseline__iter2

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: luka.027   DIFFICULTY: hard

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
WITH daily_spend_chf AS (
    -- Calculate daily ad spend in CHF, converting from other currencies using exchange rates
    SELECT
        spend.campaign_id,
        spend.spend_date,
        spend.spend_currency,
        spend.spend_amount * COALESCE(ex.rate, 1.0) AS spend_amount_chf
    FROM campaign_daily_spend AS spend
    LEFT JOIN currency_exchange_rates AS ex
        ON strftime('%Y-%m-%d', spend.spend_date) = strftime('%Y-%m-%d', ex.rate_date)
        AND spend.spend_currency = ex.from_currency
        AND ex.to_currency = 'CHF'
    WHERE
        EXTRACT(YEAR FROM spend.spend_date) = 2025
),
spend_by_channel AS (
    -- Aggregate total ad spend by the main marketing channel (Google Ads, Meta Ads) for 2025
    SELECT
        CASE
            WHEN mc.channel = 'google_ads' THEN 'Google Ads'
            WHEN mc.channel = 'meta_ads' THEN 'Meta Ads'
            -- Add other channels if needed, but question specifies only these two
        END AS channel,
        SUM(ds.spend_amount_chf) AS total_ad_spend_chf
    FROM daily_spend_chf AS ds
    JOIN marketing_campaigns AS mc
        ON ds.campaign_id = mc.campaign_id
    WHERE
        mc.channel IN ('google_ads', 'meta_ads')
    GROUP BY 1
),
attributed_revenue_by_channel AS (
    -- Calculate total attributed revenue for non-cancelled orders by marketing channel for 2025
    SELECT
        CASE
            WHEN mc.channel = 'google_ads' THEN 'Google Ads'
            WHEN mc.channel = 'meta_ads' THEN 'Meta Ads'
            -- Add other channels if needed
        END AS channel,
        SUM(go.total_amount * ca.attribution_weight) AS total_attributed_revenue_chf
    FROM campaign_attributions AS ca
    JOIN marketing_campaigns AS mc
        ON ca.campaign_id = mc.campaign_id
    JOIN g_orders AS go
        ON ca.order_id = go.order_id
    WHERE
        EXTRACT(YEAR FROM ca.touchpoint_date) = 2025
        AND mc.channel IN ('google_ads', 'meta_ads')
        AND go.is_cancelled = FALSE -- Only count revenue from non-cancelled orders
    GROUP BY 1
)
-- Final selection, joining spend and revenue to calculate ROAS
SELECT
    sbc.channel,
    ROUND(sbc.total_ad_spend_chf, 2) AS total_ad_spend,
    ROUND(ar.total_attributed_revenue_chf, 2) AS total_attributed_revenue,
    ROUND(ar.total_attributed_revenue_chf / NULLIF(sbc.total_ad_spend_chf, 0), 4) AS roas
FROM spend_by_channel AS sbc
JOIN attributed_revenue_by_channel AS ar
    ON sbc.channel = ar.channel
ORDER BY sbc.channel ASC;

COMPARATOR VERDICT: Ordered mismatch: 0/2 positional matches

GOLD RESULT (first rows):
columns: ['channel', 'spend', 'attributed_revenue', 'roas']
['google_ads', '317172.41', '117078.64', '0.3691']
['meta_ads', '306199.17', '161773.17', '0.5283']

SYSTEM RESULT (first rows):
columns: ['channel', 'total_ad_spend', 'total_attributed_revenue', 'roas']
['Google Ads', '316013.61', '115843.31', '0.3666']
['Meta Ads', '304697.79', '166553.3', '0.5466']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
