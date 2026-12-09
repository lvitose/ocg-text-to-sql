# FAILURE luka.004__ocg32__agent__iter3

TIER: OCG-32   SYSTEM: agent (graph-RAG seed + tools)   ITERATION: 3   QUESTION ID: luka.004   DIFFICULTY: very_hard

QUESTION:
For brands with at least 8 SKUs that generated any sales in 2025, what is the net revenue share of each brand's top-selling SKU within the brand? Use net revenue from non-cancelled orders, including returns. Show the 10 brands with the highest concentration. Include the brand, the number of SKUs, the total brand net revenue rounded to 2 decimals, and the top-SKU share rounded to 4 decimals. Order from most concentrated to least.

GOLD SQL:
WITH sku_rev AS (
    SELECT p.brand, p.sku, SUM(oi.revenue_net) AS sku_rev
    FROM g_order_items oi
    JOIN g_orders   o ON oi.order_id    = o.order_id
    JOIN g_products p ON oi.product_sku = p.sku
    WHERE o.is_cancelled = FALSE
      AND EXTRACT(YEAR FROM o.order_date) = 2025
      AND p.brand IS NOT NULL
    GROUP BY p.brand, p.sku
),
brand_total AS (
    SELECT brand, COUNT(*) AS n_skus, SUM(sku_rev) AS total_rev
    FROM sku_rev
    GROUP BY brand
    HAVING COUNT(*) >= 8
),
top_sku AS (
    SELECT brand, MAX(sku_rev) AS top_sku_rev FROM sku_rev GROUP BY brand
)
SELECT bt.brand, bt.n_skus,
       ROUND(bt.total_rev::DOUBLE, 2) AS total_revenue,
       ROUND((ts.top_sku_rev / NULLIF(bt.total_rev, 0))::DOUBLE, 4) AS top_sku_share
FROM brand_total bt
JOIN top_sku ts ON ts.brand = bt.brand
ORDER BY top_sku_share DESC
LIMIT 10

SYSTEM SQL:
WITH ProductSales2025 AS (
    SELECT
        oi.product_sku,
        oi.revenue_net
    FROM
        g_order_items AS oi
    JOIN
        g_orders AS o
        ON oi.order_id = o.order_id
    WHERE
        oi.item_type = 'product'
        AND o.is_cancelled = FALSE
        AND EXTRACT(YEAR FROM o.order_date) = 2025
),
SKUNetRevenue AS (
    SELECT
        product_sku AS sku,
        SUM(revenue_net) AS total_sku_net_revenue
    FROM
        ProductSales2025
    GROUP BY
        1
),
BrandSKUDetails AS (
    SELECT
        p.brand,
        p.sku,
        COALESCE(sr.total_sku_net_revenue, 0) AS total_sku_net_revenue
    FROM
        g_products AS p
    LEFT JOIN
        SKUNetRevenue AS sr
        ON p.sku = sr.sku
),
BrandMetrics AS (
    SELECT
        brand,
        COUNT(DISTINCT sku) AS num_skus,
        SUM(total_sku_net_revenue) AS brand_total_net_revenue
    FROM
        BrandSKUDetails
    GROUP BY
        1
    HAVING
        num_skus >= 8
        AND brand_total_net_revenue > 0
),
BrandTopSKURevenue AS (
    SELECT
        brand,
        sku AS top_sku,
        total_sku_net_revenue AS top_sku_net_revenue
    FROM
        BrandSKUDetails
    QUALIFY ROW_NUMBER() OVER (PARTITION BY brand ORDER BY total_sku_net_revenue DESC, sku ASC) = 1
)
SELECT
    bm.brand,
    bm.num_skus,
    ROUND(bm.brand_total_net_revenue, 2) AS brand_total_net_revenue,
    ROUND(CAST(bt.top_sku_net_revenue AS DOUBLE) / bm.brand_total_net_revenue, 4) AS top_sku_share
FROM
    BrandMetrics AS bm
JOIN
    BrandTopSKURevenue AS bt
    ON bm.brand = bt.brand
ORDER BY
    top_sku_share DESC
LIMIT 10;

