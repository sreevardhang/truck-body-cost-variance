-- Run in the SQL analytics endpoint of the attached Fabric lakehouse.
-- The table contains 2025 only. Positive values are costs above quote.
-- Dashboard check: 7,200 stages, 1,200 orders, $297,355.60 net overrun.
SELECT COUNT(*) AS stage_rows,
       COUNT(DISTINCT work_order) AS orders,
       SUM(actual_material + actual_labor - quoted_material - quoted_labor) AS overrun_usd
FROM dbo.truck_stage_costs;

-- Rank the operations. The denominator is the entire year's net overrun.
WITH quarterly AS (
    SELECT work_order, plant, stage,
           CASE WHEN [month] < '2025-04' THEN 1
                WHEN [month] < '2025-07' THEN 2
                WHEN [month] < '2025-10' THEN 3
                ELSE 4 END AS quarter_no,
           actual_material + actual_labor - quoted_material - quoted_labor AS variance_usd
    FROM dbo.truck_stage_costs
), totals AS (
    SELECT plant, stage, quarter_no,
           COUNT(DISTINCT work_order) AS work_orders,
           CAST(SUM(variance_usd) AS DECIMAL(18,2)) AS overrun_usd
    FROM quarterly
    GROUP BY plant, stage, quarter_no
)
SELECT plant, stage, quarter_no, work_orders, overrun_usd,
       CAST(100.0 * overrun_usd /
            NULLIF(CAST(SUM(overrun_usd) OVER () AS DECIMAL(18,2)), 0)
            AS DECIMAL(10,1)) AS pct_of_annual_overrun
FROM totals
ORDER BY overrun_usd DESC, plant, stage, quarter_no;
