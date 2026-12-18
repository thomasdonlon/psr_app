"""Prepare fit proposals from mechanically checkable inputs for batch review."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from database.timing_inventory import write_inventory


def checks(method, fit):
    if method == "spin":
        return {
            "positive_parallax_token": fit["single_positive_parallax_token"],
            "proper_motion_pair": bool(fit["proper_motion_pairs"]),
        }
    evidence = fit["evidence"]
    return {
        "proper_motion_pair": bool(evidence["proper_motion_pairs"]),
        "distance_or_parallax_token": bool(evidence["reported_distance_field"] or
                                           (evidence["parallax_field"] and not fit["nonpositive_parallax"])),
        "reported_or_fitted_derivative": any(
            status in {"explicitly_fit", "published_value_requires_context"}
            for status in evidence["orbital_derivative_fit_evidence"].values()
        ),
        "no_higher_frequency_terms": not evidence["higher_orbital_frequency_terms"],
    }


def comparison_evidence(fit):
    fields = fit["fields"]
    astrometry = {}
    for name in ("PX", "PMRA", "PMDEC", "PMELONG", "PMELAT"):
        if name not in fields:
            continue
        raw = fields[name]
        if isinstance(raw, list):
            tokens = raw[0]["trailing_tokens"] if len(raw) == 1 else []
            status = {"0": "explicitly_fixed", "1": "explicitly_fit"}.get(
                tokens[0] if tokens else None, "fit_flag_requires_source_review"
            )
            if len(raw) != 1:
                status = "multiple_parameter_lines"
        else:
            status = raw.get("role") or "published_value_requires_context"
        astrometry[name] = {"status": status, "source_value": raw}
    return {
        "timing_span_fields": {name: fields[name] for name in ("START", "FINISH", "DATA_SPAN", "TIMING_SPAN")
                               if name in fields},
        "astrometry": astrometry,
        "orbital_derivative_roles": fit.get("evidence", {}).get("orbital_derivative_fit_evidence", {}),
    }


def build_proposals(raw):
    review = json.loads(raw)
    proposals = {}
    counts = Counter()
    for name, entry in review["pulsars"].items():
        proposals[name] = {}
        for method in ("spin", "orbital"):
            evidence = entry[method]
            if evidence is None:
                continue
            options = []
            for fit in evidence["fits"]:
                identity = fit["identity"]
                if "predictive" in Path(identity.get("path", "")).parts:
                    continue
                results = checks(method, fit)
                options.append({"identity": identity, "checks": results, **comparison_evidence(fit)})
            shortlist = [option["identity"] for option in options if all(option["checks"].values())]
            counts[f"{method}_with_shortlist"] += bool(shortlist)
            counts[f"{method}_without_shortlist"] += not shortlist
            proposals[name][method] = {
                "status": "pending_review",
                "intact_fit_shortlist": shortlist,
                "options": options,
                "review_flags": entry["review_flags"],
            }
    return {
        "sample_review_sha256": sha256(raw).hexdigest(),
        "timing_sha256": review["timing_sha256"],
        "counts": dict(counts),
        "pulsars": proposals,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample_review", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        write_inventory(args.output, build_proposals(args.sample_review.read_bytes()))
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
