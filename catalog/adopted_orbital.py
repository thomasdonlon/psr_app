"""Calculate review-only orbital central values from a batch of adopted timing inputs."""

import argparse
from hashlib import sha256
import json
from statistics import NormalDist
from pathlib import Path

from catalog.propagation import numerical_sensitivities, propagate
from catalog.review_binary import ell1_central_terms, orbital_file_terms, j1231_table_diagnostic
from catalog.timing_uncertainty import native_inputs, timing_uncertainty
from database.timing_inventory import write_inventory


def parkes_j0437_candidate(fit, pairs):
    identity = fit["identity"]
    if (identity.get("table") != "Table 1" or identity.get("column") != {"label": "PPTA-DR3"}
            or identity.get("transcription_sha256") != "9970988134a5e6991b1e0c1780bbb7b12f37766857c90d6b5e3de507ff68d465"
            or tuple(pairs) != ("PMRA", "PMDEC")):
        raise ValueError("expected the approved J0437-4715 PPTA-DR3 table column")
    units = {"PB": "day", "PBDOT": "s/s", "PX": "mas", "PMRA": "mas/yr", "PMDEC": "mas/yr",
             "ECC": None, "A1": "light-second", "M2": "solar mass", "KIN": "deg"}
    fields = {name: fit["fields"][name] for name in units}
    if any(fields[name]["units"] != unit for name, unit in units.items()):
        raise ValueError("unexpected units in the J0437-4715 timing column")
    values, _ = native_inputs(fields)
    return {
        **ell1_central_terms(values, pairs),
        "status": "central_value_candidate_pending_review",
        "timing_fields": fields,
    }


def external_distance_inputs(values, errors, distance):
    lower, upper = distance["interval_95_kpc"]
    if not 0 < lower < upper:
        raise ValueError("expected an ordered positive distance interval")
    centers = {key: value for key, value in values.items() if key != "PX"}
    deviations = {key: value for key, value in errors.items() if key != "PX"}
    centers["distance_kpc"] = (lower + upper) / 2
    deviations["distance_kpc"] = (upper - lower) / (2 * NormalDist().inv_cdf(0.975))
    return centers, deviations


def external_distance_terms(values, pairs):
    inputs = dict(values)
    distance = inputs.pop("distance_kpc")
    if distance <= 0:
        raise ValueError("distance draw must be positive")
    return ell1_central_terms({**inputs, "PX": 1 / distance}, pairs)


def calculate(raw, external_distances=None):
    inputs = json.loads(raw)
    results = {}
    for name, methods in inputs["adopted_inputs"].items():
        if "orbital" not in methods:
            continue
        entry = methods["orbital"]
        fit = entry["fit"]
        if fit["type"] != "timing_file" and name not in {"J1231-1411", "J0437-4715"}:
            results[name] = {"status": "publication_table_requires_input_review", "identity": fit["identity"]}
            continue
        pairs = fit["evidence"]["proper_motion_pairs"]
        if len(pairs) != 1:
            results[name] = {"status": "proper_motion_pair_requires_review", "identity": fit["identity"]}
            continue
        if fit["evidence"]["higher_orbital_frequency_terms"]:
            results[name] = {"status": "orbital_variability_requires_review", "identity": fit["identity"]}
            continue
        try:
            if fit["type"] == "publication_table" and name == "J0437-4715":
                candidate = parkes_j0437_candidate(fit, pairs[0])
            elif fit["type"] == "publication_table":
                candidate = j1231_table_diagnostic({
                    "timing_candidates": [{**fit["identity"], "context": {}, "fields": fit["fields"]}],
                    "acceleration_context": entry["system_context"],
                })
            else:
                terms, fields = orbital_file_terms(fit, pairs[0], allow_t2=True)
                candidate = {
                    **terms, "status": "central_value_candidate_pending_review", "timing_fields": fields,
                }
        except (ValueError, KeyError) as error:
            results[name] = {"status": "source_fields_require_review", "identity": fit["identity"],
                             "reason": str(error)}
            continue
        products = entry.get("correlation_products_for_review", [])
        uncertainty = timing_uncertainty(candidate["timing_fields"], products,
                                         lambda values: ell1_central_terms(values, pairs[0]))
        if distance := (external_distances or {}).get(name):
            if name != "J1231-1411" or fit["type"] != "publication_table" or uncertainty["method"] != "diagonal_only":
                raise ValueError("external photometric distance requires the approved diagonal J1231 timing fit")
            values, errors = native_inputs(candidate["timing_fields"])
            values, errors = external_distance_inputs(values, errors, distance)
            replacement = external_distance_terms(values, pairs[0])
            candidate.update(replacement, external_distance=distance)
            candidate["distance"]["method"] = distance["method"]
            sensitivities = numerical_sensitivities(
                lambda v: external_distance_terms(v, pairs[0])["result"]["line_of_sight_mm_s_yr"], values, errors
            )
            uncertainty = {**propagate(sensitivities, errors), "source": "reported timing marginals and photometric distance interval",
                           "input_standard_deviations": errors, "sensitivities": sensitivities}
        results[name] = {
            **candidate,
            "fit": fit["identity"],
            "fit_decision": entry["decision"],
            "review_flags": entry["review_flags"],
            "system_context": entry["system_context"],
            "correlation_products_for_review": products,
            "timing_uncertainty": uncertainty,
        }
    return {
        "adopted_inputs_sha256": sha256(raw).hexdigest(),
        "timing_sha256": inputs["timing_sha256"],
        "status": "review_only_central_values",
        "pulsars": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.inputs.resolve() == args.output.resolve():
        parser.error("output must be separate from the input")
    try:
        write_inventory(args.output, calculate(args.inputs.read_bytes()))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
