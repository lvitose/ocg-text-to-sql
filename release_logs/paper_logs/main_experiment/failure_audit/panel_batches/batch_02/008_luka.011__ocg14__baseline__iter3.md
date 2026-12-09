# FAILURE luka.011__ocg14__baseline__iter3

TIER: OCG-14   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: luka.011   DIFFICULTY: very_hard

QUESTION:
Compare Digitaledge and Smarttech head-to-head on their 2025 sales. For each of the two brands, return: the total net revenue from non-cancelled orders in 2025; the total number of units sold; the total number of units returned; the share of sold units that were subsequently returned in those same orders (a positive proportion); and the number of distinct customers who placed at least one non-cancelled order containing one of the brand's products in 2025. Round revenue to 2 decimals and the return rate to 4 decimals. Return one row per brand, ordered alphabetically by brand.

GOLD SQL:
WITH order_lines_2025 AS (
    SELECT p.brand,
           oi.product_quantity AS qty,
           oi.is_return,
           oi.revenue_net,
           o.customer_id
    FROM g_order_items oi
    JOIN g_orders   o ON oi.order_id    = o.order_id
    JOIN g_products p ON oi.product_sku = p.sku
    WHERE p.brand IN ('DigitalEdge', 'SmartTech')
      AND o.is_cancelled = FALSE
      AND EXTRACT(YEAR FROM o.order_date) = 2025
)
SELECT brand,
       ROUND(SUM(revenue_net)::DOUBLE, 2) AS net_revenue_2025,
       SUM(qty)      FILTER (WHERE NOT is_return)         AS units_sold,
       SUM(ABS(qty)) FILTER (WHERE is_return)             AS units_returned,
       ROUND(
           (SUM(ABS(qty)) FILTER (WHERE is_return))::DOUBLE
           / NULLIF(SUM(qty) FILTER (WHERE NOT is_return), 0),
           4
       ) AS return_rate,
       COUNT(DISTINCT customer_id)
         FILTER (WHERE customer_id IS NOT NULL) AS n_customers
FROM order_lines_2025
GROUP BY brand
ORDER BY brand

SYSTEM SQL:
WITH brand_order_items_2025 AS (
    SELECT
        goi.order_id,
        goi.customer_id,
        gp.brand,
        goi.product_quantity,
        goi.revenue_net,
        goi.is_return
    FROM
        g_order_items AS goi
    INNER JOIN
        g_orders AS go
        ON goi.order_id = go.order_id
    INNER JOIN
        g_products AS gp
        ON goi.product_sku = gp.sku
    WHERE
        gp.brand IN ('Digitaledge', 'SmartTech')
        AND EXTRACT(YEAR FROM CAST(go.order_date AS DATE)) = 2025
        AND go.is_cancelled = FALSE
        AND goi.item_type = 'product' -- Ensure we only consider product line items
)
SELECT
    brand,
    ROUND(SUM(revenue_net), 2) AS total_net_revenue,
    SUM(CASE WHEN is_return = FALSE THEN product_quantity ELSE 0 END) AS total_units_sold,
    SUM(CASE WHEN is_return = TRUE THEN ABS(product_quantity) ELSE 0 END) AS total_units_returned,
    ROUND(
        CAST(SUM(CASE WHEN is_return = TRUE THEN ABS(product_quantity) ELSE 0 END) AS FLOAT) /
        NULLIF(SUM(CASE WHEN is_return = FALSE THEN product_quantity ELSE 0 END), 0),
        4
    ) AS return_rate_of_sold_units,
    COUNT(DISTINCT customer_id) AS distinct_customers_2025
FROM
    brand_order_items_2025
GROUP BY
    brand
ORDER BY
    brand;

COMPARATOR VERDICT: Ordered mismatch: expected 2 rows, got 1 (0/1 positional matches)

GOLD RESULT (first rows):
columns: ['brand', 'net_revenue_2025', 'units_sold', 'units_returned', 'return_rate', 'n_customers']
['DigitalEdge', '154532.32', '213.0', '31.0', '0.1455', '99']
['SmartTech', '79218.16', '110.0', '26.0', '0.2364', '63']

SYSTEM RESULT (first rows):
columns: ['brand', 'total_net_revenue', 'total_units_sold', 'total_units_returned', 'return_rate_of_sold_units', 'distinct_customers_2025']
['SmartTech', '79218.16', '110.0', '26.0', '0.2364', '63']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
