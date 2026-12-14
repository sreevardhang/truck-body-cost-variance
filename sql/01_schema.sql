-- Money is stored as integer US cents. Hours are integer hundredths of an hour.
-- All stage postings link to a quote, even when the quoted price is exceeded.
PRAGMA foreign_keys = ON;

CREATE TABLE work_orders (
    work_order   TEXT PRIMARY KEY NOT NULL,
    completed_on TEXT NOT NULL CHECK (date(completed_on) IS NOT NULL),
    plant        TEXT NOT NULL,
    product      TEXT NOT NULL
);

CREATE TABLE quotes (
    work_order            TEXT NOT NULL REFERENCES work_orders,
    stage                 TEXT NOT NULL,
    quoted_material_cents INTEGER NOT NULL CHECK (quoted_material_cents > 0),
    planned_hundredths    INTEGER NOT NULL CHECK (planned_hundredths > 0),
    quoted_rate_cents     INTEGER NOT NULL CHECK (quoted_rate_cents > 0),
    PRIMARY KEY (work_order, stage)
);

CREATE TABLE material_issues (
    work_order   TEXT NOT NULL,
    stage        TEXT NOT NULL,
    line_number  INTEGER NOT NULL CHECK (line_number > 0),
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    PRIMARY KEY (work_order, stage, line_number),
    FOREIGN KEY (work_order, stage) REFERENCES quotes
);

CREATE TABLE time_cards (
    work_order  TEXT NOT NULL,
    stage       TEXT NOT NULL,
    work_type   TEXT NOT NULL CHECK (work_type IN ('Regular', 'Rework')),
    hundredths  INTEGER NOT NULL CHECK (hundredths > 0),
    rate_cents  INTEGER NOT NULL CHECK (rate_cents > 0),
    PRIMARY KEY (work_order, stage, work_type),
    FOREIGN KEY (work_order, stage) REFERENCES quotes
);

