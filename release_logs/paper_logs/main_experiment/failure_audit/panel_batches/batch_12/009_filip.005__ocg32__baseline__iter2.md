# FAILURE filip.005__ocg32__baseline__iter2

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: filip.005   DIFFICULTY: hard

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
WITH chf_spend_2025 AS (
    -- Calculate total spend in CHF for each marketing channel in 2025
    SELECT
        mc.channel,
        SUM(cds.spend_amount) AS total_chf_spend
    FROM campaign_daily_spend AS cds
    INNER JOIN marketing_campaigns AS mc
        ON cds.campaign_id = mc.campaign_id
    WHERE
        EXTRACT(YEAR FROM cds.spend_date) = 2025
        AND cds.spend_currency = 'CHF'
    GROUP BY
        mc.channel
),
new_customers_2025_last_touch AS (
    -- Count distinct new customers whose first order was in 2025 and last-touch attributed to a channel
    SELECT
        mc.channel,
        COUNT(DISTINCT ca.customer_id) AS new_customer_count
    FROM campaign_attributions AS ca
    INNER JOIN g_orders AS go
        ON ca.order_id = go.order_id
    INNER JOIN marketing_campaigns AS mc
        ON ca.campaign_id = mc.campaign_id
    WHERE
        ca.customer_id IS NOT NULL -- Only count identified customers
        AND ca.order_id IS NOT NULL -- Only count attributed orders
        AND ca.attribution_type = 'last_touch' -- Last-touch attribution model
        AND EXTRACT(YEAR FROM ca.touchpoint_date) = 2025 -- Attribution happened in 2025
        AND go.nth_order = 1 -- This was the customer's very first order
        AND go.is_cancelled = FALSE -- Order was not cancelled
        AND EXTRACT(YEAR FROM go.order_date) = 2025 -- First order date was in 2025
    GROUP BY
        mc.channel
)
SELECT
    COALESCE(s.channel, nc.channel) AS channel,
    COALESCE(nc.new_customer_count, 0) AS new_customers_attributed,
    ROUND(
        COALESCE(s.total_chf_spend, 0) / NULLIF(COALESCE(nc.new_customer_count, 0), 0),
        2
    ) AS customer_acquisition_cost_chf
FROM chf_spend_2025 AS s
FULL OUTER JOIN new_customers_2025_last_touch AS nc
    ON s.channel = nc.channel
ORDER BY
    customer_acquisition_cost_chf ASC,
    channel ASC;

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
columns: ['channel', 'new_customers_attributed', 'customer_acquisition_cost_chf']
['email', '1', '1459.09']
['display', '1', '6779.59']
['tiktok_ads', '2', '9598.31']
['organic_social', '2', '13485.15']
['meta_ads', '8', '32159.31']
... (8 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
