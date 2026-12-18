"""Compare assumed-mass GR terms for pinned ELL1 timing files pending review."""

import argparse
from hashlib import sha256
import json
from math import hypot, isfinite
from pathlib import Path

from database.timing_inventory import formal_uncertainty, write_inventory

from .review_binary import CONVERSION, SECONDS_PER_DAY, binary_terms, gr_orbital_derivative, pinned_timing_file
from .timing_uncertainty import timing_uncertainty

ASSUMED_MASSES = {"neutron_star": 1.8, "white_dwarf": 1.0, "light_companion": 0.4, "unclassified": 1.8}
THRESHOLD = 0.05
MOTION_PAIRS = (("PMRA", "PMDEC"), ("PMELONG", "PMELAT"))


def diagnostic(entry, spec):
    record = pinned_timing_file(entry, spec["fit"])
    fields = record["fields"]

    def value(name):
        hits = fields[name]
        if len(hits) != 1:
            raise ValueError(f"expected one source token for {name}")
        return hits[0]["value_token"]

    def number(name):
        result = float(value(name).upper().replace("D", "E"))
        if not isfinite(result):
            raise ValueError(f"nonfinite {name}")
        return result

    if value("BINARY") not in {"ELL1", "T2"}:
        raise ValueError("expected an ELL1 or low-eccentricity T2 timing file")
    if record["binary_input_review"]["orbital_derivative_fit_evidence"].get("PBDOT") != "explicitly_fit":
        raise ValueError("expected an explicitly fitted PBDOT")
    if {"M1", "M2", "MTOT"} & fields.keys():
        raise ValueError("pilot targets must lack fitted mass tokens")
    pb = number("PB")
    observed = number("PBDOT")
    eccentricity = hypot(number("EPS1"), number("EPS2"))
    if pb <= 0 or eccentricity >= 1:
        raise ValueError("invalid orbital period or eccentricity")
    mp = ASSUMED_MASSES["neutron_star"]
    mc = ASSUMED_MASSES[spec["companion_type"]]
    gr = gr_orbital_derivative(pb * SECONDS_PER_DAY, eccentricity, mp, mc)
    effect = -gr * CONVERSION / (pb * SECONDS_PER_DAY)
    motion = next((pair for pair in MOTION_PAIRS if set(pair) <= fields.keys()), None)
    reported_error = formal_uncertainty(fields["PBDOT"][0])
    result = {
        "pulsar": spec["pulsar"],
        "fit": {key: record[key] for key in ("path", "sha256", "source")},
        "assumed_masses_solar": {"pulsar": mp, "companion": mc},
        "companion_type": spec["companion_type"],
        "companion_evidence": spec.get("companion_evidence"),
        "timing_fields": {key: fields[key] for key in (
            "BINARY", "PB", "PBDOT", "PX", "EPS1", "EPS2", "UNITS", *(motion or ())
        ) if key in fields},
        "acceleration_context": entry["acceleration_context"],
        "trial_gr_pbdot_s_s": gr,
        "trial_gr_effect_mm_s_yr": effect,
        "orbital_derivative_error_mm_s_yr": (
            float(reported_error) * CONVERSION / (pb * SECONDS_PER_DAY) if reported_error else None
        ),
        "status": "needs_distance_or_proper_motion" if not motion or "PX" not in fields
            else "pending_fraction_and_uncertainty_rule",
    }
    if not motion or "PX" not in fields:
        return result
    parallax = number("PX")
    if parallax <= 0:
        return {**result, "status": "needs_distance_inference"}
    def evaluate(inputs, include_trial_gr):
        if inputs["PB"] <= 0 or inputs["PX"] <= 0:
            raise ValueError("positive period and parallax required")
        values = {
            "pb_days": inputs["PB"], "pbdot": inputs["PBDOT"],
            "pmra_mas_yr": inputs[motion[0]], "pmdec_mas_yr": inputs[motion[1]],
            "parallax_distance_kpc": 1 / inputs["PX"],
            "eccentricity": hypot(inputs["EPS1"], inputs["EPS2"]),
            "pulsar_mass_solar": mp, "companion_mass_solar": mc,
        }
        result = binary_terms(values)
        if include_trial_gr:
            return {"result": result}
        period_s = values["pb_days"] * SECONDS_PER_DAY
        acceleration = CONVERSION * (values["pbdot"] - result["shklovskii_pbdot"]) / period_s
        return {"result": {"line_of_sight_mm_s_yr": acceleration}}

    astrometric_fields = {label: fields[label][0] for label in ("PB", "PBDOT", "PX", "EPS1", "EPS2", *motion)}
    products = [
        product for product in entry["correlation_products"]
        if (product.get("packaged_model_comparison") or {}).get("sha256") == record["sha256"]
        and (product.get("packaged_model_comparison") or {}).get("path") == record["path"]
        and product["source"] == record["source"]
    ]
    terms = binary_terms({
        "pb_days": pb, "pbdot": observed, "eccentricity": eccentricity,
        "pmra_mas_yr": number(motion[0]), "pmdec_mas_yr": number(motion[1]),
        "parallax_distance_kpc": 1 / parallax,
        "pulsar_mass_solar": mp, "companion_mass_solar": mc,
    })
    with_gr = terms["line_of_sight_mm_s_yr"]
    without_gr = with_gr - effect
    fraction = effect / abs(with_gr) if with_gr else None
    corrected_uncertainty = timing_uncertainty(astrometric_fields, products, lambda v: evaluate(v, True))
    sigma = corrected_uncertainty.get("standard_uncertainty")
    if fraction is None or fraction >= THRESHOLD:
        status = "trial_gr_at_or_above_threshold_or_undefined"
    elif sigma is None:
        status = "needs_statistical_uncertainty_to_assess_zero"
    elif abs(with_gr) <= sigma:
        status = "within_one_statistical_sigma_of_zero"
    else:
        status = "passes_fraction_and_one_sigma_checks"
    omission = {}
    if status == "passes_fraction_and_one_sigma_checks":
        omission = {
            "omitted_gr_systematic_mm_s_yr": effect,
            "no_gr_timing_uncertainty": timing_uncertainty(astrometric_fields, products, lambda v: evaluate(v, False)),
        }
    return {
        **result,
        **omission,
        "status": status,
        "distance_kpc": 1 / parallax,
        "distance_method": "reciprocal of fitted PX, central-value diagnostic",
        "acceleration_without_gr_mm_s_yr": without_gr,
        "acceleration_with_trial_gr_mm_s_yr": with_gr,
        "fraction_of_without_gr": effect / abs(without_gr) if without_gr else None,
        "fraction_of_with_trial_gr": fraction,
        "with_trial_gr_timing_uncertainty": corrected_uncertainty,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary_review", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        review_raw = args.primary_review.read_bytes()
        entries = json.loads(review_raw)["pulsars"]
        inputs = Path(__file__).with_name("gr-screen-pilot.json").read_bytes()
        write_inventory(args.output, {
            "primary_review_sha256": sha256(review_raw).hexdigest(),
            "pilot_inputs_sha256": sha256(inputs).hexdigest(),
            "approved_fraction_threshold": THRESHOLD,
            "diagnostics": [diagnostic(entries[row["pulsar"]], row) for row in json.loads(inputs)],
        })
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
