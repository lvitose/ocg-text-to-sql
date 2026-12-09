# FAILURE filip.012__ocg32__baseline__iter1

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: filip.012   DIFFICULTY: very_hard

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
WITH filtered_sev2_incidents AS (
    SELECT
        incident_id,
        CAST(detected_at AS TIMESTAMP) AS detected_timestamp,
        CAST(resolved_at AS TIMESTAMP) AS resolved_timestamp
    FROM
        application_incidents
    WHERE
        severity = 'sev2_major'
        AND EXTRACT(YEAR FROM CAST(detected_at AS DATE)) = 2025
        AND EXTRACT(YEAR FROM CAST(resolved_at AS DATE)) = 2025
        AND resolved_at IS NOT NULL -- Only include incidents that have been resolved
)
SELECT
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY DATE_DIFF('hour', detected_timestamp, resolved_timestamp)), 2) AS median_time_to_resolve_hours,
    ROUND(CAST(COUNT(incident_id) AS DOUBLE), 2) AS incident_count,
    ROUND(AVG(DATE_DIFF('hour', detected_timestamp, resolved_timestamp)), 2) AS average_time_to_resolve_hours
FROM
    filtered_sev2_incidents;

COMPARATOR VERDICT: Values differ: 0/3 matched

GOLD RESULT (first rows):
columns: ['n_incidents', 'median_hours', 'avg_hours']
['4', '2.6', '3.4']

SYSTEM RESULT (first rows):
columns: ['median_time_to_resolve_hours', 'incident_count', 'average_time_to_resolve_hours']
['2.5', '4.0', '3.5']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': True, 'issue': 'Schema validation errors:\n- DuckDB error: Catalog Error: Type with name FLOAT64 does not exist!'}, {'attempt': 2, 'validate_errors': False, 'issue': None}]
