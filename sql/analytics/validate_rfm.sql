-- Replace <project>, <dataset> and <version> before execution.
SELECT
  COUNT(*) AS rows,
  COUNT(DISTINCT user_id) AS users,
  SUM(monetary) AS purchase_event_value
FROM `<project>.<dataset>.user_rfm_<version>`;

SELECT r_score, f_score, m_score, COUNT(*) AS users
FROM `<project>.<dataset>.user_rfm_<version>`
GROUP BY r_score, f_score, m_score
ORDER BY r_score, f_score, m_score;
