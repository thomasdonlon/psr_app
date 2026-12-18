"""Export ATNF YMW16 model distances as a supplemental PAD product."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path

YMW16_PUBLICATION = "https://doi.org/10.3847/1538-4357/835/1/29"
COLUMNS = ("pulsar", "status", "dm_pc_cm3", "ymw16_distance_kpc", "atnf_parallax_mas",
           "cluster_id", "atnf_version", "atnf_collection", "atnf_database_sha256",
           "atnf_distance_line", "atnf_distance_reference", "model_publication", "roster_sha256")


def export(raw, output):
    roster = json.loads(raw)
    release = roster["atnf_release"]
    if not any("DIST_DM" in row["atnf_fields"] for row in roster["pulsars"].values()):
        raise ValueError("rebuild the discovery roster with ATNF distance fields before export")
    writer = csv.DictWriter(output, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    fingerprint = sha256(raw).hexdigest()
    for name, row in sorted(roster["pulsars"].items()):
        if row["field_screen"]["status"] != "below_threshold":
            continue
        fields = row["atnf_fields"]
        distance = fields.get("DIST_DM", {})
        writer.writerow({
            "pulsar": name,
            "status": "dm_model_estimate" if distance else "unavailable",
            "dm_pc_cm3": fields.get("DM", {}).get("value_token"),
            "ymw16_distance_kpc": distance.get("value_token"),
            "atnf_parallax_mas": fields.get("PX", {}).get("value_token"),
            "cluster_id": (row.get("cluster") or {}).get("id"),
            "atnf_version": release["version"],
            "atnf_collection": release["collection"],
            "atnf_database_sha256": roster["database_sha256"],
            "atnf_distance_line": distance.get("line"),
            "atnf_distance_reference": " ".join(distance.get("trailing_tokens", [])),
            "model_publication": YMW16_PUBLICATION if distance else None,
            "roster_sha256": fingerprint,
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        raw = args.roster.read_bytes()
        if args.roster.resolve() == args.output.resolve():
            raise ValueError("output must be separate from the roster")
        with args.output.open("x", encoding="utf-8", newline="") as stream:
            export(raw, stream)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
