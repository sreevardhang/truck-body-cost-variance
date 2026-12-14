# Where did the overrun come from?

**Review Riverside’s paint operation first.** In this simulated 2025 production run, 848 of 1,200 orders exceeded their quotes. Actual cost was $17,408,124.77 against $17,110,769.17 quoted. The net overrun was **$297,355.60 (1.74%)** after including 352 orders under budget.

| Scope | Overrun | Above quote | Rework hours per order |
|---|---:|---:|---:|
| Riverside paint, Q2 | $1,448.38 | 0.78% | 0.12 |
| **Riverside paint, Q3** | **$113,483.77** | **54.02%** | **4.89** |
| Summit paint, Q3 | $1,859.25 | 1.05% | 0.13 |
| Riverside paint, Q4 | $4,331.05 | 1.89% | 0.14 |

The Q3 Riverside paint operation alone contributed **38.2% of the annual net overrun**. Its 158 orders incurred $68,450.02 in excess materials, $39,910.52 from additional labor time and $5,123.23 from rate differences. Rework was recorded on 133 orders. The pattern appears in all three months and all three product families.

## Does product mix explain the gap?

For each product, the [SQL analysis](../sql/03_analysis.sql) multiplies its prior-quarter variance rate by its current quoted dollars at the same plant and stage. Summing these estimates gives a **$1,728.05** expected overrun at Q2 rates. The remaining **$111,755.72** is a diagnostic estimate. A single prior quarter cannot establish causality or predict recoverable savings. Q4 also illustrates why an abnormal baseline can exaggerate a subsequent improvement.

## What to check next

Review repeat material issues and rework cards against paint inspection records. Separate defects from planned touch-ups, then pilot a first-pass quality check on one product family. Compare extra material per unit and rework hours per order with Summit before expanding the pilot. The synthetic inputs include no defect codes or intervention outcomes.

[Monthly trend](monthly.csv) · [Stage contributions](stage_breakdown.csv) · [Quarterly comparison](quarterly_diagnostics.csv)

