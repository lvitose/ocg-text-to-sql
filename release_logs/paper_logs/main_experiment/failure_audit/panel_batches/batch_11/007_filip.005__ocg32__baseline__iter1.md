# FAILURE filip.005__ocg32__baseline__iter1

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: filip.005   DIFFICULTY: hard

QUESTION:
For each marketing channel in 2025, compute the customer acquisition cost in Swiss francs, defined as total channel spend across the year (counting only the daily spend records that were already booked in Swiss francs; do not convert any other currency) divided by the number of distinct customers whose very first ever non-cancelled order took place in 2025 and was last-touch attributed to that channel. Return — in this exact column order — the channel, the number of newly-acquired customers attributed to that channel, and the customer acquisition cost in Swiss francs rounded to 2 decimal places. Order rows from lowest CAC to highest, breaking ties on CAC by channel name alphabetically ascending.

GOLD SQL:
WITH new_customers AS (
  SELECT mc.channel,
         COUNT(DISTINCT ca.customer_id) AS new_customer_count
  FROM campaign_attributions ca
  JOIN marketing_campaigns mc ON ca.campaign_id = mc.campaign_id
  JOIN g_orders go ON ca.order_id = go.order_id
  WHERE go.order_year = 2025
    AND go.nth_order = 1
    AND go.is_cancelled = FALSE
    AND ca.attribution_type = 'last_touch'
  GROUP BY mc.channel
),
channel_spend AS (
  SELECT mc.channel,
         SUM(cs.spend_amount) AS total_spend_chf
  FROM campaign_daily_spend cs
  JOIN marketing_campaigns mc ON cs.campaign_id = mc.campaign_id
  WHERE EXTRACT(YEAR FROM cs.spend_date) = 2025
    AND cs.spend_currency = 'CHF'
  GROUP BY mc.channel
)
SELECT nc.channel,
       nc.new_customer_count,
       ROUND(cs.total_spend_chf / NULLIF(nc.new_customer_count, 0), 2) AS cac_chf
FROM new_customers nc
JOIN channel_spend cs ON nc.channel = cs.channel
ORDER BY cac_chf ASC

SYSTEM SQL:
WITH chf_channel_spend_2025 AS (
    SELECT
        mc.channel,
        SUM(cds.spend_amount) AS total_chf_spend
    FROM
        campaign_daily_spend AS cds
    INNER JOIN
        marketing_campaigns AS mc
        ON cds.campaign_id = mc.campaign_id
    WHERE
        EXTRACT(YEAR FROM CAST(cds.spend_date AS DATE)) = 2025
        AND cds.spend_currency = 'CHF'
    GROUP BY
        mc.channel
),
new_customers_last_touch_attributed_2025 AS (
    SELECT DISTINCT
        o.customer_id,
        mc.channel
    FROM
        g_orders AS o
    INNER JOIN
        campaign_attributions AS ca
        ON o.order_id = ca.order_id
    INNER JOIN
        marketing_campaigns AS mc
        ON ca.campaign_id = mc.campaign_id
    WHERE
        EXTRACT(YEAR FROM CAST(o.order_date AS DATE)) = 2025 -- Order placed in 2025
        AND o.is_cancelled = FALSE                             -- Non-cancelled order
        AND o.nth_order = 1                                    -- Very first ever order for this customer
        AND ca.attribution_type = 'last_touch'                 -- Last-touch attributed
),
newly_acquired_customers_by_channel AS (
    SELECT
        channel,
        COUNT(DISTINCT customer_id) AS newly_acquired_customers_count
    FROM
        new_customers_last_touch_attributed_2025
    GROUP BY
        channel
)
SELECT
    cs.channel,
    COALESCE(nac.newly_acquired_customers_count, 0) AS newly_acquired_customers_count,
    ROUND(cs.total_chf_spend / NULLIF(COALESCE(nac.newly_acquired_customers_count, 0), 0), 2) AS customer_acquisition_cost_chf
FROM
    chf_channel_spend_2025 AS cs
LEFT JOIN -- Use LEFT JOIN to ensure all channels with spend are included, even if they acquired no new customers
    newly_acquired_customers_by_channel AS nac
    ON cs.channel = nac.channel
ORDER BY
    customer_acquisition_cost_chf ASC NULLS LAST, -- Channels with no acquired customers (CAC is NULL) will be listed last
    cs.channel ASC;

COMPARATOR VERDICT: Ordered mismatch: expected 6 rows, got 8 (6/6 positional matches)

GOLD RESULT (first rows):
columns: ['channel', 'new_customer_count', 'cac_chf']
['email', '1', '1459.09']
['display', '1', '6779.59']
['tiktok_ads', '2', '9598.31']
['organic_social', '2', '13485.15']
['meta_ads', '8', '32159.31']
... (6 rows in total)

SYSTEM RESULT (first rows):
columns: ['channel', 'newly_acquired_customers_count', 'customer_acquisition_cost_chf']
['email', '1', '1459.09']
['display', '1', '6779.59']
['tiktok_ads', '2', '9598.31']
['organic_social', '2', '13485.15']
['meta_ads', '8', '32159.31']
... (8 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
