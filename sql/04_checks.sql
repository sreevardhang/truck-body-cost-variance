-- One row per failed check. The loader aborts on any result.
WITH bad_quotes AS (
    SELECT o.work_order
    FROM work_orders AS o LEFT JOIN quotes AS q USING (work_order)
    GROUP BY o.work_order HAVING COUNT(q.stage) <> 6
), totals AS (
    SELECT SUM(actual_material_cents) AS materials, SUM(actual_labor_cents) AS labor
    FROM stage_costs
)
SELECT 'Expected 1,200 completed work orders' AS failure
WHERE (SELECT COUNT(*) FROM work_orders) <> 1200
UNION ALL SELECT 'Unexpected completion year' WHERE EXISTS (
    SELECT 1 FROM work_orders WHERE substr(completed_on, 1, 4) <> '2025'
)
UNION ALL SELECT 'Missing quote or unexpected number of stages'
WHERE EXISTS (SELECT 1 FROM bad_quotes)
   OR (SELECT COUNT(DISTINCT stage) FROM quotes) <> 6
UNION ALL SELECT 'Missing postings or multiplied work-order stages'
WHERE (SELECT COUNT(*) FROM stage_costs) <> (SELECT COUNT(*) FROM quotes)
UNION ALL SELECT 'Duplicate work-order stage' WHERE EXISTS (
    SELECT 1 FROM stage_costs GROUP BY work_order, stage HAVING COUNT(*) > 1
)
UNION ALL SELECT 'Rework exceeds reported time or regular time is absent'
WHERE EXISTS (SELECT 1 FROM stage_costs WHERE actual_hundredths <= rework_hundredths)
UNION ALL SELECT 'Cost bridge does not tie to actual less quote' WHERE EXISTS (
    SELECT 1 FROM cost_bridge
    WHERE variance_cents <> material_effect_cents + hours_effect_cents + rate_effect_cents
)
UNION ALL SELECT 'Posted cost does not tie to source transactions'
FROM totals
WHERE materials <> (SELECT SUM(amount_cents) FROM material_issues)
   OR labor <> (SELECT SUM((hundredths * rate_cents + 50) / 100) FROM time_cards)
UNION ALL SELECT 'Missing product benchmark after Q1' WHERE EXISTS (
    SELECT 1 FROM quarterly_diagnostics WHERE quarter > 1 AND excess_usd IS NULL
);

