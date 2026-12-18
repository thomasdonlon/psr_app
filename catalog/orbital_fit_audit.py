"""Compare calculation-ready intact ELL1 inputs before selecting primary fits."""

import argparse
from hashlib import sha256
import json
from math import fsum, sqrt
from pathlib import Path

from catalog.adopted_orbital import external_distance_inputs, external_distance_terms
from catalog.review_binary import SECONDS_PER_DAY, ell1_central_terms, orbital_file_terms
from catalog.spin_candidate import CALIBRATION
from catalog.propagation import numerical_sensitivities, propagate
from catalog.timing_uncertainty import embedded_inputs, native_inputs, timing_uncertainty
from database.timing_inventory import write_inventory


def calibration_observables(inputs, motion_pair):
    frequency = inputs["F0"]
    if frequency <= 0:
        raise ValueError("nonpositive spin frequency")
    period = 1 / frequency
    spin_derivative = -inputs["F1"] * period**2
    orbital_inputs = {key: value for key, value in inputs.items() if key not in ("F0", "F1")}
    terms = (external_distance_terms(orbital_inputs, motion_pair) if "distance_kpc" in orbital_inputs
             else ell1_central_terms(orbital_inputs, motion_pair))
    corrections = terms["result"]
    period_ratio = period / (inputs["PB"] * SECONDS_PER_DAY)
    braking = spin_derivative - period_ratio * (inputs["PBDOT"] - corrections["gr_pbdot"])
    corrected_spin = spin_derivative - period_ratio * corrections["shklovskii_pbdot"]
    if corrected_spin <= 0:
        raise ValueError("nonpositive Shklovskii-corrected spin derivative")
    return CALIBRATION["field_coefficient"] * sqrt(period * corrected_spin), braking


def calibration_candidate(fit, fields, motion_pair, products, external_distance=None):
    if fit["type"] == "publication_table":
        spin_fields = {key: fit["fields"].get(key, {}) for key in ("F0", "F1")}
        if tuple(spin_fields[key].get("units") for key in ("F0", "F1")) != ("Hz", "Hz/s"):
            return {"status": "same_fit_spin_pair_unavailable"}
    else:
        spin_fields = {key: fit["fields"].get(key, []) for key in ("F0", "F1")}
        if any(len(lines) != 1 for lines in spin_fields.values()):
            return {"status": "same_fit_spin_pair_unavailable"}
        spin_fields = {key: lines[0] for key, lines in spin_fields.items()}
    try:
        all_fields = {**fields, **spin_fields}
        inputs, errors = native_inputs(all_fields)
        if external_distance:
            inputs, errors = external_distance_inputs(inputs, errors, external_distance)
        field, braking = calibration_observables(inputs, motion_pair)
        if braking <= 0:
            raise ValueError("nonpositive braking target")
        matrix = None
        source = {"method": "diagonal_only"}
        for product in (() if external_distance else products):
            try:
                _, inputs, errors, matrix = embedded_inputs(product, all_fields)
            except (ValueError, KeyError, TypeError):
                continue
            source = {"method": "full_covariance", "matrix_path": product["matrix_path"],
                      "matrix_sha256": product["matrix_sha256"],
                      "embedded_model_sha256": product["embedded_model_sha256"]}
            break
        # Scale the outputs for convergence checks and convert covariance back to native units.
        scales = (1e8, 1e-21)
        gradients = [
            numerical_sensitivities(
                lambda values: calibration_observables(values, motion_pair)[index] / scale, inputs, errors
            )
            for index, scale in enumerate(scales)
        ]
        standard_errors = [propagate(g, errors, matrix)["standard_uncertainty"] * scale
                           for g, scale in zip(gradients, scales)]
        labels = tuple(errors)
        cross = fsum(
            gradients[0][a] * errors[a] * gradients[1][b] * errors[b] *
            (matrix[i][j] if matrix is not None else float(i == j))
            for i, a in enumerate(labels) for j, b in enumerate(labels)
        ) * scales[0] * scales[1]
    except ValueError as error:
        return {"status": "requires_input_review", "reason": str(error)}
    return {
        "status": "inside_published_field_cut" if field < CALIBRATION["maximum_field_gauss"]
        else "outside_published_field_cut",
        "eq6_braking_s_s": braking,
        "eq9_field_gauss": field,
        "spin_timing_fields": spin_fields,
        "timing_uncertainty": {
            **source, "order": ["eq9_field_gauss", "eq6_braking_s_s"],
            "covariance": [[standard_errors[0]**2, cross], [cross, standard_errors[1]**2]],
        },
    }


def compare_fits(raw):
    review = json.loads(raw)
    options = {}
    for name, entry in review["pulsars"].items():
        rows = []
        for fit in entry["timing_candidates"]:
            evidence = fit.get("binary_input_review", {})
            pairs = evidence.get("proper_motion_pairs", [])
            if (fit["type"] != "timing_file" or len(pairs) != 1 or evidence.get("higher_orbital_frequency_terms")
                    or "predictive" in Path(fit["path"]).parts):
                continue
            try:
                terms, fields = orbital_file_terms(fit, pairs[0], allow_t2=True)
            except ValueError:
                continue
            identity = {key: fit[key] for key in ("path", "sha256", "source")}
            products = [
                product for product in entry["correlation_products"]
                if (product.get("packaged_model_comparison") or {}).get("sha256") == fit["sha256"]
                and (product.get("packaged_model_comparison") or {}).get("path") == fit["path"]
                and product["source"] == fit["source"]
            ]
            uncertainty = timing_uncertainty(fields, products, lambda values: ell1_central_terms(values, pairs[0]))
            rows.append({
                "fit": identity, "source_fields": fields, "terms": terms, "timing_uncertainty": uncertainty,
                "spin_calibration_inputs": calibration_candidate(fit, fields, pairs[0], products),
            })
        if rows:
            options[name] = {"options": rows, "system_context": entry["acceleration_context"]}
    return {
        "primary_review_sha256": sha256(raw).hexdigest(),
        "timing_sha256": review["input_sha256"]["timing"],
        "pulsars": options,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.review.resolve() == args.output.resolve():
            raise ValueError("output must be separate from the input")
        write_inventory(args.output, compare_fits(args.review.read_bytes()))
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
