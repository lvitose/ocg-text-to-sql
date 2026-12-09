# FAILURE marko.008__ocg24__baseline__iter1

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: marko.008   DIFFICULTY: very_hard

QUESTION:
For each product brand that is supplied by at least two distinct suppliers, identify both the best-performing and the worst-performing supplier for that brand and put them side by side in a single row per brand. The best supplier is the one with the shortest average shipping time for that brand; the worst supplier is the one with the longest average shipping time. Shipping time is the number of days between the purchase order date and the actual delivery date, averaged across all of that supplier's delivered purchase orders that contain at least one product of the given brand. For each qualifying brand return the following columns in this order: the brand name, the best supplier's name, the best supplier's average shipping days rounded to 2 decimals, the worst supplier's name, the worst supplier's average shipping days rounded to 2 decimals, and the gap (worst minus best) rounded to 2 decimals. Break ties on average shipping days by supplier name alphabetically ascending. Return only the top 10 brands by gap, ordered from largest gap to smallest, breaking ties on gap by brand name alphabetically ascending.

GOLD SQL:
WITH brand_supplier_avg AS (
    SELECT p.brand,
           s.supplier_name,
           AVG(DATE_DIFF('day', spo.order_date, spo.actual_delivery_date)) AS avg_days
    FROM supplier_purchase_orders spo
    JOIN suppliers s ON s.supplier_id = spo.supplier_id
    JOIN supplier_purchase_order_items spoi ON spoi.purchase_order_id = spo.purchase_order_id
    JOIN g_products p ON p.sku = spoi.sku
    WHERE spo.status = 'delivered'
      AND spo.actual_delivery_date IS NOT NULL
    GROUP BY p.brand, s.supplier_name
),
ranked AS (
    SELECT brand, supplier_name, avg_days,
           ROW_NUMBER() OVER (PARTITION BY brand ORDER BY avg_days ASC,  supplier_name ASC) AS best_rk,
           ROW_NUMBER() OVER (PARTITION BY brand ORDER BY avg_days DESC, supplier_name ASC) AS worst_rk
    FROM brand_supplier_avg
)
SELECT brand,
       MAX(CASE WHEN best_rk  = 1 THEN supplier_name END)               AS best_supplier,
       ROUND(MAX(CASE WHEN best_rk  = 1 THEN avg_days END)::DOUBLE, 2)  AS best_avg_days,
       MAX(CASE WHEN worst_rk = 1 THEN supplier_name END)               AS worst_supplier,
       ROUND(MAX(CASE WHEN worst_rk = 1 THEN avg_days END)::DOUBLE, 2)  AS worst_avg_days,
       ROUND((MAX(CASE WHEN worst_rk = 1 THEN avg_days END)
              - MAX(CASE WHEN best_rk = 1 THEN avg_days END))::DOUBLE, 2) AS gap_days
FROM ranked
GROUP BY brand
HAVING COUNT(DISTINCT supplier_name) >= 2
ORDER BY gap_days DESC, brand ASC
LIMIT 10