COMPARATOR VERDICT: Ordered mismatch: 9/10 positional matches

GOLD RESULT (first rows):
columns: ['brand', 'n_skus', 'total_revenue', 'top_sku_share']
['SportsPro', '8', '8583.79', '0.3102']
['InnovateTech', '12', '80526.34', '0.2691']
['FashionFirst', '10', '8176.63', '0.2417']
['ElectroMax', '12', '48212.93', '0.238']
['HomeStyle', '20', '28686.53', '0.2379']
... (10 rows in total)

SYSTEM RESULT (first rows):
columns: ['brand', 'num_skus', 'brand_total_net_revenue', 'top_sku_share']
['SportsPro', '8', '8583.79', '0.3102']
['InnovateTech', '12', '80526.34', '0.2691']
['FashionFirst', '11', '8176.63', '0.2417']
['ElectroMax', '12', '48212.93', '0.238']
['HomeStyle', '20', '28686.53', '0.2379']
... (10 rows in total)

TOOL CALLS MADE BY THE AGENT (6):
- get_table_columns({"compact": false, "table_name": "g_products"})
- get_table_columns({"compact": false, "table_name": "g_order_items"})
- get_table_columns({"compact": false, "table_name": "g_orders"})
- find_join_path({"table_b": "g_orders", "table_a": "g_order_items"})
- find_join_path({"table_b": "g_products", "table_a": "g_order_items"})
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

