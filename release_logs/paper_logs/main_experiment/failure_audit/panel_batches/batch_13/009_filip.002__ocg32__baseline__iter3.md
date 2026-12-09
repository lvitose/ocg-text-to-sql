# FAILURE filip.002__ocg32__baseline__iter3

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: filip.002   DIFFICULTY: very_hard

QUESTION:
Identify the top 3 executives by total signed contract value in 2025, where a signed contract is any contract whose status is not 'draft' and whose signed date falls in 2025. For each executive return their full name (first name, space, last name), the total signed contract value rounded to 2 decimals, the number of contracts signed, and the number of CRM activities of type 'call' and of type 'email' they logged during 2025. Order from highest signed value to lowest.

GOLD SQL:
WITH execs AS (
    SELECT employee_id, first_name, last_name
    FROM employees WHERE role = 'executive'
),
contracts_2025 AS (
    SELECT signed_by_employee_id AS rep_id,
           SUM(value_total) AS total_contract_value,
           COUNT(*) AS n_contracts
    FROM crm_contracts
    WHERE status != 'draft'
      AND EXTRACT(YEAR FROM signed_date) = 2025
    GROUP BY signed_by_employee_id
),
activities AS (
    SELECT owner_id AS rep_id,
           SUM(CASE WHEN activity_type = 'call'  THEN 1 ELSE 0 END) AS n_calls,
           SUM(CASE WHEN activity_type = 'email' THEN 1 ELSE 0 END) AS n_emails
    FROM crm_activities
    WHERE EXTRACT(YEAR FROM activity_date) = 2025
    GROUP BY owner_id
)
SELECT e.first_name || ' ' || e.last_name AS rep_name,
       ROUND(COALESCE(c.total_contract_value, 0)::DOUBLE, 2) AS total_signed_value,
       COALESCE(c.n_contracts, 0) AS n_contracts,
       COALESCE(a.n_calls,  0) AS n_calls,
       COALESCE(a.n_emails, 0) AS n_emails
FROM execs e
LEFT JOIN contracts_2025 c ON c.rep_id = e.employee_id
LEFT JOIN activities     a ON a.rep_id = e.employee_id
ORDER BY total_signed_value DESC
LIMIT 3

SYSTEM SQL:
WITH signed_contracts_2025 AS (
    SELECT
        cc.signed_by_employee_id AS employee_id,
        cc.contract_id,
        -- Convert contract value to CHF using exchange rates.
        -- COALESCE handles cases where an explicit rate is not found (e.g., if currency_exchange_rates
        -- doesn't list CHF to CHF, it defaults to 1.0 for same-currency conversion).
        cc.value_total * COALESCE(cer.rate, 1.0) AS value_total_chf
    FROM crm_contracts AS cc
    LEFT JOIN currency_exchange_rates AS cer
        ON CAST(cc.signed_date AS DATE) = CAST(cer.rate_date AS DATE)
        AND cc.currency = cer.from_currency
        AND cer.to_currency = 'CHF'
    WHERE
        cc.status != 'draft'
        AND EXTRACT(YEAR FROM CAST(cc.signed_date AS DATE)) = 2025
),
total_contracts_value AS (
    SELECT
        employee_id,
        ROUND(SUM(value_total_chf), 2) AS total_signed_contract_value,
        COUNT(contract_id) AS num_contracts_signed
    FROM signed_contracts_2025
    GROUP BY
        employee_id
),
activity_calls_2025 AS (
    SELECT
        owner_id AS employee_id,
        COUNT(activity_id) AS num_calls
    FROM crm_activities
    WHERE
        activity_type = 'call'
        AND EXTRACT(YEAR FROM CAST(activity_date AS DATE)) = 2025
    GROUP BY
        owner_id
),
activity_emails_2025 AS (
    SELECT
        owner_id AS employee_id,
        COUNT(activity_id) AS num_emails
    FROM crm_activities
    WHERE
        activity_type = 'email'
        AND EXTRACT(YEAR FROM CAST(activity_date AS DATE)) = 2025
    GROUP BY
        owner_id
)
SELECT
    e.first_name || ' ' || e.last_name AS executive_full_name,
    COALESCE(tc.total_signed_contract_value, 0.00) AS total_signed_contract_value,
    COALESCE(tc.num_contracts_signed, 0) AS num_contracts_signed,
    COALESCE(ac.num_calls, 0) AS num_calls_logged,
    COALESCE(ae.num_emails, 0) AS num_emails_logged
FROM employees AS e
LEFT JOIN total_contracts_value AS tc
    ON e.employee_id = tc.employee_id
LEFT JOIN activity_calls_2025 AS ac
    ON e.employee_id = ac.employee_id
LEFT JOIN activity_emails_2025 AS ae
    ON e.employee_id = ae.employee_id
WHERE
    e.role = 'executive'
ORDER BY
    total_signed_contract_value DESC
LIMIT 3;

COMPARATOR VERDICT: Mismatch: expected 3 rows, got 3 (0/3 rows matched)

GOLD RESULT (first rows):
columns: ['rep_name', 'total_signed_value', 'n_contracts', 'n_calls', 'n_emails']
['Julie Blaser', '579416.98', '10', '40', '34']
['Jean-Claude Bachmann', '496021.82', '9', '15', '30']
['Thomas Gfeller', '413810.57', '12', '20', '33']

SYSTEM RESULT (first rows):
columns: ['executive_full_name', 'total_signed_contract_value', 'num_contracts_signed', 'num_calls_logged', 'num_emails_logged']
['Julie Blaser', '546059.72', '10', '40', '34']
['Jean-Claude Bachmann', '469704.56', '9', '15', '30']
['Thomas Gfeller', '402875.57', '12', '20', '33']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': True, 'issue': "Schema validation errors:\n- Column 'g' does not exist in table 'employees' — use manager_id instead"}, {'attempt': 2, 'validate_errors': True, 'issue': "Schema validation errors:\n- Column 'g' does not exist in table 'employees' — use manager_id instead"}, {'attempt': 3, 'validate_errors': True, 'issue': "Schema validation errors:\n- Column 'g' does not exist in table 'employees' — use manager_id instead"}, {'attempt': 4, 'validate_errors': True, 'issue': "Schema validation errors:\n- Column 'g' does not exist in table 'employees' — use manager_id instead"}, {'attempt': 5, 'validate_errors': True, 'issue': "Schema validation errors:\n- Column 'g' does not exist in table 'employees' — use manager_id instead", 'exhausted': True}]