SYSTEM SQL:
WITH po_brand_mapping AS (
    -- Identify unique (purchase_order_id, brand) pairs
    -- A single purchase order can contain products of multiple brands, and multiple items of the same brand.
    -- We need to ensure each PO is counted once per brand it contains for shipping time calculation.
    SELECT DISTINCT
        spoi.purchase_order_id,
        gp.brand
    FROM
        supplier_purchase_order_items spoi
    JOIN
        g_products gp ON spoi.sku = gp.sku
),
supplier_brand_po_data AS (
    -- Link purchase orders to brands, get shipping times, and associate with the PO's supplier
    SELECT
        pbm.brand,
        spo.supplier_id,
        s.supplier_name,
        spo.purchase_order_id,
        DATE_DIFF('day', spo.order_date, spo.actual_delivery_date) AS shipping_time_days
    FROM
        po_brand_mapping pbm
    JOIN
        supplier_purchase_orders spo ON pbm.purchase_order_id = spo.purchase_order_id
    JOIN
        suppliers s ON spo.supplier_id = s.supplier_id
    WHERE
        spo.status = 'delivered' -- Only consider delivered purchase orders
        AND spo.actual_delivery_date IS NOT NULL
        AND spo.order_date IS NOT NULL
),
brand_supplier_avg_shipping AS (
    -- Calculate average shipping days for each (brand, supplier) combination
    SELECT
        brand,
        supplier_id,
        supplier_name,
        ROUND(AVG(shipping_time_days), 2) AS avg_shipping_days
    FROM
        supplier_brand_po_data
    GROUP BY
        brand,
        supplier_id,
        supplier_name
    HAVING
        -- Ensure the supplier has at least one delivered PO for this specific brand
        COUNT(DISTINCT purchase_order_id) > 0
),
qualified_brands AS (
    -- Identify brands that are supplied by at least two distinct suppliers (of purchase orders)
    SELECT
        brand
    FROM
        brand_supplier_avg_shipping
    GROUP BY
        brand
    HAVING
        COUNT(DISTINCT supplier_id) >= 2
),
ranked_suppliers_per_brand AS (
    -- Rank suppliers for each qualified brand based on average shipping days
    SELECT
        bsa.brand,
        bsa.supplier_name,
        bsa.avg_shipping_days,
        -- Rank for best supplier (shortest shipping time)
        ROW_NUMBER() OVER (PARTITION BY bsa.brand ORDER BY bsa.avg_shipping_days ASC, bsa.supplier_name ASC) AS rnk_best,
        -- Rank for worst supplier (longest shipping time)
        ROW_NUMBER() OVER (PARTITION BY bsa.brand ORDER BY bsa.avg_shipping_days DESC, bsa.supplier_name ASC) AS rnk_worst
    FROM
        brand_supplier_avg_shipping bsa
    JOIN
        qualified_brands qb ON bsa.brand = qb.brand
)
SELECT
    rb.brand AS brand_name,
    rb.supplier_name AS best_supplier_name,
    rb.avg_shipping_days AS best_supplier_avg_shipping_days,
    rw.supplier_name AS worst_supplier_name,
    rw.avg_shipping_days AS worst_supplier_avg_shipping_days,
    ROUND(rw.avg_shipping_days - rb.avg_shipping_days, 2) AS shipping_day_gap
FROM
    ranked_suppliers_per_brand rb
JOIN
    ranked_suppliers_per_brand rw ON rb.brand = rw.brand
WHERE
    rb.rnk_best = 1    -- Select the best supplier for each brand
    AND rw.rnk_worst = 1 -- Select the worst supplier for each brand
ORDER BY
    shipping_day_gap DESC,
    brand_name ASC
LIMIT 10;

COMPARATOR VERDICT: Ordered mismatch: 1/10 positional matches

GOLD RESULT (first rows):
columns: ['brand', 'best_supplier', 'best_avg_days', 'worst_supplier', 'worst_avg_days', 'gap_days']
['InnovateTech', 'TechSource GmbH', '8.19', 'Dragon Electronics Ltd', '40.25', '32.06']
['SmartTech', 'SmartParts AG', '7.89', 'Dragon Electronics Ltd', '39.08', '31.19']
['DigitalEdge', 'TechSource GmbH', '7.61', 'Dragon Electronics Ltd', '38.18', '30.57']
['ElectroMax', 'TechSource GmbH', '8.18', 'Dragon Electronics Ltd', '38.6', '30.42']
['GadgetHub', 'TechSource GmbH', '8.32', 'Dragon Electronics Ltd', '38.6', '30.28']
... (10 rows in total)

SYSTEM RESULT (first rows):
columns: ['brand_name', 'best_supplier_name', 'best_supplier_avg_shipping_days', 'worst_supplier_name', 'worst_supplier_avg_shipping_days', 'shipping_day_gap']
['InnovateTech', 'TechSource GmbH', '8.29', 'Dragon Electronics Ltd', '40.71', '32.42']
['SmartTech', 'SmartParts AG', '7.29', 'Dragon Electronics Ltd', '38.86', '31.57']
['GadgetHub', 'TechSource GmbH', '8.26', 'Dragon Electronics Ltd', '39.0', '30.74']
['ElectroMax', 'TechSource GmbH', '7.96', 'Dragon Electronics Ltd', '38.61', '30.65']
['DigitalEdge', 'TechSource GmbH', '7.84', 'Dragon Electronics Ltd', '38.44', '30.6']
... (10 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
