"""Calculate review-only spin central values from a batch of adopted timing inputs."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from catalog.propagation import spin_predictive_uncertainty
from catalog.spin_candidate import CONVERSION, spin_file_candidate, spin_input_terms, spin_table_candidate, spin_terms
from catalog.timing_uncertainty import timing_uncertainty
from database.timing_inventory import write_inventory


def calibration_diagnostic(name, candidate, pair, products, report):
    if report["status"] != "calibration_diagnostic" or not report["held_out"]:
        return {"status": "calibration_holdouts_unavailable"}
    model = report["fit"]
    model_scope = "full_training_sample"
    if name in report["systems"]:
        holdouts = [row.get("model") for row in report["held_out"] if row["pulsar"] == name]
        if len(holdouts) != 1 or holdouts[0] is None:
            return {"status": "training_system_requires_holdout"}
        model = holdouts[0]
        model_scope = "leave_one_binary_out"
    period = candidate["period_s"]
    result = spin_terms(period, candidate["observed_derivative_s_s"],
                        candidate["proper_motion_mas_yr"], candidate["distance_kpc"], model)
    if "line_of_sight_mm_s_yr" not in result:
        return {"status": result["status"]}
    timing = timing_uncertainty(
        candidate["timing_fields"], products, lambda values: spin_input_terms(values, pair, model)
    )
    diagnostic = {"status": "conditional_prediction_diagnostic", "model_scope": model_scope,
                  "result": result, "timing_uncertainty": timing}
    if "standard_uncertainty" not in timing:
        return {**diagnostic, "status": "prediction_timing_uncertainty_unavailable"}
    return {
        **diagnostic,
        "predictive_uncertainty_mm_s_yr": spin_predictive_uncertainty(
            period, result["field_proxy_gauss"], timing["standard_uncertainty"]**2,
            model["conditional_coefficient_covariance"], model["intrinsic_scatter_s_s"], CONVERSION,
        ),
    }


def calculate(raw, calibration_raw=None):
    inputs = json.loads(raw)
    calibration_report = None
    provenance = {}
    if calibration_raw is not None:
        calibration_report = json.loads(calibration_raw)
        if calibration_report["timing_sha256"] != inputs["timing_sha256"]:
            raise ValueError("calibration and adopted inputs use different timing snapshots")
        provenance["calibration_diagnostic_sha256"] = sha256(calibration_raw).hexdigest()
    results = {}
    for name, methods in inputs["adopted_inputs"].items():
        if "spin" not in methods:
            continue
        entry = methods["spin"]
        fit = entry["fit"]
        pairs = fit["proper_motion_pairs"]
        if len(pairs) != 1:
            results[name] = {"status": "proper_motion_pair_requires_review", "identity": fit["identity"]}
            continue
        try:
            if fit["type"] == "publication_table":
                candidate = spin_table_candidate(fit, pairs[0])
            else:
                candidate = spin_file_candidate({**fit["identity"], "fields": fit["fields"]}, pairs[0])
        except ValueError as error:
            results[name] = {"status": "source_fields_require_review", "identity": fit["identity"],
                             "reason": str(error)}
            continue
        products = entry.get("correlation_products_for_review", [])
        uncertainty = None
        if candidate["result"].get("line_of_sight_mm_s_yr") is not None:
            uncertainty = timing_uncertainty(candidate["timing_fields"], products,
                                             lambda values: spin_input_terms(values, pairs[0]))
        results[name] = {
            **candidate,
            "status": candidate["result"]["status"],
            "fit_decision": entry["decision"],
            "review_flags": entry["review_flags"],
            "system_context": entry["system_context"],
            "correlation_products_for_review": products,
            "timing_uncertainty": uncertainty,
        }
        if calibration_report is not None:
            results[name]["calibration_diagnostic"] = calibration_diagnostic(
                name, candidate, pairs[0], products, calibration_report
            )
            results[name]["calibration_diagnostic"]["report_sha256"] = provenance["calibration_diagnostic_sha256"]
    return {
        **provenance,
        "adopted_inputs_sha256": sha256(raw).hexdigest(),
        "timing_sha256": inputs["timing_sha256"],
        "status": "review_only_central_values",
        "pulsars": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--calibration-diagnostic", type=Path)
    args = parser.parse_args()
    input_paths = [path for path in (args.inputs, args.calibration_diagnostic) if path is not None]
    if args.output.resolve() in {path.resolve() for path in input_paths}:
        parser.error("output must be separate from the inputs")
    try:
        calibration = args.calibration_diagnostic.read_bytes() if args.calibration_diagnostic else None
        write_inventory(args.output, calculate(args.inputs.read_bytes(), calibration))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
