# FAILURE marko.011__ocg24__agent__iter1

TIER: OCG-24   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 1   QUESTION ID: marko.011   DIFFICULTY: very_hard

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
  headcount_2024 AS (
    SELECT
      department,
      COUNT(employee_id) AS headcount_2024
    FROM employees
    WHERE
      hire_date <= '2024-12-31'
      AND (
        termination_date IS NULL
        OR termination_date > '2024-12-31'
      )
    GROUP BY
      department
  ),
  headcount_2025 AS (
    SELECT
      department,
      COUNT(employee_id) AS headcount_2025
    FROM employees
    WHERE
      hire_date <= '2025-12-31'
      AND (
        termination_date IS NULL
        OR termination_date > '2025-12-31'
      )
    GROUP BY
      department
  ),
  department_headcounts AS (
    SELECT
      COALESCE(h2024.department, h2025.department) AS department,
      COALESCE(h2024.headcount_2024, 0) AS headcount_2024,
      COALESCE(h2025.headcount_2025, 0) AS headcount_2025
    FROM headcount_2024 AS h2024
    FULL OUTER JOIN headcount_2025 AS h2025
      ON h2024.department = h2025.department
  )
SELECT
  department,
  headcount_2024,
  headcount_2025,
  (headcount_2025 - headcount_2024) AS absolute_change_2024_2025,
  ROUND(
    CASE
      WHEN headcount_2024 = 0
      THEN 0
      ELSE (
        (headcount_2025 - headcount_2024) * 100.0 / headcount_2024
      )
    END,
    2
  ) AS growth_rate_percent_2024_2025,
  ROUND(
    headcount_2025 * (
      1 + CASE
        WHEN headcount_2024 = 0
        THEN 0
        ELSE (headcount_2025 - headcount_2024) * 1.0 / headcount_2024
      END
    ),
    2
  ) AS projected_headcount_2026
FROM department_headcounts
ORDER BY
  absolute_change_2024_2025 DESC;

COMPARATOR VERDICT: Ordered mismatch: 6/8 positional matches

GOLD RESULT (first rows):
columns: ['department', 'hc_2024', 'hc_2025', 'change_24_to_25', 'rate_pct', 'projected_2026']
['operations', '54', '66', '12', '22.22', '80.67']
['customer_service', '15', '19', '4', '26.67', '24.07']
['engineering', '10', '12', '2', '20.0', '14.4']
['sales', '9', '11', '2', '22.22', '13.44']
['hr', '4', '5', '1', '25.0', '6.25']
... (8 rows in total)

SYSTEM RESULT (first rows):
columns: ['department', 'headcount_2024', 'headcount_2025', 'absolute_change_2024_2025', 'growth_rate_percent_2024_2025', 'projected_headcount_2026']
['operations', '54', '66', '12', '22.22', '80.67']
['customer_service', '15', '19', '4', '26.67', '24.07']
['engineering', '10', '12', '2', '20.0', '14.4']
['sales', '9', '11', '2', '22.22', '13.44']
['hr', '4', '5', '1', '25.0', '6.25']
... (8 rows in total)

TOOL CALLS MADE BY THE AGENT (2):
- get_table_columns({"compact": false, "table_name": "employees"})
- validate_sql() [forced by harness]

GOLD COLUMNS NOT PRESENT IN THE SEED (computed): none — every gold column was in the seed

RETRIEVAL SEED THE AGENT RECEIVED:
=== Database Overview ===
24 tables available:
  application_incidents (14 cols, grain: incident_id) — Production application incidents tracking system outages, degradations
  campaign_attributions (12 cols, grain: attribution_id) — Multi-touch attribution linking web sessions and orders to marketing c
  campaign_daily_spend (8 cols, grain: spend_date + campaign_id + platform) — Daily advertising spend per campaign per platform. One row per (campai
  currency_exchange_rates (5 cols, grain: rate_date + from_currency + to_currency) — Daily foreign exchange rates used to convert amounts between currencie
  data_subject_requests (13 cols, grain: request_id) — Data subject requests submitted by customers under GDPR (European Unio
  employees (13 cols, grain: employee_id) — Company employees including warehouse workers, customer support agents
  g_customer_analytics (49 cols, grain: customer_id) — Customer profile combining demographics, contact information, and life
  g_order_items (30 cols, grain: order_id + line_item_number) — Order line items including products, vouchers, shipping costs, and ret
  g_order_properties (10 cols, grain: order_id) — Order-level attributes and properties. One row per order containing pa
  g_orders (33 cols, grain: order_id) — Order-level summary with totals, quantities, returns, cancellations, a
  g_products (38 cols, grain: sku) — Product catalog with pricing, categories, stock levels, and lifetime p
  gl_entries (12 cols, grain: entry_id) — General ledger entries implementing double-entry bookkeeping. Each bus
  inventory_snapshots (9 cols, grain: snapshot_date + sku) — Weekly inventory snapshots per product SKU. Each row captures the stoc
  marketing_campaigns (11 cols, grain: campaign_id) — Marketing campaign master data. Each row represents one campaign run b
  payment_transactions (13 cols, grain: transaction_id) — Payment processor transactions for customer orders. Each order can hav
  product_property_optimized (9 cols, grain: product_id + property_name) — Product attributes stored in a key-value format. Each product has mult
  product_reviews (11 cols, grain: review_id) — Customer product reviews at the product group level. Each row is one r
  shipment_events (9 cols, grain: event_id) — Chronological tracking event log for shipments. Each shipment progress
  shipments (19 cols, grain: shipment_id) — Physical shipments for customer orders. One order can be split into mu
  silver_google_events_mock (7 cols, grain: event_timestamp + user_pseudo_id + session_id + event_name) — Google Analytics 4 style web events tracking user behavior on the webs
  supplier_purchase_order_items (8 cols, grain: purchase_order_id + line_item_number) — Individual line items within supplier purchase orders. Each row repres
  supplier_purchase_orders (9 cols, grain: purchase_order_id) — Inbound purchase orders placed with suppliers to replenish inventory. 
  suppliers (16 cols, grain: supplier_id) — Supplier master data containing company information, contract terms, a
  warehouse_shifts (13 cols, grain: shift_id) — Shift schedule and work log for warehouse staff. Each row represents o

=== Relevant Columns ===
  0.999  employees.termination_date (STRING) — Date when the employee left the company. NULL for currently employed staff
         values: 2025-09-16, 2024-11-23
  0.997  employees.hire_date (STRING) — Date when the employee was hired
         values: 2025-04-16, 2022-10-05

=== Value Matches ===
  "product" → g_order_items.item_type — Type of line item: 'product' (purchased items), 'voucher' (d
  "rejected" → supplier_purchase_order_items.quality_status — Result of the quality inspection upon receiving goods: 'acce
  "rejected" → data_subject_requests.status — Current processing state: 'received', 'verified' (identity c
  "Large" → product_property_optimized.property_value — Value of the product attribute, such as 'XL', 'Cotton', '500

=== Exact Column Names (hit columns + PK/FK) ===
  employees: base_salary_annual, department, email, employee_id, employment_type, first_name, hire_date, last_name, manager_id, primary_location, role, salary_currency, termination_date

