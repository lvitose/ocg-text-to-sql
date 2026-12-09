# FAILURE luka.004__ocg14__baseline__iter1

TIER: OCG-14   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: luka.004   DIFFICULTY: very_hard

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
WITH filtered_order_items AS (
    -- Select relevant order item data for 2025, excluding cancelled orders and focusing on product line items.
    -- This CTE handles the "net revenue from non-cancelled orders, including returns" requirement,
    -- as g_order_items.revenue_net will be negative for returned items and sums correctly.
    SELECT
        goi.product_sku,
        gp.brand,
        goi.revenue_net
    FROM
        g_order_items AS goi
    JOIN
        g_orders AS go
        ON goi.order_id = go.order_id
    JOIN
        g_products AS gp
        ON goi.product_sku = gp.sku
    WHERE
        goi.order_year = 2025
        AND go.is_cancelled = FALSE
        AND goi.item_type = 'product'
),
sku_performance_2025 AS (
    -- Calculate the total net revenue for each product SKU within its brand for 2025.
    -- Only include SKUs that generated a positive net revenue (i.e., "any sales").
    SELECT
        brand,
        product_sku,
        SUM(revenue_net) AS sku_net_revenue
    FROM
        filtered_order_items
    GROUP BY
        brand,
        product_sku
    HAVING
        SUM(revenue_net) > 0
),
brand_level_aggs AS (
    -- Aggregate SKU performance to the brand level to get total brand net revenue
    -- and the count of distinct SKUs that generated sales.
    -- Filter for brands with at least 8 SKUs that generated sales.
    SELECT
        brand,
        COUNT(DISTINCT product_sku) AS num_skus_with_sales,
        SUM(sku_net_revenue) AS total_brand_net_revenue
    FROM
        sku_performance_2025
    GROUP BY
        brand
    HAVING
        COUNT(DISTINCT product_sku) >= 8
),
top_sku_revenue_per_brand AS (
    -- For each brand, identify the net revenue of its single top-selling SKU.
    -- This is done by ranking SKUs within each brand by their net revenue.
    SELECT
        brand,
        sku_net_revenue AS top_sku_revenue
    FROM (
        SELECT
            brand,
            sku_net_revenue,
            ROW_NUMBER() OVER (PARTITION BY brand ORDER BY sku_net_revenue DESC) AS rn
        FROM
            sku_performance_2025
    ) AS ranked_skus
    WHERE
        rn = 1
)
-- Final selection: join brand-level aggregates with top SKU revenues,
-- calculate the share, round values, and order the results.
SELECT
    bla.brand,
    bla.num_skus_with_sales AS num_skus,
    ROUND(bla.total_brand_net_revenue, 2) AS total_brand_net_revenue,
    ROUND(tsrb.top_sku_revenue / bla.total_brand_net_revenue, 4) AS top_sku_share
FROM
    brand_level_aggs AS bla
JOIN
    top_sku_revenue_per_brand AS tsrb
    ON bla.brand = tsrb.brand
ORDER BY
    top_sku_share DESC
LIMIT 10;

COMPARATOR VERDICT: Ordered mismatch: 7/10 positional matches

GOLD RESULT (first rows):
columns: ['brand', 'n_skus', 'total_revenue', 'top_sku_share']
['SportsPro', '8', '8583.79', '0.3102']
['InnovateTech', '12', '80526.34', '0.2691']
['FashionFirst', '10', '8176.63', '0.2417']
['ElectroMax', '12', '48212.93', '0.238']
['HomeStyle', '20', '28686.53', '0.2379']
... (10 rows in total)

SYSTEM RESULT (first rows):
columns: ['brand', 'num_skus', 'total_brand_net_revenue', 'top_sku_share']
['SportsPro', '8', '8583.79', '0.3102']
['InnovateTech', '11', '80526.34', '0.2691']
['FashionFirst', '10', '8176.63', '0.2417']
['ElectroMax', '11', '48212.93', '0.238']
['HomeStyle', '20', '28686.53', '0.2379']
... (10 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
