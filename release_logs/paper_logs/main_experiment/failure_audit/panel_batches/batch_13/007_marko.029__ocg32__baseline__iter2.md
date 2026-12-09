# FAILURE marko.029__ocg32__baseline__iter2

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: marko.029   DIFFICULTY: very_hard

QUESTION:
Identify the three brands with the worst year-over-year sales decline between 2024 and 2025, measured as the ratio of 2025 net revenue to 2024 net revenue (using only non-cancelled orders). Return the brand name and the ratio rounded to 2 decimals, restricted to brands with sales in both 2024 and 2025, ordered from lowest ratio (largest decline) to highest.

GOLD SQL:
WITH brand_sales AS (
    SELECT p.brand,
           EXTRACT(YEAR FROM o.order_date) AS yr,
           SUM(oi.revenue_net) AS sales
    FROM g_order_items oi
    JOIN g_orders   o ON o.order_id = oi.order_id
    JOIN g_products p ON p.sku      = oi.product_sku
    WHERE o.is_cancelled = FALSE
      AND EXTRACT(YEAR FROM o.order_date) IN (2024, 2025)
      AND oi.product_sku IS NOT NULL
    GROUP BY p.brand, EXTRACT(YEAR FROM o.order_date)
),
pivoted AS (
    SELECT brand,
           SUM(CASE WHEN yr = 2024 THEN sales ELSE 0 END) AS sales_2024,
           SUM(CASE WHEN yr = 2025 THEN sales ELSE 0 END) AS sales_2025
    FROM brand_sales
    GROUP BY brand
)
SELECT brand,
       ROUND((sales_2025 / sales_2024)::DOUBLE, 2) AS yoy_ratio
FROM pivoted
WHERE sales_2024 > 0 AND sales_2025 > 0
ORDER BY yoy_ratio ASC
LIMIT 3

SYSTEM SQL:
WITH brand_revenue_2024 AS (
    -- Calculate total net revenue for each brand in 2024
    SELECT
        gp.brand,
        SUM(goi.revenue_net) AS net_revenue_2024
    FROM
        g_order_items AS goi
    JOIN
        g_orders AS go ON goi.order_id = go.order_id
    JOIN
        g_products AS gp ON goi.product_sku = gp.sku
    WHERE
        go.is_cancelled = FALSE -- Exclude cancelled orders
        AND goi.item_type = 'product' -- Focus only on product line items
        AND goi.is_return = FALSE -- Exclude returned items
        AND EXTRACT(YEAR FROM go.order_date) = 2024
    GROUP BY
        gp.brand
    HAVING
        SUM(goi.revenue_net) > 0 -- Ensure positive sales in 2024
),
brand_revenue_2025 AS (
    -- Calculate total net revenue for each brand in 2025
    SELECT
        gp.brand,
        SUM(goi.revenue_net) AS net_revenue_2025
    FROM
        g_order_items AS goi
    JOIN
        g_orders AS go ON goi.order_id = go.order_id
    JOIN
        g_products AS gp ON goi.product_sku = gp.sku
    WHERE
        go.is_cancelled = FALSE -- Exclude cancelled orders
        AND goi.item_type = 'product' -- Focus only on product line items
        AND goi.is_return = FALSE -- Exclude returned items
        AND EXTRACT(YEAR FROM go.order_date) = 2025
    GROUP BY
        gp.brand
    HAVING
        SUM(goi.revenue_net) > 0 -- Ensure positive sales in 2025
)
SELECT
    br24.brand,
    ROUND(br25.net_revenue_2025 / br24.net_revenue_2024, 2) AS sales_decline_ratio
FROM
    brand_revenue_2024 AS br24
INNER JOIN
    brand_revenue_2025 AS br25 ON br24.brand = br25.brand
ORDER BY
    sales_decline_ratio ASC -- Lowest ratio indicates the largest decline
LIMIT 3;

COMPARATOR VERDICT: Ordered mismatch: 0/3 positional matches

GOLD RESULT (first rows):
columns: ['brand', 'yoy_ratio']
['SmartTech', '0.65']
['HealthPlus', '0.75']
['GardenPro', '0.85']

SYSTEM RESULT (first rows):
columns: ['brand', 'sales_decline_ratio']
['HealthPlus', '0.78']
['ElectroMax', '0.82']
['SmartTech', '0.82']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
