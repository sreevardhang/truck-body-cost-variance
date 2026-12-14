"""Embed the local SQL export in a portable five-table Power BI model.

Run with Python 3.10+ after rebuilding the data mart. Uses only the standard
library. The Power Query sources are literal gzip CSVs. Refresh is offline.
"""
import base64
import calendar
import csv
import gzip
import io
import json
from pathlib import Path
import uuid

HERE = Path(__file__).resolve().parent
MODEL = HERE / "CostReview.SemanticModel"
NAMESPACE = uuid.UUID("ab4687ce-e8f2-4c0b-9664-d818495cf81c")
USD = '"$"#,0;("$"#,0);"$"0'
NUMBER = '#,0'
HOURS = '#,0.0;(#,0.0);0.0'
PERCENT = '0.00%;(0.00%);0.00%'
TEXT = 'string'
CASH = 'decimal'
INT = 'int64'


def tag(key):
    return str(uuid.uuid5(NAMESPACE, key))


def m_query(columns, records):
    """Use a self-contained, typed source. Limit text literals to 12k bytes."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(k for k, _ in columns)
    writer.writerows(records)
    payload = base64.b64encode(gzip.compress(buf.getvalue().encode("utf8"), mtime=0)).decode("ascii")
    chunks = [payload[i:i + 12000] for i in range(0, len(payload), 12000)]
    convert = {TEXT: "type text", CASH: "Currency.Type", INT: "Int64.Type", "double": "type number"}
    conversion = ", ".join('{"' + k + '", ' + convert[t] + '}' for k, t in columns)
    return [
        "let",
        "    Encoded = Text.Combine({",
        *['        "' + piece + '"' + (',' if i + 1 < len(chunks) else '') for i, piece in enumerate(chunks)],
        "    }),",
        "    Data = Binary.Decompress(Binary.FromText(Encoded, BinaryEncoding.Base64), Compression.GZip),",
        '    Source = Csv.Document(Data, [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        "    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),",
        '    Typed = Table.TransformColumnTypes(Headers, {' + conversion + '}, "en-US")',
        "in",
        "    Typed"
    ]


def table(name, description, columns, rows, *, hidden=(), sort=None):
    fields = []
    for col, kind in columns:
        f = {"name": col, "dataType": kind, "sourceColumn": col,
             "lineageTag": tag(name + "/" + col), "summarizeBy": "none"}
        if col in hidden:
            f["isHidden"] = True
        if sort and col in sort:
            f["sortByColumn"] = sort[col]
        fields.append(f)
    return {"name": name, "description": description, "lineageTag": tag(name), "columns": fields,
            "partitions": [{"name": name, "mode": "import",
                            "source": {"type": "m", "expression": m_query(columns, rows)}}]}


def measures():
    items = []

    def add(name, dax, fmt, folder, description):
        rec = {"name": name, "expression": dax, "description": description,
               "lineageTag": tag("Measure/" + name), "displayFolder": folder}
        if fmt:
            rec["formatString"] = fmt
        items.append(rec)

    add('Work orders', "DISTINCTCOUNT('Cost'[Work order])", NUMBER, 'Volume', 'Counts an order once, even when multiple stages are selected.')
    add('Quoted cost', "SUM('Cost'[Quoted material]) + SUM('Cost'[Quoted labor])", USD, 'Cost', 'Frozen quote for direct material and labor.')
    add('Actual cost', "SUM('Cost'[Actual material]) + SUM('Cost'[Actual labor])", USD, 'Cost', 'Posted material issues and time cards, including rework.')
    add('Cost variance', "[Actual cost] - [Quoted cost]", USD, 'Cost', 'Actual less quote in USD. Positive is unfavorable.')
    add('Variance %', "DIVIDE([Cost variance], [Quoted cost])", PERCENT, 'Cost', 'Dollar variance divided by the selected quote total, never an average of row percentages.')
    add('Variance per order', "DIVIDE([Cost variance], [Work orders])", USD, 'Cost', 'Net dollar variance per distinct order in the current selection.')
    add('Material variance', "SUM('Cost'[Actual material]) - SUM('Cost'[Quoted material])", USD, 'Drivers', 'Net material cost above or below the original quote.')
    add('Labor variance', "SUM('Cost'[Actual labor]) - SUM('Cost'[Quoted labor])", USD, 'Drivers', 'Labor cost change from both hours and effective rate.')
    add('Planned hours', "SUM('Cost'[Planned hours raw])", HOURS, 'Time', 'Total expected labor hours for included stages.')
    add('Actual hours', "SUM('Cost'[Actual hours raw])", HOURS, 'Time', 'Total crew hours, including time tagged as rework.')
    add('Extra hours', "[Actual hours] - [Planned hours]", HOURS, 'Time', 'Positive values mean more labor hours than planned.')
    add('Rework hours', "SUM('Cost'[Rework hours raw])", HOURS, 'Time', 'Hours tagged as rework on time cards. Already included in actual hours.')
    add('Rework %', "DIVIDE([Rework hours], [Actual hours])", PERCENT, 'Time', 'Fraction of actual hours tagged as rework.')
    add('Rework per order', "DIVIDE([Rework hours], [Work orders])", HOURS, 'Time', 'Rework hours per order, including orders with zero rework.')
    add('Cost check', "ROUND([Cost variance] - [Material variance] - [Labor variance], 2)", USD, 'Audit', 'Reconciliation check. Must be zero in any filter context.')
    return items


def build():
    with (HERE.parent / "data" / "mart.csv").open(newline="", encoding="utf-8") as file:
        reader = csv.reader(file)
        header = next(reader)
        expected = ("work_order month plant product stage quoted_material actual_material "
                    "quoted_labor actual_labor planned_hours actual_hours rework_hours").split()
        if header != expected:
            raise ValueError(f"Unexpected mart contract: {header}")
        rows = list(reader)
    stages = ["Cutting", "Forming", "Welding", "Paint", "Assembly", "Inspection"]
    if {r[4] for r in rows} != set(stages) or len({(r[0], r[4]) for r in rows}) != len(rows):
        raise ValueError("Expected one record per distinct work order and production stage")
    if any(not r[1].startswith("2025-") for r in rows):
        raise ValueError("This case study expects 2025 work orders.")
    fields = [('Work order', TEXT), ('Month key', TEXT), ('Plant key', TEXT), ('Product key', TEXT),
              ('Stage key', TEXT), ('Quoted material', CASH), ('Actual material', CASH),
              ('Quoted labor', CASH), ('Actual labor', CASH), ('Planned hours raw', CASH),
              ('Actual hours raw', CASH), ('Rework hours raw', CASH)]
    fact = table('Cost', 'One row per completed work order and production stage.', fields, rows,
                 hidden=[k for k, _ in fields[1:]])
    fact['measures'] = measures()
    tables = [
        fact,
        table("Calendar", "Completion month in calendar year 2025.",
              [("Month key", TEXT), ("Month", TEXT), ("Quarter", TEXT), ("Month number", INT)],
              [(f"2025-{i:02}", calendar.month_abbr[i], f"Q{(i - 1) // 3 + 1}", i) for i in range(1, 13)],
              hidden=("Month key", "Month number"), sort={"Month": "Month number"}),
        table("Plants", "Fictional factory names.", [("Plant", TEXT)], sorted({(r[2],) for r in rows})),
        table("Products", "Truck body family.", [("Product", TEXT)], sorted({(r[3],) for r in rows})),
        table("Operations", "Routing sequence from cutting through inspection.",
              [("Stage", TEXT), ("Sequence", INT)], [(s, i) for i, s in enumerate(stages, start=1)],
              hidden=("Sequence",), sort={"Stage": "Sequence"}),
    ]
    links = [
        ("Month key", "Calendar", "Month key"), ("Plant key", "Plants", "Plant"),
        ("Product key", "Products", "Product"), ("Stage key", "Operations", "Stage")]
    relationships = [{"name": tag("link/" + k), "fromTable": "Cost", "fromColumn": k,
                      "toTable": d, "toColumn": col, "crossFilteringBehavior": "oneDirection"}
                     for k, d, col in links]
    model = {"name": "CostReview", "compatibilityLevel": 1600, "model": {
        "culture": "en-US", "defaultPowerBIDataSourceVersion": "powerBI_V3",
        "sourceQueryCulture": "en-US",
        "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
        "tables": tables, "relationships": relationships,
        "annotations": [{"name": "PBI_QueryOrder", "value": json.dumps([t["name"] for t in tables])},
                        {"name": "__PBI_TimeIntelligenceEnabled", "value": "0"}]}}
    MODEL.mkdir(exist_ok=True)
    (MODEL / 'model.bim').write_text(json.dumps(model, indent=2) + '\n', encoding="utf8")
    print(f"Embedded {len(rows):,} order stages, {len(tables)} tables, {len(fact['measures'])} measures.")


if __name__ == '__main__':
    build()

