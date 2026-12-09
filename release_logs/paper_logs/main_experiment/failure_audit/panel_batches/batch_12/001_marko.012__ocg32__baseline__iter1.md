# FAILURE marko.012__ocg32__baseline__iter1

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: marko.012   DIFFICULTY: very_hard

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
WITH attributed_margin_by_campaign AS (
    SELECT
        ca.campaign_id,
        SUM(o.total_margin_gross * ca.attribution_weight) AS attributed_margin
    FROM
        g_orders AS o
    JOIN
        campaign_attributions AS ca
        ON o.order_id = ca.order_id
    WHERE
        o.is_cancelled = FALSE
        AND EXTRACT(YEAR FROM CAST(ca.touchpoint_date AS DATE)) = 2025
    GROUP BY
        ca.campaign_id
),
total_spend_by_campaign AS (
    SELECT
        cds.campaign_id,
        SUM(cds.spend_amount) AS total_spend
    FROM
        campaign_daily_spend AS cds
    WHERE
        EXTRACT(YEAR FROM CAST(cds.spend_date AS DATE)) = 2025
    GROUP BY
        cds.campaign_id
)
SELECT
    mc.target_audience,
    ROUND(SUM(COALESCE(am.attributed_margin, 0)), 2) AS total_attributed_margin_2025,
    ROUND(SUM(COALESCE(ts.total_spend, 0)), 2) AS total_campaign_spend_2025,
    ROUND(SUM(COALESCE(am.attributed_margin, 0)) - SUM(COALESCE(ts.total_spend, 0)), 2) AS profit_2025
FROM
    marketing_campaigns AS mc
LEFT JOIN
    attributed_margin_by_campaign AS am
    ON mc.campaign_id = am.campaign_id
LEFT JOIN
    total_spend_by_campaign AS ts
    ON mc.campaign_id = ts.campaign_id
WHERE
    am.campaign_id IS NOT NULL OR ts.campaign_id IS NOT NULL -- Only include target audiences that had attributed margin or spend in 2025
GROUP BY
    mc.target_audience
ORDER BY
    profit_2025 DESC;

COMPARATOR VERDICT: Ordered mismatch: 0/7 positional matches

GOLD RESULT (first rows):
columns: ['target_audience', 'margin', 'spend', 'profit']
['new_customers', '14248.44', '26923.17', '-12674.73']
['geo_ch', '10847.06', '27253.15', '-16406.09']
['lapsed', '7762.3', '40969.78', '-33207.48']
['all', '11922.73', '73764.48', '-61841.75']
['geo_de', '59339.68', '165685.47', '-106345.79']
... (7 rows in total)

SYSTEM RESULT (first rows):
columns: ['target_audience', 'total_attributed_margin_2025', 'total_campaign_spend_2025', 'profit_2025']
['new_customers', '14471.74', '26923.17', '-12451.43']
['geo_ch', '12056.27', '27253.15', '-15196.88']
['lapsed', '7111.51', '40969.78', '-33858.27']
['all', '11775.81', '73764.48', '-61988.67']
['geo_de', '57910.95', '165685.47', '-107774.52']
... (7 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
