# FAILURE marko.012__ocg32__baseline__iter2

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: marko.012   DIFFICULTY: very_hard

QUESTION:
Which target audience reacts best to our marketing campaigns in 2025 in terms of profit, where profit is defined as the attributed margin from those campaigns minus the campaigns' total spend? For each target audience compute: the total attributed margin from non-cancelled orders during 2025 (each order's gross margin is apportioned across its campaign touchpoints using the attribution weight), the total campaign spend during 2025 (sum the spend amounts at face value, do not convert currencies), and the profit (margin minus spend). Round each monetary value to 2 decimals. Order from highest profit to lowest.

GOLD SQL:
WITH audience_margin AS (
    SELECT mc.target_audience,
           SUM(o.total_margin_gross * ca.attribution_weight) AS attributed_margin
    FROM campaign_attributions ca
    JOIN marketing_campaigns mc ON mc.campaign_id = ca.campaign_id
    JOIN g_orders o ON o.order_id = ca.order_id
    WHERE o.is_cancelled = FALSE
      AND EXTRACT(YEAR FROM o.order_date) = 2025
    GROUP BY mc.target_audience
),
audience_spend AS (
    SELECT mc.target_audience,
           SUM(cds.spend_amount) AS total_spend
    FROM campaign_daily_spend cds
    JOIN marketing_campaigns mc ON mc.campaign_id = cds.campaign_id
    WHERE EXTRACT(YEAR FROM cds.spend_date) = 2025
    GROUP BY mc.target_audience
)
SELECT am.target_audience,
       ROUND(am.attributed_margin::DOUBLE, 2) AS margin,
       ROUND(asp.total_spend::DOUBLE, 2) AS spend,
       ROUND((am.attributed_margin - asp.total_spend)::DOUBLE, 2) AS profit
FROM audience_margin am
JOIN audience_spend asp ON asp.target_audience = am.target_audience
ORDER BY profit DESC

SYSTEM SQL:
WITH attributed_margin_2025 AS (
    SELECT
        mc.target_audience,
        ROUND(SUM(go.total_margin_gross * ca.attribution_weight), 2) AS attributed_margin
    FROM g_orders AS go
    INNER JOIN campaign_attributions AS ca
        ON go.order_id = ca.order_id
    INNER JOIN marketing_campaigns AS mc
        ON ca.campaign_id = mc.campaign_id
    WHERE
        go.is_cancelled = FALSE
        AND EXTRACT(YEAR FROM go.order_date) = 2025
        AND EXTRACT(YEAR FROM ca.touchpoint_date) = 2025 -- Ensure attribution date is also in 2025
    GROUP BY
        mc.target_audience
),
total_spend_2025 AS (
    SELECT
        mc.target_audience,
        ROUND(SUM(cds.spend_amount), 2) AS total_spend
    FROM campaign_daily_spend AS cds
    INNER JOIN marketing_campaigns AS mc
        ON cds.campaign_id = mc.campaign_id
    WHERE
        EXTRACT(YEAR FROM cds.spend_date) = 2025
    GROUP BY
        mc.target_audience
)
SELECT
    COALESCE(am.target_audience, ts.target_audience) AS target_audience,
    COALESCE(am.attributed_margin, 0.00) AS attributed_margin,
    COALESCE(ts.total_spend, 0.00) AS total_campaign_spend,
    ROUND(COALESCE(am.attributed_margin, 0.00) - COALESCE(ts.total_spend, 0.00), 2) AS profit
FROM attributed_margin_2025 AS am
FULL OUTER JOIN total_spend_2025 AS ts
    ON am.target_audience = ts.target_audience
ORDER BY
    profit DESC;

COMPARATOR VERDICT: Ordered mismatch: 2/7 positional matches

GOLD RESULT (first rows):
columns: ['target_audience', 'margin', 'spend', 'profit']
['new_customers', '14248.44', '26923.17', '-12674.73']
['geo_ch', '10847.06', '27253.15', '-16406.09']
['lapsed', '7762.3', '40969.78', '-33207.48']
['all', '11922.73', '73764.48', '-61841.75']
['geo_de', '59339.68', '165685.47', '-106345.79']
... (7 rows in total)

SYSTEM RESULT (first rows):
columns: ['target_audience', 'attributed_margin', 'total_campaign_spend', 'profit']
['new_customers', '14025.98', '26923.17', '-12897.19']
['geo_ch', '10847.06', '27253.15', '-16406.09']
['lapsed', '7111.51', '40969.78', '-33858.27']
['all', '11777.89', '73764.48', '-61986.59']
['geo_de', '57550.17', '165685.47', '-108135.3']
... (7 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
