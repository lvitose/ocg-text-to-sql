# FAILURE luka.022__ocg32__baseline__iter2

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: luka.022   DIFFICULTY: hard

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
WITH daily_spend_chf AS (
    SELECT
        mcs.campaign_id,
        mcs.platform,
        mcs.spend_date,
        mcs.spend_amount * COALESCE(cer.rate, 1.0) AS spend_amount_chf -- COALESCE with 1.0 to handle cases where currency is already CHF or no rate exists (though rates for CHF->CHF should be 1.0)
    FROM campaign_daily_spend AS mcs
    LEFT JOIN currency_exchange_rates AS cer
        ON mcs.spend_date = cer.rate_date
        AND mcs.spend_currency = cer.from_currency
        AND cer.to_currency = 'CHF'
    WHERE
        EXTRACT(YEAR FROM CAST(mcs.spend_date AS DATE)) = 2025
)
SELECT
    mc.channel,
    ROUND(SUM(dsc.spend_amount_chf), 2) AS total_spend_chf
FROM daily_spend_chf AS dsc
INNER JOIN marketing_campaigns AS mc
    ON dsc.campaign_id = mc.campaign_id
GROUP BY
    mc.channel
ORDER BY
    total_spend_chf DESC;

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
columns: ['channel', 'total_spend_chf']
['google_ads', '316013.61']
['meta_ads', '304697.79']
['organic_social', '37221.55']
['direct_mail', '19641.58']
['tiktok_ads', '19196.63']
... (8 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
