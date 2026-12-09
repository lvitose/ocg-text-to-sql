# FAILURE marko.011__ocg24__baseline__iter2

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: marko.011   DIFFICULTY: very_hard

QUESTION:
For each department, compute the change in headcount from the end of 2024 to the end of 2025, and project the end-of-2026 headcount assuming the same year-over-year growth rate continues into the next year. Year-end headcount is defined as employees whose hire date falls on or before December 31 of that year and who were either still employed at year-end or terminated after December 31 of that year. For each department return the department name, the 2024 year-end headcount, the 2025 year-end headcount, the absolute change from 2024 to 2025 (positive for growth, negative for decline), the year-over-year growth rate as a percentage on a 0-100 scale rounded to 2 decimals, and the projected 2026 year-end headcount obtained by applying the same growth rate to the 2025 figure (do not round to whole employees — keep the fractional value rounded to 2 decimals). Order from the largest positive change (biggest growth) down to the largest negative change (biggest decline).

GOLD SQL:
WITH headcount AS (
    SELECT department,
           SUM(CASE WHEN hire_date <= DATE '2024-12-31'
                     AND (termination_date IS NULL OR termination_date > DATE '2024-12-31')
                    THEN 1 ELSE 0 END) AS hc_2024,
           SUM(CASE WHEN hire_date <= DATE '2025-12-31'
                     AND (termination_date IS NULL OR termination_date > DATE '2025-12-31')
                    THEN 1 ELSE 0 END) AS hc_2025
    FROM employees
    GROUP BY department
)
SELECT department,
       hc_2024,
       hc_2025,
       (hc_2025 - hc_2024) AS change_24_to_25,
       ROUND((100.0 * (hc_2025 - hc_2024) / NULLIF(hc_2024, 0))::DOUBLE, 2) AS rate_pct,
       ROUND((hc_2025 * (1.0 + (hc_2025 - hc_2024) * 1.0 / NULLIF(hc_2024, 0)))::DOUBLE, 2) AS projected_2026
FROM headcount
ORDER BY change_24_to_25 DESC

SYSTEM SQL:
WITH
-- CTE 1: Prepare employee data by casting date strings to DATE types
employee_dates AS (
    SELECT
        employee_id,
        department,
        CAST(hire_date AS DATE) AS hire_date,
        CAST(termination_date AS DATE) AS termination_date
    FROM
        employees
),
-- CTE 2: Calculate year-end headcount for 2024
-- An employee is counted if hired on or before 2024-12-31
-- AND was still employed at year-end (termination_date IS NULL) or terminated after year-end.
headcount_2024 AS (
    SELECT
        department,
        COUNT(employee_id) AS hc_2024
    FROM
        employee_dates
    WHERE
        hire_date <= '2024-12-31'
        AND (termination_date IS NULL OR termination_date > '2024-12-31')
    GROUP BY
        department
),
-- CTE 3: Calculate year-end headcount for 2025
-- An employee is counted if hired on or before 2025-12-31
-- AND was still employed at year-end (termination_date IS NULL) or terminated after year-end.
headcount_2025 AS (
    SELECT
        department,
        COUNT(employee_id) AS hc_2025
    FROM
        employee_dates
    WHERE
        hire_date <= '2025-12-31'
        AND (termination_date IS NULL OR termination_date > '2025-12-31')
    GROUP BY
        department
),
-- CTE 4: Combine headcounts for both years using a FULL OUTER JOIN
-- This ensures all departments from either year are included,
-- and assigns a headcount of 0 if a department did not exist in a given year.
combined_headcounts AS (
    SELECT
        COALESCE(h24.department, h25.department) AS department,
        COALESCE(h24.hc_2024, 0) AS hc_2024,
        COALESCE(h25.hc_2025, 0) AS hc_2025
    FROM
        headcount_2024 AS h24
    FULL OUTER JOIN
        headcount_2025 AS h25
        ON h24.department = h25.department
)
-- Final SELECT: Calculate the required metrics
SELECT
    department,
    hc_2024 AS "2024_year_end_headcount",
    hc_2025 AS "2025_year_end_headcount",
    (hc_2025 - hc_2024) AS absolute_change_2024_2025,
    -- Calculate the year-over-year growth rate as a percentage.
    -- If headcount_2024 was 0 and headcount_2025 is also 0, growth is 0%.
    -- If headcount_2024 was 0 and headcount_2025 is > 0, the growth rate is mathematically infinite and cannot be expressed as a finite percentage; hence NULL.
    -- Otherwise, calculate as (current - previous) / previous * 100.
    CASE
        WHEN hc_2024 = 0 AND hc_2025 = 0 THEN 0.00
        WHEN hc_2024 = 0 AND hc_2025 > 0 THEN NULL
        ELSE ROUND((hc_2025 - hc_2024)::FLOAT / hc_2024 * 100.0, 2)
    END AS yoy_growth_rate_percent,
    -- Project the 2026 year-end headcount by applying the 2024-2025 growth rate to the 2025 headcount.
    -- If growth rate is undefined (NULL), the projection is also NULL.
    -- Round fractional values to 2 decimals.
    CASE
        WHEN hc_2024 = 0 AND hc_2025 = 0 THEN 0.00
        WHEN hc_2024 = 0 AND hc_2025 > 0 THEN NULL
        ELSE ROUND(hc_2025 * (1 + (hc_2025 - hc_2024)::FLOAT / hc_2024), 2)
    END AS projected_2026_year_end_headcount
FROM
    combined_headcounts
ORDER BY
    absolute_change_2024_2025 DESC;

COMPARATOR VERDICT: Ordered mismatch: 4/8 positional matches

GOLD RESULT (first rows):
columns: ['department', 'hc_2024', 'hc_2025', 'change_24_to_25', 'rate_pct', 'projected_2026']
['operations', '54', '66', '12', '22.22', '80.67']
['customer_service', '15', '19', '4', '26.67', '24.07']
['sales', '9', '11', '2', '22.22', '13.44']
['engineering', '10', '12', '2', '20.0', '14.4']
['finance', '5', '6', '1', '20.0', '7.2']
... (8 rows in total)

SYSTEM RESULT (first rows):
columns: ['department', '2024_year_end_headcount', '2025_year_end_headcount', 'absolute_change_2024_2025', 'yoy_growth_rate_percent', 'projected_2026_year_end_headcount']
['operations', '54', '66', '12', '22.219999313354492', '80.66999816894531']
['customer_service', '15', '19', '4', '26.670000076293945', '24.06999969482422']
['engineering', '10', '12', '2', '20.0', '14.399999618530273']
['sales', '9', '11', '2', '22.219999313354492', '13.4399995803833']
['marketing', '6', '7', '1', '16.670000076293945', '8.170000076293945']
... (8 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
