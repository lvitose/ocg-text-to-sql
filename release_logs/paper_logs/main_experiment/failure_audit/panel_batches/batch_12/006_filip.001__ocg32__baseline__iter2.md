# FAILURE filip.001__ocg32__baseline__iter2

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 2   QUESTION ID: filip.001   DIFFICULTY: very_hard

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
WITH OrderProductRevenue AS (
    -- Calculate the total net revenue for product items per order,
    -- excluding returns and cancelled orders.
    SELECT
        goi.order_id,
        SUM(goi.revenue_net) AS product_revenue_net_per_order
    FROM g_order_items AS goi
    JOIN g_orders AS go
        ON goi.order_id = go.order_id
    WHERE
        goi.is_return = FALSE
        AND goi.item_type = 'product'
        AND go.is_cancelled = FALSE
    GROUP BY
        goi.order_id
),
DeliveredShipments2025 AS (
    -- Identify all unique order_id and origin_warehouse pairs
    -- for delivered shipments in 2025.
    SELECT DISTINCT
        s.order_id,
        s.origin_warehouse
    FROM shipments AS s
    WHERE
        s.shipment_status = 'delivered'
        AND EXTRACT(YEAR FROM s.actual_delivery_date) = 2025
),
RevenueByWarehouse AS (
    -- Aggregate the product revenue by warehouse location.
    -- If an order had shipments from multiple warehouses delivered in 2025,
    -- its full product revenue (from non-cancelled, non-returned items)
    -- is attributed to each warehouse that made such a delivery.
    SELECT
        ds.origin_warehouse AS warehouse_location,
        SUM(opr.product_revenue_net_per_order) AS total_net_revenue
    FROM DeliveredShipments2025 AS ds
    JOIN OrderProductRevenue AS opr
        ON ds.order_id = opr.order_id
    GROUP BY
        ds.origin_warehouse
),
ShiftMetrics2025 AS (
    -- Calculate shift-related metrics for each warehouse in 2025.
    SELECT
        ws.warehouse_location,
        COUNT(ws.shift_id) AS num_warehouse_shifts,
        COUNT(DISTINCT ws.employee_id) AS num_distinct_workers,
        ROUND(AVG(ws.items_picked), 2) AS avg_items_picked_per_shift
    FROM warehouse_shifts AS ws
    WHERE
        EXTRACT(YEAR FROM ws.shift_date) = 2025
    GROUP BY
        ws.warehouse_location
)
SELECT
    rbw.warehouse_location,
    rbw.total_net_revenue,
    sm.num_warehouse_shifts,
    sm.num_distinct_workers,
    sm.avg_items_picked_per_shift
FROM RevenueByWarehouse AS rbw
LEFT JOIN ShiftMetrics2025 AS sm
    ON rbw.warehouse_location = sm.warehouse_location
ORDER BY
    rbw.total_net_revenue DESC;

COMPARATOR VERDICT: Mismatch: expected 3 rows, got 3 (0/3 rows matched)

GOLD RESULT (first rows):
columns: ['warehouse_location', 'total_revenue_2025', 'n_shifts', 'n_workers', 'avg_items_picked_per_shift']
['WH-ZURICH', '684805.22', '4405', '21', '93.14']
['WH-BERN', '339953.58', '4766', '24', '78.03']
['WH-BASEL', '190706.76', '4437', '20', '73.52']

SYSTEM RESULT (first rows):
columns: ['warehouse_location', 'total_net_revenue', 'num_warehouse_shifts', 'num_distinct_workers', 'avg_items_picked_per_shift']
['WH-ZURICH', '650844.2', '4405', '21', '93.14']
['WH-BERN', '329805.61', '4766', '24', '78.03']
['WH-BASEL', '186802.27', '4437', '20', '73.52']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
