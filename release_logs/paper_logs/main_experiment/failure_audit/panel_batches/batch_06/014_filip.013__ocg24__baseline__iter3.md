# FAILURE filip.013__ocg24__baseline__iter3

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: filip.013   DIFFICULTY: hard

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
WITH filtered_order_items AS (
    -- Step 1: Filter relevant product order items for 2025, excluding cancelled orders
    SELECT
        p.brand,
        oi.product_quantity,
        oi.is_return
    FROM
        g_order_items AS oi
    INNER JOIN
        g_orders AS o
        ON oi.order_id = o.order_id
    INNER JOIN
        g_products AS p
        ON oi.product_sku = p.sku
    WHERE
        o.is_cancelled = FALSE
        AND oi.order_year = 2025
        AND oi.item_type = 'product'
),
brand_quantities AS (
    -- Step 2: Calculate total units originally ordered and total units returned per brand
    SELECT
        brand,
        SUM(CASE WHEN is_return = FALSE THEN product_quantity ELSE 0 END) AS total_units_originally_ordered,
        SUM(CASE WHEN is_return = TRUE THEN ABS(product_quantity) ELSE 0 END) AS total_units_returned
    FROM
        filtered_order_items
    GROUP BY
        brand
),
ranked_brands AS (
    -- Step 3: Filter brands with at least 100 units originally ordered and calculate return rate
    SELECT
        brand,
        (100.0 * total_units_returned) / NULLIF(total_units_originally_ordered, 0) AS return_rate_percentage
    FROM
        brand_quantities
    WHERE
        total_units_originally_ordered >= 100
)
-- Step 4: Select the top 10 brands, rounded to 2 decimal places, ordered by return rate
SELECT
    brand,
    ROUND(return_rate_percentage, 2) AS return_rate_percentage
FROM
    ranked_brands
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
