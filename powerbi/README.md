# Power BI report

Open [CostReview.pbix](CostReview.pbix) for a populated two-page report. It contains the imported data and all 15 measures. The editable [CostReview.pbip](CostReview.pbip) holds the same report design as version-controlled text files. Keep both adjacent folders when moving the project.

## Report guide

| Page | Filters | Decision |
|---|---|---|
| Cost overview | Plant, product, quarter | Compare quoted and actual costs, identify the month of the increase and separate labor from materials. |
| Labor & rework | Stage, product, quarter | Check whether an overrun coincides with extra labor hours or higher rates of rework at one plant. |

The filters on each page work independently. Select a mark to narrow the other visuals on that page. Select it again to clear the selection. Positive cost variance is unfavorable. Parentheses indicate a negative value.

## Model

A work order has one observation per production stage. Each dimension filters the **Cost** fact table through a one-to-many, single-direction relationship. The design keeps the same measures usable at plant, product, stage and month level.

| Dimension | Key | Rows | Display fields |
|---|---|---:|---|
| Calendar | Month key | 12 | Month sorted by month number, quarter |
| Operations | Stage | 6 | Stage sorted by routing sequence |
| Plants | Plant | 2 | Plant |
| Products | Product | 3 | Product |
| Cost | Work order and stage together | 7,200 | Work order, measures |

The month represents the date the work order was completed. The model uses fixed decimal fields for costs and hours. Material and labor postings are aggregated independently in [SQL](../sql/02_cost_model.sql) and then joined to a quote at the same grain.

## Measures

The [model builder](build_model.py) contains every expression and its definition. The DAX below illustrates how slicers change both the numerator and denominator.

```dax
Work orders = DISTINCTCOUNT('Cost'[Work order])

Quoted cost = SUM('Cost'[Quoted material]) + SUM('Cost'[Quoted labor])

Actual cost = SUM('Cost'[Actual material]) + SUM('Cost'[Actual labor])

Cost variance = [Actual cost] - [Quoted cost]

Variance % = DIVIDE([Cost variance], [Quoted cost])

Rework % = DIVIDE([Rework hours], [Actual hours])
```

- **Cost** also includes variance per order. Material and labor variance reconcile the two components of the cost gap.
- **Time** includes planned hours, actual hours, extra hours, rework hours, rework share and rework per order. Rework hours are a subset of actual hours.
- **Cost check** returns zero when cost variance equals material variance plus labor variance.

For a quick verification, open **Labor & rework**, choose Paint and Q3, and leave Product on All. Riverside should show 158 orders, $113,484 over quote and 33.46% of actual hours spent on rework. Summit should show 132 orders, $1,859 over quote and 1.34% rework.

## Refresh the project

The input is a snapshot. The [builder](build_model.py) embeds the [SQL export](../data/mart.csv) and lookups as compressed CSVs in the semantic model. Power Query decodes and types them in memory. This keeps the example portable and avoids machine-specific file paths, credentials and database drivers.

1. Close the project before rebuilding. Run the following commands from the repository root. The builder replaces `CostReview.SemanticModel/model.bim`, so keep any custom measures in the builder or save your edits separately.
2. Open `CostReview.pbip` in Power BI Desktop. The source project omits the local cache. Use **Home → Refresh** and wait for all five tables. If Desktop first prompts for a relationship refresh, finish that step and refresh the data again. During the initial test, a second refresh cleared a transient Calendar query error.
3. Confirm the annual totals, then select **File → Save As** and choose **Power BI file (.pbix)** to update the standalone snapshot. Rebuilding the text model alone leaves the PBIX unchanged.

```sh
python pipeline/build.py
python powerbi/build_model.py
python powerbi/check_model.py
python preview/build.py
```

[Microsoft’s Power BI project reference](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview) explains how the report and semantic model folders work together.

