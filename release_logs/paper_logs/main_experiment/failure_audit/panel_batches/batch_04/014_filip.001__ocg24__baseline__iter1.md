# FAILURE filip.001__ocg24__baseline__iter1

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: filip.001   DIFFICULTY: very_hard

QUESTION:
For each warehouse that fulfilled deliveries during 2025, return the total net revenue from delivered shipments originating there (looking at non-cancelled, non-returned line items only), the number of warehouse shifts worked at that location during 2025, the number of distinct workers who worked any shift there in 2025, and the average items picked per shift rounded to 2 decimals. Order from highest revenue to lowest.

GOLD SQL:
WITH ship_rev AS (
    SELECT sh.origin_warehouse,
           SUM(oi.revenue_net) AS total_revenue
    FROM shipments     sh
    JOIN g_orders      o  ON sh.order_id = o.order_id
    JOIN g_order_items oi ON oi.order_id = o.order_id
    WHERE sh.shipment_status = 'delivered'
      AND o.is_cancelled = FALSE AND oi.is_return = FALSE
      AND EXTRACT(YEAR FROM sh.actual_delivery_date) = 2025
    GROUP BY sh.origin_warehouse
),
shifts_2025 AS (
    SELECT warehouse_location,
           COUNT(*)                       AS n_shifts,
           COUNT(DISTINCT employee_id)    AS n_workers,
           ROUND(AVG(items_picked)::DOUBLE, 2) AS avg_items_picked_per_shift
    FROM warehouse_shifts
    WHERE EXTRACT(YEAR FROM shift_date) = 2025
    GROUP BY warehouse_location
)
SELECT sr.origin_warehouse              AS warehouse_location,
       ROUND(sr.total_revenue::DOUBLE, 2) AS total_revenue_2025,
       COALESCE(s.n_shifts, 0)          AS n_shifts,
       COALESCE(s.n_workers, 0)         AS n_workers,
       s.avg_items_picked_per_shift
FROM ship_rev sr
LEFT JOIN shifts_2025 s ON s.warehouse_location = sr.origin_warehouse
ORDER BY total_revenue_2025 DESC

SYSTEM SQL:
WITH DeliveredOrdersFromWarehouse AS (
    -- Step 1: Identify all unique (order_id, origin_warehouse) pairs for shipments that were successfully
    -- delivered in the year 2025. This CTE identifies which orders are relevant for each warehouse.
    SELECT DISTINCT
        s.order_id,
        s.origin_warehouse
    FROM
        shipments AS s
    WHERE
        EXTRACT(YEAR FROM s.actual_delivery_date) = 2025
        AND s.shipment_status = 'delivered'
),
ProductRevenuePerWarehouse AS (
    -- Step 2: Calculate the total net product revenue for each warehouse.
    -- We join the relevant orders (identified in the previous CTE) with g_orders
    -- to get the pre-calculated products_revenue_net for each order.
    -- We filter for non-cancelled orders.
    -- The g_orders.products_revenue_net metric already excludes vouchers and shipping,
    -- and accounts for returns at the order level (only net products remaining after returns).
    -- Note: If an order had shipments originating from multiple warehouses and delivered in 2025,
    -- the total product revenue for that order will be attributed to each of those warehouses.
    -- This is a necessary simplification given the absence of shipment_id at the g_order_items level.
    SELECT
        dow.origin_warehouse,
        SUM(go.products_revenue_net) AS total_net_product_revenue
    FROM
        DeliveredOrdersFromWarehouse AS dow
    JOIN
        g_orders AS go ON dow.order_id = go.order_id
    WHERE
        go.is_cancelled = FALSE
    GROUP BY
        dow.origin_warehouse
),
WarehouseShiftMetrics AS (
    -- Step 3: Calculate warehouse operational metrics for the year 2025.
    -- This includes the total number of shifts, distinct workers, and average items picked per shift.
    SELECT
        ws.warehouse_location,
        COUNT(ws.shift_id) AS total_shifts_2025,
        COUNT(DISTINCT ws.employee_id) AS distinct_workers_2025,
        ROUND(AVG(CAST(ws.items_picked AS DOUBLE)), 2) AS avg_items_picked_per_shift
    FROM
        warehouse_shifts AS ws
    WHERE
        EXTRACT(YEAR FROM ws.shift_date) = 2025
    GROUP BY
        ws.warehouse_location
)
-- Final Selection: Combine revenue and operational metrics for each warehouse.
-- We LEFT JOIN to ensure that warehouses which had revenue (fulfilled deliveries) are the primary focus,
-- and their shift metrics are brought in if available.
SELECT
    prpw.origin_warehouse AS warehouse_location,
    prpw.total_net_product_revenue,
    wsm.total_shifts_2025,
    wsm.distinct_workers_2025,
    wsm.avg_items_picked_per_shift
FROM
    ProductRevenuePerWarehouse AS prpw
LEFT JOIN
    WarehouseShiftMetrics AS wsm
    ON prpw.origin_warehouse = wsm.warehouse_location
ORDER BY
    prpw.total_net_product_revenue DESC;

COMPARATOR VERDICT: Mismatch: expected 3 rows, got 3 (0/3 rows matched)

GOLD RESULT (first rows):
columns: ['warehouse_location', 'total_revenue_2025', 'n_shifts', 'n_workers', 'avg_items_picked_per_shift']
['WH-ZURICH', '684805.22', '4405', '21', '93.14']
['WH-BERN', '339953.58', '4766', '24', '78.03']
['WH-BASEL', '190706.76', '4437', '20', '73.52']

SYSTEM RESULT (first rows):
columns: ['warehouse_location', 'total_net_product_revenue', 'total_shifts_2025', 'distinct_workers_2025', 'avg_items_picked_per_shift']
['WH-ZURICH', '537706.2', '4405', '21', '93.14']
['WH-BERN', '278768.7799999999', '4766', '24', '78.03']
['WH-BASEL', '150077.77', '4437', '20', '73.52']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': True, 'issue': 'Schema validation errors:\n- DuckDB error: Catalog Error: Type with name FLOAT64 does not exist!'}, {'attempt': 2, 'validate_errors': False, 'issue': None}]
