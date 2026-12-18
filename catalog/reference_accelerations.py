"""Extract PAD's reference acceleration lists from the pinned Donlon v3 data."""

import argparse
import csv
from decimal import Decimal
from hashlib import sha256
from io import StringIO
from pathlib import Path

from catalog.check_j1909_donlon import V3_SHA256
from database.timing_inventory import write_inventory

SOURCE = {
    "name": "Donlon et al. 2025 · v3",
    "publication": "https://arxiv.org/abs/2501.03409",
    "dataset": "https://github.com/thomasdonlon/Empirical_Model_MSP_Spindown_Accels/blob/6cb4e31f6b2e732f5973b024634507c2e4f59988/v3/data.csv",
    "dataset_sha256": V3_SHA256,
    "units": "mm/s/yr",
}
METHODS = {"binary": "ALOS_PB", "spin": "ALOS_PS"}


def extract_reference(raw):
    if sha256(raw).hexdigest() != V3_SHA256:
        raise ValueError("expected v3/data.csv from the pinned Donlon dataset")
    records = {method: [] for method in METHODS}
    for row in csv.DictReader(StringIO(raw.decode("utf-8"))):
        name = row["NAME"]
        if not name:
            continue
        for method, column in METHODS.items():
            value, uncertainty = row[column], row[f"{column}_ERR"]
            if not value and not uncertainty:
                continue
            if (not value or not uncertainty or not Decimal(value).is_finite()
                    or not Decimal(uncertainty).is_finite() or Decimal(uncertainty) < 0):
                raise ValueError(f"incomplete or invalid {method} acceleration for {name}")
            records[method].append({
                "pulsar": name, "acceleration": value, "uncertainty": uncertainty,
            })
    return {"source": SOURCE, **records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        write_inventory(args.output, extract_reference(args.csv.read_bytes()))
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
