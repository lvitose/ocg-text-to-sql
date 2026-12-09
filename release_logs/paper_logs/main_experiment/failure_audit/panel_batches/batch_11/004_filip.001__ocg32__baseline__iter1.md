# FAILURE filip.001__ocg32__baseline__iter1

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: filip.001   DIFFICULTY: very_hard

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
WITH DeliveredOrdersByWarehouse AS (
    -- Identify unique pairs of (origin_warehouse, order_id) for delivered, non-cancelled shipments in 2025.
    -- This ensures that only revenue from relevant orders/shipments is considered.
    -- An order's product revenue is linked to the warehouse that fulfilled a delivered shipment for that order in 2025.
    SELECT DISTINCT
        s.origin_warehouse,
        o.order_id
    FROM shipments AS s
    JOIN g_orders AS o
        ON s.order_id = o.order_id
    WHERE
        s.shipment_status = 'delivered'
        AND EXTRACT(YEAR FROM s.actual_delivery_date) = 2025
        AND o.is_cancelled = FALSE
),
WarehouseRevenue AS (
    -- Calculate the total net revenue for each origin_warehouse
    -- by summing the net revenue of non-returned product line items
    -- from the orders identified in DeliveredOrdersByWarehouse.
    SELECT
        dow.origin_warehouse,
        SUM(goi.revenue_net) AS total_net_revenue
    FROM DeliveredOrdersByWarehouse AS dow
    JOIN g_order_items AS goi
        ON dow.order_id = goi.order_id
    WHERE
        goi.is_return = FALSE
        AND goi.item_type = 'product'
    GROUP BY
        dow.origin_warehouse
),
WarehouseShifts AS (
    -- Count the total number of warehouse shifts worked at each location in 2025.
    SELECT
        ws.warehouse_location,
        COUNT(ws.shift_id) AS num_shifts
    FROM warehouse_shifts AS ws
    WHERE
        EXTRACT(YEAR FROM ws.shift_date) = 2025
    GROUP BY
        ws.warehouse_location
),
DistinctWorkers AS (
    -- Count the number of distinct employees who worked at each warehouse in 2025.
    SELECT
        ws.warehouse_location,
        COUNT(DISTINCT ws.employee_id) AS num_distinct_workers
    FROM warehouse_shifts AS ws
    WHERE
        EXTRACT(YEAR FROM ws.shift_date) = 2025
    GROUP BY
        ws.warehouse_location
),
AverageItemsPicked AS (
    -- Calculate the average number of items picked per shift for each warehouse in 2025, rounded to 2 decimal places.
    SELECT
        ws.warehouse_location,
        ROUND(AVG(ws.items_picked), 2) AS avg_items_picked_per_shift
    FROM warehouse_shifts AS ws
    WHERE
        EXTRACT(YEAR FROM ws.shift_date) = 2025
    GROUP BY
        ws.warehouse_location
)
-- Combine all the calculated metrics.
-- Start with WarehouseRevenue to ensure only warehouses with delivered shipments in 2025 are included.
SELECT
    wr.origin_warehouse,
    wr.total_net_revenue,
    COALESCE(ws_cte.num_shifts, 0) AS total_warehouse_shifts_2025,
    COALESCE(dw.num_distinct_workers, 0) AS distinct_workers_2025,
    COALESCE(aip.avg_items_picked_per_shift, 0.00) AS avg_items_picked_per_shift_2025
FROM WarehouseRevenue AS wr
LEFT JOIN WarehouseShifts AS ws_cte
    ON wr.origin_warehouse = ws_cte.warehouse_location
LEFT JOIN DistinctWorkers AS dw
    ON wr.origin_warehouse = dw.warehouse_location
LEFT JOIN AverageItemsPicked AS aip
    ON wr.origin_warehouse = aip.warehouse_location
ORDER BY
    wr.total_net_revenue DESC;

COMPARATOR VERDICT: Mismatch: expected 3 rows, got 3 (0/3 rows matched)

GOLD RESULT (first rows):
columns: ['warehouse_location', 'total_revenue_2025', 'n_shifts', 'n_workers', 'avg_items_picked_per_shift']
['WH-ZURICH', '684805.22', '4405', '21', '93.14']
['WH-BERN', '339953.58', '4766', '24', '78.03']
['WH-BASEL', '190706.76', '4437', '20', '73.52']

SYSTEM RESULT (first rows):
columns: ['origin_warehouse', 'total_net_revenue', 'total_warehouse_shifts_2025', 'distinct_workers_2025', 'avg_items_picked_per_shift_2025']
['WH-ZURICH', '650844.2000000008', '4405', '21', '93.14']
['WH-BERN', '329805.6100000003', '4766', '24', '78.03']
['WH-BASEL', '186802.2700000001', '4437', '20', '73.52']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': True, 'issue': "Schema validation errors:\n- Column 'num_shifts' does not exist in table 'warehouse_shifts'\n- Column 'origin_warehouse' d"}, {'attempt': 2, 'validate_errors': True, 'issue': "Schema validation errors:\n- Column 'num_shifts' does not exist in table 'warehouse_shifts'"}, {'attempt': 3, 'validate_errors': False, 'issue': None}]
