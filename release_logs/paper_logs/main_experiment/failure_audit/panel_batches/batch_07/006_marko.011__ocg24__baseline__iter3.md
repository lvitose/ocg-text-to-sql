# FAILURE marko.011__ocg24__baseline__iter3

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: marko.011   DIFFICULTY: very_hard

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
-- CTE 1: Prepare employee data with proper date types for comparison
employee_dates AS (
    SELECT
        employee_id,
        department,
        CAST(hire_date AS DATE) AS hire_date,
        CAST(termination_date AS DATE) AS termination_date
    FROM employees
),

-- CTE 2: Calculate headcount at the end of 2024 for each department
-- An employee is counted if hired on or before 2024-12-31 AND
-- either not terminated OR terminated after 2024-12-31.
headcount_2024 AS (
    SELECT
        department,
        COUNT(employee_id) AS hc_2024
    FROM employee_dates
    WHERE
        hire_date <= '2024-12-31'
        AND (termination_date IS NULL OR termination_date > '2024-12-31')
    GROUP BY department
),

-- CTE 3: Calculate headcount at the end of 2025 for each department
-- An employee is counted if hired on or before 2025-12-31 AND
-- either not terminated OR terminated after 2025-12-31.
headcount_2025 AS (
    SELECT
        department,
        COUNT(employee_id) AS hc_2025
    FROM employee_dates
    WHERE
        hire_date <= '2025-12-31'
        AND (termination_date IS NULL OR termination_date > '2025-12-31')
    GROUP BY department
),

-- CTE 4: Combine 2024 and 2025 headcounts, ensuring all departments are included
-- Coalesce NULL headcounts to 0 for departments that might not exist in one of the years
department_headcounts AS (
    SELECT
        COALESCE(h2024.department, h2025.department) AS department,
        COALESCE(h2024.hc_2024, 0) AS hc_2024,
        COALESCE(h2025.hc_2025, 0) AS hc_2025
    FROM headcount_2024 h2024
    FULL OUTER JOIN headcount_2025 h2025
        ON h2024.department = h2025.department
)

-- Final SELECT: Compute change, year-over-year growth rate, and projected 2026 headcount
SELECT
    department,
    hc_2024 AS "2024_year_end_headcount",
    hc_2025 AS "2025_year_end_headcount",
    (hc_2025 - hc_2024) AS "absolute_change_2024_to_2025",
    -- Calculate year-over-year growth rate as a percentage, rounded to 2 decimals
    -- Handle division by zero if 2024 headcount was 0
    ROUND(
        100.0 * (hc_2025 - hc_2024) / NULLIF(hc_2024, 0),
        2
    ) AS "yoy_growth_rate_percent",
    -- Project 2026 headcount by applying the same growth rate to 2025 headcount, rounded to 2 decimals
    -- If 2024 headcount was 0, the growth rate is undefined, so the projection will be NULL
    ROUND(
        hc_2025 * (1 + (hc_2025 - hc_2024) * 1.0 / NULLIF(hc_2024, 0)),
        2
    ) AS "projected_2026_headcount"
FROM department_headcounts
ORDER BY "absolute_change_2024_to_2025" DESC;

COMPARATOR VERDICT: Ordered mismatch: 6/8 positional matches

GOLD RESULT (first rows):
columns: ['department', 'hc_2024', 'hc_2025', 'change_24_to_25', 'rate_pct', 'projected_2026']
['operations', '54', '66', '12', '22.22', '80.67']
['customer_service', '15', '19', '4', '26.67', '24.07']
['engineering', '10', '12', '2', '20.0', '14.4']
['sales', '9', '11', '2', '22.22', '13.44']
['marketing', '6', '7', '1', '16.67', '8.17']
... (8 rows in total)

SYSTEM RESULT (first rows):
columns: ['department', '2024_year_end_headcount', '2025_year_end_headcount', 'absolute_change_2024_to_2025', 'yoy_growth_rate_percent', 'projected_2026_headcount']
['operations', '54', '66', '12', '22.22', '80.67']
['customer_service', '15', '19', '4', '26.67', '24.07']
['sales', '9', '11', '2', '22.22', '13.44']
['engineering', '10', '12', '2', '20.0', '14.4']
['marketing', '6', '7', '1', '16.67', '8.17']
... (8 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
