"""Generate binary input proposals and an intact-fit central-value check."""

import argparse
from hashlib import sha256
from decimal import Decimal
import json
from math import hypot, isfinite, pi, radians, sin, sqrt
from pathlib import Path
import re

from database.timing_inventory import formal_uncertainty

from .check_j1909_donlon import (
    CONVERSION, KPC_METRES, LIGHT_SPEED, SECONDS_PER_DAY, SECONDS_PER_YEAR,
    rounded_residual,
)

SOLAR_GM = 1.3271244e20  # IAU nominal solar mass parameter, m^3/s^2.


def gr_orbital_derivative(period_seconds, eccentricity, pulsar_mass, companion_mass):
    e2 = eccentricity**2
    eccentricity_factor = (1 + 73 / 24 * e2 + 37 / 96 * e2**2) / (1 - e2) ** 3.5
    mass_factor = pulsar_mass * companion_mass / (pulsar_mass + companion_mass) ** (1 / 3)
    return (-192 * pi / 5 * (2 * pi * SOLAR_GM / (period_seconds * LIGHT_SPEED**3)) ** (5 / 3)
            * eccentricity_factor * mass_factor)


def binary_terms(values):
    period = values["pb_days"] * SECONDS_PER_DAY
    motion = hypot(values["pmra_mas_yr"], values["pmdec_mas_yr"])
    motion *= pi / (180 * 3600 * 1000 * SECONDS_PER_YEAR)
    distance = values["parallax_distance_kpc"] * KPC_METRES
    shklovskii = period * motion**2 * distance / LIGHT_SPEED
    gr = gr_orbital_derivative(period, values["eccentricity"], values["pulsar_mass_solar"],
                              values["companion_mass_solar"])
    residual = values["pbdot"] - shklovskii - gr
    return {
        "observed_pbdot": values["pbdot"],
        "shklovskii_pbdot": shklovskii,
        "gr_pbdot": gr,
        "residual_pbdot": residual,
        "line_of_sight_mm_s_yr": residual * CONVERSION / period,
        "distance_sensitivity_mm_s_yr_per_kpc": -shklovskii * CONVERSION / (
            period * values["parallax_distance_kpc"]
        ),
    }


def review_report(evidence):
    benchmark = evidence["benchmark"]
    values = {key: float(field["value"]) for key, field in benchmark["fields"].items()}
    proposals = []
    for candidate in evidence["candidates"]:
        circular = "PBDOT" in candidate.get("depends_on", [])
        proposals.append({
            **candidate,
            "base_id": evidence["base"]["id"],
            "status": "circular_for_pbdot_correction" if circular else "requires_review",
        })
    result = {
        "pulsar": evidence["pulsar"],
        "base_candidate": evidence["base"],
        "proposals": proposals,
        "intact_fit_benchmark": {
            **benchmark,
            "status": "central_value_diagnostic",
            "method": "https://arxiv.org/html/2401.15808",
            "result": binary_terms(values),
        },
    }
    if printed := benchmark.get("printed_derivative_central_values"):
        central, bounds = rounded_residual(
            printed, values["pb_days"] * SECONDS_PER_DAY,
            "observed", "shklovskii", "gr",
        )
        result["intact_fit_benchmark"]["printed_term_diagnostic"] = {
            "line_of_sight_mm_s_yr": central,
            "rounding_bounds_mm_s_yr": bounds,
        }
    return result


def pinned_timing_file(entry, base):
    matches = [
        row for row in entry["timing_candidates"]
        if row.get("path") == base["member"] and row.get("sha256") == base["sha256"]
        and row["source"]["publication"] == base["publication"]
    ]
    if len(matches) != 1:
        raise ValueError("expected exactly one pinned timing file")
    return matches[0]


def orbital_file_terms(record, proper_motion_pair, allow_t2=False):
    source_fields = record["fields"]
    binary = source_fields.get("BINARY", [])
    model = binary[0]["value_token"] if len(binary) == 1 else None
    supported = {"ELL1", "T2"} if allow_t2 else {"ELL1"}
    if model not in supported:
        raise ValueError("unsupported orbital model")
    eccentricity_fields = ("EPS1", "EPS2")
    inclination_field = "SINI"
    if model == "T2":
        if "ECC" in source_fields:
            if {"EPS1", "EPS2"} & source_fields.keys():
                raise ValueError("multiple eccentricity parameterizations")
            eccentricity_fields = ("ECC",)
        sini = source_fields.get("SINI", [])
        if len(sini) == 1 and sini[0]["value_token"] == "KIN":
            inclination_field = "KIN"
        if "XPBDOT" in source_fields:
            raise ValueError("separate excess orbital derivative requires source review")
    required = ("PB", "PBDOT", "PX", *proper_motion_pair, *eccentricity_fields, "A1", "M2", inclination_field)
    fields = {name: record["fields"].get(name, []) for name in ("BINARY", *required)}
    if any(len(hits) != 1 for hits in fields.values()):
        raise ValueError("each required orbital parameter must occur exactly once")
    fields = {name: hits[0] for name, hits in fields.items()}
    if fields["PBDOT"]["trailing_tokens"][:1] != ["1"] or formal_uncertainty(fields["PBDOT"]) is None:
        raise ValueError("the diagnostic requires an explicitly fitted PBDOT with an error token")
    v = {name: float(fields[name]["value_token"].upper().replace("D", "E")) for name in required}
    return ell1_central_terms(v, proper_motion_pair), fields


