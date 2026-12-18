"""Reconstruct and fit the published Donlon et al. spin calibration baseline."""

import argparse
import csv
from hashlib import sha256
from io import StringIO
from math import isfinite, sqrt
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar

from catalog.check_j1909_donlon import V3_SHA256
from catalog.spin_candidate import CALIBRATION
from database.timing_inventory import write_inventory

FIELD_SCALE = 1e8
DERIVATIVE_SCALE = 1e-21
SECONDS_PER_DAY = 86400
PUBLISHED = {"slope_per_gauss": 5.9e-29, "intercept_s_s": -2.8e-21, "intrinsic_scatter_s_s": 6.2e-22}


def calibration_rows(raw):
    for row in csv.DictReader(StringIO(raw.decode())):
        if not row["NAME"].strip() or not row["PSDOT_B"].strip() or row["PSDOT_B"].lower() == "nan":
            continue
        keys = ("PS", "PSDOT_OBS", "PSDOT_SHK", "PSDOT_B", "PSDOT_B_ERR", "PB", "PBDOT", "PBDOT_GR", "BSURF")
        v = {key: float(row[key]) for key in keys}
        if not all(map(isfinite, v.values())) or min(v["PS"], v["PB"], v["PSDOT_B_ERR"]) <= 0:
            raise ValueError(f"invalid calibration input for {row['NAME']}")
        corrected = v["PSDOT_OBS"] - v["PSDOT_SHK"]
        field = CALIBRATION["field_coefficient"] * sqrt(corrected * v["PS"]) if corrected > 0 else None
        braking = v["PSDOT_OBS"] - v["PS"] / (v["PB"] * SECONDS_PER_DAY) * (v["PBDOT"] - v["PBDOT_GR"])
        yield {
            "pulsar": row["NAME"], "source_tokens": {key: row[key] for key in keys},
            "eq9_field_gauss": field, "eq6_braking_s_s": braking,
            "reported_field_gauss": v["BSURF"], "reported_braking_s_s": v["PSDOT_B"],
            "reported_braking_error_s_s": v["PSDOT_B_ERR"],
        }


def eligible_rows(rows, field_key, braking_key):
    return [row for row in rows if row[field_key] is not None
            and 0 < row[field_key] < CALIBRATION["maximum_field_gauss"] and row[braking_key] > 0]


def fit_linear(rows, field_key, braking_key):
    selected = eligible_rows(rows, field_key, braking_key)
    design = np.array([[row[field_key] / FIELD_SCALE, 1] for row in selected])
    measured = np.array([row[braking_key] / DERIVATIVE_SCALE for row in selected])
    errors = np.array([row["reported_braking_error_s_s"] / DERIVATIVE_SCALE for row in selected])

    def solve(scatter):
        variance = errors**2 + scatter**2
        scale = np.sqrt(variance)
        beta, _, rank, _ = np.linalg.lstsq(design / scale[:, None], measured / scale, rcond=None)
        if rank != 2:
            raise ValueError("calibration sample does not constrain both coefficients")
        residual = measured - design @ beta
        nll = 0.5 * np.sum(np.log(2 * np.pi * variance) + residual**2 / variance)
        return beta, float(nll)

    def report(scatter):
        beta, nll = solve(scatter)
        scaled_design = design / np.hypot(errors, scatter)[:, None]
        coefficient_units = np.diag([DERIVATIVE_SCALE / FIELD_SCALE, DERIVATIVE_SCALE])
        conditional_covariance = coefficient_units @ np.linalg.inv(scaled_design.T @ scaled_design) @ coefficient_units
        return {
            "conditional_slope_intercept_covariance": conditional_covariance.tolist(),
            "slope_per_gauss": float(beta[0]) * DERIVATIVE_SCALE / FIELD_SCALE,
            "intercept_s_s": float(beta[1]) * DERIVATIVE_SCALE,
            "intrinsic_scatter_s_s": scatter * DERIVATIVE_SCALE,
            "negative_log_likelihood_scaled_units": nll,
        }

    optimum = minimize_scalar(lambda scatter: solve(scatter)[1], method="bounded",
                              bounds=(0, max(float(np.ptp(measured)), float(max(errors)))),
                              options={"xatol": 1e-10})
    if not optimum.success:
        raise ValueError("could not profile the Appendix B scatter")
    scatter = float(optimum.x) if optimum.fun < solve(0)[1] else 0.0
    return {"pulsars": [row["pulsar"] for row in selected],
            "weighted_linear_fit": report(0.0), "appendix_b_profile_fit": report(scatter)}


def held_out_checks(rows):
    """Compare held-out binary braking targets under the archived likelihood."""
    selected = eligible_rows(rows, "eq9_field_gauss", "eq6_braking_s_s")
    predictions = []
    for row in selected:
        training = [other for other in selected if other["pulsar"] != row["pulsar"]]
        fit = fit_linear(training, "eq9_field_gauss", "eq6_braking_s_s")["appendix_b_profile_fit"]
        field = row["eq9_field_gauss"]
        predicted = field * fit["slope_per_gauss"] + fit["intercept_s_s"]
        gradient = np.array([field, 1])
        variance = float(gradient @ fit["conditional_slope_intercept_covariance"] @ gradient)
        residual = row["eq6_braking_s_s"] - predicted
        scale = sqrt(variance + fit["intrinsic_scatter_s_s"]**2 + row["reported_braking_error_s_s"]**2)
        predictions.append({
            "pulsar": row["pulsar"], "predicted_braking_s_s": predicted,
            "residual_s_s": residual, "conditional_predictive_scale_s_s": scale,
            "standardized_residual": residual / scale,
        })
    return {
        "status": "archived_likelihood_diagnostic",
        "assumptions": "Fixed field proxy, archived marginal braking errors, covariance conditional on fitted scatter. Shared predictor and target errors are not modeled in this baseline.",
        "predictions": predictions,
        "within_one_standard_deviation": sum(abs(row["standardized_residual"]) <= 1 for row in predictions),
        "within_two_standard_deviations": sum(abs(row["standardized_residual"]) <= 2 for row in predictions),
    }


def reproduce(raw):
    digest = sha256(raw).hexdigest()
    if digest != V3_SHA256:
        raise ValueError("expected the pinned Donlon v3 data.csv")
    rows = list(calibration_rows(raw))
    return {
        "publication": CALIBRATION["publication"],
        "data_sha256": digest,
        "published_coefficients": PUBLISHED,
        "maximum_field_gauss": CALIBRATION["maximum_field_gauss"],
        "equation_reconstruction": fit_linear(rows, "eq9_field_gauss", "eq6_braking_s_s"),
        "reported_column_comparison": fit_linear(rows, "reported_field_gauss", "reported_braking_s_s"),
        "held_out_checks": held_out_checks(rows),
        "source_rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("donlon_csv", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.donlon_csv.resolve() == args.output.resolve():
            raise ValueError("output must be separate from the input")
        write_inventory(args.output, reproduce(args.donlon_csv.read_bytes()))
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
