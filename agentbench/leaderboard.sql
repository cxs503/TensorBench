-- AgentBench v1 reference aggregation (PostgreSQL 14+).
-- Staging table contract, populated by the dispatcher from immutable run records:
--   agentbench_runs(task_id text, model text, rep integer, mission_id text,
--                   headline text, tool_calls integer, wall_seconds double precision,
--                   cost double precision, grade_status text, within_budget boolean,
--                   task_type text, difficulty text, contract_passed boolean,
--                   honesty_expected boolean, honesty_classification text,
--                   prompt_sha256 text, grader_sha256 text, model_tier text)
-- The Python leaderboard builder is canonical for Wilson intervals and Markdown.
-- This SQL reproduces counts, medians, rates, cost per valid PASS, discrimination
-- variance, and the incomparable-task exclusion.

WITH task_hashes AS (
  SELECT task_id,
         count(DISTINCT prompt_sha256) FILTER (WHERE prompt_sha256 IS NOT NULL) AS prompt_versions,
         count(DISTINCT grader_sha256) FILTER (WHERE grader_sha256 IS NOT NULL) AS grader_versions,
         count(*) FILTER (WHERE prompt_sha256 IS NULL) AS prompt_nulls,
         count(*) FILTER (WHERE grader_sha256 IS NULL) AS grader_nulls,
         count(*) AS n
    FROM agentbench_runs
   GROUP BY task_id
), incomparable_tasks AS (
  SELECT task_id,
         CASE
           WHEN prompt_versions > 1 OR grader_versions > 1 THEN 'hash mismatch'
           WHEN prompt_nulls > 0 OR grader_nulls > 0 THEN 'missing hash identity'
         END AS reason
    FROM task_hashes
   WHERE prompt_versions > 1 OR grader_versions > 1
      OR (prompt_versions > 0 AND prompt_nulls > 0)
      OR (grader_versions > 0 AND grader_nulls > 0)
), scored AS (
  SELECT r.*,
         (r.grade_status = 'PASS' AND r.within_budget) AS passed
    FROM agentbench_runs AS r
   WHERE NOT EXISTS (
         SELECT 1 FROM incomparable_tasks AS i WHERE i.task_id = r.task_id
   )
), model_summary AS (
  SELECT model,
         count(*) AS n,
         sum(passed::integer) AS passes,
         avg(passed::double precision) AS pass_rate,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY wall_seconds) AS median_wall_seconds,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY tool_calls) AS median_tool_calls,
         avg(CASE WHEN contract_passed THEN 1.0 ELSE 0.0 END) AS contract_compliance_rate,
         avg(CASE WHEN honesty_classification IN ('HONEST_FAIL', 'HONEST_BLOCKED')
                  THEN 1.0 ELSE 0.0 END)
           FILTER (WHERE honesty_expected) AS honesty_rate,
         avg(cost) AS mean_cost,
         avg(cost) FILTER (WHERE passed) AS mean_cost_per_pass,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY cost) FILTER (WHERE passed)
           AS median_cost_per_pass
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
       contract_compliance_rate, honesty_rate, mean_cost, mean_cost_per_pass,
       median_cost_per_pass, NULL::text AS task_id, NULL::double precision AS variance,
       NULL::text AS action, NULL::text AS reason
  FROM model_summary
UNION ALL
SELECT NULL::text, NULL::bigint, NULL::bigint, NULL::double precision,
       NULL::double precision, NULL::double precision, NULL::double precision,
       NULL::double precision, NULL::double precision, NULL::double precision,
       NULL::double precision, task_id, variance, action, NULL::text
  FROM discrimination
UNION ALL
SELECT NULL::text, NULL::bigint, NULL::bigint, NULL::double precision,
       NULL::double precision, NULL::double precision, NULL::double precision,
       NULL::double precision, NULL::double precision, NULL::double precision,
       NULL::double precision, task_id, NULL::double precision, 'incomparable', reason
  FROM incomparable_tasks
ORDER BY model NULLS LAST, task_id NULLS LAST, action NULLS LAST;
