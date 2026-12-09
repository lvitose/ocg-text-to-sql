# FAILURE marko.030__ocg32__agent__iter2

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 2   QUESTION ID: marko.030   DIFFICULTY: very_hard

QUESTION:
For each lead industry with at least 5 closed CRM opportunities in 2025 (closed_won and closed_lost combined), what is the median pipeline velocity in days? Show the industry, the number of closed opportunities, and the median pipeline velocity rounded to 2 decimals. Order from fastest median velocity to slowest.

GOLD SQL:
SELECT cl.industry,
       COUNT(*) AS n_closed,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP
             (ORDER BY JULIAN(co.actual_close_date) - JULIAN(co.created_date))::DOUBLE, 2)
         AS median_velocity_days
FROM crm_opportunities co
JOIN crm_leads cl ON co.lead_id = cl.lead_id
WHERE co.stage IN ('closed_won', 'closed_lost')
  AND co.actual_close_date IS NOT NULL
  AND EXTRACT(YEAR FROM co.actual_close_date) = 2025
  AND cl.industry IS NOT NULL
GROUP BY cl.industry
HAVING COUNT(*) >= 5
ORDER BY median_velocity_days ASC

SYSTEM SQL:
WITH
  ClosedOpportunities AS (
    SELECT
      o.opportunity_id,
      l.industry,
      DATE_DIFF('day', CAST(o.created_date AS DATE), CAST(o.actual_close_date AS DATE)) AS pipeline_velocity_days
    FROM
      crm_opportunities AS o
      LEFT JOIN crm_leads AS l ON o.lead_id = l.lead_id
    WHERE
      o.stage IN ('closed_won', 'closed_lost')
      AND o.fiscal_year = 2025
      AND l.industry IS NOT NULL
  )
SELECT
  industry,
  COUNT(opportunity_id) AS closed_opportunities_count,
  ROUND(MEDIAN(pipeline_velocity_days), 2) AS median_pipeline_velocity_days
FROM
  ClosedOpportunities
GROUP BY
  industry
HAVING
  COUNT(opportunity_id) >= 5
ORDER BY
  median_pipeline_velocity_days ASC;

COMPARATOR VERDICT: Mismatch: expected 8 rows, got 8 (2/8 rows matched)

GOLD RESULT (first rows):
columns: ['industry', 'n_closed', 'median_velocity_days']
['Media', '21', '69.0']
['Retail', '29', '72.0']
['Hospitality', '21', '73.0']
['Financial Services', '19', '81.0']
['Healthcare', '18', '82.0']
... (8 rows in total)

SYSTEM RESULT (first rows):
columns: ['industry', 'closed_opportunities_count', 'median_pipeline_velocity_days']
['Financial Services', '16', '49.0']
['Media', '19', '66.0']
['Retail', '29', '72.0']
['Hospitality', '17', '73.0']
['Healthcare', '19', '80.0']
... (8 rows in total)

TOOL CALLS MADE BY THE AGENT (6):
- get_column_details({"column_name": "created_date", "table_name": "crm_opportunities"})
- get_column_details({"column_name": "actual_close_date", "table_name": "crm_opportunities"})
- find_join_path({"table_a": "crm_leads", "table_b": "crm_opportunities"})
- get_column_details({"column_name": "lead_id", "table_name": "crm_opportunities"})
- get_column_details({"column_name": "lead_id", "table_name": "crm_leads"})
- validate_sql() [forced by harness]

GOLD COLUMNS NOT PRESENT IN THE SEED (computed): none — every gold column was in the seed

