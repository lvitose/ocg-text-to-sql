# FAILURE filip.014__ocg24__baseline__iter3

TIER: OCG-24   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: filip.014   DIFFICULTY: hard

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
WITH GroupCategoryMapping AS (
    -- Ensure each product group is uniquely mapped to one top-level category label.
    -- This handles the many-to-many relationship between product_reviews (via group_id)
    -- and g_products by providing a canonical category for each group.
    SELECT DISTINCT
        group_id,
        top_category_label
    FROM g_products
    WHERE top_category_label IS NOT NULL -- Exclude any products without a top category
),
ReviewCategories AS (
    -- Map each product review to its associated top-level category.
    -- Prioritize linking via the specific product SKU (for verified purchases)
    -- and fall back to the product group ID (for unverified reviews or if SKU link fails).
    SELECT
        pr.review_id,
        pr.rating,
        COALESCE(
            specific_product.top_category_label, -- Category from the specific SKU if available
            gcm.top_category_label               -- Fallback to category from the product group
        ) AS top_category_label
    FROM product_reviews AS pr
    LEFT JOIN g_products AS specific_product
        ON pr.sku = specific_product.sku
    LEFT JOIN GroupCategoryMapping AS gcm
        ON pr.group_id = gcm.group_id
    WHERE
        -- Ensure that we can associate the review with a category
        COALESCE(specific_product.top_category_label, gcm.top_category_label) IS NOT NULL
)
-- Calculate the average rating for each top-level category
SELECT
    top_category_label,
    ROUND(AVG(rating), 2) AS average_rating
FROM ReviewCategories
GROUP BY
    top_category_label
ORDER BY
    average_rating DESC,
    top_category_label ASC;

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
['Health & Beauty', '3.72']
['Toys & Games', '3.7']
['Electronics', '3.69']
['Sports & Outdoors', '3.68']
['Books & Media', '3.66']
... (7 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
