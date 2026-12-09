# FAILURE marko.008__ocg24__baseline__iter3

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: marko.008   DIFFICULTY: very_hard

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
WITH delivered_po_shipping_days AS (
    -- Calculate the shipping duration in days for each delivered purchase order.
    -- Shipping time is defined as the difference between actual delivery date and order date.
    SELECT
        spo.purchase_order_id,
        spo.supplier_id,
        DATE_DIFF('day', spo.order_date, spo.actual_delivery_date) AS shipping_days
    FROM
        supplier_purchase_orders AS spo
    WHERE
        spo.status = 'delivered'
        AND spo.actual_delivery_date IS NOT NULL -- Ensure actual delivery date is present for calculation
),
po_product_brands AS (
    -- Identify all distinct product brands associated with each purchase order.
    -- A single purchase order can contain products from multiple brands.
    SELECT DISTINCT
        spoi.purchase_order_id,
        gp.brand
    FROM
        supplier_purchase_order_items AS spoi
    JOIN
        g_products AS gp
        ON spoi.sku = gp.sku
),
po_brand_shipping_info AS (
    -- Combine the shipping duration of each purchase order with all the brands it contains.
    -- This step is crucial because the average shipping time needs to be computed
    -- for a supplier's POs that contain *at least one product of the given brand*.
    -- If a PO contains products from multiple brands, its shipping_days will be
    -- associated with each of those brands.
    SELECT
        dpsd.purchase_order_id,
        dpsd.supplier_id,
        ppb.brand,
        dpsd.shipping_days
    FROM
        delivered_po_shipping_days AS dpsd
    JOIN
        po_product_brands AS ppb
        ON dpsd.purchase_order_id = ppb.purchase_order_id
),
supplier_brand_avg_shipping AS (
    -- Calculate the average shipping days for each unique (supplier, brand) pair.
    -- This average is taken across all unique purchase orders supplied by 'supplier'
    -- that contained at least one product of 'brand'.
    SELECT
        pbsi.supplier_id,
        s.supplier_name,
        pbsi.brand,
        AVG(pbsi.shipping_days) AS avg_shipping_days
    FROM
        po_brand_shipping_info AS pbsi
    JOIN
        suppliers AS s
        ON pbsi.supplier_id = s.supplier_id
    GROUP BY
        pbsi.supplier_id,
        s.supplier_name,
        pbsi.brand
),
qualified_brands AS (
    -- Filter for brands that are supplied by at least two distinct suppliers.
    SELECT
        brand
    FROM
        supplier_brand_avg_shipping
    GROUP BY
        brand
    HAVING
        COUNT(DISTINCT supplier_id) >= 2
),
ranked_suppliers AS (
    -- For each qualified brand, rank suppliers based on their average shipping days.
    -- Ties in average shipping days are broken by supplier name alphabetically ascending.
    SELECT
        sbas.brand,
        sbas.supplier_name,
        sbas.avg_shipping_days,
        ROW_NUMBER() OVER (PARTITION BY sbas.brand ORDER BY sbas.avg_shipping_days ASC, sbas.supplier_name ASC) AS rnk_best,
        ROW_NUMBER() OVER (PARTITION BY sbas.brand ORDER BY sbas.avg_shipping_days DESC, sbas.supplier_name ASC) AS rnk_worst
    FROM
        supplier_brand_avg_shipping AS sbas
    JOIN
        qualified_brands AS qb
        ON sbas.brand = qb.brand
),
final_brand_performance AS (
    -- Extract the best and worst performing suppliers for each qualified brand
    -- using the ranks calculated in the previous CTE.
    SELECT
        brand,
        MAX(CASE WHEN rnk_best = 1 THEN supplier_name END) AS best_supplier_name,
        MAX(CASE WHEN rnk_best = 1 THEN avg_shipping_days END) AS best_supplier_avg_shipping_days,
        MAX(CASE WHEN rnk_worst = 1 THEN supplier_name END) AS worst_supplier_name,
        MAX(CASE WHEN rnk_worst = 1 THEN avg_shipping_days END) AS worst_supplier_avg_shipping_days
    FROM
        ranked_suppliers
    GROUP BY
        brand
)
-- Final selection, rounding, gap calculation, ordering, and limiting the results.
SELECT
    brand,
    best_supplier_name,
    ROUND(best_supplier_avg_shipping_days, 2) AS best_supplier_avg_shipping_days,
    worst_supplier_name,
    ROUND(worst_supplier_avg_shipping_days, 2) AS worst_supplier_avg_shipping_days,
    ROUND(worst_supplier_avg_shipping_days - best_supplier_avg_shipping_days, 2) AS gap
FROM
    final_brand_performance
ORDER BY
    gap DESC, -- Largest gap first
    brand ASC -- Tie-break by brand name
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
columns: ['brand', 'best_supplier_name', 'best_supplier_avg_shipping_days', 'worst_supplier_name', 'worst_supplier_avg_shipping_days', 'gap']
['InnovateTech', 'TechSource GmbH', '8.29', 'Dragon Electronics Ltd', '40.71', '32.42']
['SmartTech', 'SmartParts AG', '7.29', 'Dragon Electronics Ltd', '38.86', '31.56']
['GadgetHub', 'TechSource GmbH', '8.26', 'Dragon Electronics Ltd', '39.0', '30.74']
['ElectroMax', 'TechSource GmbH', '7.96', 'Dragon Electronics Ltd', '38.61', '30.64']
['DigitalEdge', 'TechSource GmbH', '7.84', 'Dragon Electronics Ltd', '38.44', '30.6']
... (10 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
