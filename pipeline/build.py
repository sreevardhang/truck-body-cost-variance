"""Reproduce the complete SQL analysis with Python's standard library."""

import csv
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

if __package__:
    from .generate import generate
else:
    from generate import generate

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"
EXPORTS = {
    "data/mart.csv": "SELECT * FROM mart ORDER BY work_order, stage",
    "analysis/monthly.csv": "SELECT * FROM monthly ORDER BY month",
    "analysis/stage_breakdown.csv": "SELECT * FROM stage_breakdown ORDER BY variance_usd DESC",
    "analysis/quarterly_diagnostics.csv":
        "SELECT * FROM quarterly_diagnostics ORDER BY quarter, priority_rank, plant, stage",
}


def write_csv(path, columns, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def validate(db):
    failures = [row[0] for row in db.execute((SQL / "04_checks.sql").read_text(encoding="utf-8"))]
    if db.execute("PRAGMA foreign_key_check").fetchone():
        failures.append("Invalid parent key")
    if failures:
        raise ValueError("\n".join(failures))


def load(db, dest):
    """Generate sources, import the exported CSV rows, then run the SQL checks."""
    db.executescript((SQL / "01_schema.sql").read_text(encoding="utf-8"))
    for table, records in generate().items():
        columns = [r[1] for r in db.execute(f"PRAGMA table_info({table})")]
        raw = dest / "data" / "raw" / f"{table}.csv"
        write_csv(raw, columns, records)
        slots = ", ".join("?" for _ in columns)
        with raw.open(newline="", encoding="utf-8") as stream:
            reader = csv.reader(stream)
            if next(reader) != columns:
                raise ValueError(f"Unexpected columns in {table}")
            db.executemany(f"INSERT INTO {table} VALUES ({slots})", reader)
    for script in ("02_cost_model.sql", "03_analysis.sql"):
        db.executescript((SQL / script).read_text(encoding="utf-8"))
    validate(db)


def build(root=ROOT):
    if sqlite3.sqlite_version_info < (3, 25, 0):
        raise RuntimeError("SQLite 3.25 or later is required for window functions.")
    # Validate a complete build before replacing any published CSVs.
    with TemporaryDirectory(dir=root) as tmp:
        dest = Path(tmp)
        database = dest / "build" / "costs.sqlite"
        database.parent.mkdir()
        with closing(sqlite3.connect(database)) as db:
            load(db, dest)
            for relative, query in EXPORTS.items():
                cursor = db.execute(query)
                fields = [col[0] for col in cursor.description]
                write_csv(dest / relative, fields, cursor)
            counts = db.execute(
                "SELECT COUNT(DISTINCT work_order), COUNT(*), SUM(variance_cents) FROM cost_bridge"
            ).fetchone()
        for file in sorted(dest.rglob("*")):
            if file.is_file():
                target = root / file.relative_to(dest)
                target.parent.mkdir(parents=True, exist_ok=True)
                file.replace(target)
    print(f"Checks passed | {counts[0]:,} orders | {counts[1]:,} stage rows | "
          f"USD {counts[2] / 100:,.2f} net overrun")


if __name__ == "__main__":
    build()

