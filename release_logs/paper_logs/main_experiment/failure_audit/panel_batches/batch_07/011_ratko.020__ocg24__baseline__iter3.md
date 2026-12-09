# FAILURE ratko.020__ocg24__baseline__iter3

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: ratko.020   DIFFICULTY: hard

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
WITH
  attributed_revenue_by_model AS (
    SELECT
      ca.utm_source,
      ca.attribution_type,
      (o.total_amount * ca.attribution_weight) AS attributed_revenue_amount
    FROM g_orders AS o
    INNER JOIN campaign_attributions AS ca
      ON o.order_id = ca.order_id
    WHERE
      o.is_cancelled = FALSE
      AND EXTRACT(YEAR FROM o.order_date) = 2025
      AND ca.utm_source IS NOT NULL
      AND ca.attribution_type IN ('first_touch', 'last_touch')
  )
SELECT
  utm_source AS channel,
  ROUND(SUM(CASE WHEN attribution_type = 'first_touch' THEN attributed_revenue_amount ELSE 0 END), 2) AS first_touch_revenue,
  ROUND(SUM(CASE WHEN attribution_type = 'last_touch' THEN attributed_revenue_amount ELSE 0 END), 2) AS last_touch_revenue
FROM attributed_revenue_by_model
GROUP BY
  utm_source
ORDER BY
  channel;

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
columns: ['channel', 'first_touch_revenue', 'last_touch_revenue']
['affiliate', '650.82', '0.0']
['direct_mail', '3507.09', '13360.54']
['display_network', '4470.96', '1758.27']
['facebook', '25011.64', '21741.52']
['google', '20307.91', '24365.93']
... (8 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
