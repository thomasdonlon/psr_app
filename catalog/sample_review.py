"""Assemble a single source-linked review packet for the primary acceleration sample."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from catalog.distance_review import evidence_rows
from catalog.orbital_review import build_queue as orbital_queue
from catalog.spin_review import build_queue as spin_queue
from database.timing_inventory import write_inventory


def build_packet(raw):
    orbital = orbital_queue(raw)
    spin = spin_queue(raw)
    primary = json.loads(raw)
    distance = defaultdict(list)
    for row in evidence_rows(raw):
        distance[row["pulsar"]].append(row)
    packet = {}
    counts = Counter()
    for name in sorted(orbital["pulsars"].keys() | spin["pulsars"].keys() | distance.keys()):
        binary = orbital["pulsars"].get(name)
        rotation = spin["pulsars"].get(name)
        entry = primary["pulsars"][name]
        flags = []
        if binary and binary["orbital_input_status"] != "same_record_pair":
            flags.append(binary["orbital_input_status"])
        if distance[name]:
            flags.append("nonpositive_parallax_in_indexed_evidence")
        if binary and any(fit["evidence"]["higher_orbital_frequency_terms"] for fit in binary["fits"]):
            flags.append("higher_orbital_frequency_terms")
        if rotation and rotation["fits"] and not any(
            fit["single_positive_parallax_token"] and fit["proper_motion_pairs"]
            for fit in rotation["fits"]
        ):
            flags.append("no_same_record_positive_parallax_and_proper_motion_for_spin")
        counts.update(flags)
        packet[name] = {
            "review_flags": flags,
            "orbital": binary,
            "spin": rotation,
            "distance_evidence": distance[name],
            "system_context": entry["acceleration_context"],
            "correlation_products": entry["correlation_products"],
        }
    return {
        "primary_review_sha256": sha256(raw).hexdigest(),
        "timing_sha256": primary["input_sha256"]["timing"],
        "pulsar_count": len(packet),
        "flag_counts": dict(counts),
        "orbital_coverage": orbital["coverage"],
        "spin_coverage": spin["coverage"],
        "pulsars": packet,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        write_inventory(args.output, build_packet(args.review.read_bytes()))
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
