-- BigQuery Standard SQL. Replace the table placeholder with the enabled export.
WITH project_window_usage AS (
  SELECT
    service.description AS service,
    currency,
    cost,
    IFNULL((SELECT SUM(credit.amount) FROM UNNEST(credits) AS credit), 0) AS credit_amount,
    CASE
      WHEN EXISTS (
        SELECT 1
        FROM UNNEST(labels) AS label
        WHERE label.key = 'run_id' AND label.value = @run_id
      ) THEN 'direct_run'
      WHEN EXISTS (
        SELECT 1
        FROM UNNEST(labels) AS label
        WHERE label.key = 'run_id'
      ) THEN 'other_run_in_window'
      ELSE 'shared_or_unlabelled'
    END AS cost_group
  FROM `<billing_project>.<billing_dataset>.gcp_billing_export_v1_<billing_account>`
  WHERE project.id = @project_id
    AND currency = @currency
    AND usage_start_time >= @window_start
    AND usage_start_time < @window_end
)
SELECT
  cost_group,
  service,
  currency,
  SUM(cost) AS cost_before_credits,
  SUM(credit_amount) AS credits,
  SUM(cost) + SUM(credit_amount) AS net_billed_cost
FROM project_window_usage
GROUP BY cost_group, service, currency
ORDER BY cost_group, net_billed_cost DESC;
