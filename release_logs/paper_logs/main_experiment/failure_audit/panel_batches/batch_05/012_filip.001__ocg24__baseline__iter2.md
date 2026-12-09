# FAILURE filip.001__ocg24__baseline__iter2

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: filip.001   DIFFICULTY: very_hard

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
WITH DeliveredShipmentsIn2025 AS (
    -- Step 1: Identify all unique order_id and origin_warehouse pairs
    --         for shipments delivered in 2025.
    SELECT DISTINCT
        s.order_id,
        s.origin_warehouse AS warehouse_location
    FROM
        shipments AS s
    WHERE
        EXTRACT(YEAR FROM s.actual_delivery_date) = 2025
        AND s.shipment_status = 'delivered'
),
WarehouseRevenue AS (
    -- Step 2: Calculate total net revenue from relevant orders for each warehouse.
    --         Each order's product revenue will be attributed to any warehouse
    --         that had a delivered shipment for that order in 2025.
    SELECT
        ds.warehouse_location,
        SUM(goi.revenue_net) AS total_net_revenue_from_delivered_shipments
    FROM
        DeliveredShipmentsIn2025 AS ds
    JOIN
        g_order_items AS goi ON ds.order_id = goi.order_id
    JOIN
        g_orders AS go ON goi.order_id = go.order_id
    WHERE
        go.is_cancelled = FALSE
        AND goi.is_return = FALSE
        AND goi.item_type = 'product'
    GROUP BY
        ds.warehouse_location
),
WarehouseShiftCounts AS (
    -- Step 3: Count the total number of warehouse shifts worked at each location in 2025.
    SELECT
        ws.warehouse_location,
        COUNT(ws.shift_id) AS num_shifts_2025
    FROM
        warehouse_shifts AS ws
    WHERE
        EXTRACT(YEAR FROM ws.shift_date) = 2025
    GROUP BY
        ws.warehouse_location
),
WarehouseDistinctWorkers AS (
    -- Step 4: Count the number of distinct workers at each warehouse in 2025.
    SELECT
        ws.warehouse_location,
        COUNT(DISTINCT ws.employee_id) AS num_distinct_workers_2025
    FROM
        warehouse_shifts AS ws
    WHERE
        EXTRACT(YEAR FROM ws.shift_date) = 2025
    GROUP BY
        ws.warehouse_location
),
WarehouseAvgItemsPicked AS (
    -- Step 5: Calculate the average items picked per shift for warehouse pickers in 2025.
    SELECT
        ws.warehouse_location,
        ROUND(SUM(ws.items_picked) / NULLIF(COUNT(ws.shift_id), 0), 2) AS avg_items_picked_per_shift
    FROM
        warehouse_shifts AS ws
    JOIN
        employees AS e ON ws.employee_id = e.employee_id
    WHERE
        EXTRACT(YEAR FROM ws.shift_date) = 2025
        AND e.role = 'warehouse_picker'
    GROUP BY
        ws.warehouse_location
)
-- Final Join: Combine all metrics for the relevant warehouses
SELECT
    wr.warehouse_location,
    wr.total_net_revenue_from_delivered_shipments,
    COALESCE(wsc.num_shifts_2025, 0) AS num_warehouse_shifts_2025,
    COALESCE(wdw.num_distinct_workers_2025, 0) AS num_distinct_workers_2025,
    wap.avg_items_picked_per_shift -- Display NULL if no picking shifts for clarity
FROM
    WarehouseRevenue AS wr
LEFT JOIN
    WarehouseShiftCounts AS wsc ON wr.warehouse_location = wsc.warehouse_location
LEFT JOIN
    WarehouseDistinctWorkers AS wdw ON wr.warehouse_location = wdw.warehouse_location
LEFT JOIN
    WarehouseAvgItemsPicked AS wap ON wr.warehouse_location = wap.warehouse_location
ORDER BY
    wr.total_net_revenue_from_delivered_shipments DESC;

COMPARATOR VERDICT: Mismatch: expected 3 rows, got 3 (0/3 rows matched)

GOLD RESULT (first rows):
columns: ['warehouse_location', 'total_revenue_2025', 'n_shifts', 'n_workers', 'avg_items_picked_per_shift']
['WH-ZURICH', '684805.22', '4405', '21', '93.14']
['WH-BERN', '339953.58', '4766', '24', '78.03']
['WH-BASEL', '190706.76', '4437', '20', '73.52']

SYSTEM RESULT (first rows):
columns: ['warehouse_location', 'total_net_revenue_from_delivered_shipments', 'num_warehouse_shifts_2025', 'num_distinct_workers_2025', 'avg_items_picked_per_shift']
['WH-ZURICH', '650844.2000000009', '4405', '21', '139.84']
['WH-BERN', '329805.6100000003', '4766', '24', '139.23']
['WH-BASEL', '186802.27000000008', '4437', '20', '139.89']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
