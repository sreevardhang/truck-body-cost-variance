"""Behavioral checks against a fresh, isolated build using only the standard library."""

from collections import defaultdict
import csv
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from pipeline.build import ROOT, build, validate


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class TestCosts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.dest = Path(tmp.name)
        build(cls.dest)
        cls.db = sqlite3.connect(cls.dest / "build" / "costs.sqlite")
        cls.addClassCleanup(cls.db.close)
        cls.db.execute("PRAGMA foreign_keys = ON")
        cls.rows = read_rows(cls.dest / "data" / "mart.csv")

    def test_published_csvs_match_clean_build(self):
        # Compare content, allowing Git to normalize CRLF on Windows.
        for path in self.dest.rglob("*.csv"):
            relative = path.relative_to(self.dest)
            with self.subTest(path=relative):
                self.assertEqual(path.read_text(encoding="utf-8"),
                                 (ROOT / relative).read_text(encoding="utf-8"))

    def test_grain_and_coverage(self):
        self.assertEqual(len(self.rows), 7200)
        stages = defaultdict(set)
        for row in self.rows:
            stages[row["work_order"]].add(row["stage"])
        self.assertEqual(len(stages), 1200)
        self.assertEqual({len(s) for s in stages.values()}, {6})
        self.assertEqual(len({r["plant"] for r in self.rows}), 2)
        self.assertEqual(len({r["product"] for r in self.rows}), 3)
        self.assertEqual({r["month"] for r in self.rows},
                         {f"2025-{i:02d}" for i in range(1, 13)})

    def test_postings_once_per_stage(self):
        # Independent check with Decimal arithmetic. A direct raw-to-raw join
        # would overstate both costs for every stage with a second posting.
        amounts = defaultdict(lambda: defaultdict(Decimal))
        for table in ("quotes", "material_issues", "time_cards"):
            for r in read_rows(self.dest / "data" / "raw" / (table + ".csv")):
                a = amounts[(r["work_order"], r["stage"])]
                if table == "quotes":
                    a["quoted_material"] = Decimal(r["quoted_material_cents"]) / 100
                    a["planned_hours"] = Decimal(r["planned_hundredths"]) / 100
                    rate = Decimal(r["quoted_rate_cents"]) / 100
                    a["quoted_labor"] = (rate * a["planned_hours"]).quantize(
                        Decimal(".01"), rounding=ROUND_HALF_UP
                    )
                elif table == "material_issues":
                    a["actual_material"] += Decimal(r["amount_cents"]) / 100
                else:
                    hours = Decimal(r["hundredths"]) / 100
                    rate = Decimal(r["rate_cents"]) / 100
                    a["actual_labor"] += (hours * rate).quantize(
                        Decimal(".01"), rounding=ROUND_HALF_UP
                    )
                    a["actual_hours"] += hours
                    if r["work_type"] == "Rework":
                        a["rework_hours"] += hours
        self.assertEqual(len(amounts), len(self.rows))
        for row in self.rows:
            key = (row["work_order"], row["stage"])
            for field in ("quoted_material", "actual_material", "quoted_labor", "actual_labor",
                          "planned_hours", "actual_hours", "rework_hours"):
                self.assertEqual(Decimal(row[field]), amounts[key][field], (key, field))

    def test_variance_bridge_and_order_signs(self):
        result = self.db.execute("""
            SELECT SUM(quoted), SUM(actual), SUM(materials), SUM(hours), SUM(rate),
                   SUM(variance), SUM(variance > 0), SUM(variance < 0)
            FROM order_variance
        """).fetchone()
        quote, actual, materials, hours, rate, total, over, under = result
        self.assertEqual(total, actual - quote)
        self.assertEqual(total, materials + hours + rate)
        self.assertEqual((quote, total, over, under), (1711076917, 29735560, 848, 352))

    def test_prior_quarter_comparator(self):
        self.assertEqual(self.db.execute("""
            SELECT COUNT(*) FROM quarterly_diagnostics
            WHERE quarter = 1 AND priority_rank IS NULL AND excess_usd IS NULL
        """).fetchone()[0], 12)
        row = self.db.execute("""
            SELECT plant, stage, prior_mix_adjusted_variance_usd, excess_usd
            FROM quarterly_diagnostics WHERE quarter = 3 AND priority_rank = 1
        """).fetchone()
        self.assertEqual(row, ("Riverside", "Paint", 1728.05, 111755.72))

    def test_missing_cost_is_rejected(self):
        try:
            self.db.execute("DELETE FROM material_issues WHERE work_order='WO-0001'")
            with self.assertRaisesRegex(ValueError, "Missing postings"):
                validate(self.db)
        finally:
            self.db.rollback()

    def test_key_constraints(self):
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.execute("INSERT INTO quotes SELECT * FROM quotes LIMIT 1")
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.execute("INSERT INTO material_issues VALUES ('orphan', 'Paint', 1, 200)")
        finally:
            self.db.rollback()


if __name__ == "__main__":
    unittest.main()

