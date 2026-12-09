# FAILURE filip.004__ocg24__baseline__iter1

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: filip.004   DIFFICULTY: very_hard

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
WITH CampaignTotalSpendCHF AS (
    SELECT
        mc.campaign_id,
        mc.campaign_name,
        mc.channel,
        SUM(
            CASE
                WHEN cds.spend_currency = 'CHF' THEN cds.spend_amount
                ELSE cds.spend_amount * cer.rate
            END
        ) AS total_2025_ad_spend
    FROM campaign_daily_spend AS cds
    JOIN marketing_campaigns AS mc
        ON cds.campaign_id = mc.campaign_id
    LEFT JOIN currency_exchange_rates AS cer
        ON
            cds.spend_date = cer.rate_date
            AND cds.spend_currency = cer.from_currency
            AND cer.to_currency = 'CHF'
    WHERE
        EXTRACT(YEAR FROM cds.spend_date) = 2025
    GROUP BY
        mc.campaign_id,
        mc.campaign_name,
        mc.channel
),
NewCustomersAcquired AS (
    SELECT
        ca.campaign_id,
        COUNT(DISTINCT ca.customer_id) AS new_customers_count
    FROM campaign_attributions AS ca
    JOIN g_orders AS o
        ON
            ca.order_id = o.order_id
            AND ca.customer_id = o.customer_id
    WHERE
        o.nth_order = 1 -- First order for the customer
        AND EXTRACT(YEAR FROM o.order_date) = 2025 -- First order placed in 2025
    GROUP BY
        ca.campaign_id
)
SELECT
    cts.campaign_name,
    cts.channel,
    ROUND(cts.total_2025_ad_spend, 2) AS total_2025_ad_spend_chf,
    nca.new_customers_count,
    ROUND(cts.total_2025_ad_spend / nca.new_customers_count, 2) AS customer_acquisition_cost_chf
FROM CampaignTotalSpendCHF AS cts
JOIN NewCustomersAcquired AS nca
    ON cts.campaign_id = nca.campaign_id
WHERE
    nca.new_customers_count > 0 -- Restricted to campaigns with at least one newly acquired customer in 2025
ORDER BY
    customer_acquisition_cost_chf ASC
LIMIT 5;

COMPARATOR VERDICT: Mismatch: expected 5 rows, got 5 (3/5 rows matched)

GOLD RESULT (first rows):
columns: ['campaign_name', 'channel', 'total_spend', 'n_acquired', 'cac']
['Winter Clearance 2024', 'email', '1055.59', '6', '175.93']
['VIP Exclusive 2024', 'affiliate', '725.35', '4', '181.34']
['Valentine Specials 2025', 'email', '1889.67', '7', '269.95']
['Mothers Day 2025', 'email', '1459.09', '2', '729.55']
['Retargeting Flash 2024', 'display', '6779.59', '7', '968.51']

SYSTEM RESULT (first rows):
columns: ['campaign_name', 'channel', 'total_2025_ad_spend_chf', 'new_customers_count', 'customer_acquisition_cost_chf']
['Winter Clearance 2024', 'email', '1026.49', '6', '171.08']
['VIP Exclusive 2024', 'affiliate', '725.35', '4', '181.34']
['Valentine Specials 2025', 'email', '1835.8', '7', '262.26']
['Mothers Day 2025', 'email', '1459.09', '2', '729.54']
['Retargeting Flash 2024', 'display', '6779.59', '7', '968.51']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
