-- Replace <project>, <dataset> and <version> before execution.
SELECT
  COUNT(*) AS grains,
  SUM(views) AS views,
  SUM(carts) AS carts,
  SUM(purchases) AS purchases
FROM `<project>.<dataset>.daily_funnel_<version>`
WHERE view_to_cart_rate IS NOT NULL;

SELECT event_date, category_code, COUNT(*) AS rows_at_grain
FROM `<project>.<dataset>.daily_funnel_<version>`
GROUP BY event_date, category_code
HAVING COUNT(*) != 1;
