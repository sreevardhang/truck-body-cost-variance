# Truck body cost variance

**Where should a plant manager look first when production runs over budget?**

Start with the paint line at Riverside. In the third quarter, this one operation accounted for **$113,484 of the $297,356 annual net overrun (38.2%)**. Rework rose to 4.89 hours per order, compared with 0.13 at the other plant. The next step is to review repeat material issues and rework records before changing quotes across the business.

This is a portfolio case study using **entirely synthetic data** for 2025. Both plants, all work orders and all amounts are fictional. The model covers direct material and direct labor in USD.

[Power BI report](powerbi/CostReview.pbix) · [Offline browser report](preview/index.html) · [SQL analysis](sql/03_analysis.sql) · [Findings](analysis/README.md) · [Data dictionary](data/README.md) · [Microsoft Fabric notebook](fabric/)

![Power BI cost overview with the monthly variance spike, cost by stage and a product comparison](docs/overview.png)

## Explore the case

Download and extract the repository. Open **`powerbi/CostReview.pbix`** in Power BI Desktop for the populated dashboard. To use the interactive browser version, open **`preview/index.html`** from the extracted folder. GitHub’s source viewer displays the HTML code. The local file contains all the data it needs.

1. In **Cost overview**, compare the monthly trend with cost variance by stage. September has the highest overrun rate. Paint contributes the most dollars over the year.
2. In **Labor & rework**, choose **Paint** and **Q3**, leaving Product on All. In the plant table, compare the overrun rate at Riverside (54.02%) with Summit (1.05%).
3. Review [the product-mix adjustment](analysis/README.md#does-product-mix-explain-the-gap). At the previous quarter’s rates, the same Q3 mix at Riverside would imply only $1,728 in paint overruns. The difference warrants investigation. It does not establish how much a process change would save.

![Power BI labor and rework page comparing two plants across months and six stages](docs/labor.png)

## How the analysis works

| Question | Method |
|---|---|
| Did actual costs exceed the quote? | Compare labor and material totals at work order and stage level, then sum the dollar differences. |
| Did the product mix change? | Apply the previous quarter’s variance rate for each plant, stage and product to the current quarter’s quoted dollars. Rank the largest residuals with `DENSE_RANK`. |
| Where did the extra labor cost come from? | Price actual hours at the quoted rate to isolate the time effect. The balance is the rate effect. |
| How do we avoid double counting? | Total material issues and time cards independently before joining. Count distinct work orders in DAX because each order has six stages. |

**Data flow**  
[Python simulation](pipeline/generate.py) → [four raw CSVs](data/raw) → [SQLite cost model](sql/02_cost_model.sql) → [7,200 order-stage records](data/mart.csv) → [Power BI model and measures](powerbi/README.md) and [browser preview](preview/index.html).

### Microsoft Fabric lakehouse

The [Python notebook](fabric/truck_costs.ipynb) rebuilds the cost table from the four raw CSVs. In a local Delta Lake test, every value in all 7,200 rows matched the SQL export. The [Fabric guide](fabric/README.md) explains how to save the table in a lakehouse and verify the 38.2% finding through the SQL analytics endpoint.

### Reproduce the results

Use Python 3.10 or newer with SQLite 3.25 or newer. The pipeline uses the standard library. Run from the repository root.

```sh
python pipeline/build.py
python -m unittest discover -s tests -v
python powerbi/check_model.py
```

The first command writes a local database to `build/costs.sqlite` and regenerates the CSV exports. The tests independently recalculate stage costs, validate keys and reconcile the published extracts. The last command checks the embedded Power BI data, dimension keys, chart fields and page layout.

To explore the result in a SQLite client, open `build/costs.sqlite` and run the following query.

```sql
SELECT quarter, plant, stage, orders,
       variance_usd, variance_pct, rework_hours_per_order,
       prior_mix_adjusted_variance_usd, excess_usd
FROM quarterly_diagnostics
WHERE quarter = 3
ORDER BY priority_rank
LIMIT 5;
```

To regenerate the editable Power BI model and the browser preview from the mart, run `python powerbi/build_model.py` and `python preview/build.py`. See [refresh instructions](powerbi/README.md#refresh-the-project) for saving a new PBIX.

## Scope and limitations

The generator introduces a temporary increase in paint rework and additional material issues. The SQL finds the affected segment by ranking costs without using a flag for the simulated disruption. There are no inspection codes, shift records or intervention results. A manager would need those records to establish the cause and measure any improvement.

All costs are rounded to whole dollars in the Power BI visuals. The [CSV outputs](analysis) retain cents. Positive variance means **over budget**. A percentage always uses the total quote in the selected scope as its denominator.