RETRIEVAL SEED THE AGENT RECEIVED:
=== Database Overview ===
32 tables available:
  application_incidents (14 cols, grain: incident_id) — Production application incidents tracking system outages, degradations
  campaign_attributions (12 cols, grain: attribution_id) — Multi-touch attribution linking web sessions and orders to marketing c
  campaign_daily_spend (8 cols, grain: spend_date + campaign_id + platform) — Daily advertising spend per campaign per platform. One row per (campai
  crm_activities (22 cols, grain: activity_id) — Sales activities logged by representatives, including calls, emails, m
  crm_contracts (29 cols, grain: contract_id) — Signed contracts and service agreements with customers. Each contract 
  crm_leads (30 cols, grain: lead_id) — Sales leads representing potential customers before conversion. Each l
  crm_opportunities (34 cols, grain: opportunity_id) — Sales opportunities representing active deals in the pipeline. Each op
  crm_pipeline_history (12 cols, grain: history_id) — Historical record of stage changes for sales opportunities. Each row c
  crm_quotes (30 cols, grain: quote_id) — Formal price quotes generated for sales opportunities. Each quote cont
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
  loyalty_members (18 cols, grain: member_id) — Customer loyalty program membership. Each row represents one customer'
  loyalty_transactions (15 cols, grain: transaction_id) — Point transactions in the loyalty program. Each row represents one eve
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

=== Relevant Metrics (searched 3 concepts: ['lead industry', 'closed CRM opportunities 2025', 'pipeline velocity days']) ===
  0.996  [METRIC] pipeline_velocity = AVG(crm_opportunities.actual_close_date - crm_opportunities.created_date)
         Average number of days from opportunity creation to close, measuring how quickly deals move through 
         filter: WHERE crm_opportunities.stage IN ('closed_won', 'closed_lost') — only measure closed deals
         note: Pipeline velocity varies significantly by deal_type: new_business is slower (60-120 days), renewals are faster (15-30 da
         uses: crm_opportunities.actual_close_date, crm_opportunities.created_date, crm_opportunities.stage
  0.726  [METRIC] sales_win_rate = 100.0 * COUNT(CASE WHEN crm_opportunities.stage = 'closed_won' THEN 1 END) / NULLIF(COUNT(CASE WHEN crm_opportunities.stage IN ('closed_won', 'closed_lost') THEN 1 END), 0)
         Percentage of sales opportunities that reached closed_won stage out of all opportunities that reache
         filter: Only count closed opportunities (stage IN ('closed_won', 'closed_lost')). Open opportunities in prospecting/qualification/proposal/negotiation are excluded
         note: Win rate is computed over CLOSED deals only — it excludes open pipeline. Typical B2B SaaS win rates range from 20-40%. F
         uses: crm_opportunities.stage

=== Relevant Columns ===
  1.0  crm_opportunities.actual_close_date (STRING) — Date when the deal was actually closed (won or lost). NULL for open opportunitie
         values: 2026-02-10, 2025-02-04
  0.999  crm_opportunities.expected_close_date (STRING) — Target date for closing the deal, set by the sales rep and updated during the sa
         values: 2026-02-10, 2025-02-04
  0.998  crm_leads.industry (STRING) — Industry sector of the lead's company: 'Technology', 'Retail', 'Manufacturing', 
         values: Media, Retail
  0.998  crm_opportunities.fiscal_year (INT64) — Fiscal year of the expected close date, e.g. '2025'
         values: 2025, 2024
  0.992  crm_opportunities.last_modified_date (STRING) — Date of the most recent update to this opportunity
         values: 2025-03-29, 2026-02-04
  0.992  crm_opportunities.last_referenced_date (STRING) — Date when a user last viewed this opportunity record in the CRM interface
         values: 2024-12-27, 2025-03-09
  0.989  crm_opportunities.last_activity_date (STRING) — Date of the most recent activity (call, email, meeting) logged against this oppo
         values: 2024-05-24, 2026-02-10
  0.978  crm_opportunities.opportunity_name (STRING) — Descriptive name of the deal, typically including the customer name and product/
         values: Crevoisier - Product Bundle 2024, Boillat - Annual Subscription 2025
  0.71  crm_leads.company_size (STRING) — Estimated number of employees at the lead's company: 'SMB' (1-50), 'Mid-Market' 
         values: SMB, Mid-Market
  0.686  crm_leads.annual_revenue_estimate (FLOAT64) — Estimated annual revenue of the lead's company in CHF. Used for lead scoring and
         values: 22399135.81, 714787.27
  0.643  crm_leads.company (STRING) — Company or organization the lead represents
         values: Monnet, Joly
  0.642  crm_pipeline_history.days_in_previous_stage (FLOAT64) — Number of days the opportunity spent in the from_stage before this transition. N
         values: 9, 4
  0.567  crm_opportunities.stage (STRING) — Current stage in the sales pipeline: 'prospecting' (initial research), 'qualific
         values: closed_won, closed_lost

=== Value Matches ===
  "closed" → crm_opportunities.forecast_category — Forecast bucket for revenue planning: 'pipeline' (early stag
  "closed_won" → crm_opportunities.stage — Current stage in the sales pipeline: 'prospecting' (initial 
  "closed_won" → crm_pipeline_history.to_stage — Stage the opportunity moved to: 'prospecting', 'qualificatio

=== Exact Column Names (hit columns + PK/FK) ===
  crm_leads: annual_revenue_estimate, company, company_size, converted_date, converted_opportunity_id, converted_to_customer_id, country, created_by, created_date, email, email_bounced_date, first_name, industry, is_deleted, last_modified_by, last_modified_date, last_name, lead_id, lead_score, lead_source, owner_id, phone, photo_url, record_type, sf_record_id, status, title, utm_campaign, utm_medium, utm_source
  crm_opportunities: actual_close_date, amount, competitor_name, contract_term_months, created_by, created_date, currency, customer_id, days_in_pipeline, days_since_last_activity, deal_type, expected_close_date, fiscal_quarter, fiscal_year, forecast_category, has_open_activity, is_deleted, last_activity_date, last_modified_by, last_modified_date, last_referenced_date, lead_id, lead_source, loss_reason, next_step_description, opportunity_id, opportunity_name, owner_id, payment_terms, probability, record_type_id, sf_record_id, stage, system_modstamp
  crm_pipeline_history: amount_at_change, changed_by_id, changed_date, created_date, days_in_previous_stage, from_stage, history_id, is_deleted, opportunity_id, probability_at_change, sf_record_id, to_stage

