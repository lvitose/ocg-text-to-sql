# FAILURE filip.014__ocg14__baseline__iter3

TIER: OCG-14   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: filip.014   DIFFICULTY: hard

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
SELECT
  gp.top_category_label AS top_level_category,
  ROUND(AVG(pr.rating), 2) AS average_rating
FROM
  product_reviews AS pr
INNER JOIN
  g_products AS gp
ON
  pr.group_id = gp.group_id
GROUP BY
  gp.top_category_label
ORDER BY
  average_rating DESC,
  top_level_category ASC;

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
columns: ['top_level_category', 'average_rating']
['Electronics', '3.72']
['Toys & Games', '3.71']
['Health & Beauty', '3.68']
['Sports & Outdoors', '3.68']
['Books & Media', '3.67']
... (7 rows in total)

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
