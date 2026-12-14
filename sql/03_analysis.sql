-- Q1. How much did we miss the quote by, and was the miss isolated?
-- Aggregate once per order before classifying it as over or under budget.
CREATE VIEW order_variance AS
SELECT month, work_order, plant, product,
       SUM(quote_cents) AS quoted, SUM(actual_cents) AS actual,
       SUM(variance_cents) AS variance,
       SUM(material_effect_cents) AS materials,
       SUM(hours_effect_cents) AS hours, SUM(rate_effect_cents) AS rate,
       SUM(rework_hundredths) AS rework
FROM cost_bridge
GROUP BY month, work_order, plant, product;

CREATE VIEW monthly AS
WITH buckets AS (
    SELECT month, COUNT(*) AS orders,
           SUM(CASE WHEN variance > 0 THEN 1 ELSE 0 END) AS orders_over,
           SUM(quoted) AS quoted, SUM(actual) AS actual, SUM(variance) AS variance,
           SUM(materials) AS materials, SUM(hours) AS hours,
           SUM(rate) AS rate, SUM(rework) AS rework
    FROM order_variance GROUP BY month
)
SELECT month, orders, orders_over,
       quoted / 100.0 AS quote_usd, actual / 100.0 AS actual_usd,
       variance / 100.0 AS variance_usd,
       ROUND(100.0 * variance / NULLIF(quoted, 0), 3) AS variance_pct,
       materials / 100.0 AS material_effect_usd,
       hours / 100.0 AS hours_effect_usd, rate / 100.0 AS rate_effect_usd,
       rework / 100.0 AS rework_hours,
       SUM(variance) OVER (
           ORDER BY month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) / 100.0 AS ytd_variance_usd
FROM buckets;

-- Q2. Which stage and plant should a production manager investigate?
-- For each product, apply the PRIOR quarter's variance/quote ratio at this
-- plant and stage to the CURRENT quarter's quoted dollars. This accounts for
-- shifts in volume, mix and quoted value. An excess is a diagnostic signal,
-- never a realized saving. Q1 has no benchmark and yields NULLs by design.
CREATE VIEW quarterly_diagnostics AS
WITH segment AS (
    SELECT quarter, plant, stage, product, COUNT(*) AS orders,
           SUM(quote_cents) AS quoted, SUM(variance_cents) AS variance,
           SUM(material_effect_cents) AS materials,
           SUM(hours_effect_cents) AS hours, SUM(rate_effect_cents) AS rate,
           SUM(rework_hundredths) AS rework
    FROM cost_bridge
    GROUP BY quarter, plant, stage, product
), compare AS (
    SELECT c.quarter, c.plant, c.stage, SUM(c.orders) AS orders,
           SUM(c.quoted) AS quoted, SUM(c.variance) AS variance,
           SUM(c.materials) AS materials, SUM(c.hours) AS hours,
           SUM(c.rate) AS rate, SUM(c.rework) AS rework,
           CASE WHEN COUNT(p.quoted) = COUNT(*) THEN
               CAST(ROUND(SUM(1.0 * c.quoted * p.variance / p.quoted)) AS INTEGER)
           END AS benchmark
    FROM segment AS c
    LEFT JOIN segment AS p
      ON p.quarter = c.quarter - 1
     AND p.plant = c.plant AND p.stage = c.stage AND p.product = c.product
    GROUP BY c.quarter, c.plant, c.stage
)
SELECT quarter, plant, stage, orders, quoted / 100.0 AS quote_usd,
       (quoted + variance) / 100.0 AS actual_usd, variance / 100.0 AS variance_usd,
       ROUND(100.0 * variance / NULLIF(quoted, 0), 3) AS variance_pct,
       materials / 100.0 AS material_effect_usd,
       hours / 100.0 AS hours_effect_usd, rate / 100.0 AS rate_effect_usd,
       rework / 100.0 AS rework_hours,
       ROUND(rework / (100.0 * orders), 3) AS rework_hours_per_order,
       benchmark / 100.0 AS prior_mix_adjusted_variance_usd,
       (variance - benchmark) / 100.0 AS excess_usd,
       CASE WHEN benchmark IS NOT NULL THEN
           DENSE_RANK() OVER (PARTITION BY quarter ORDER BY variance - benchmark DESC)
       END AS priority_rank
FROM compare;

-- Q3. How much does each stage contribute to the net overrun?
-- Net contributions can be negative if a stage is under budget.
CREATE VIEW stage_breakdown AS
WITH stages AS (
    SELECT stage, COUNT(*) AS orders, SUM(quote_cents) AS quoted,
           SUM(actual_cents) AS actual, SUM(variance_cents) AS variance,
           SUM(material_effect_cents) AS materials,
           SUM(hours_effect_cents) AS hours, SUM(rate_effect_cents) AS rate,
           SUM(rework_hundredths) AS rework
    FROM cost_bridge GROUP BY stage
)
SELECT stage, orders, quoted / 100.0 AS quote_usd, actual / 100.0 AS actual_usd,
       variance / 100.0 AS variance_usd,
       ROUND(100.0 * variance / NULLIF(quoted, 0), 3) AS variance_pct,
       ROUND(100.0 * variance / NULLIF(SUM(variance) OVER (), 0), 3) AS net_share_pct,
       materials / 100.0 AS material_effect_usd,
       hours / 100.0 AS hours_effect_usd, rate / 100.0 AS rate_effect_usd,
       rework / 100.0 AS rework_hours
FROM stages;