=== Relevant Metrics (searched 3 concepts: ['brand SKU count', 'net revenue including returns', 'top-selling SKU revenue share']) ===
  0.977  [METRIC] brand_conversion_rate = 100.0 * COUNT(DISTINCT customer_id) FILTER (WHERE customer showed intent for brand AND customer also has a non-cancelled order containing a product of that brand) / NULLIF(COUNT(DISTINCT customer_id) FILTER (WHERE customer showed intent for brand), 0)
         Customer-level conversion rate per brand: the percentage of customers who first showed intent for a 
         filter: Intent events: event_name IN ('view_item', 'add_to_cart') in silver_google_events_mock with customer_id IS NOT NULL and product_sku IS NOT NULL. Purchases: g_orders.is_cancelled = FALSE (cancellation removes the buy event; returns do not). Brand mapping: g_products.brand via product_sku.
         note: Implementation typically uses two CTEs: brand_intent (DISTINCT customer_id, brand from filtered events JOIN g_products o
         uses: silver_google_events_mock.customer_id, silver_google_events_mock.event_name, silver_google_events_mock.product_sku, g_orders.customer_id, g_orders.is_cancelled, g_order_items.order_id, g_order_items.product_sku, g_products.brand, g_products.sku
  0.962  [METRIC] revenue_net = SUM(g_orders.total_amount_net)
         Total net revenue excluding tax from product sales, after accounting for returns and voucher discoun
         filter: Exclude cancelled orders: WHERE g_orders.is_cancelled = FALSE
         note: Net revenue removes the Swiss VAT (7.7%) from the gross amount. Use this for margin calculations and profitability analy
         uses: g_orders.total_amount_net, g_orders.is_cancelled
  0.955  [METRIC] brand_retention_rate = 100.0 * COUNT(DISTINCT customer_id) FILTER (WHERE customer placed 2+ distinct non-cancelled orders containing the brand) / NULLIF(COUNT(DISTINCT customer_id) FILTER (WHERE customer placed 1+ non-cancelled order containing the brand), 0)
         Customer-level retention rate per brand using the repeat-purchase definition: the percentage of cust
         filter: Both numerator and denominator restrict to non-cancelled orders (g_orders.is_cancelled = FALSE). Brand membership of an order is determined by: at least one product in the order belongs to the brand, mapped through g_order_items.product_sku → g_products.brand. Do NOT also filter g_order_items.is_return — a returned item still represents a buy event.
         note: Repeat-purchase definition (no time window — lifetime). Implementation: for each (customer_id, brand) pair count distinc
         uses: g_orders.customer_id, g_orders.order_id, g_orders.is_cancelled, g_order_items.order_id, g_order_items.product_sku, g_products.brand, g_products.sku
  0.568  [METRIC] revenue_gross = SUM(g_orders.total_amount)
         Total gross revenue including tax from product sales, after accounting for returns and voucher disco
         filter: Exclude cancelled orders: WHERE g_orders.is_cancelled = FALSE
         note: total_amount already includes voucher deductions and return adjustments. Do NOT subtract vouchers separately — they are 
         uses: g_orders.total_amount, g_orders.is_cancelled

=== Relevant Columns ===
  0.968  g_products.total_orders_count (INT64) — Total number of distinct orders that contain this product SKU across all time
         values: 13, 14
  0.709  product_reviews.sku (STRING FK→g_products.sku) — Stock Keeping Unit of the specific product variant the reviewer purchased. NULL 
         values: SKU-b0ba66bafe8c, SKU-17ec5e34198b
  0.677  inventory_snapshots.sku (STRING PK FK→g_products.sku) — Stock Keeping Unit of the product this snapshot describes
         values: SKU-bb462a303b92, SKU-f72ccb33a849
  0.584  g_products.sku (STRING PK) — Stock Keeping Unit — unique product variant code that identifies a specific purc
         values: SKU-bb462a303b92, SKU-f72ccb33a849
  0.573  supplier_purchase_order_items.sku (STRING FK→g_products.sku) — Stock Keeping Unit of the product being ordered from the supplier
         values: SKU-097c6fdfd319, SKU-7d3926b00500

=== Value Matches ===
  "brand" → marketing_campaigns.campaign_type — Type of marketing campaign: 'brand' (awareness), 'performanc
  "brand" → marketing_campaigns.owner_department — Department running the campaign: 'brand', 'performance', or 

=== Exact Column Names (hit columns + PK/FK) ===
  g_order_items: creation_tm, customer_id, data_source_system, external_order_id, is_return, item_description, item_id, item_type, line_item_id, line_item_number, margin_gross, margin_net, order_date, order_datetime, order_id, order_month, order_sys_cd, order_year, original_date, persona_id, product_quantity, product_sku, product_total_list_price_gross, product_unit_discount_value, product_unit_list_price_gross, product_unit_sales_price_gross, revenue_gross, revenue_net, string_attributes, voucher_source
  g_orders: cancel_reason, creation_tm, customer_id, distinct_products_final, distinct_products_original, distinct_products_returned, external_order_id, has_return, has_voucher, is_cancelled, last_return_date, nth_order, order_date, order_id, persona_id, products_margin_gross, products_margin_net, products_revenue_gross, products_revenue_net, quantity_initially_ordered, quantity_returned, return_rate, return_type, shipping_cost_gross, shipping_cost_net, total_amount, total_amount_net, total_margin_gross, total_margin_net, total_quantity, voucher_count, vouchers_revenue_gross, vouchers_revenue_net
  g_products: avg_order_price, avg_quantity_per_order, brand, color, current_discount_price, current_price, days_since_last_order, first_order_date, group_id, is_active, is_active_last_30_days, is_active_last_365_days, is_active_last_90_days, last_order_date, link, margin_rate, max_order_price, medium_category_id, medium_category_label, min_order_price, product_id, return_rate, sku, stock, sub_category_id, sub_category_label, supplier_id, title, top_category_id, top_category_label, total_margin_gross, total_margin_net, total_orders_count, total_quantity_ordered, total_quantity_returned, total_revenue_gross, total_revenue_net, unique_customers_count
  inventory_snapshots: is_out_of_stock, sku, snapshot_date, stock_quantity, units_received_last_7_days, units_sold_last_7_days, warehouse_location, warehouse_name, warehouse_zipcode
  product_reviews: customer_id, group_id, helpful_votes, rating, review_date, review_id, review_text, review_title, sku, unhelpful_votes, verified_purchase
  silver_google_events_mock: customer_id, device_category, event_name, event_timestamp, product_sku, session_id, user_pseudo_id
  supplier_purchase_order_items: line_item_number, purchase_order_id, quality_status, quantity_ordered, quantity_received, sku, total_cost, unit_cost

