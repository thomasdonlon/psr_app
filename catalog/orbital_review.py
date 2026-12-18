"""Export the source-linked batch review queue for orbital acceleration inputs."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from database.timing_inventory import write_inventory
from .distance_review import KINDS


def build_queue(review_raw):
    review = json.loads(review_raw)
    coverage = Counter()
    queue = {}
    for name, entry in sorted(review["pulsars"].items()):
        status = entry.get("orbital_input_status")
        if status is None:
            continue
        reference = "binary" in entry["published_reference"]
        coverage[status] += 1
        coverage["donlon_binary_reference" if reference else "outside_donlon_binary_reference"] += 1
        fits = []
        derivative_measurements = []
        for candidate in entry["timing_candidates"]:
            evidence = candidate.get("binary_input_review")
            fields = candidate["fields"]
            standalone = candidate["type"] == "publication_table" and any(
                fields.get(key, {}).get("role") == "derived_cross_epoch" for key in ("PBDOT", "FB1")
            )
            if evidence is None and not standalone:
                continue
            if candidate["type"] == "publication_table":
                identity = {key: candidate[key] for key in (
                    "publication", "artifact_url", "table", "column", "transcription_sha256",
                )}
            else:
                identity = {key: candidate[key] for key in ("path", "sha256", "source")}
            if standalone:
                derivative_measurements.append({
                    "identity": identity,
                    "fields": {key: fields[key] for key in ("PBDOT", "FB1", *KINDS) if key in fields},
                })
            if evidence is None:
                continue
            relevant = {
                name for pair in evidence["orbital_pairs"] + evidence["proper_motion_pairs"] for name in pair
            }
            relevant.update(evidence["mass_related_fields"])
            relevant.update(evidence["higher_orbital_frequency_terms"])
            relevant.update(KINDS)
            relevant.update(("BINARY", "ECC", "EPS1", "EPS2", "TASC", "PEPOCH", "START", "FINISH",
                             "DATA_SPAN", "TIMING_SPAN", "UNITS", "OPV_AMPLITUDE", "OPV_CUTOFF", "OPV_INDEX"))
            fits.append({
                "type": candidate["type"],
                "identity": identity,
                "nonpositive_parallax": candidate["nonpositive_parallax"],
                "evidence": evidence,
                "fields": {key: value for key, value in fields.items() if key in relevant},
            })
        coverage["fits_with_orbital_pair"] += len(fits)
        coverage["fits_with_nonpositive_parallax"] += sum(fit["nonpositive_parallax"] for fit in fits)
        coverage["fits_with_higher_orbital_frequency_terms"] += sum(
            bool(fit["evidence"]["higher_orbital_frequency_terms"]) for fit in fits
        )
        system = entry.get("shared_binary_orbit")
        queue[name] = {
            "orbital_input_status": status,
            "donlon_binary_reference": entry["published_reference"].get("binary"),
            "field_screen": entry["field_screen"],
            "cluster": entry["cluster"],
            "context": entry["acceleration_context"],
            "shared_orbit": system,
            "fits": fits,
            "standalone_derivative_measurements": derivative_measurements,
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
