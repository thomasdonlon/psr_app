"""Fit the low-field braking relation with joint field and target measurement errors."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from catalog.spin_calibration import DERIVATIVE_SCALE, FIELD_SCALE
from database.timing_inventory import write_inventory


def sample_arrays(rows):
    values = np.array([[row["eq9_field_gauss"], row["eq6_braking_s_s"]] for row in rows])
    covariance = np.array([row["timing_uncertainty"]["covariance"] for row in rows])
    units = np.array([FIELD_SCALE, DERIVATIVE_SCALE])
    if covariance.shape != (len(rows), 2, 2) or not np.isfinite(covariance).all():
        raise ValueError("expected finite 2 by 2 timing covariance per system")
    for row in rows:
        if row["timing_uncertainty"]["order"] != ["eq9_field_gauss", "eq6_braking_s_s"]:
            raise ValueError("unexpected calibration covariance ordering")
    values = values / units
    covariance = covariance / units[:, None] / units[None, :]
    if (not np.isfinite(values).all() or not np.allclose(covariance, covariance.transpose(0, 2, 1))
            or np.any(np.diagonal(covariance, axis1=1, axis2=2) <= 0)
            or np.any(np.linalg.eigvalsh(covariance) < -1e-12)):
        raise ValueError("invalid calibration values or timing covariance")
    return values.T, covariance


def residual_variance(slope, covariance):
    return covariance[..., 1, 1] - 2 * slope * covariance[..., 0, 1] + slope**2 * covariance[..., 0, 0]


def fit(rows):
    (field, braking), covariance = sample_arrays(rows)
    design = np.column_stack((field, np.ones_like(field)))
    initial, _, rank, _ = np.linalg.lstsq(design, braking, rcond=None)
    if len(rows) <= 3 or rank != 2:
        raise ValueError("need field leverage and residual degrees of freedom for slope, intercept and scatter")

    def likelihood(parameters):
        slope, intercept, scatter = parameters
        variance = residual_variance(slope, covariance) + scatter**2
        if np.any(variance <= 0):
            return np.inf
        residual = braking - slope * field - intercept
        return float(0.5 * np.sum(np.log(2 * np.pi * variance) + residual**2 / variance))

    residual_scale = np.std(braking - design @ initial)
    attempts = [minimize(likelihood, (*initial, start), method="L-BFGS-B",
                         bounds=((None, None), (None, None), (0, None)))
                for start in (0.0, float(residual_scale))]
    successful = [attempt for attempt in attempts if attempt.success and np.isfinite(attempt.fun)]
    if not successful:
        raise ValueError("joint calibration likelihood failed to converge")
    best = min(successful, key=lambda attempt: attempt.fun)
    slope, intercept, scatter = best.x
    variance = residual_variance(slope, covariance) + scatter**2
    weighted_design = design / np.sqrt(variance)[:, None]
    coefficient_units = np.diag([DERIVATIVE_SCALE / FIELD_SCALE, DERIVATIVE_SCALE])
    coefficient_covariance = coefficient_units @ np.linalg.inv(weighted_design.T @ weighted_design) @ coefficient_units
    coefficient_covariance = (coefficient_covariance + coefficient_covariance.T) / 2
    return {
        "slope_per_gauss": float(slope) * DERIVATIVE_SCALE / FIELD_SCALE,
        "intercept_s_s": float(intercept) * DERIVATIVE_SCALE,
        "intrinsic_scatter_s_s": float(scatter) * DERIVATIVE_SCALE,
        "negative_log_likelihood_scaled_units": float(best.fun),
        "conditional_coefficient_covariance": coefficient_covariance.tolist(),
        "scatter_at_zero_boundary": float(scatter) == 0.0,
    }


def held_out(rows):
    results = []
    for index, row in enumerate(rows):
        model = fit(rows[:index] + rows[index + 1:])
        field = row["eq9_field_gauss"]
        slope = model["slope_per_gauss"]
        predicted = slope * field + model["intercept_s_s"]
        centered = row["eq6_braking_s_s"] - predicted
        timing = residual_variance(slope, np.asarray(row["timing_uncertainty"]["covariance"]))
        vector = np.array([field, 1])
        calibration = vector @ model["conditional_coefficient_covariance"] @ vector
        sigma = float(np.sqrt(timing + calibration + model["intrinsic_scatter_s_s"]**2))
        results.append({"pulsar": row["pulsar"], "model": model, "residual_s_s": centered,
                        "conditional_predictive_sigma_s_s": sigma, "standardized_residual": centered / sigma})
    return results


def assess(raw, include_external=()):
    training = json.loads(raw)
    for name in include_external:
        row = training["pulsars"].get(name, {})
        if (row.get("status") != "external_distance_training_review"
                or row.get("candidate_status") != "inside_published_field_cut"):
            raise ValueError(f"{name}: no eligible external-distance training candidate")
    rows = [
        {**row, "pulsar": name}
        for name, row in training["pulsars"].items()
        if (row["status"] == "inside_published_field_cut" or name in include_external)
        and not any(flag["flag"] == "excluded_from_galactic_acceleration" for flag in row["system_context"])
    ]
    result = {
        "training_sha256": sha256(raw).hexdigest(),
        "timing_sha256": training["timing_sha256"],
        "systems": [row["pulsar"] for row in rows],
        "status": "insufficient_residual_degrees_of_freedom",
    }
    if include_external:
        result["external_distance_sensitivity_systems"] = sorted(set(include_external))
    if len(rows) > 3:
        result.update(status="calibration_diagnostic", fit=fit(rows))
        result["held_out"] = held_out(rows) if len(rows) > 4 else []
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("training", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--include-external", action="append", default=[], metavar="PULSAR",
                        help="include a reviewed-distance candidate in a sensitivity fit")
    args = parser.parse_args()
    try:
        if args.training.resolve() == args.output.resolve():
            raise ValueError("output must be separate from its input")
        write_inventory(args.output, assess(args.training.read_bytes(), args.include_external))
    except (OSError, KeyError, ValueError, np.linalg.LinAlgError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
