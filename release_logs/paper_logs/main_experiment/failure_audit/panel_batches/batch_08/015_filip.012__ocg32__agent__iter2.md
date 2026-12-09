# FAILURE filip.012__ocg32__agent__iter2

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 2   QUESTION ID: filip.012   DIFFICULTY: very_hard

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
WITH sev2_incidents_2025 AS (
    SELECT
        DATE_DIFF('hour', CAST(detected_at AS TIMESTAMP), CAST(resolved_at AS TIMESTAMP)) AS time_to_resolve_hours
    FROM
        application_incidents
    WHERE
        severity = 'sev2_major'
        AND resolved_at IS NOT NULL
        AND EXTRACT(YEAR FROM CAST(detected_at AS TIMESTAMP)) = 2025
        AND EXTRACT(YEAR FROM CAST(resolved_at AS TIMESTAMP)) = 2025
)
SELECT
    MEDIAN(time_to_resolve_hours) AS median_mttr_hours,
    ROUND(AVG(time_to_resolve_hours), 2) AS average_mttr_hours,
    ROUND(COUNT(*), 2) AS incident_count
FROM
    sev2_incidents_2025;

COMPARATOR VERDICT: Values differ: 0/3 matched

GOLD RESULT (first rows):
columns: ['n_incidents', 'median_hours', 'avg_hours']
['4', '2.6', '3.4']

SYSTEM RESULT (first rows):
columns: ['median_mttr_hours', 'average_mttr_hours', 'incident_count']
['2.5', '3.5', '4']

TOOL CALLS MADE BY THE AGENT (4):
- get_table_columns({"compact": false, "table_name": "application_incidents"})
- get_column_details({"column_name": "detected_at", "table_name": "application_incidents"})
- get_column_details({"column_name": "resolved_at", "table_name": "application_incidents"})
- validate_sql({"sql": "\nWITH sev2_incidents_2025 AS (\n    SELECT\n        DATE_DIFF('hour', CAST(detected_at AS TIMESTAMP), CAST(resolved_at AS TIMESTAMP)) AS time_to_resolve_hours\n    FROM\n        application_incidents\n    WHERE\n        severity = 'sev2_major'\n        AND resolved_at IS NOT NULL\n        AND EXTRACT(YEAR FROM CAST(detected_at AS TIMESTAMP)) = 2025\n        AND EXTRACT(YEAR FROM CAST(resolved_at AS TIMESTAMP)) = 2025\n)\nSELECT\n    MEDIAN(time_to_resolve_hours) AS median_mttr_hours,\n    ROUND(AVG(time_to_resolve_hours), 2) AS average_mttr_hours,\n    ROUND(COUNT(*), 2) AS incident_count\nFROM\n    sev2_incidents_2025;\n"})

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

=== Relevant Metrics (searched 4 concepts: ['sev2 major application incident', 'incident detection resolution 2025 date', 'incident time to resolve hours', 'incident count']) ===
  0.997  [METRIC] mean_time_to_resolve = AVG((JULIAN(application_incidents.resolved_at) - JULIAN(application_incidents.detected_at)) * 24)
         Mean Time To Resolve (MTTR) — the average elapsed time from when a production incident is detected t
         filter: WHERE application_incidents.resolved_at IS NOT NULL — only include resolved incidents. Filter by severity to compute per-severity MTTR (sev1/sev2/sev3/sev4)
         note: Uses (resolved_at - detected_at), not (resolved_at - started_at) — detection delay is part of MTTR by SRE convention. Mu
         uses: application_incidents.detected_at, application_incidents.resolved_at, application_incidents.severity
  0.973  [METRIC] incident_revenue_impact = SUM(application_incidents.revenue_impact_chf)
         Total estimated revenue lost due to production incidents, computed from post-mortem estimates stored
         filter: Filter by resolved_at or started_at range; filter by severity for sev1/sev2 only if measuring critical impact
         note: Already expressed in CHF — no FX conversion needed. Zero for incidents with no revenue impact (internal tooling outages,
         uses: application_incidents.revenue_impact_chf, application_incidents.severity, application_incidents.started_at

=== Relevant Columns ===
  0.999  application_incidents.severity (STRING) — Severity classification: 'sev1_critical' (full outage, revenue impact), 'sev2_ma
         values: sev3_minor, sev2_major
  0.992  application_incidents.started_at (STRING) — Timestamp when the incident actually began (determined from logs, not detection 
         values: 2025-04-28 01:27:00, 2025-09-12 04:38:00
  0.988  application_incidents.detected_at (STRING) — Timestamp when the monitoring alert first fired
         values: 2025-04-28 01:31:00, 2025-09-12 04:51:00
  0.953  application_incidents.resolved_at (STRING) — Timestamp when the incident was fully resolved and service restored. NULL for op
         values: 2025-04-28 03:43:00, 2025-09-12 06:42:00
  0.725  application_incidents.duration_minutes (INT64) — Total duration of the incident in minutes, from started_at to resolved_at
         values: 85, 99
  0.499  application_incidents.orders_impacted (INT64) — Estimated number of orders that were impacted by the incident, populated after p
         values: 0, 102
  0.45  application_incidents.incident_commander (STRING FK→employees.employee_id) — Identifier of the employee who led the incident response
         values: EMP-00120, EMP-00121

=== Value Matches ===
  "rejected" → supplier_purchase_order_items.quality_status — Result of the quality inspection upon receiving goods: 'acce
  "rejected" → data_subject_requests.status — Current processing state: 'received', 'verified' (identity c
  "rejected" → crm_quotes.status — Quote lifecycle status: 'draft' (being prepared), 'sent' (de

=== Exact Column Names (hit columns + PK/FK) ===
  application_incidents: affected_system, detected_at, duration_minutes, incident_commander, incident_id, incident_number, orders_impacted, postmortem_url, resolved_at, revenue_impact_chf, root_cause_category, root_cause_summary, severity, started_at

