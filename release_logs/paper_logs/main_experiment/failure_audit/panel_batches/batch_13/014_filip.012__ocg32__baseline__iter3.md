# FAILURE filip.012__ocg32__baseline__iter3

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: filip.012   DIFFICULTY: very_hard

QUESTION:
For sev2-major application incidents that were detected and resolved during 2025, what is the median mean-time-to-resolve in hours? Also return the count of such incidents and the average time-to-resolve in hours, both rounded to 2 decimals.

GOLD SQL:
SELECT COUNT(*) AS n_incidents,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP
             (ORDER BY (JULIAN(resolved_at) - JULIAN(detected_at)) * 24)::DOUBLE, 2)
         AS median_hours,
       ROUND(AVG((JULIAN(resolved_at) - JULIAN(detected_at)) * 24)::DOUBLE, 2)
         AS avg_hours
FROM application_incidents
WHERE severity = 'sev2_major'
  AND resolved_at IS NOT NULL
  AND EXTRACT(YEAR FROM detected_at) = 2025
  AND EXTRACT(YEAR FROM resolved_at) = 2025

SYSTEM SQL:
WITH IncidentDurations AS (
    SELECT
        DATE_DIFF('hour', CAST(ai.detected_at AS TIMESTAMP), CAST(ai.resolved_at AS TIMESTAMP)) AS time_to_resolve_hours
    FROM
        application_incidents AS ai
    WHERE
        ai.severity = 'sev2_major'
        AND ai.resolved_at IS NOT NULL
        AND EXTRACT(YEAR FROM CAST(ai.detected_at AS DATE)) = 2025
        AND EXTRACT(YEAR FROM CAST(ai.resolved_at AS DATE)) = 2025
)
SELECT
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY time_to_resolve_hours), 2) AS median_time_to_resolve_hours,
    ROUND(AVG(time_to_resolve_hours), 2) AS average_time_to_resolve_hours,
    COUNT(time_to_resolve_hours) AS incident_count
FROM
    IncidentDurations;

COMPARATOR VERDICT: Values differ: 0/3 matched

GOLD RESULT (first rows):
columns: ['n_incidents', 'median_hours', 'avg_hours']
['4', '2.6', '3.4']

SYSTEM RESULT (first rows):
columns: ['median_time_to_resolve_hours', 'average_time_to_resolve_hours', 'incident_count']
['2.5', '3.5', '4']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
