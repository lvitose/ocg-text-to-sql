# FAILURE filip.001__ocg24__baseline__iter3

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: filip.001   DIFFICULTY: very_hard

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
WITH order_product_metrics AS (
    -- Calculate total net product revenue and count of distinct product SKUs for each order.
    -- This CTE focuses on non-cancelled orders and non-returned product line items.
    -- The output will be used to derive an average net revenue per distinct product SKU for each order.
    SELECT
        goi.order_id,
        SUM(goi.revenue_net) AS total_product_revenue_net,
        COUNT(DISTINCT goi.product_sku) AS distinct_product_skus_in_order
    FROM
        g_order_items AS goi
    JOIN
        g_orders AS go ON goi.order_id = go.order_id
    WHERE
        goi.item_type = 'product'
        AND goi.is_return = FALSE
        AND go.is_cancelled = FALSE
    GROUP BY
        goi.order_id
),
warehouse_delivered_revenue AS (
    -- Calculate the total net revenue attributed to each origin warehouse from delivered shipments in 2025.
    -- Revenue is attributed proportionally: (order's total product net revenue / order's total distinct product SKUs)
    -- multiplied by the number of distinct product SKUs in the specific shipment from that warehouse.
    SELECT
        s.origin_warehouse,
        SUM(
            CASE
                -- Prevent division by zero if an order somehow has no distinct product SKUs after filters
                WHEN opm.distinct_product_skus_in_order > 0
                THEN (opm.total_product_revenue_net * s.items_count) / opm.distinct_product_skus_in_order
                ELSE 0
            END
        ) AS total_net_revenue_from_delivered_shipments
    FROM
        shipments AS s
    JOIN
        order_product_metrics AS opm ON s.order_id = opm.order_id
    WHERE
        s.shipment_status = 'delivered'
        AND EXTRACT(YEAR FROM s.actual_delivery_date) = 2025
    GROUP BY
        s.origin_warehouse
),
warehouse_shift_summary AS (
    -- Summarize warehouse shift metrics for each warehouse location during 2025.
    SELECT
        ws.warehouse_location,
        COUNT(ws.shift_id) AS number_of_warehouse_shifts,
        COUNT(DISTINCT ws.employee_id) AS number_of_distinct_workers,
        SUM(ws.items_picked) AS total_items_picked,
        COUNT(ws.shift_id) AS total_shifts_for_avg_picked_calc -- Used to correctly calculate average per shift
    FROM
        warehouse_shifts AS ws
    WHERE
        EXTRACT(YEAR FROM ws.shift_date) = 2025
    GROUP BY
        ws.warehouse_location
)
-- Final selection: join delivered revenue with shift summaries.
-- Start with warehouse_delivered_revenue to ensure only warehouses fulfilling deliveries in 2025 are included.
SELECT
    wdr.origin_warehouse AS warehouse_location,
    wdr.total_net_revenue_from_delivered_shipments,
    COALESCE(wss.number_of_warehouse_shifts, 0) AS number_of_warehouse_shifts,
    COALESCE(wss.number_of_distinct_workers, 0) AS number_of_distinct_workers,
    ROUND(COALESCE(CAST(wss.total_items_picked AS FLOAT) / NULLIF(wss.total_shifts_for_avg_picked_calc, 0), 0), 2) AS average_items_picked_per_shift
FROM
    warehouse_delivered_revenue AS wdr
LEFT JOIN
    warehouse_shift_summary AS wss ON wdr.origin_warehouse = wss.warehouse_location
ORDER BY
    total_net_revenue_from_delivered_shipments DESC;

COMPARATOR VERDICT: Mismatch: expected 3 rows, got 3 (0/3 rows matched)

GOLD RESULT (first rows):
columns: ['warehouse_location', 'total_revenue_2025', 'n_shifts', 'n_workers', 'avg_items_picked_per_shift']
['WH-ZURICH', '684805.22', '4405', '21', '93.14']
['WH-BERN', '339953.58', '4766', '24', '78.03']
['WH-BASEL', '190706.76', '4437', '20', '73.52']

SYSTEM RESULT (first rows):
columns: ['warehouse_location', 'total_net_revenue_from_delivered_shipments', 'number_of_warehouse_shifts', 'number_of_distinct_workers', 'average_items_picked_per_shift']
['WH-ZURICH', '730573.9448333338', '4405', '21', '93.13999938964844']
['WH-BERN', '335868.5005', '4766', '24', '78.02999877929688']
['WH-BASEL', '178628.7876666666', '4437', '20', '73.5199966430664']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': True, 'issue': 'Schema validation errors:\n- DuckDB error: Parser Error: syntax error at or near "THYEN"'}, {'attempt': 2, 'validate_errors': False, 'issue': None}]
