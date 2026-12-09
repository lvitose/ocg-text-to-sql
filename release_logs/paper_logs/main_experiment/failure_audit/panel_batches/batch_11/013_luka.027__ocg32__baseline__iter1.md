# FAILURE luka.027__ocg32__baseline__iter1

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: luka.027   DIFFICULTY: hard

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
WITH campaign_spend AS (
    SELECT
        mc.channel,
        SUM(cds.spend_amount) AS total_ad_spend
    FROM marketing_campaigns AS mc
    JOIN campaign_daily_spend AS cds
        ON mc.campaign_id = cds.campaign_id
    WHERE
        EXTRACT(YEAR FROM cds.spend_date) = 2025
        AND mc.channel IN ('google_ads', 'meta_ads')
    GROUP BY
        mc.channel
), attributed_revenue AS (
    SELECT
        mc.channel,
        SUM(go.total_amount * ca.attribution_weight) AS total_attributed_revenue
    FROM campaign_attributions AS ca
    JOIN marketing_campaigns AS mc
        ON ca.campaign_id = mc.campaign_id
    JOIN g_orders AS go
        ON ca.order_id = go.order_id
    WHERE
        EXTRACT(YEAR FROM ca.touchpoint_date) = 2025
        AND EXTRACT(YEAR FROM go.order_date) = 2025
        AND go.is_cancelled = FALSE
        AND mc.channel IN ('google_ads', 'meta_ads')
    GROUP BY
        mc.channel
)
SELECT
    cs.channel,
    ROUND(cs.total_ad_spend, 2) AS total_ad_spend,
    ROUND(ar.total_attributed_revenue, 2) AS total_attributed_revenue,
    ROUND(ar.total_attributed_revenue / NULLIF(cs.total_ad_spend, 0), 4) AS roas
FROM campaign_spend AS cs
LEFT JOIN attributed_revenue AS ar
    ON cs.channel = ar.channel
ORDER BY
    cs.channel;

COMPARATOR VERDICT: Ordered mismatch: 1/2 positional matches

GOLD RESULT (first rows):
columns: ['channel', 'spend', 'attributed_revenue', 'roas']
['google_ads', '317172.41', '117078.64', '0.3691']
['meta_ads', '306199.17', '161773.17', '0.5283']

SYSTEM RESULT (first rows):
columns: ['channel', 'total_ad_spend', 'total_attributed_revenue', 'roas']
['google_ads', '317172.41', '112582.91', '0.355']
['meta_ads', '306199.17', '160300.22', '0.5235']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
