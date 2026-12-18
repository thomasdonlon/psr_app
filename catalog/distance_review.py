"""Export source-linked distance evidence for pulsars with flagged parallaxes."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path

from .primary_review import nonpositive_parallax

KINDS = {
    "PX": "reported_parallax",
    "DIST": "distance_method_requires_source_review",
    "DIST_DM": "dispersion_measure_distance",
    "DIST_DM_NE2001": "dispersion_measure_distance",
    "DIST_DM_YMW16": "dispersion_measure_distance",
    "DIST_PBDOT": "orbital_decay_distance",
    "DIST_PX_PBDOT_EDSD": "parallax_and_orbital_decay_distance",
}
COLUMNS = (
    "pulsar", "field", "kind", "reported", "units", "role", "note",
    "nonpositive_parallax", "derivative_pair_in_record", "timing_tokens",
    "publication", "artifact_url", "record", "member_line", "record_sha256",
    "primary_review_sha256",
)


def evidence_rows(review_raw):
    review = json.loads(review_raw)
    review_hash = sha256(review_raw).hexdigest()
    for name, entry in sorted(review["pulsars"].items()):
        candidates = entry["timing_candidates"]
        if not any(candidate["nonpositive_parallax"] for candidate in candidates):
            continue
        for candidate in candidates:
            is_table = candidate["type"] == "publication_table"
            source = candidate if is_table else candidate["source"]
            record = (f"{candidate['table']} · {candidate['column']['label']}"
                      if is_table else candidate["path"])
            fingerprint = candidate["transcription_sha256"] if is_table else candidate["sha256"]
            for field, kind in KINDS.items():
                values = candidate["fields"].get(field)
                if values is None:
                    continue
                for value in ([values] if is_table else values):
                    reported = value["reported"] if is_table else value["value_token"]
                    if reported is None:
                        continue
                    yield {
                        "pulsar": name,
                        "field": field,
                        "kind": "optical_distance" if field == "DIST" and value.get("role") == "external_optical_distance" else kind,
                        "reported": reported,
                        "units": value["units"] if is_table else ("mas" if field == "PX" else None),
                        "role": value.get("role"),
                        "note": value.get("note"),
                        "nonpositive_parallax": field == "PX" and nonpositive_parallax([reported]),
                        "derivative_pair_in_record": candidate["input_groups"]["orbital_period_and_derivative"],
                        "timing_tokens": " ".join(value.get("trailing_tokens", [])),
                        "publication": source["publication"],
                        "artifact_url": source["artifact_url"],
                        "record": record,
                        "member_line": value.get("line"),
                        "record_sha256": fingerprint,
                        "primary_review_sha256": review_hash,
                    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        rows = list(evidence_rows(args.review.read_bytes()))
        with args.output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
