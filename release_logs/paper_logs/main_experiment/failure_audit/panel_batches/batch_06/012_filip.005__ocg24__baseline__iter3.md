# FAILURE filip.005__ocg24__baseline__iter3

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: filip.005   DIFFICULTY: hard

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
WITH ChannelSpendCHF AS (
    -- Step 1: Calculate total CHF spend for each channel in 2025
    SELECT
        mc.channel,
        SUM(cds.spend_amount) AS total_spend_chf
    FROM campaign_daily_spend AS cds
    JOIN marketing_campaigns AS mc
        ON cds.campaign_id = mc.campaign_id
    WHERE
        EXTRACT(YEAR FROM cds.spend_date) = 2025
        AND cds.spend_currency = 'CHF'
    GROUP BY
        mc.channel
),
NewCustomersAttributed AS (
    -- Step 2: Count distinct newly-acquired customers whose first order in 2025 was last-touch attributed to a channel
    SELECT
        mc.channel,
        COUNT(DISTINCT go.customer_id) AS new_customers_count
    FROM g_orders AS go
    JOIN campaign_attributions AS ca
        ON go.order_id = ca.order_id
    JOIN marketing_campaigns AS mc
        ON ca.campaign_id = mc.campaign_id
    WHERE
        go.is_cancelled = FALSE -- Only non-cancelled orders
        AND go.nth_order = 1 -- Customer's very first order
        AND EXTRACT(YEAR FROM go.order_date) = 2025 -- First order placed in 2025
        AND ca.attribution_type = 'last_touch' -- Last-touch attribution model
    GROUP BY
        mc.channel
)
-- Step 3 & 4: Combine the data, calculate CAC, and order the results
SELECT
    cs.channel,
    COALESCE(nca.new_customers_count, 0) AS new_customers_attributed,
    ROUND(cs.total_spend_chf / NULLIF(nca.new_customers_count, 0), 2) AS customer_acquisition_cost_chf
FROM ChannelSpendCHF AS cs
LEFT JOIN NewCustomersAttributed AS nca
    ON cs.channel = nca.channel
ORDER BY
    customer_acquisition_cost_chf ASC,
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
columns: ['channel', 'new_customers_attributed', 'customer_acquisition_cost_chf']
['email', '1', '1459.09']
['display', '1', '6779.59']
['tiktok_ads', '2', '9598.31']
['organic_social', '2', '13485.15']
['meta_ads', '8', '32159.31']
... (8 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
