"""Read-only model, embedded data and report cross-checks. No network or writes."""
from pathlib import Path
from collections import Counter
from decimal import Decimal as D
from itertools import combinations
import base64
import csv
import gzip
import io
import json
import re
import sys


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def decode(table):
    src = table["partitions"][0]["source"]
    assert src["type"] == "m"
    text = src["expression"]
    if isinstance(text, list):
        text = "\n".join(text)
    payload = re.findall(r'^\s*"([A-Za-z0-9/+=]+)",?\s*$', text, re.M)
    assert payload and "Compression.GZip" in text
    data = gzip.decompress(base64.b64decode("".join(payload), validate=True))
    rows = csv.DictReader(io.StringIO(data.decode("utf-8")))
    assert rows.fieldnames == [c["sourceColumn"] for c in table["columns"]]
    return list(rows)


def walk(value):
    if isinstance(value, list):
        for i in value:
            yield from walk(i)
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from walk(item)


def total(rows, title):
    def s(key):
        return sum(D(r[key]) for r in rows)
    n = len({r['Work order'] for r in rows})
    budget = s("Quoted labor") + s("Quoted material")
    actual = s("Actual labor") + s("Actual material")
    diff = actual - budget
    print(f"{title}: {n:,} orders, USD {actual:,.2f} actual, {budget:,.2f} quoted, "
          f"{diff:,.2f} variance ({diff / budget:.2%}), "
          f"{s('Rework hours raw') / s('Actual hours raw'):.2%} rework")


def check_data(powerbi):
    [bim] = powerbi.glob('*.SemanticModel/model.bim')
    model = read(bim)["model"]
    columns = {}
    decoded = {}
    fieldnames = set()
    for table in model["tables"]:
        tab = table["name"]
        decoded[tab] = decode(table)
        for kind in ["Column", "Measure"]:
            columns[tab, kind] = {r["name"] for r in table.get(kind.lower() + "s", [])}
            fieldnames.update(columns[tab, kind])
    for table in model["tables"]:
        for measure in table.get("measures", []):
            names = set(re.findall(r"\[([^\]]+)\]", str(measure["expression"])))
            assert names <= fieldnames, (measure["name"], names - fieldnames)
    for edge in model["relationships"]:
        left = {r[edge["fromColumn"]] for r in decoded[edge["fromTable"]]}
        right = [r[edge["toColumn"]] for r in decoded[edge["toTable"]]]
        assert len(set(right)) == len(right)
        assert left <= set(right)
    cost = decoded['Cost']
    assert len(cost) == 7200
    with (powerbi.parent/'data'/'mart.csv').open(encoding='utf-8-sig', newline='') as f:
        next(f)
        assert Counter(tuple(row) for row in csv.reader(f)) == Counter(tuple(row.values()) for row in cost)
    assert len({row["Work order"] for row in cost}) == 1200
    assert all(n == 6 for n in Counter(row["Work order"] for row in cost).values())
    assert len({(r["Work order"], r["Stage key"]) for r in cost}) == len(cost)
    print("All embedded fact rows match the SQL export, lookup keys are unique and every row joins.")
    total(cost, "All production")
    for plant in ["Riverside", "Summit"]:
        paint = [r for r in cost if r["Plant key"] == plant and r["Stage key"] == "Paint"
                 and r["Month key"] in {"2025-07","2025-08","2025-09"}]
        total(paint, f"{plant} Q3 Paint")
    return columns, bim.parent.resolve()


def check_links(powerbi, fields, model):
    [shortcut] = powerbi.glob('*.pbip')
    report = (powerbi/read(shortcut)['artifacts'][0]['report']['path']).resolve()
    assert (report/read(report/'definition.pbir')['datasetReference']['byPath']['path']).resolve() == model
    pages = report/'definition'/'pages'
    order = read(pages/'pages.json')
    page_names = {f.parent.name for f in pages.glob('*/page.json')}
    assert set(order['pageOrder']) == page_names
    assert order['activePageName'] in page_names
    bound = Counter()
    for name in order['pageOrder']:
        page = read(pages/name/'page.json')
        assert page['name'] == name
        locations = {}
        for path in sorted((pages/name).glob('visuals/*/visual.json')):
            visual = read(path)
            assert visual['name'] == path.parent.name
            box = visual['position']
            left, top = box['x'], box['y']
            right, bottom = left + box['width'], top + box['height']
            assert 0 <= left < right <= page['width'] and 0 <= top < bottom <= page['height'], path
            locations[path.parent.name] = (left,top,right,bottom)
            for node in walk(visual):
                for kind in ["Column", "Measure"]:
                    resource = node.get(kind)
                    if not isinstance(resource, dict) or 'Expression' not in resource:
                        continue
                    tab = resource['Expression'].get('SourceRef',{}).get('Entity')
                    key = resource['Property']
                    if tab:
                        assert key in fields[tab, kind], (path,tab,kind,key)
                        bound[tab,kind,key] += 1
        print(f"{page['displayName']}: {len(locations)} visuals inside page")
        for a,b in combinations(locations,2):
            x,y,u,v = locations[a]
            X,Y,U,V = locations[b]
            area = max(min(u,U)-max(x,X),0) * max(min(v,V)-max(y,Y),0)
            assert area == 0, f"Unexpected overlap of {a} and {b} ({area} px²)"
    print(f"{sum(bound.values())} semantic field references verified across {len(bound)} fields.")


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError("Run checks with assertions enabled.")
    root = Path(sys.argv[1]).resolve() if sys.argv[1:] else Path(__file__).resolve().parent
    fields, model = check_data(root)
    check_links(root, fields, model)
