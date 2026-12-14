# Data dictionary

All values come from a [seeded Python simulation](../pipeline/generate.py) of 2025 production. Each completed work order represents one truck body. No customer, supplier or employer records are included. The model covers direct materials and direct labor only. A quote is a cost estimate, so this analysis cannot establish revenue or margin.

## Source records

| CSV | Rows | Key and meaning |
|---|---:|---|
| [work_orders](raw/work_orders.csv) | 1,200 | One row per work_order with completion date, plant and product family |
| [quotes](raw/quotes.csv) | 7,200 | One budget per work_order and stage, including quoted material, planned hours and quoted hourly rate |
| [material_issues](raw/material_issues.csv) | 7,997 | One posted cost per work_order, stage and line_number |
| [time_cards](raw/time_cards.csv) | 7,997 | One labor entry per work_order, stage and work_type (Regular or Rework) |

Raw money uses integer US cents and raw time uses hundredths of a crew-hour. Labor cost rounds half up to cents per card. The [SQL model](../sql/02_cost_model.sql) totals each posting table independently before joining on work_order and stage. A direct join between issues and cards would produce 9,591 rows and count some costs twice.

## Power BI input

[mart.csv](mart.csv) has one row per work order and stage. Use a distinct order count because every order appears six times.

| Fields | Unit and interpretation |
|---|---|
| work_order, month | Synthetic key and completion month in YYYY-MM format |
| plant, product, stage | Two plants, three product families and six production stages |
| quoted_material, actual_material | Estimated and issued material in USD |
| quoted_labor, actual_labor | Estimated and posted labor in USD |
| planned_hours, actual_hours, rework_hours | Decimal crew-hours. Actual hours already include rework |

Positive variance means actual cost exceeded the quote. Divide total variance by total quoted cost for a weighted rate. SQL separates labor variance into the cost of extra hours at the quoted rate and the remaining rate effect.

The generator shifts product mix midyear and increases the chance and severity of rework and additional material issues at Riverside Paint in Q3. The SQL ranking uses recorded costs only. These assumptions create a known test case for the analysis.

