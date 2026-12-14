"""Generate closed work orders, their frozen quotes and shop-floor postings.

All amounts and operating assumptions are fictional. No production data is read.
"""

from calendar import monthrange
from datetime import date
from random import Random

SEED = 78231
VOLUME = (89, 92, 103, 104, 94, 102, 83, 91, 116, 120, 112, 94)
STAGES = ("Cutting", "Forming", "Welding", "Paint", "Assembly", "Inspection")
# Base material dollars and crew hours per body in STAGES order.
PROFILES = {
    "Dry Freight": ((2750, 860, 780, 640, 2650, 60), (6, 5, 13, 8, 17, 3)),
    "Refrigerated": ((3220, 1090, 1120, 860, 7140, 125), (8, 7, 16, 10, 26, 5)),
    "Service": ((3040, 1340, 1260, 930, 4430, 100), (9, 7, 19, 11, 22, 4)),
}
HOURLY_USD = (51, 50, 59, 52, 53, 49)


def scaled(value, basis_points):
    """Scale positive integer units and round half up."""
    return (value * basis_points + 5000) // 10000


def generate():
    rng = Random(SEED)
    records = {key: [] for key in ("work_orders", "quotes", "material_issues", "time_cards")}
    for month, count in enumerate(VOLUME, start=1):
        days = [date(2025, month, d) for d in range(1, monthrange(2025, month)[1] + 1)]
        weekdays = [d for d in days if d.weekday() < 5]
        for day in sorted(rng.choices(weekdays, k=count)):
            order = f"WO-{len(records['work_orders']) + 1:04d}"
            plant = rng.choices(("Riverside", "Summit"), weights=(52, 48))[0]
            # Model shifts in product mix so unadjusted per-body comparisons can mislead.
            mix = (35, 42, 23) if month >= 7 else (52, 23, 25)
            product = rng.choices(tuple(PROFILES), weights=mix)[0]
            records["work_orders"].append((order, day.isoformat(), plant, product))

            materials, hours = PROFILES[product]
            customization = rng.randint(8800, 11500)
            price_drift = rng.randint(-210, 190) + 23 * (month - 1)
            skill_mix = rng.randint(-270, 260)
            for i, stage in enumerate(STAGES):
                planned = scaled(hours[i] * 100, customization + rng.randint(-450, 450))
                quoted = scaled(materials[i] * 100, customization + rng.randint(-650, 650))
                rate = HOURLY_USD[i] * 100 + (150 if plant == "Summit" else 0)
                records["quotes"].append((order, stage, quoted, planned, rate))

                # The one planted disruption lasts one quarter. Affected orders have
                # additional material issues and separately recorded rework time.
                exposed = plant == "Riverside" and stage == "Paint" and 7 <= month <= 9
                disrupted = exposed and rng.random() < 0.83
                rework = 0
                if disrupted:
                    rework = scaled(planned, rng.randint(3700, 8200))
                elif rng.random() < 0.095:
                    rework = scaled(planned, rng.randint(500, 2300))

                primary = scaled(quoted, 9940 + price_drift + rng.randint(-610, 610))
                issues = records["material_issues"]
                issues.append((order, stage, 1, primary))
                if rework:
                    extra = rng.randint(3900, 8400) if disrupted else rng.randint(120, 850)
                    issues.append((order, stage, 2, scaled(quoted, extra)))

                actual = scaled(planned, 9970 + skill_mix + rng.randint(-900, 900))
                paid_rate = scaled(rate, rng.randint(9660, 10380))
                cards = records["time_cards"]
                cards.append((order, stage, "Regular", actual, paid_rate))
                if rework:
                    cards.append((order, stage, "Rework", rework, scaled(paid_rate, 11200)))
    return records

