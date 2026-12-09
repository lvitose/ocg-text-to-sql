# FAILURE filip.013__ocg24__baseline__iter2

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: filip.013   DIFFICULTY: hard

QUESTION:
Among brands with at least 100 product units originally ordered in 2025, what was the quantity-weighted return rate as a percentage — the share of ordered units that were later returned? Show the top 10 brands ranked from highest return rate to lowest, rounded to 2 decimal places.

GOLD SQL:
WITH brand_qty AS (
  SELECT p.brand,
         SUM(CASE WHEN oi.is_return = FALSE THEN oi.product_quantity ELSE 0 END) AS units_ordered,
         SUM(CASE WHEN oi.is_return = TRUE  THEN -oi.product_quantity ELSE 0 END) AS units_returned
  FROM g_order_items oi
  JOIN g_products p ON oi.product_sku = p.sku
  WHERE oi.order_year = 2025
    AND oi.item_type = 'product'
  GROUP BY p.brand
)
SELECT brand,
       ROUND(100.0 * units_returned / NULLIF(units_ordered, 0), 2) AS return_rate_pct
FROM brand_qty
WHERE units_ordered >= 100
ORDER BY return_rate_pct DESC
LIMIT 10

SYSTEM SQL:
WITH BrandProductQuantities AS (
    SELECT
        gp.brand,
        SUM(CASE
                WHEN goi.item_type = 'product' AND goi.is_return = FALSE AND go.is_cancelled = FALSE THEN goi.product_quantity
                ELSE 0
            END) AS total_ordered_quantity,
        SUM(CASE
                WHEN goi.item_type = 'product' AND goi.is_return = TRUE AND go.is_cancelled = FALSE THEN ABS(goi.product_quantity)
                ELSE 0
            END) AS total_returned_quantity
    FROM
        g_order_items AS goi
    JOIN
        g_products AS gp
        ON goi.product_sku = gp.sku
    JOIN
        g_orders AS go
        ON goi.order_id = go.order_id
    WHERE
        -- Filter for orders placed in 2025
        EXTRACT(YEAR FROM CAST(goi.order_date AS DATE)) = 2025
    GROUP BY
        gp.brand
),
BrandReturnRates AS (
    SELECT
        brand,
        total_ordered_quantity,
        total_returned_quantity,
        -- Calculate quantity-weighted return rate as a percentage
        ROUND(
            100.0 * total_returned_quantity / NULLIF(total_ordered_quantity, 0),
            2
        ) AS return_rate_percentage
    FROM
        BrandProductQuantities
    WHERE
        -- Filter for brands with at least 100 product units originally ordered in 2025
        total_ordered_quantity >= 100
)
SELECT
    brand,
    return_rate_percentage
FROM
    BrandReturnRates
ORDER BY
    return_rate_percentage DESC
LIMIT 10;

COMPARATOR VERDICT: Ordered mismatch: 0/10 positional matches

GOLD RESULT (first rows):
columns: ['brand', 'return_rate_pct']
['GardenPro', '25.63']
['GadgetHub', '24.76']
['SmartTech', '23.28']
['MediaHub', '22.8']
['BookWorld', '20.94']
... (10 rows in total)

SYSTEM RESULT (first rows):
columns: ['brand', 'return_rate_percentage']
['GardenPro', '25.32']
['SmartTech', '23.64']
['MediaHub', '22.75']
['HealthPlus', '21.3']
['FitGear', '20.75']
... (10 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
