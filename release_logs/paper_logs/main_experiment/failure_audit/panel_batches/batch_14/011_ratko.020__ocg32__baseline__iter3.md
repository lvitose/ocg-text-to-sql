# FAILURE ratko.020__ocg32__baseline__iter3

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: ratko.020   DIFFICULTY: hard

QUESTION:
For each marketing channel, compare the revenue credited under a first-touch attribution model against the revenue credited under a last-touch attribution model, looking at non-cancelled orders placed in 2025. For each channel, return the channel name, the first-touch attributed revenue rounded to 2 decimals, and the last-touch attributed revenue rounded to 2 decimals. Treat each touchpoint's revenue contribution as its attribution weight times the order's gross total. Order alphabetically by channel.

GOLD SQL:
SELECT mc.channel,
       ROUND(SUM(CASE WHEN ca.attribution_type = 'first_touch'
                      THEN o.total_amount * ca.attribution_weight
                      ELSE 0 END)::DOUBLE, 2) AS first_touch_revenue,
       ROUND(SUM(CASE WHEN ca.attribution_type = 'last_touch'
                      THEN o.total_amount * ca.attribution_weight
                      ELSE 0 END)::DOUBLE, 2) AS last_touch_revenue
FROM campaign_attributions ca
JOIN marketing_campaigns mc USING (campaign_id)
JOIN g_orders o ON ca.order_id = o.order_id
WHERE EXTRACT(YEAR FROM o.order_date) = 2025
  AND o.is_cancelled = FALSE
  AND ca.attribution_type IN ('first_touch', 'last_touch')
GROUP BY mc.channel
ORDER BY mc.channel

SYSTEM SQL:
WITH base_orders AS (
    SELECT
        order_id,
        total_amount
    FROM
        g_orders
    WHERE
        is_cancelled = FALSE
        AND EXTRACT(YEAR FROM order_date) = 2025
),
first_touch_attributed_revenue AS (
    SELECT
        ca.utm_source AS channel,
        SUM(bo.total_amount * ca.attribution_weight) AS first_touch_revenue
    FROM
        base_orders AS bo
    INNER JOIN
        campaign_attributions AS ca
        ON bo.order_id = ca.order_id
    WHERE
        ca.attribution_type = 'first_touch'
    GROUP BY
        ca.utm_source
),
last_touch_attributed_revenue AS (
    SELECT
        ca.utm_source AS channel,
        SUM(bo.total_amount * ca.attribution_weight) AS last_touch_revenue
    FROM
        base_orders AS bo
    INNER JOIN
        campaign_attributions AS ca
        ON bo.order_id = ca.order_id
    WHERE
        ca.attribution_type = 'last_touch'
    GROUP BY
        ca.utm_source
)
SELECT
    COALESCE(ft.channel, lt.channel) AS channel_name,
    ROUND(COALESCE(ft.first_touch_revenue, 0), 2) AS first_touch_attributed_revenue,
    ROUND(COALESCE(lt.last_touch_revenue, 0), 2) AS last_touch_attributed_revenue
FROM
    first_touch_attributed_revenue AS ft
FULL OUTER JOIN
    last_touch_attributed_revenue AS lt
    ON ft.channel = lt.channel
ORDER BY
    channel_name;

COMPARATOR VERDICT: Ordered mismatch: 3/8 positional matches

GOLD RESULT (first rows):
columns: ['channel', 'first_touch_revenue', 'last_touch_revenue']
['affiliate', '650.82', '0.0']
['direct_mail', '3507.09', '13360.54']
['display', '4470.96', '1758.27']
['email', '20135.79', '6669.41']
['google_ads', '20307.91', '24365.93']
... (8 rows in total)

SYSTEM RESULT (first rows):
columns: ['channel_name', 'first_touch_attributed_revenue', 'last_touch_attributed_revenue']
['affiliate', '650.82', '0.0']
['direct_mail', '3507.09', '13360.54']
['display_network', '4470.96', '1758.27']
['facebook', '25011.64', '21741.52']
['google', '20307.91', '24365.93']
... (8 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
