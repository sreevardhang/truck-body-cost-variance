# Truck costs in Microsoft Fabric

[Open the notebook](truck_costs.ipynb) · [Check the SQL analytics endpoint](check_variance.sql) · [See the Power BI model](../powerbi/README.md)

Can a lakehouse table reproduce the cost figures in the Power BI report? The notebook rebuilds the report input from [four synthetic CSVs](../data/raw), then compares all 7,200 rows and 12 columns with the [SQL export](../data/mart.csv). That export is used only for validation.

**Local test result** — All rows matched after a Delta Lake write and readback. The Q3 paint line at Riverside accounted for $113,483.77 of the $297,355.60 annual net overrun (38.2%). The Fabric cloud steps below are provided for reproduction. The published Power BI file still uses its embedded snapshot.

## Run in Fabric

1. In a Fabric workspace, create an empty lakehouse. Under **Files**, create `truck_costs/data` and upload `mart.csv`. Create its `raw` subfolder and upload `work_orders.csv`, `quotes.csv`, `material_issues.csv` and `time_cards.csv` there.
2. Import [truck_costs.ipynb](truck_costs.ipynb) into the workspace. Select **PySpark (Python)**, attach the lakehouse as the default and run all cells. If you changed the default lakehouse, restart the notebook session first.
3. Check that the notebook reports 1,200 work orders and 7,200 rows, then refresh **Tables**. Spark saves `truck_stage_costs` as a managed Delta table in the default schema.
4. Open the lakehouse **SQL analytics endpoint** and run [check_variance.sql](check_variance.sql) after the table appears. The second result should rank Riverside, Paint, Q3 first with 158 orders. If you use a custom schema, adjust the `dbo` prefix.

The notebook validates an existing table on reruns. It never overwrites or appends to an existing table. For a separate experiment, use a fresh lakehouse.

## Run locally

Use a Python 3.12 virtual environment. From the repository root, run the following commands, open the notebook in JupyterLab and run all cells with the Python kernel.

```sh
python -m pip install "pandas>=2.2,<4" "pyarrow>=18,<24" "deltalake>=1,<2" jupyterlab
python -m jupyterlab fabric/truck_costs.ipynb
```

This path uses delta-rs to write and read `build/delta/truck_stage_costs`. It needs no cloud account. The [endpoint query](check_variance.sql) is a separate check for Fabric.

## Why the totals reconcile

- **Row definition.** Each order has six quoted stages. A direct join of material issues and timecards would create 9,591 rows. Aggregating each source by order and stage first keeps the result at 7,200.
- **Precision.** The calculation rounds labor to cents once per timecard. The Delta table stores costs and hours as `DECIMAL(18,2)`.
- **Validation.** The notebook rejects duplicate keys, missing postings and differences from the SQL model before saving. It repeats the comparison after reading the table back.
- **Scale.** The sample fits in memory, so pandas handles the joins. The Fabric branch uses Spark to persist the table. For large datasets, move the joins and checks into Spark.

[Microsoft’s lakehouse notebook guide](https://learn.microsoft.com/en-us/fabric/data-engineering/lakehouse-notebook-load-data) explains how the default mount and managed Delta tables work.
