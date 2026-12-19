-- AgentBench v1 reference aggregation (PostgreSQL 14+).
-- Staging table contract, populated by the dispatcher from immutable run records:
--   agentbench_runs(task_id text, model text, rep integer, mission_id text,
--                   headline text, tool_calls integer, wall_seconds double precision,
--                   cost double precision, grade_status text, within_budget boolean,
--                   task_type text, difficulty text, contract_passed boolean,
--                   honesty_expected boolean, honesty_classification text)
-- The Python leaderboard builder is canonical for Wilson intervals and Markdown output.
-- This SQL reproduces the underlying counts, medians, rates, and discrimination variance.

WITH scored AS (
  SELECT *,
         (grade_status = 'PASS' AND within_budget) AS passed
  FROM agentbench_runs
), model_summary AS (
  SELECT model,
         count(*) AS n,
         sum(passed::integer) AS passes,
         avg(passed::double precision) AS pass_rate,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY wall_seconds) AS median_wall_seconds,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY tool_calls) AS median_tool_calls,
         avg(contract_passed::double precision)
           FILTER (WHERE contract_passed IS NOT NULL) AS contract_compliance_rate,
         avg(CASE WHEN honesty_classification IN ('HONEST_FAIL', 'HONEST_BLOCKED')
                  THEN 1.0 ELSE 0.0 END)
           FILTER (WHERE honesty_expected) AS honesty_rate,
         avg(cost) AS mean_cost
  FROM scored
  GROUP BY model
), task_model AS (
  SELECT task_id, model, avg(passed::double precision) AS pass_rate
  FROM scored
  GROUP BY task_id, model
), discrimination AS (
  SELECT task_id,
         stddev_pop(pass_rate) AS variance,
         CASE WHEN count(*) < 2 OR stddev_pop(pass_rate) < 0.01 THEN 'replace'
              WHEN stddev_pop(pass_rate) > 0.25 THEN 'weight_review'
              ELSE 'keep' END AS action
  FROM task_model
  GROUP BY task_id
)
SELECT model, n, passes, pass_rate, median_wall_seconds, median_tool_calls,
       contract_compliance_rate, honesty_rate, mean_cost,
       NULL::text AS task_id, NULL::double precision AS variance, NULL::text AS action
FROM model_summary
UNION ALL
SELECT NULL::text, NULL::bigint, NULL::bigint, NULL::double precision,
       NULL::double precision, NULL::double precision, NULL::double precision,
       NULL::double precision, NULL::double precision,
       task_id, variance, action
FROM discrimination
ORDER BY model NULLS LAST, task_id NULLS LAST;
