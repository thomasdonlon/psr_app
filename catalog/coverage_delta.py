"""Compare timing-source coverage for two snapshots of the same discovery roster."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from catalog.snapshot_check import verify_snapshot
from database.timing_inventory import write_inventory


def compare_coverage(previous, current):
    checks = [verify_snapshot(directory) for directory in (previous, current)]
    rosters = [json.loads((directory / "discovery-roster.json").read_bytes())
               for directory in (previous, current)]
    old, new = rosters
    for key in ("database_sha256", "observed_dipole_threshold_gauss"):
        if old[key] != new[key]:
            raise ValueError(f"coverage comparison requires the same {key}")
    if old["pulsars"].keys() != new["pulsars"].keys():
        raise ValueError("coverage comparison requires the same roster names")
    groups, changed = {}, {}
    count_fields = ("timing_files_in_searched_inventories", "timing_table_columns_in_searched_inventories")
    for name, before in sorted(old["pulsars"].items()):
        after = new["pulsars"][name]
        status = before["field_screen"]["status"]
        if status != after["field_screen"]["status"]:
            raise ValueError(f"{name}: field-screen category differs between rosters")
        counts = [tuple(row.get(key, 0) for key in count_fields) for row in (before, after)]
        if any(type(value) is not int or value < 0 for pair in counts for value in pair):
            raise ValueError(f"{name}: invalid timing record counts")
        was_covered, is_covered = (any(pair) for pair in counts)
        group = groups.setdefault(status, {"roster_count": 0, "previous_with_timing_data": 0,
                                           "current_with_timing_data": 0, "newly_covered": [], "coverage_lost": []})
        group["roster_count"] += 1
        group["previous_with_timing_data"] += was_covered
        group["current_with_timing_data"] += is_covered
        if is_covered and not was_covered:
            group["newly_covered"].append(name)
        if was_covered and not is_covered:
            group["coverage_lost"].append(name)
        if counts[0] != counts[1]:
            changed[name] = {"field_screen": status,
                             "previous": dict(zip(count_fields, counts[0])),
                             "current": dict(zip(count_fields, counts[1]))}
    return {
        "status": "same_roster_coverage_comparison", "database_sha256": old["database_sha256"],
        "previous_snapshot_manifest_sha256": checks[0]["snapshot_manifest_sha256"],
        "current_snapshot_manifest_sha256": checks[1]["snapshot_manifest_sha256"],
        "previous_timing_sha256": checks[0]["files_sha256"]["timing.json"],
        "current_timing_sha256": checks[1]["files_sha256"]["timing.json"],
        "coverage_by_field_screen": groups, "changed_record_counts": changed,
        "generator_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "limitations": ["Timing-source coverage does not establish acceleration eligibility or scientific fit adoption.",
                       "Different ATNF rosters or field-screen thresholds require a separate identity and scope review."],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        # Reports must stay outside the immutable snapshot directories.
        if any(args.output.resolve().is_relative_to(root.resolve()) for root in (args.previous, args.current)):
            raise ValueError("output must be outside both snapshot directories")
        write_inventory(args.output, compare_coverage(args.previous, args.current))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
