-- Purchase-event value is not accounting revenue: no order ID, quantity or refunds.
-- Replace <project>, <dataset> and <version> before execution.
SELECT
  category_code,
  SUM(purchases) AS purchase_events,
  SAFE_DIVIDE(SUM(purchases), SUM(SUM(purchases)) OVER ()) AS purchase_event_share
FROM `<project>.<dataset>.daily_funnel_<version>`
GROUP BY category_code
ORDER BY purchase_events DESC;
