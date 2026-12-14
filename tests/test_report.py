"""Verify the standalone exports and test the case study's headline results."""
import csv
from decimal import Decimal
from pathlib import Path
import json
import re
import unittest
from zipfile import ZipFile

from preview.build import extract

ROOT = Path(__file__).resolve().parents[1]


class ReportChecks(unittest.TestCase):
    def test_browser_data_matches_sql(self):
        page = (ROOT / "preview/index.html").read_text(encoding="utf-8")
        match = re.search(r'<script id="extract" type="application/json">(.*?)</script>', page, re.S)
        self.assertIsNotNone(match)
        contents = json.loads(match.group(1))
        self.assertEqual(len(contents["stages"]), 6)
        self.assertEqual(contents["groups"], extract(ROOT / "data/mart.csv"))
        self.assertEqual(sum(group[3] for group in contents["groups"]), 1200)

    def test_simulated_case(self):
        with (ROOT / "analysis/quarterly_diagnostics.csv").open(newline="", encoding="utf8") as f:
            segments = list(csv.DictReader(f))
        net = sum(Decimal(s["variance_usd"]) for s in segments)
        worst = max(segments, key=lambda s: Decimal(s["variance_usd"]))
        self.assertEqual((worst["quarter"], worst["plant"], worst["stage"]), ("3", "Riverside", "Paint"))
        variance = Decimal(worst["variance_usd"])
        self.assertEqual(net, Decimal("297355.60"))
        self.assertEqual(variance, Decimal("113483.77"))
        self.assertEqual(round(100 * variance / net, 1), Decimal("38.2"))

    def test_report_package(self):
        # These checks cover packaging. Open the PBIX in Desktop to evaluate DAX.
        with ZipFile(ROOT / "powerbi/CostReview.pbix") as pbix:
            self.assertIsNone(pbix.testzip())
            self.assertGreater(pbix.getinfo("DataModel").file_size, 0)
            pages = [p for p in pbix.namelist() if p.endswith("/page.json")]
            self.assertEqual(len(pages), 2)
        model = json.loads((ROOT / "powerbi/CostReview.SemanticModel/model.bim").read_text(encoding="utf8"))
        self.assertEqual(sum(len(t.get("measures", [])) for t in model["model"]["tables"]), 15)


if __name__ == "__main__":
    unittest.main()

