# FAILURE filip.004__ocg32__baseline__iter3

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: filip.004   DIFFICULTY: very_hard

QUESTION:
Compute the customer acquisition cost (CAC) for each marketing campaign using only 2025 ad spend and customers whose first order was placed in 2025. Show the 5 most efficient campaigns (lowest CAC), restricted to campaigns with at least one newly acquired customer in 2025. Return the campaign name, the channel, the total 2025 ad spend rounded to 2 decimals, the count of newly acquired customers, and the CAC rounded to 2 decimals.

GOLD SQL:
WITH spend_2025 AS (
    SELECT campaign_id, SUM(spend_amount) AS total_spend
    FROM campaign_daily_spend
    WHERE EXTRACT(YEAR FROM spend_date) = 2025
    GROUP BY campaign_id
),
new_customers_2025 AS (
    SELECT ca.campaign_id,
           COUNT(DISTINCT ca.customer_id) AS n_acquired
    FROM campaign_attributions ca
    JOIN g_orders o ON ca.order_id = o.order_id
    WHERE o.nth_order = 1
      AND ca.customer_id IS NOT NULL
      AND EXTRACT(YEAR FROM o.order_date) = 2025
    GROUP BY ca.campaign_id
)
SELECT mc.campaign_name,
       mc.channel,
       ROUND(s.total_spend::DOUBLE, 2) AS total_spend,
       nc.n_acquired,
       ROUND((s.total_spend / NULLIF(nc.n_acquired, 0))::DOUBLE, 2) AS cac
FROM marketing_campaigns mc
JOIN spend_2025          s  ON s.campaign_id  = mc.campaign_id
JOIN new_customers_2025  nc ON nc.campaign_id = mc.campaign_id
WHERE nc.n_acquired > 0 AND s.total_spend > 0
ORDER BY cac ASC
LIMIT 5

SYSTEM SQL:
WITH campaign_spend_2025 AS (
    -- Calculate total ad spend for each campaign in 2025, converted to CHF
    SELECT
        cds.campaign_id,
        mc.campaign_name,
        mc.channel,
        SUM(
            CASE
                WHEN cds.spend_currency = 'CHF' THEN cds.spend_amount
                WHEN cer.rate IS NOT NULL THEN cds.spend_amount * cer.rate
                ELSE NULL -- If currency is not CHF and no exchange rate is found, treat spend as unconvertible for this sum
            END
        ) AS total_2025_spend_chf
    FROM
        campaign_daily_spend AS cds
    JOIN
        marketing_campaigns AS mc
        ON cds.campaign_id = mc.campaign_id
    LEFT JOIN
        currency_exchange_rates AS cer
        ON cds.spend_date = cer.rate_date
        AND cds.spend_currency = cer.from_currency
        AND cer.to_currency = 'CHF'
    WHERE
        EXTRACT(YEAR FROM cds.spend_date) = 2025
    GROUP BY
        cds.campaign_id,
        mc.campaign_name,
        mc.channel
),
new_customers_2025 AS (
    -- Identify distinct customers whose first order (nth_order = 1) was in 2025,
    -- was not cancelled, and was attributed to a campaign.
    SELECT DISTINCT
        go.customer_id,
        ca.campaign_id
    FROM
        g_orders AS go
    JOIN
        campaign_attributions AS ca
        ON go.order_id = ca.order_id
    WHERE
        go.nth_order = 1
        AND EXTRACT(YEAR FROM go.order_date) = 2025
        AND go.is_cancelled = FALSE
        AND ca.customer_id IS NOT NULL -- Ensure the customer is identified, not anonymous
),
campaign_new_customer_counts AS (
    -- Count the number of newly acquired customers for each campaign in 2025
    SELECT
        campaign_id,
        COUNT(DISTINCT customer_id) AS new_customer_count
    FROM
        new_customers_2025
    GROUP BY
        campaign_id
)
SELECT
    cs.campaign_name,
    cs.channel,
    ROUND(cs.total_2025_spend_chf, 2) AS total_2025_ad_spend,
    cnc.new_customer_count AS newly_acquired_customers_count,
    ROUND(cs.total_2025_spend_chf / NULLIF(cnc.new_customer_count, 0), 2) AS customer_acquisition_cost
FROM
    campaign_spend_2025 AS cs
JOIN
    campaign_new_customer_counts AS cnc
    ON cs.campaign_id = cnc.campaign_id
WHERE
    cnc.new_customer_count >= 1 -- Only include campaigns that acquired at least one new customer
    AND cs.total_2025_spend_chf IS NOT NULL -- Exclude campaigns if spend couldn't be fully converted or was zero
ORDER BY
    customer_acquisition_cost ASC
LIMIT 5;

COMPARATOR VERDICT: Mismatch: expected 5 rows, got 5 (1/5 rows matched)

GOLD RESULT (first rows):
columns: ['campaign_name', 'channel', 'total_spend', 'n_acquired', 'cac']
['Winter Clearance 2024', 'email', '1055.59', '6', '175.93']
['VIP Exclusive 2024', 'affiliate', '725.35', '4', '181.34']
['Valentine Specials 2025', 'email', '1889.67', '7', '269.95']
['Mothers Day 2025', 'email', '1459.09', '2', '729.55']
['Retargeting Flash 2024', 'display', '6779.59', '7', '968.51']

SYSTEM RESULT (first rows):
columns: ['campaign_name', 'channel', 'total_2025_ad_spend', 'newly_acquired_customers_count', 'customer_acquisition_cost']
['Winter Clearance 2024', 'email', '1026.49', '4', '256.62']
['Valentine Specials 2025', 'email', '1835.8', '6', '305.97']
['VIP Exclusive 2024', 'affiliate', '725.35', '2', '362.67']
['Mothers Day 2025', 'email', '1459.09', '2', '729.54']
['Retargeting Flash 2024', 'display', '6779.59', '5', '1355.92']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
