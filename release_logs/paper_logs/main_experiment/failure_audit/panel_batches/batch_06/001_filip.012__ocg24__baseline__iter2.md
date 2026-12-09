# FAILURE filip.012__ocg24__baseline__iter2

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: filip.012   DIFFICULTY: very_hard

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
WITH
-- First, filter for incidents that meet the criteria:
-- - Severity is 'sev2_major'
-- - Both detection and resolution occurred in the year 2025
-- - The incident must have been resolved (resolved_at is not NULL)
filtered_sev2_incidents AS (
    SELECT
        incident_id,
        CAST(detected_at AS TIMESTAMP) AS detected_timestamp,
        CAST(resolved_at AS TIMESTAMP) AS resolved_timestamp
    FROM
        application_incidents
    WHERE
        severity = 'sev2_major'
        AND EXTRACT(YEAR FROM CAST(detected_at AS TIMESTAMP)) = 2025
        AND EXTRACT(YEAR FROM CAST(resolved_at AS TIMESTAMP)) = 2025
        AND resolved_at IS NOT NULL
),
-- Calculate the time-to-resolve in hours for each filtered incident
incident_durations AS (
    SELECT
        incident_id,
        DATE_DIFF('second', detected_timestamp, resolved_timestamp) / 3600.0 AS time_to_resolve_hours
    FROM
        filtered_sev2_incidents
)
-- Finally, compute the median, count, and average of these durations
SELECT
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY time_to_resolve_hours), 2) AS median_mean_time_to_resolve_hours,
    ROUND(COUNT(incident_id)::NUMERIC, 2) AS incident_count,
    ROUND(AVG(time_to_resolve_hours), 2) AS average_time_to_resolve_hours
FROM
    incident_durations;

COMPARATOR VERDICT: Values differ: 1/3 matched

GOLD RESULT (first rows):
columns: ['n_incidents', 'median_hours', 'avg_hours']
['4', '2.6', '3.4']

SYSTEM RESULT (first rows):
columns: ['median_mean_time_to_resolve_hours', 'incident_count', 'average_time_to_resolve_hours']
['2.6', '4.00', '3.4']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
