"""Evaluate the published low-field spin calibration on a single fit."""

from math import hypot, isfinite, pi, sqrt

from .check_j1909_donlon import CONVERSION, KPC_METRES, LIGHT_SPEED, SECONDS_PER_YEAR
from .review_binary import pinned_timing_file
from .primary_review import parallax_value

CALIBRATION = {
    "publication": "https://arxiv.org/html/2501.03409v2#S4",
    "equations": [9, 10, 12],
    "field_coefficient": 3.2e19,
    "slope_per_gauss": 5.9e-29,
    "intercept_s_s": -2.8e-21,
    "maximum_field_gauss": 3e8,
    "minimum_age_gyr": 5,
}


def spin_terms(period, observed, motion_mas_yr, distance_kpc, calibration=CALIBRATION):
    if not all(map(isfinite, (period, observed, motion_mas_yr, distance_kpc))):
        raise ValueError("spin inputs must be finite")
    if period <= 0 or distance_kpc <= 0 or motion_mas_yr < 0:
        raise ValueError("spin period and distance must be positive and motion nonnegative")
    motion = motion_mas_yr * pi / (180 * 3600 * 1000 * SECONDS_PER_YEAR)
    shk = period * distance_kpc * KPC_METRES * motion**2 / LIGHT_SPEED
    corrected = observed - shk
    result = {"shklovskii_s_s": shk, "corrected_derivative_s_s": corrected}
    if corrected <= 0:
        return {**result, "status": "nonpositive_shklovskii_corrected_derivative"}
    field = CALIBRATION["field_coefficient"] * sqrt(period * corrected)
    age = period / (2 * corrected * SECONDS_PER_YEAR * 1e9)
    result.update(field_proxy_gauss=field, characteristic_age_proxy_gyr=age)
    if field >= CALIBRATION["maximum_field_gauss"] or age <= CALIBRATION["minimum_age_gyr"]:
        return {**result, "status": "outside_published_calibration_domain"}
    intrinsic = calibration["slope_per_gauss"] * field + calibration["intercept_s_s"]
    return {
        **result,
        "status": "central_value_candidate_pending_review",
        "intrinsic_model_s_s": intrinsic,
        "line_of_sight_mm_s_yr": CONVERSION * (corrected - intrinsic) / period,
    }


def spin_fit_candidate(entry, base):
    return {
        **spin_file_candidate(pinned_timing_file(entry, base), ("PMELONG", "PMELAT")),
        "correlation_products_for_review": entry["correlation_products"],
        "acceleration_context": entry["acceleration_context"],
    }


def spin_file_candidate(record, proper_motion_pair):
    required = ("F0", "F1", "PX", *proper_motion_pair)
    if any(len(record["fields"].get(name, [])) != 1 for name in required):
        raise ValueError("expected exactly one value for each spin and astrometric input")
    fields = {name: record["fields"][name][0] for name in required}
    values = {name: float(field["value_token"].upper().replace("D", "E")) for name, field in fields.items()}
    return {
        "fit": {key: record[key] for key in ("path", "sha256", "source")},
        "timing_fields": fields,
        **spin_input_terms(values, proper_motion_pair),
        "distance_method": "reciprocal of fitted PX",
    }


def spin_table_candidate(fit, proper_motion_pair):
    fields = fit["fields"]
    units = {"PX": {"mas"}, **dict.fromkeys(proper_motion_pair, {"mas/yr"})}
    if ("F0", "F1") in map(tuple, fit["spin_pairs"]):
        units.update(F0={"Hz"}, F1={"Hz/s"})
    else:
        units.update(P0={"s", "ms"}, P1={"s/s"})
    selected = {}
    values = {}
    for name, supported in units.items():
        field = fields.get(name, {})
        if field.get("units") not in supported or "limit" in (field.get("role") or "").lower():
            raise ValueError(f"unsupported units or measurement role for {name}")
        value = parallax_value(field["reported"])
        if value is None:
            raise ValueError(f"invalid central-value token for {name}")
        selected[name] = field
        values[name] = float(value)
    if selected.get("P0", {}).get("units") == "ms":
        values["P0"] /= 1000
    return {"fit": fit["identity"], "timing_fields": selected, **spin_input_terms(values, proper_motion_pair)}


def spin_input_terms(values, proper_motion_pair, calibration=CALIBRATION):
    scale = values["F0"] if "F0" in values else values["P0"]
    if not all(map(isfinite, values.values())) or min(scale, values["PX"]) <= 0:
        raise ValueError("positive spin scale and parallax required for this central-value diagnostic")
    period = 1 / scale if "F0" in values else scale
    observed = -values["F1"] * period**2 if "F0" in values else values["P1"]
    motion = hypot(*(values[name] for name in proper_motion_pair))
    distance = 1 / values["PX"]
    return {
        "period_s": period, "observed_derivative_s_s": observed,
        "proper_motion_mas_yr": motion, "distance_kpc": distance, "distance_method": "reciprocal of reported PX",
        "calibration": calibration, "result": spin_terms(period, observed, motion, distance, calibration),
    }
