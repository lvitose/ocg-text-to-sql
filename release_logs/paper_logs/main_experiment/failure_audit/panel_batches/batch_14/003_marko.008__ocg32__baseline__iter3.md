# FAILURE marko.008__ocg32__baseline__iter3

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: marko.008   DIFFICULTY: very_hard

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
WITH brand_supplier_shipping_time AS (
    SELECT
        p.brand,
        s.supplier_id,
        s.supplier_name,
        AVG(DATE_DIFF('day', spo.order_date, spo.actual_delivery_date)) AS avg_shipping_days
    FROM g_products AS p
    JOIN supplier_purchase_order_items AS spoi
        ON p.sku = spoi.sku
    JOIN supplier_purchase_orders AS spo
        ON spoi.purchase_order_id = spo.purchase_order_id
    JOIN suppliers AS s
        ON p.supplier_id = s.supplier_id
    WHERE
        spo.status = 'delivered'
        AND spo.actual_delivery_date IS NOT NULL
    GROUP BY
        p.brand,
        s.supplier_id,
        s.supplier_name
),
qualified_brands_with_ranked_suppliers AS (
    SELECT
        brand,
        supplier_name,
        avg_shipping_days,
        COUNT(DISTINCT supplier_id) OVER (PARTITION BY brand) AS num_suppliers_for_brand,
        ROW_NUMBER() OVER (PARTITION BY brand ORDER BY avg_shipping_days ASC, supplier_name ASC) AS rnk_best,
        ROW_NUMBER() OVER (PARTITION BY brand ORDER BY avg_shipping_days DESC, supplier_name ASC) AS rnk_worst
    FROM brand_supplier_shipping_time
),
best_suppliers AS (
    SELECT
        brand,
        supplier_name AS best_supplier_name,
        ROUND(avg_shipping_days, 2) AS best_avg_shipping_days
    FROM qualified_brands_with_ranked_suppliers
    WHERE
        rnk_best = 1
        AND num_suppliers_for_brand >= 2
),
worst_suppliers AS (
    SELECT
        brand,
        supplier_name AS worst_supplier_name,
        ROUND(avg_shipping_days, 2) AS worst_avg_shipping_days
    FROM qualified_brands_with_ranked_suppliers
    WHERE
        rnk_worst = 1
        AND num_suppliers_for_brand >= 2
)
SELECT
    bs.brand,
    bs.best_supplier_name,
    bs.best_avg_shipping_days,
    ws.worst_supplier_name,
    ws.worst_avg_shipping_days,
    ROUND(ws.worst_avg_shipping_days - bs.best_avg_shipping_days, 2) AS gap
FROM best_suppliers AS bs
JOIN worst_suppliers AS ws
    ON bs.brand = ws.brand
ORDER BY
    gap DESC,
    bs.brand ASC
LIMIT 10;

COMPARATOR VERDICT: Ordered mismatch: 8/10 positional matches

GOLD RESULT (first rows):
columns: ['brand', 'best_supplier', 'best_avg_days', 'worst_supplier', 'worst_avg_days', 'gap_days']
['InnovateTech', 'TechSource GmbH', '8.19', 'Dragon Electronics Ltd', '40.25', '32.06']
['SmartTech', 'SmartParts AG', '7.89', 'Dragon Electronics Ltd', '39.08', '31.19']
['DigitalEdge', 'TechSource GmbH', '7.61', 'Dragon Electronics Ltd', '38.18', '30.57']
['ElectroMax', 'TechSource GmbH', '8.18', 'Dragon Electronics Ltd', '38.6', '30.42']
['GadgetHub', 'TechSource GmbH', '8.32', 'Dragon Electronics Ltd', '38.6', '30.28']
... (10 rows in total)

SYSTEM RESULT (first rows):
columns: ['brand', 'best_supplier_name', 'best_avg_shipping_days', 'worst_supplier_name', 'worst_avg_shipping_days', 'gap']
['InnovateTech', 'TechSource GmbH', '8.19', 'Dragon Electronics Ltd', '40.25', '32.06']
['SmartTech', 'SmartParts AG', '7.89', 'Dragon Electronics Ltd', '39.08', '31.19']
['DigitalEdge', 'TechSource GmbH', '7.61', 'Dragon Electronics Ltd', '38.18', '30.57']
['ElectroMax', 'TechSource GmbH', '8.18', 'Dragon Electronics Ltd', '38.6', '30.42']
['GadgetHub', 'TechSource GmbH', '8.32', 'Dragon Electronics Ltd', '38.6', '30.28']
... (10 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
