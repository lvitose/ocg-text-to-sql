# FAILURE filip.016__ocg32__baseline__iter1

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: filip.016   DIFFICULTY: hard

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
WITH q4_2025_chf_spend AS (
    -- Calculate total CHF ad spend for each campaign in Q4 2025
    SELECT
        mc.channel,
        cds.campaign_id,
        SUM(cds.spend_amount) AS total_chf_spend
    FROM campaign_daily_spend AS cds
    JOIN marketing_campaigns AS mc
        ON cds.campaign_id = mc.campaign_id
    WHERE
        cds.spend_date BETWEEN '2025-10-01' AND '2025-12-31'
        AND cds.spend_currency = 'CHF'
    GROUP BY
        mc.channel,
        cds.campaign_id
),
q4_2025_last_touch_attributed_revenue AS (
    -- Calculate total last-touch attributed revenue for each campaign from non-cancelled orders in Q4 2025
    SELECT
        mc.channel,
        ca.campaign_id,
        SUM(go.total_amount * ca.attribution_weight) AS attributed_revenue
    FROM g_orders AS go
    JOIN campaign_attributions AS ca
        ON go.order_id = ca.order_id
    JOIN marketing_campaigns AS mc
        ON ca.campaign_id = mc.campaign_id
    WHERE
        go.is_cancelled = FALSE
        AND go.order_date BETWEEN '2025-10-01' AND '2025-12-31'
        AND ca.attribution_type = 'last_touch'
    GROUP BY
        mc.channel,
        ca.campaign_id
)
SELECT
    spend.channel,
    ROUND(
        SUM(COALESCE(revenue.attributed_revenue, 0)) / NULLIF(SUM(spend.total_chf_spend), 0),
        2
    ) AS roas
FROM q4_2025_chf_spend AS spend
LEFT JOIN q4_2025_last_touch_attributed_revenue AS revenue
    ON spend.campaign_id = revenue.campaign_id
GROUP BY
    spend.channel
ORDER BY
    roas DESC,
    spend.channel ASC;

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
