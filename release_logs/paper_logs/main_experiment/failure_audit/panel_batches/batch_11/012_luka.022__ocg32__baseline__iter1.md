# FAILURE luka.022__ocg32__baseline__iter1

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: luka.022   DIFFICULTY: hard

QUESTION:
What was our total advertising spend in 2025, broken down by marketing channel? Return the channel and the total spend rounded to 2 decimals. Order from highest spend to lowest.

GOLD SQL:
SELECT mc.channel,
       ROUND(SUM(s.spend_amount)::DOUBLE, 2) AS total_spend
FROM campaign_daily_spend  s
JOIN marketing_campaigns mc ON s.campaign_id = mc.campaign_id
WHERE EXTRACT(YEAR FROM s.spend_date) = 2025
GROUP BY mc.channel
ORDER BY total_spend DESC

SYSTEM SQL:
WITH daily_spend_converted AS (
    SELECT
        mc.channel,
        cds.spend_amount,
        cds.spend_currency,
        cds.spend_date,
        CASE
            WHEN cds.spend_currency = 'CHF' THEN cds.spend_amount
            ELSE cds.spend_amount * cer.rate
        END AS spend_amount_chf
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
        EXTRACT(YEAR FROM CAST(cds.spend_date AS DATE)) = 2025
)
SELECT
    channel,
    ROUND(SUM(spend_amount_chf), 2) AS total_spend
FROM
    daily_spend_converted
GROUP BY
    channel
ORDER BY
    total_spend DESC;

COMPARATOR VERDICT: Ordered mismatch: 7/8 positional matches

GOLD RESULT (first rows):
columns: ['channel', 'total_spend']
['google_ads', '317172.41']
['meta_ads', '306199.17']
['organic_social', '37539.74']
['direct_mail', '19641.58']
['tiktok_ads', '19196.63']
... (8 rows in total)

SYSTEM RESULT (first rows):
columns: ['channel', 'total_spend']
['google_ads', '316013.61']
['meta_ads', '304697.79']
['organic_social', '37221.55']
['direct_mail', '19641.58']
['tiktok_ads', '19196.63']
... (8 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
