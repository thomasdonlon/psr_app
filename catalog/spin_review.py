"""Export same-record spin inputs for review without adopting a timing solution."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from database.timing_inventory import write_inventory
from .distance_review import KINDS
from .primary_review import PROPER_MOTION_PAIRS, parallax_value

SPIN_PAIRS = (("F0", "F1"), ("P0", "P1"))
FIELDS = (
    "RAJ", "DECJ", "ELONG", "ELAT", "ECL", "POSEPOCH", "PEPOCH", "UNITS",
    "START", "FINISH", "DATA_SPAN", "TIMING_SPAN", *KINDS,
    *(field for pair in SPIN_PAIRS + PROPER_MOTION_PAIRS for field in pair),
)


def fit_evidence(candidate):
    is_table = candidate["type"] == "publication_table"
    if is_table:
        keys = ("publication", "artifact_url", "table", "column", "transcription_sha256")
        present = {name for name, field in candidate["fields"].items() if field["reported"] is not None}
    else:
        keys = ("path", "sha256", "source")
        present = candidate["fields"].keys()
    parallax = None
    if "PX" in present:
        field = candidate["fields"]["PX"]
        if is_table:
            parallax = parallax_value(field["reported"])
        elif len(field) == 1:
            parallax = parallax_value(field[0]["value_token"])
    return {
        "type": candidate["type"],
        "identity": {key: candidate[key] for key in keys},
        "spin_pairs": [pair for pair in SPIN_PAIRS if set(pair) <= present],
        "proper_motion_pairs": [pair for pair in PROPER_MOTION_PAIRS if set(pair) <= present],
        "distance_fields": [name for name in KINDS if name in present],
        "nonpositive_parallax": candidate["nonpositive_parallax"],
        "single_positive_parallax_token": parallax is not None and parallax > 0,
        "fields": {name: candidate["fields"][name] for name in FIELDS if name in present},
    }


def build_queue(review_raw):
    review = json.loads(review_raw)
    queue = {}
    coverage = Counter()
    for name, entry in sorted(review["pulsars"].items()):
        reference = entry["published_reference"].get("spin")
        fits = [
            fit_evidence(candidate) for candidate in entry["timing_candidates"]
            if candidate["input_groups"]["spin_period_and_derivative"]
        ]
        if reference is None and not fits:
            continue
        with_parallax_and_motion = any(
            fit["proper_motion_pairs"] and "PX" in fit["distance_fields"] for fit in fits
        )
        with_positive_parallax_and_motion = any(
            fit["proper_motion_pairs"] and fit["single_positive_parallax_token"] for fit in fits
        )
        coverage["pulsars"] += 1
        coverage["donlon_spin_reference" if reference is not None else "outside_donlon_spin_reference"] += 1
        coverage["pulsars_with_spin_pair"] += bool(fits)
        coverage["pulsars_with_same_record_parallax_and_motion"] += with_parallax_and_motion
        coverage["outside_reference_with_same_record_parallax_and_motion"] += (
            reference is None and with_parallax_and_motion
        )
        coverage["outside_reference_with_same_record_positive_parallax_and_motion"] += (
            reference is None and with_positive_parallax_and_motion
        )
        coverage["records_with_spin_pair"] += len(fits)
        queue[name] = {
            "donlon_spin_reference": reference,
            "field_screen": entry["field_screen"],
            "cluster": entry["cluster"],
            "context": entry["acceleration_context"],
            "correlation_products": entry["correlation_products"],
            "fits": fits,
        }
    return {
        "primary_review_sha256": sha256(review_raw).hexdigest(),
        "timing_sha256": review["input_sha256"]["timing"],
        "coverage": dict(coverage),
        "pulsars": queue,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        write_inventory(args.output, build_queue(args.review.read_bytes()))
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
