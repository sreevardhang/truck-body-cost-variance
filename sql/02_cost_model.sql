-- Aggregate the two independent posting tables BEFORE joining. Joining raw
-- issues to raw time cards would count a two-issue, two-card stage four times.
-- Integer division of (positive value + 50) by 100 rounds to the nearest cent.
CREATE VIEW stage_costs AS
WITH materials AS (
    SELECT work_order, stage, SUM(amount_cents) AS actual_material_cents
    FROM material_issues
    GROUP BY work_order, stage
), labor AS (
    SELECT work_order, stage,
           SUM(hundredths) AS actual_hundredths,
           SUM(CASE WHEN work_type = 'Rework' THEN hundredths ELSE 0 END)
               AS rework_hundredths,
           SUM((hundredths * rate_cents + 50) / 100) AS actual_labor_cents
    FROM time_cards
    GROUP BY work_order, stage
)
SELECT q.work_order, substr(o.completed_on, 1, 7) AS month,
       (CAST(substr(o.completed_on, 6, 2) AS INTEGER) - 1) / 3 + 1 AS quarter,
       o.plant, o.product, q.stage, q.quoted_material_cents, m.actual_material_cents,
       (q.planned_hundredths * q.quoted_rate_cents + 50) / 100 AS quoted_labor_cents,
       l.actual_labor_cents,
       (l.actual_hundredths * q.quoted_rate_cents + 50) / 100 AS labor_at_quote_rate_cents,
       q.planned_hundredths, l.actual_hundredths, l.rework_hundredths
FROM quotes AS q
JOIN work_orders AS o USING (work_order)
JOIN materials AS m USING (work_order, stage)
JOIN labor AS l USING (work_order, stage);

-- Positive = over budget. Price the hours actually used at the original rate,
-- then isolate the change in rate. The two labor effects sum exactly to the
-- labor variance, including cent rounding at the time-card level.
CREATE VIEW cost_bridge AS
SELECT *,
       quoted_material_cents + quoted_labor_cents AS quote_cents,
       actual_material_cents + actual_labor_cents AS actual_cents,
       actual_material_cents - quoted_material_cents AS material_effect_cents,
       labor_at_quote_rate_cents - quoted_labor_cents AS hours_effect_cents,
       actual_labor_cents - labor_at_quote_rate_cents AS rate_effect_cents,
       actual_material_cents + actual_labor_cents
           - quoted_material_cents - quoted_labor_cents AS variance_cents
FROM stage_costs;

-- One row per work order and production stage. Keep cents for calculations
-- above and emit two decimal places only at the CSV boundary.
CREATE VIEW mart AS
SELECT work_order, month, plant, product, stage,
       printf('%.2f', quoted_material_cents / 100.0) AS quoted_material,
       printf('%.2f', actual_material_cents / 100.0) AS actual_material,
       printf('%.2f', quoted_labor_cents / 100.0) AS quoted_labor,
       printf('%.2f', actual_labor_cents / 100.0) AS actual_labor,
       printf('%.2f', planned_hundredths / 100.0) AS planned_hours,
       printf('%.2f', actual_hundredths / 100.0) AS actual_hours,
       printf('%.2f', rework_hundredths / 100.0) AS rework_hours
FROM stage_costs;

