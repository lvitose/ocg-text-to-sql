# FAILURE marko.011__ocg32__baseline__iter2

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: marko.011   DIFFICULTY: very_hard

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
WITH headcount_2024 AS (
    -- Calculate year-end 2024 headcount for each department
    SELECT
        e.department,
        COUNT(e.employee_id) AS count_2024
    FROM
        employees AS e
    WHERE
        e.hire_date <= '2024-12-31'
        AND (e.termination_date IS NULL OR e.termination_date > '2024-12-31')
    GROUP BY
        e.department
),
headcount_2025 AS (
    -- Calculate year-end 2025 headcount for each department
    SELECT
        e.department,
        COUNT(e.employee_id) AS count_2025
    FROM
        employees AS e
    WHERE
        e.hire_date <= '2025-12-31'
        AND (e.termination_date IS NULL OR e.termination_date > '2025-12-31')
    GROUP BY
        e.department
),
combined_headcounts AS (
    -- Combine 2024 and 2025 headcounts, handling departments that might not exist in both years
    SELECT
        COALESCE(h2024.department, h2025.department) AS department,
        COALESCE(h2024.count_2024, 0) AS headcount_2024,
        COALESCE(h2025.count_2025, 0) AS headcount_2025
    FROM
        headcount_2024 AS h2024
    FULL OUTER JOIN
        headcount_2025 AS h2025 ON h2024.department = h2025.department
)
SELECT
    c.department,
    c.headcount_2024,
    c.headcount_2025,
    (c.headcount_2025 - c.headcount_2024) AS absolute_change_2024_2025,
    ROUND(
        (CAST(c.headcount_2025 AS FLOAT) - c.headcount_2024) * 100.0 / NULLIF(c.headcount_2024, 0),
        2
    ) AS growth_rate_percent,
    ROUND(
        c.headcount_2025 * (
            1 + (CAST(c.headcount_2025 AS FLOAT) - c.headcount_2024) / NULLIF(c.headcount_2024, 0)
        ),
        2
    ) AS projected_headcount_2026
FROM
    combined_headcounts AS c
ORDER BY
    absolute_change_2024_2025 DESC;

COMPARATOR VERDICT: Ordered mismatch: 5/8 positional matches

GOLD RESULT (first rows):
columns: ['department', 'hc_2024', 'hc_2025', 'change_24_to_25', 'rate_pct', 'projected_2026']
['operations', '54', '66', '12', '22.22', '80.67']
['customer_service', '15', '19', '4', '26.67', '24.07']
['sales', '9', '11', '2', '22.22', '13.44']
['engineering', '10', '12', '2', '20.0', '14.4']
['finance', '5', '6', '1', '20.0', '7.2']
... (8 rows in total)

SYSTEM RESULT (first rows):
columns: ['department', 'headcount_2024', 'headcount_2025', 'absolute_change_2024_2025', 'growth_rate_percent', 'projected_headcount_2026']
['operations', '54', '66', '12', '22.219999313354492', '80.66999816894531']
['customer_service', '15', '19', '4', '26.670000076293945', '24.06999969482422']
['sales', '9', '11', '2', '22.219999313354492', '13.4399995803833']
['engineering', '10', '12', '2', '20.0', '14.399999618530273']
['hr', '4', '5', '1', '25.0', '6.25']
... (8 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
