"""Recalculate J1909-3744 reference values from the printed Donlon inputs."""

import argparse
import csv
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import json
from math import pi
from pathlib import Path

SECONDS_PER_DAY = 86400
SECONDS_PER_YEAR = 365.25 * SECONDS_PER_DAY
KPC_METRES = 3.085677581491367e19
LIGHT_SPEED = 299792458
CONVERSION = LIGHT_SPEED * SECONDS_PER_YEAR * 1000
V3_SHA256 = "35a03b5db490fc90ec0360d06b6bc8046e4df4eb8b436dabc0001a1a5ca59e02"


def rounded_residual(row, period, observed, *corrections):
    residual = float(row[observed]) - sum(float(row[key]) for key in corrections)
    # Independent rounding bounds on the printed derivatives, at fixed period.
    rounding = sum(0.5 * 10 ** Decimal(row[key]).as_tuple().exponent
                   for key in (observed, *corrections))
    scale = CONVERSION / period
    return scale * residual, [scale * (residual - rounding), scale * (residual + rounding)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("v3_data_csv", type=Path)
    data = parser.parse_args().v3_data_csv.read_bytes()
    if sha256(data).hexdigest() != V3_SHA256:
        parser.error("expected v3/data.csv from the pinned Donlon dataset")
    row = next(row for row in csv.DictReader(StringIO(data.decode())) if row["NAME"] == "J1909-3744")
    values = {key: float(value) for key, value in row.items() if key != "NAME"}

    spin_period = values["PS"]
    binary_period = values["PB"] * SECONDS_PER_DAY
    motion = values["PMTOT"] * pi / (180 * 3600 * 1000 * SECONDS_PER_YEAR)
    shk_fraction = values["DIST"] * KPC_METRES * motion**2 / LIGHT_SPEED

    spin, spin_range = rounded_residual(row, spin_period, "PSDOT_OBS", "PSDOT_SHK", "MODEL_PSDOT_B")
    binary, binary_range = rounded_residual(row, binary_period, "PBDOT", "PBDOT_SHK", "PBDOT_GR")
    table1_residual = 5.09e-13 - 4.94e-13 - (-2.90e-15)
    print(json.dumps({
        "donlon_2024_table_1_recomputed_binary_mm_s_yr": CONVERSION * table1_residual / binary_period,
        "donlon_2025_v3": {
            "binary_reported_mm_s_yr": values["ALOS_PB"],
            "binary_from_listed_terms_mm_s_yr": binary,
            "binary_range_from_derivative_rounding_mm_s_yr": binary_range,
            "binary_shk_from_distance_and_motion": shk_fraction * binary_period,
            "binary_shk_listed": values["PBDOT_SHK"],
            "spin_reported_mm_s_yr": values["ALOS_PS"],
            "spin_from_listed_terms_mm_s_yr": spin,
            "spin_range_from_derivative_rounding_mm_s_yr": spin_range,
            "spin_shk_from_distance_and_motion": shk_fraction * spin_period,
            "spin_shk_listed": values["PSDOT_SHK"],
        },
    }, indent=2))


if __name__ == "__main__":
    main()
