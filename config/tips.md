# SQL Tips for This Database

## Take your time — write SQL modularly, in CTEs

Do not rush a one-shot monolithic query. Build the answer step by step using
named CTEs (`WITH name AS (...), other AS (...) SELECT ...`) — each CTE
should produce one well-defined intermediate result you can reason about on
its own. This makes mistakes easier to spot and fix, and it composes
naturally with the next pattern.

## Aggregation: avoid fan-out via CTE-per-metric

When asked "for each X, show metric_A, metric_B, metric_C" (e.g. supplier
scorecards, campaign reports), compute each metric in its OWN CTE grouped
by X, then `LEFT JOIN` them at the end. Do NOT join all source tables
together first and then `GROUP BY` — that inflates `SUM`s and `COUNT`s
via fan-out (a row from one side gets duplicated by many-side rows from
another).

## Column names must be verbatim

Every `table.column` in your SQL must appear verbatim in the schema. Do not invent variants by adding prefixes, suffixes, or shortening (e.g. `revenue_gross` stays `revenue_gross`, not `line_item_amount_gross` or `revenue_gross_chf`). If you are not sure a column exists on a table, double-check it against the schema before using it.

## Date and timestamp columns — no SUBSTR/LEFT/SUBSTRING

For DATE or TIMESTAMP columns, extract parts with `EXTRACT(YEAR|MONTH|DAY FROM col)` or format with `strftime('%Y-%m', col)`. Do NOT use `SUBSTR`, `SUBSTRING`, or `LEFT` on DATE/TIMESTAMP types — DuckDB errors. If you truly need string slicing, CAST to VARCHAR first: `SUBSTR(CAST(col AS VARCHAR), 1, 7)`.

## Order Items vs Orders — When to Use Which

**g_orders** has precomputed order-level totals (total_amount, total_margin_gross, quantity counts). Use it when:
- Question asks for order-level aggregation with no product-level filters
- Example: "average order value", "orders per month", "orders with vouchers"

**g_order_items** has line-level detail. You MUST use it when:
- Filtering by item_type (product, voucher, shipping_cost)
- Filtering by product attributes (brand, category) AND computing revenue/margin — because g_orders totals include all item types, not just the filtered product
- Computing demand (is_return = FALSE) or return value (is_return = TRUE)
- The question mentions "product sales", "product revenue", or "item-level"

**Common mistake**: Using g_orders.total_amount when the question asks for "product revenue" — total_amount includes shipping and voucher impacts. Use g_order_items WHERE item_type = 'product' instead, or g_orders.products_revenue_gross.

## Precomputed Metrics in g_products

g_products has lifetime totals: total_revenue_gross, total_orders_count, return_rate, etc. These are aggregated across ALL time with NO filters. They are fine for:
- "Which product has the highest revenue?" (all-time)
- "Products with return rate > 20%"

They are NOT usable when the question has:
- A time filter ("in Q1 2024") — precomputed metrics have no date dimension
- A customer filter ("for Swiss customers") — no customer dimension
- An order attribute filter ("paid by credit card") — no order property dimension

In those cases, go through g_order_items and aggregate yourself.

## Customer Analytics — Precomputed Lifetime Metrics

g_customer_analytics has lifetime_revenue_gross, avg_order_value_gross, return_rate_percent, etc. Same rule: fine for all-time customer questions, but if you need to filter by time period or order attribute, join through g_orders/g_order_items.

## Product Properties — Key-Value Table

product_property_optimized stores attributes like size, material, weight as rows (not columns):
```
product_id | property_name | property_value
PROD-001   | color         | Red
PROD-001   | size          | XL
PROD-001   | material      | Cotton
```

To filter by color: `WHERE property_name = 'color' AND property_value = 'Red'`
To get color as a column: pivot or filter with a subquery.

## Reviews are at Group Level

product_reviews joins to g_products on group_id (not sku, not product_id). Multiple product variants (sizes of the same shirt) share reviews. Be aware of fan-out: joining products to reviews through group_id produces multiple rows per review if multiple SKUs share a group.

## Shipments — One Order Can Have Multiple

12% of orders have 2+ shipments (split shipping). When counting deliveries or calculating delivery time, use shipments table, not g_orders. Cancelled and pickup orders have no shipments.

## Cancelled Orders

Always filter `WHERE is_cancelled = FALSE` when computing revenue, order counts, or other business metrics, unless the question specifically asks about cancellations.

## GA Events — Anonymous Sessions

silver_google_events_mock.customer_id is NULL for anonymous browsing sessions (~30%). Only logged-in sessions have customer_id. Use LEFT JOIN when connecting events to customers.

## Supplier Cost vs Retail Price

supplier_purchase_order_items.unit_cost is the wholesale cost (30-60% of retail). g_products.current_price is the retail price. The difference is the true product margin before operational costs.

## Fan-out and Join Cardinality

Before writing any JOIN, identify the cardinality of the relationship between the two tables. Then apply:

- **one-to-one / many-to-one**: safe to join and aggregate directly.
- **one-to-many**: the "one" side gets duplicated. AVG/SUM/COUNT on "one"-side columns will be inflated. Pre-aggregate the "many" side in a CTE first.
- **many-to-many**: cartesian explosion. Deduplicate one side with `SELECT DISTINCT key1, key2` before joining.

When you JOIN a table that has multiple rows per key (e.g., supplier_purchase_order_items has many rows per purchase_order_id), COUNT(*) and SUM() will be inflated. Use COUNT(DISTINCT ...) for the parent table's grain, or pre-aggregate in a subquery/CTE first.

Example mistake: Joining supplier_purchase_orders to supplier_purchase_order_items then doing COUNT(*) gives the total LINE ITEMS, not the total PURCHASE ORDERS. To count POs, use COUNT(DISTINCT po.purchase_order_id).

## DuckDB SQL Syntax

For date differences, use direct subtraction: `date1 - date2` returns an integer number of days.
You can also use `DATE_DIFF('day', date1, date2)`. Do NOT use JULIANDAY() or TIMESTAMP_DIFF() — they do not exist in DuckDB and will cause an error.

## "How many X have Y?" — Wrap in Subquery

When the question asks "how many X have Y" (e.g., "how many customers bought from 3+ suppliers", "how many shipments had 2+ failed attempts"), you need TWO levels of aggregation:
1. Inner: GROUP BY X, HAVING condition on Y
2. Outer: SELECT COUNT(*) FROM (inner)

Common mistake: doing `SELECT COUNT(DISTINCT x) ... GROUP BY x HAVING ...` returns individual rows, not a single count. Always wrap with `SELECT COUNT(*) FROM (SELECT ... GROUP BY ... HAVING ...) sub`.