def intact_ell1_candidate(evidence, review_raw):
    """Calculate a review-only central value from a pinned ELL1 timing file."""
    entry = json.loads(review_raw)["pulsars"][evidence["pulsar"]]
    record = pinned_timing_file(entry, evidence["base"])
    derived, fields = orbital_file_terms(record, ("PMELONG", "PMELAT"))
    comparison = evidence["benchmark"]["reported_comparison"]
    return {
        **derived,
        "status": "central_value_candidate_pending_review",
        "primary_review_sha256": sha256(review_raw).hexdigest(),
        "fit": {"path": record["path"], "sha256": record["sha256"], "source": record["source"]},
        "timing_fields": fields,
        "published_difference_mm_s_yr": (
            derived["result"]["line_of_sight_mm_s_yr"] - comparison["line_of_sight_central_value_mm_s_yr"]
        ),
        "acceleration_uncertainty_mm_s_yr": None,
        "correlation_products_for_review": entry["correlation_products"],
        "acceleration_context": entry["acceleration_context"],
    }


def ell1_central_terms(v, motion_keys):
    if not all(map(isfinite, v.values())) or min(v["PB"], v["PX"], v["A1"], v["M2"]) <= 0:
        raise ValueError("invalid ELL1 inputs or nonpositive parallax for reciprocal-distance diagnostic")
    if "KIN" in v and not 0 < v["KIN"] < 180:
        raise ValueError("KIN must be between 0 and 180 degrees")
    sin_i = sin(radians(v["KIN"])) if "KIN" in v else v["SINI"]
    if not 0 < sin_i <= 1:
        raise ValueError("SINI must be in (0, 1]")
    mass_function = 4 * pi**2 * (v["A1"] * LIGHT_SPEED)**3 / (
        (v["PB"] * SECONDS_PER_DAY)**2 * SOLAR_GM
    )
    pulsar_mass = sqrt((v["M2"] * sin_i)**3 / mass_function) - v["M2"]
    eccentricity = v["ECC"] if "ECC" in v else hypot(v["EPS1"], v["EPS2"])
    if pulsar_mass <= 0 or not 0 <= eccentricity < 1:
        raise ValueError("nonphysical derived mass or eccentricity")
    values = {
        "pb_days": v["PB"], "pbdot": v["PBDOT"],
        "pmra_mas_yr": v[motion_keys[0]], "pmdec_mas_yr": v[motion_keys[1]],
        "parallax_distance_kpc": 1 / v["PX"], "eccentricity": eccentricity,
        "pulsar_mass_solar": pulsar_mass, "companion_mass_solar": v["M2"],
    }
    return {
        "distance": {"value_kpc": values["parallax_distance_kpc"], "method": "reciprocal of fitted PX"},
        "mass_function_solar": mass_function,
        "pulsar_mass_solar": pulsar_mass,
        "eccentricity_first_order": eccentricity,
        "result": binary_terms(values),
    }


def j1231_table_diagnostic(entry):
    """Read only the pinned linear-regression column, with no posterior substitutions."""
    publication = "https://doi.org/10.3847/1538-4357/ae3d95"
    checksum = "03a40c6b22a40e0b72b72d0a1e6990ecc326deefa6fed67ea7447df8da837139"
    matches = [
        row for row in entry["timing_candidates"]
        if row.get("publication") == publication and row.get("table") == "Table 1"
        and row.get("transcription_sha256") == checksum
    ]
    if len(matches) != 1:
        raise ValueError("expected the pinned J1231-1411 timing table")
    record = matches[0]
    units = {"PB": "day", "PBDOT": "s/s", "PX": "mas", "PMRA": "mas/yr", "PMDEC": "mas/yr",
             "EPS1": None, "EPS2": None, "A1": "light-second", "M2": "solar mass", "SINI": None}
    fields = {name: record["fields"][name] for name in units}
    values = {}
    errors = {}
    for name, field in fields.items():
        match = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)\((\d+)\)(e[+-]?\d+)?", field["reported"])
        if field["units"] != units[name] or not match:
            raise ValueError(f"unexpected J1231-1411 table units or token for {name}")
        values[name] = float(match[1] + (match[3] or ""))
        errors[name] = float(Decimal(match[2]).scaleb(Decimal(match[1] + (match[3] or "")).as_tuple().exponent))
    return {
        **ell1_central_terms(values, ("PMRA", "PMDEC")),
        "status": "diagnostic_mass_and_covariance_pending_review",
        "fit": {name: record[name] for name in (
            "publication", "artifact_url", "table", "column", "transcription_sha256", "context",
        )},
        "timing_fields": fields,
        "central_timing_values": values,
        "reported_marginal_errors": errors,
        "acceleration_context": entry["acceleration_context"],
        "posterior_products": "https://doi.org/10.5281/zenodo.17596801",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--primary-review", type=Path)
    args = parser.parse_args()
    try:
        evidence = json.loads(args.evidence.read_bytes())
        report = review_report(evidence)
        if args.primary_review:
            report["intact_fit_candidate"] = intact_ell1_candidate(evidence, args.primary_review.read_bytes())
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
