# FAILURE ratko.007__ocg32__baseline__iter3

TIER: OCG-32   SYSTEM: full-schema baseline (information-complete dump, no tools)   ITERATION: 3   QUESTION ID: ratko.007   DIFFICULTY: hard

QUESTION:
Compare verified product reviews against unverified ones across the whole review history. For each of the two groups, return whether the review was verified, the number of reviews in that group, and the average star rating rounded to 4 decimals. Return the verified group first, the unverified group second.

GOLD SQL:
SELECT verified_purchase,
       COUNT(*) AS n_reviews,
       ROUND(AVG(rating)::DOUBLE, 4) AS avg_rating
FROM product_reviews
GROUP BY verified_purchase
ORDER BY verified_purchase DESC

SYSTEM SQL:
SELECT
    CASE
        WHEN pr.verified_purchase = TRUE THEN 'Verified'
        ELSE 'Unverified'
    END AS review_status,
    COUNT(pr.review_id) AS number_of_reviews,
    ROUND(AVG(pr.rating), 4) AS average_star_rating
FROM
    product_reviews AS pr
GROUP BY
    pr.verified_purchase
ORDER BY
    pr.verified_purchase DESC;

COMPARATOR VERDICT: Ordered mismatch: 0/2 positional matches

GOLD RESULT (first rows):
columns: ['verified_purchase', 'n_reviews', 'avg_rating']
['True', '2400', '3.7104']
['False', '600', '3.6217']

SYSTEM RESULT (first rows):
columns: ['review_status', 'number_of_reviews', 'average_star_rating']
['Verified', '2400', '3.7104']
['Unverified', '600', '3.6217']

BASELINE RETRY LOG: [{'attempt': 1, 'validate_errors': False, 'issue': None}]
