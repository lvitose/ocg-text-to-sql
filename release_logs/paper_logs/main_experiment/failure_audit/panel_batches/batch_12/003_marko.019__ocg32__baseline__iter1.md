# FAILURE marko.019__ocg32__baseline__iter1

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: marko.019   DIFFICULTY: easy

QUESTION:
How many GDPR data subject requests did we receive in 2025?

GOLD SQL:
SELECT COUNT(*) AS n_requests
FROM data_subject_requests
WHERE EXTRACT(YEAR FROM submitted_at) = 2025

SYSTEM SQL:
SELECT
  COUNT(DISTINCT request_id) AS gdpr_requests_2025
FROM data_subject_requests
WHERE
  SUBSTR(legal_basis, 1, 4) = 'gdpr'
  AND EXTRACT(YEAR FROM submitted_at) = 2025;

COMPARATOR VERDICT: Values differ: 0/1 matched

GOLD RESULT (first rows):
columns: ['n_requests']
['56']

SYSTEM RESULT (first rows):
columns: ['gdpr_requests_2025']
['54']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
