"""Combine spin and orbital diagnostics calculated from the same adopted inputs."""

import argparse
from collections import defaultdict
import csv
import io
from hashlib import sha256
import json
from math import isclose, isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile

from catalog.adopted_inputs import bind_inputs
from catalog.adopted_orbital import calculate as calculate_orbital
from catalog.adopted_spin import calculate as calculate_spin
from database.timing_inventory import formal_uncertainty

METHODS = ("binary", "spin")
COLUMNS = ("pulsar", "timing_sha256", "adopted_inputs_sha256", *(
    f"{method}_{field}" for method in METHODS
    for field in ("acceleration_mm_s_yr", "status", "provenance_json", "uncertainty_status",
                  "timing_uncertainty_mm_s_yr", "timing_uncertainty_method")
))


def correlation_coverage(entry):
    required = sorted(set(entry.get("timing_fields", {})) - {"BINARY"})
    coverage = []
    for product in entry.get("correlation_products_for_review", []):
        parameters = product.get("matrix_parameters")
        if parameters is None:
            coverage.append({"matrix_path": product["matrix_path"], "status": "parameter_metadata_unavailable",
                             "required_labels": required})
            continue
        by_label = defaultdict(list)
        for parameter in parameters:
            by_label[parameter["label"]].append(parameter)
        missing = [label for label in required if label not in by_label]
        ambiguous = [label for label in required if len(by_label[label]) > 1]
        invalid = [
            label for label in required if len(by_label[label]) == 1
            and (not isfinite(by_label[label][0]["sigma"]) or by_label[label][0]["sigma"] <= 0)
        ]
        comparisons = {}
        for label in required:
            field = entry["timing_fields"][label]
            if len(by_label[label]) != 1 or label in invalid or "trailing_tokens" not in field:
                continue
            error = formal_uncertainty(field)
            if error is None or not isfinite(float(error)) or float(error) == 0:
                continue
            parameter = by_label[label][0]
            comparisons[label] = {
                "matrix_sigma": parameter["sigma"],
                "matrix_units": parameter["units"],
                "timing_error_token": str(error),
                "raw_numeric_values_agree": isclose(
                    parameter["sigma"], float(error), rel_tol=1e-8, abs_tol=0
                ),
            }
        coverage.append({
            "matrix_path": product["matrix_path"],
            "status": "incomplete" if missing or ambiguous or invalid else "required_labels_present",
            "required_labels": required,
            "missing_labels": missing,
            "ambiguous_labels": ambiguous,
            "invalid_sigma_labels": invalid,
            "reported_error_comparisons": comparisons,
            "required_pair_coefficients": (
                [pair for pair in product["tracked_coefficients"] if set(pair["parameters"]) <= set(required)]
                if product.get("tracked_coefficients") is not None else None
            ),
        })
    return coverage


def uncertainty_status(entry):
    if entry.get("result", {}).get("line_of_sight_mm_s_yr") is None:
        return "central_value_unavailable"
    propagated = (entry.get("timing_uncertainty") or {}).get("method")
    if propagated in {"diagonal_only", "full_covariance"}:
        return f"propagated_{propagated}"
    fields = entry["timing_fields"]
    if "reported" in next(iter(fields.values())):
        return "published_marginal_errors_require_review"
    numeric_fields = [field for name, field in fields.items() if name != "BINARY"]
    if any(formal_uncertainty(field) is None for field in numeric_fields):
        return "missing_formal_error_tokens"
    products = entry.get("correlation_products_for_review", [])
    if not products:
        return "no_fit_matched_correlation_product"
    if not any(product["packaged_model_comparison"]["same_noncomment_tokens"] for product in products):
        return "embedded_model_tokens_differ"
    return "correlation_product_pending_parameter_and_covariance_review"


def combine(orbital, spin):
    reports = dict(zip(METHODS, (orbital, spin)))
    hashes = {}
    for key in ("timing_sha256", "adopted_inputs_sha256"):
        if orbital[key] != spin[key]:
            raise ValueError(f"spin and orbital results disagree on {key}")
        hashes[key] = orbital[key]
    if any(report["status"] != "review_only_central_values" for report in reports.values()):
        raise ValueError("expected review-only central-value reports")
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    for name in sorted(orbital["pulsars"].keys() | spin["pulsars"].keys()):
        row = {"pulsar": name, **hashes}
        for method, report in reports.items():
            entry = report["pulsars"].get(name)
            if entry is None:
                continue
            row[f"{method}_acceleration_mm_s_yr"] = entry.get("result", {}).get("line_of_sight_mm_s_yr")
            row[f"{method}_status"] = entry["status"]
            row[f"{method}_uncertainty_status"] = uncertainty_status(entry)
            uncertainty = entry.get("timing_uncertainty") or {}
            row[f"{method}_timing_uncertainty_mm_s_yr"] = uncertainty.get("standard_uncertainty")
            row[f"{method}_timing_uncertainty_method"] = uncertainty.get("method")
            provenance = {**entry, "correlation_parameter_coverage": correlation_coverage(entry)}
            row[f"{method}_provenance_json"] = json.dumps(provenance, sort_keys=True, separators=(",", ":"))
        writer.writerow(row)
    return output.getvalue()


def write_csv(output, data):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as handle:
        staged = Path(handle.name)
        try:
            handle.write(data)
            handle.flush()
            staged.replace(output)
        finally:
            staged.unlink(missing_ok=True)


def from_decisions(sample_raw, proposal_raw, decisions_raw, calibration_raw=None):
    inputs = bind_inputs(sample_raw, proposal_raw, json.loads(decisions_raw))
    inputs["decisions_sha256"] = sha256(decisions_raw).hexdigest()
    raw = json.dumps(inputs, sort_keys=True).encode()
    reports = {"orbital": calculate_orbital(raw), "spin": calculate_spin(raw, calibration_raw)}
    for decision in inputs["deferred"]:
        reports[decision["method"]]["pulsars"][decision["pulsar"]] = {
            "status": "deferred", "fit_decision": decision,
        }
    return combine(reports["orbital"], reports["spin"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("orbital", type=Path)
    parser.add_argument("spin", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sample", type=Path,
                        help="read the two positional inputs as proposals and decisions using this sample")
    parser.add_argument("--calibration-diagnostic", type=Path,
                        help="include conditional spin predictions in provenance when calculating from decisions")
    args = parser.parse_args()
    if args.calibration_diagnostic and not args.sample:
        parser.error("--calibration-diagnostic requires --sample")
    inputs = [path for path in (args.orbital, args.spin, args.sample, args.calibration_diagnostic)
              if path is not None]
    if args.output.resolve() in {path.resolve() for path in inputs}:
        parser.error("output must be separate from both inputs")
    try:
        first, second = (path.read_bytes() for path in inputs[:2])
        if args.sample:
            calibration = args.calibration_diagnostic.read_bytes() if args.calibration_diagnostic else None
            data = from_decisions(args.sample.read_bytes(), first, second, calibration)
        else:
            data = combine(json.loads(first), json.loads(second))
        write_csv(args.output, data)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
