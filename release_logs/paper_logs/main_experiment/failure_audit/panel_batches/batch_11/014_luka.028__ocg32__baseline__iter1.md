# FAILURE luka.028__ocg32__baseline__iter1

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: luka.028   DIFFICULTY: hard

QUESTION:
Which CRM lead source has the highest conversion rate, defined as the share of leads from that source that ultimately converted? Return the lead source, the number of leads, the number that converted, and the conversion rate rounded to 4 decimals. Order from highest rate to lowest.

GOLD SQL:
SELECT lead_source,
       COUNT(*) AS n_leads,
       SUM(CASE WHEN status = 'converted' THEN 1 ELSE 0 END) AS n_converted,
       ROUND(SUM(CASE WHEN status = 'converted' THEN 1 ELSE 0 END)::DOUBLE
             / NULLIF(COUNT(*), 0), 4) AS conversion_rate
FROM crm_leads
WHERE lead_source IS NOT NULL
GROUP BY lead_source
ORDER BY conversion_rate DESC

SYSTEM SQL:
WITH lead_summary_by_source AS (
    SELECT
        lead_source,
        COUNT(lead_id) AS total_leads,
        COUNT(CASE WHEN status = 'converted' THEN lead_id END) AS converted_leads
    FROM
        crm_leads
    WHERE
        is_deleted = FALSE
    GROUP BY
        lead_source
)
SELECT
    lead_source,
    total_leads,
    converted_leads,
    ROUND(CAST(converted_leads AS FLOAT) / NULLIF(total_leads, 0), 4) AS conversion_rate
FROM
    lead_summary_by_source
ORDER BY
    conversion_rate DESC, total_leads DESC;

COMPARATOR VERDICT: Ordered mismatch: 0/7 positional matches

GOLD RESULT (first rows):
columns: ['lead_source', 'n_leads', 'n_converted', 'conversion_rate']
['referral', '124', '57', '0.4597']
['event', '129', '57', '0.4419']
['web', '119', '47', '0.395']
['partner', '99', '39', '0.3939']
['trade_show', '118', '46', '0.3898']
... (7 rows in total)

SYSTEM RESULT (first rows):
columns: ['lead_source', 'total_leads', 'converted_leads', 'conversion_rate']
['referral', '120', '55', '0.45829999446868896']
['event', '127', '56', '0.4408999979496002']
['trade_show', '116', '46', '0.39660000801086426']
['web', '116', '46', '0.39660000801086426']
['partner', '95', '37', '0.3894999921321869']
... (7 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
