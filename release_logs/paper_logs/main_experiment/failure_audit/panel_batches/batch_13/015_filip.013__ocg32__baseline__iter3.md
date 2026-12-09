# FAILURE filip.013__ocg32__baseline__iter3

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: filip.013   DIFFICULTY: hard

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
WITH brand_line_item_quantities_2025 AS (
    -- Calculate initial ordered and returned quantities at the line item level for products in 2025
    SELECT
        p.brand,
        oi.order_id,
        -- Quantity initially ordered for product items (positive values)
        CASE WHEN oi.is_return = FALSE THEN oi.product_quantity ELSE 0 END AS initial_ordered_qty_per_item,
        -- Quantity returned for product return items (as a positive value, since product_quantity is negative for returns)
        CASE WHEN oi.is_return = TRUE THEN ABS(oi.product_quantity) ELSE 0 END AS returned_qty_per_item
    FROM
        g_order_items AS oi
    INNER JOIN
        g_orders AS o ON oi.order_id = o.order_id
    INNER JOIN
        g_products AS p ON oi.product_sku = p.sku
    WHERE
        o.is_cancelled = FALSE -- Exclude cancelled orders
        AND EXTRACT(YEAR FROM o.order_date) = 2025 -- Filter for orders placed in 2025
        AND oi.item_type = 'product' -- Only consider actual product line items for quantity calculations
),
brand_total_quantities_2025 AS (
    -- Aggregate total initial ordered and returned quantities for each brand in 2025
    SELECT
        brand,
        SUM(initial_ordered_qty_per_item) AS total_initial_ordered_qty,
        SUM(returned_qty_per_item) AS total_returned_qty
    FROM
        brand_line_item_quantities_2025
    GROUP BY
        brand
),
filtered_brands_with_return_rate AS (
    -- Filter brands with at least 100 product units originally ordered and calculate their return rate
    SELECT
        brand,
        total_initial_ordered_qty,
        total_returned_qty,
        -- Calculate the quantity-weighted return rate as a percentage
        (total_returned_qty * 100.0) / NULLIF(total_initial_ordered_qty, 0) AS return_rate_percentage
    FROM
        brand_total_quantities_2025
    WHERE
        total_initial_ordered_qty >= 100 -- Condition: at least 100 product units originally ordered
)
-- Select the top 10 brands by return rate, rounded to 2 decimal places
SELECT
    brand,
    ROUND(return_rate_percentage, 2) AS return_rate_percentage
FROM
    filtered_brands_with_return_rate
WHERE
    return_rate_percentage IS NOT NULL -- Exclude cases where division by zero resulted in NULL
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
