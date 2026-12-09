# FAILURE filip.016__ocg32__baseline__iter3

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: filip.016   DIFFICULTY: hard

QUESTION:
For each marketing channel, compute the return on advertising spend (ROAS) in the fourth quarter of 2025, defined as total last-touch attributed revenue from non-cancelled orders placed in that quarter, divided by the total ad spend over the same quarter. For ad spend, count only those daily spend records that were already booked in Swiss francs; do not attempt to convert spend recorded in any other currency. Only return channels that have at least one CHF-denominated spend record in the quarter (i.e., skip channels whose entire quarterly spend is in non-CHF currencies). Round the ROAS to 2 decimal places and order from highest to lowest, breaking ties on ROAS by channel name alphabetically ascending.

GOLD SQL:
WITH channel_revenue AS (
  SELECT mc.channel,
         SUM(go.total_amount * ca.attribution_weight) AS attributed_revenue
  FROM campaign_attributions ca
  JOIN marketing_campaigns mc ON ca.campaign_id = mc.campaign_id
  JOIN g_orders go ON ca.order_id = go.order_id
  WHERE go.order_date BETWEEN DATE '2025-10-01' AND DATE '2025-12-31'
    AND go.is_cancelled = FALSE
    AND ca.attribution_type = 'last_touch'
  GROUP BY mc.channel
),
channel_spend AS (
  SELECT mc.channel,
         SUM(cs.spend_amount) AS total_spend_chf
  FROM campaign_daily_spend cs
  JOIN marketing_campaigns mc ON cs.campaign_id = mc.campaign_id
  WHERE cs.spend_date BETWEEN DATE '2025-10-01' AND DATE '2025-12-31'
    AND cs.spend_currency = 'CHF'
  GROUP BY mc.channel
)
SELECT cr.channel,
       ROUND(cr.attributed_revenue / NULLIF(cs.total_spend_chf, 0), 2) AS roas
FROM channel_revenue cr
JOIN channel_spend cs ON cr.channel = cs.channel
ORDER BY roas DESC, cr.channel ASC

SYSTEM SQL:
WITH campaign_chf_spend_q4_2025 AS (
    SELECT
        cs.campaign_id,
        SUM(cs.spend_amount) AS total_chf_spend
    FROM campaign_daily_spend AS cs
    WHERE
        cs.spend_date BETWEEN '2025-10-01' AND '2025-12-31'
        AND cs.spend_currency = 'CHF'
    GROUP BY
        cs.campaign_id
    HAVING
        SUM(cs.spend_amount) > 0 -- Ensure only campaigns with actual CHF spend are considered
),
campaign_attributed_revenue_q4_2025 AS (
    SELECT
        ca.campaign_id,
        SUM(go.total_amount * ca.attribution_weight) AS attributed_revenue
    FROM campaign_attributions AS ca
    JOIN g_orders AS go
        ON ca.order_id = go.order_id
    WHERE
        go.order_date BETWEEN '2025-10-01' AND '2025-12-31' -- Orders placed in Q4 2025
        AND go.is_cancelled = FALSE
        AND ca.attribution_type = 'last_touch'
        AND ca.touchpoint_date BETWEEN '2025-10-01' AND '2025-12-31' -- Touchpoints also in Q4 2025
    GROUP BY
        ca.campaign_id
)
SELECT
    mc.channel,
    ROUND(
        COALESCE(SUM(car.attributed_revenue), 0) / NULLIF(SUM(ccs.total_chf_spend), 0),
        2
    ) AS roas
FROM marketing_campaigns AS mc
INNER JOIN campaign_chf_spend_q4_2025 AS ccs
    ON mc.campaign_id = ccs.campaign_id
LEFT JOIN campaign_attributed_revenue_q4_2025 AS car
    ON mc.campaign_id = car.campaign_id
GROUP BY
    mc.channel
ORDER BY
    roas DESC,
    mc.channel ASC;

COMPARATOR VERDICT: Ordered mismatch: 2/3 positional matches

GOLD RESULT (first rows):
columns: ['channel', 'roas']
['google_ads', '0.11']
['meta_ads', '0.06']
['organic_social', '0.06']

SYSTEM RESULT (first rows):
columns: ['channel', 'roas']
['google_ads', '0.08']
['meta_ads', '0.06']
['organic_social', '0.06']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
