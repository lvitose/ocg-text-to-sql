# FAILURE filip.014__ocg32__baseline__iter1

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 1   QUESTION ID: filip.014   DIFFICULTY: hard

QUESTION:
Each product review is written about one specific product. Look up the top-level product category for that specific product, then for every top-level category compute the average review rating across all reviews of products belonging to that category. Round the average to 2 decimal places and order categories from highest average rating to lowest, breaking ties by category name alphabetically ascending.

GOLD SQL:
SELECT p.top_category_label,
       ROUND(AVG(r.rating), 2) AS avg_rating
FROM product_reviews r
JOIN g_products p ON r.sku = p.sku
GROUP BY p.top_category_label
ORDER BY avg_rating DESC, p.top_category_label ASC

SYSTEM SQL:
WITH product_categories AS (
    -- Get a distinct mapping of product groups to their top-level categories.
    -- All SKUs within a group are expected to belong to the same category.
    SELECT DISTINCT
        group_id,
        top_category_label
    FROM g_products
)
SELECT
    pc.top_category_label,
    ROUND(AVG(pr.rating), 2) AS average_rating
FROM
    product_reviews AS pr
JOIN
    product_categories AS pc
    ON pr.group_id = pc.group_id
GROUP BY
    pc.top_category_label
ORDER BY
    average_rating DESC,
    pc.top_category_label ASC;

COMPARATOR VERDICT: Ordered mismatch: 1/7 positional matches

GOLD RESULT (first rows):
columns: ['top_category_label', 'avg_rating']
['Electronics', '3.77']
['Books & Media', '3.73']
['Clothing', '3.73']
['Health & Beauty', '3.73']
['Toys & Games', '3.73']
... (7 rows in total)

SYSTEM RESULT (first rows):
columns: ['top_category_label', 'average_rating']
['Electronics', '3.73']
['Toys & Games', '3.7']
['Books & Media', '3.68']
['Health & Beauty', '3.68']
['Sports & Outdoors', '3.68']
... (7 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
