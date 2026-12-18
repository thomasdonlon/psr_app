"""Build the first PAD release candidate from pinned review and benchmark inputs."""

import argparse
import csv
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import json
from math import pi
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from .adopted_inputs import bind_inputs
from .adopted_orbital import calculate as calculate_orbital
from .dm_distances import export as export_dm_distances
from .check_j1909_donlon import (
    CONVERSION, KPC_METRES, LIGHT_SPEED, SECONDS_PER_YEAR, V3_SHA256, rounded_residual,
)
from .review_binary import ell1_central_terms, intact_ell1_candidate
from .fit_proposals import build_proposals
from .joint_uncertainty import export as export_joint_uncertainty
from .release_review import fit_matches
from .sample_review import build_packet
from .spin_candidate import CALIBRATION, spin_fit_candidate, spin_input_terms, spin_terms
from .timing_uncertainty import native_inputs, timing_uncertainty

VERSION = "0.1.0-rc.20"
SPIN_PULSAR = "J1909-3744"
SPIN_FIT = {
    "publication": "https://doi.org/10.3847/2041-8213/acda9a",
    "member": "NANOGrav15yr_PulsarTiming_v2.1.0/narrowband/par/J1909-3744_PINT_20220303.nb.par",
    "sha256": "1198bdee5ce08c58161b9959d1c54efe323ffb7423cd6c3d16759be1f8cec901",
}
POSITION_COLUMNS = ("sky_lon_deg", "sky_lat_deg", "sky_frame", "sky_epoch_mjd", "sky_epoch_timescale")
FIELDS = (
    "pulsar", "binary_acceleration_mm_s_yr", "binary_uncertainty_mm_s_yr",
    "spin_acceleration_mm_s_yr", "spin_uncertainty_mm_s_yr",
    "binary_parallax_mas", "binary_parallax_error_mas", "binary_distance_kpc",
    "binary_period_days", "binary_period_derivative_s_s", "binary_shklovskii_s_s",
    "binary_gr_s_s", "spin_parallax_mas", "spin_parallax_error_mas", "spin_distance_kpc",
    "spin_period_s", "spin_period_derivative_s_s", "spin_shklovskii_s_s",
    "spin_intrinsic_model_s_s", "binary_provenance_json", "spin_provenance_json",
    "binary_pm_ecliptic_lon_mas_yr", "binary_pm_ecliptic_lat_mas_yr",
    "binary_pulsar_mass_solar", "binary_companion_mass_solar", "binary_eccentricity",
    "spin_pm_total_mas_yr", "spin_galactic_lon_deg", "spin_galactic_lat_deg",
    "spin_field_proxy_gauss", "spin_characteristic_age_proxy_gyr",
    "binary_pm_ra_mas_yr", "binary_pm_dec_mas_yr", "binary_status",
    *(f"{method}_{column}" for method in ("binary", "spin") for column in POSITION_COLUMNS),
    "spin_status", "binary_distance_method", "spin_distance_method", "binary_uncertainty_method",
    "spin_uncertainty_method",
    "binary_fit_sensitivity_min_mm_s_yr", "binary_fit_sensitivity_max_mm_s_yr",
    "environment", "cluster_id", "cluster_center_offset_arcmin", "shared_binary_system",
    "black_widow_note", "galactic_sample_excluded", "acceleration_context_json",
)

METHOD_COLUMN_DESCRIPTIONS = {
    "acceleration_mm_s_yr": "Line-of-sight acceleration central value in mm/s per Julian year.",
    "uncertainty_mm_s_yr": "Acceleration uncertainty in mm/s per Julian year when available.",
    "parallax_mas": "Parallax from the method's source fit in milliarcseconds.",
    "parallax_error_mas": "Reported marginal parallax error in milliarcseconds.",
    "distance_kpc": "Distance used in the central-value calculation, in kiloparsecs.",
    "distance_method": "Estimator used for the distance column.",
    "period_derivative_s_s": "Observed period derivative in seconds per second.",
    "shklovskii_s_s": "Shklovskii correction to the period derivative in seconds per second.",
    "status": "Review status for the estimate.",
    "provenance_json": "JSON object containing source identifiers, original inputs, and calculation details.",
    "sky_lon_deg": "Sky longitude in degrees in the stated frame (right ascension for equatorial frames).",
    "sky_lat_deg": "Sky latitude in degrees in the stated frame (declination for equatorial frames).",
    "sky_frame": "Native position frame and convention from the source fit.",
    "sky_epoch_mjd": "Position reference epoch in Modified Julian Date.",
    "sky_epoch_timescale": "Time coordinate used for the position reference epoch.",
}
COLUMN_DESCRIPTIONS = {
    "pulsar": "Canonical PAD pulsar identifier.",
    "binary_period_days": "Binary orbital period in days.",
    "binary_uncertainty_method": "Method used for the binary within-fit uncertainty.",
    "spin_uncertainty_method": "Method used for the spin uncertainty. Timing-only values condition on the published calibration.",
    "binary_fit_sensitivity_min_mm_s_yr": "Lowest acceleration in the documented fit comparison.",
    "binary_fit_sensitivity_max_mm_s_yr": "Highest acceleration in the documented fit comparison.",
    "binary_gr_s_s": "GR contribution to orbital period derivative in seconds per second.",
    "binary_pm_ecliptic_lon_mas_yr": "Ecliptic longitude proper motion, including cos(latitude), in mas/yr.",
    "binary_pm_ecliptic_lat_mas_yr": "Ecliptic latitude proper motion in mas/yr.",
    "binary_pm_ra_mas_yr": "Right ascension proper motion, including cos(declination), in mas/yr.",
    "binary_pm_dec_mas_yr": "Declination proper motion in mas/yr.",
    "binary_pulsar_mass_solar": "Pulsar mass used in the binary calculation in solar masses.",
    "binary_companion_mass_solar": "Companion mass used in the binary calculation in solar masses.",
    "binary_eccentricity": "Orbital eccentricity used in the binary calculation.",
    "spin_period_s": "Pulsar rotation period in seconds.",
    "spin_intrinsic_model_s_s": "Modeled intrinsic spin-down in seconds per second.",
    "spin_pm_total_mas_yr": "Magnitude of proper motion in mas/yr.",
    "spin_galactic_lon_deg": "Galactic longitude in degrees where supplied.",
    "spin_galactic_lat_deg": "Galactic latitude in degrees where supplied.",
    "spin_field_proxy_gauss": "Surface magnetic-field proxy used by the spin calibration in gauss.",
    "spin_characteristic_age_proxy_gyr": "Characteristic age proxy used by the spin calibration in Gyr.",
    "environment": "Cluster or field classification based on the reviewed discovery roster.",
    "cluster_id": "Catalog identifier of the associated globular cluster.",
    "cluster_center_offset_arcmin": "Projected angular separation from the reported cluster center in arcminutes.",
    "shared_binary_system": "Identifier linking two named pulsars that share an orbital acceleration observable.",
    "black_widow_note": "Source-linked black-widow classification where reported.",
    "galactic_sample_excluded": "True for a pulsar explicitly excluded from the default Galactic acceleration sample.",
    "acceleration_context_json": "JSON array of source-linked scientific context flags and evidence status.",
}


def build_dictionary():
    columns = []
    for name in FIELDS:
        suffix = name.split("_", 1)[-1]
        description = COLUMN_DESCRIPTIONS.get(name) or METHOD_COLUMN_DESCRIPTIONS[suffix]
        columns.append({"name": name, "description": description})
    return {
        "release_version": VERSION,
        "missing_value": "An empty cell indicates unavailable or inapplicable data.",
        "columns": columns,
    }


def context_columns(entry):
    flags = entry["acceleration_context"]
    cluster = entry.get("cluster")
    widow_sources = sorted({
        flag["publication"] for flag in flags
        if flag["flag"] == "black_widow" and flag["evidence_status"] == "reported_classification"
    })
    return {
        "environment": "cluster" if cluster else ("field" if entry.get("field_screen") else ""),
        "cluster_id": cluster["id"] if cluster else "",
        "cluster_center_offset_arcmin": cluster.get("offset_arcmin") if cluster else None,
        "shared_binary_system": entry.get("shared_binary_orbit", {}).get("system", ""),
        "black_widow_note": "Reported black widow. " + " · ".join(widow_sources) if widow_sources else "",
        "galactic_sample_excluded": str(any(flag["flag"] == "excluded_from_galactic_acceleration"
                                           for flag in flags)).lower(),
        "acceleration_context_json": json.dumps(flags, sort_keys=True, separators=(",", ":")),
    }


def sexagesimal_degrees(token, scale):
    major, minute, second = re.sub(r"\(\d+\)$", "", token).split(":")
    magnitude = abs(Decimal(major)) + Decimal(minute) / 60 + Decimal(second) / 3600
    return str(magnitude * (-scale if major.startswith("-") else scale))


def add_sky_position(row, method, entry, provenance):
    records = [record for record in entry["timing_candidates"] if fit_matches(provenance["fit"], record)]
    if len(records) != 1:
        raise ValueError(f"{row['pulsar']}: expected one source fit for the sky position")
    record = records[0]
    if record["type"] == "timing_file" and "ELONG" in record["fields"]:
        names = ("ELONG", "ELAT", "ECL", "POSEPOCH", "UNITS")
        fields = {name: record["fields"][name][0] for name in names if len(record["fields"].get(name, [])) == 1}
        lon, lat, convention, epoch, timescale = (fields[name]["value_token"] for name in names)
        frame = f"ecliptic ({convention})"
    elif record["type"] == "timing_file":
        names = ("RAJ", "DECJ", "POSEPOCH", "UNITS")
        fields = {name: record["fields"][name][0] for name in names}
        ra, dec, epoch, timescale = (fields[name]["value_token"] for name in names)
        lon, lat = sexagesimal_degrees(ra, 15), sexagesimal_degrees(dec, 1)
        frame = "equatorial (J2000)"
    elif record["fields"]["RAJ"]["units"] == "h:m:s (J2000)":
        fields = {name: record["fields"][name] for name in ("RAJ", "DECJ", "PEPOCH")}
        lon = sexagesimal_degrees(fields["RAJ"]["reported"], 15)
        lat = sexagesimal_degrees(fields["DECJ"]["reported"], 1)
        epoch, timescale = fields["PEPOCH"]["reported"], ""
        frame = "equatorial (J2000)"
    else:
        names = ("RAJ", "DECJ", "POSEPOCH", "UNITS")
        fields = {name: record["fields"][name] for name in names}
        if (fields["RAJ"]["units"], fields["DECJ"]["units"]) != ("hours (J2000)", "deg (J2000)"):
            raise ValueError(f"{row['pulsar']}: unrecognized coordinate units")
        ra, dec, epoch, timescale = (fields[name]["reported"] for name in names)
        lon = str(Decimal(re.sub(r"\(\d+\)$", "", ra)) * 15)
        lat = re.sub(r"\(\d+\)$", "", dec)
        frame = "equatorial (J2000)"
    if not 0 <= Decimal(lon) < 360 or not -90 <= Decimal(lat) <= 90:
        raise ValueError(f"{row['pulsar']}: sky coordinates out of range")
    position = dict(zip(POSITION_COLUMNS, (lon, lat, frame, epoch, timescale)))
    row.update({f"{method}_{key}": value for key, value in position.items()})
    row[f"{method}_distance_method"] = (
        provenance["distance"]["method"] if method == "binary" else provenance["distance_method"]
    )
    row.update(context_columns(entry))
    provenance["sky_position"] = position
    provenance["timing_fields"].update(fields)
    row[f"{method}_provenance_json"] = json.dumps(provenance, sort_keys=True, separators=(",", ":"))


def add_reviewed_orbital_rows(rows, review_raw, entries, decision_manifest):
    sample = json.dumps(build_packet(review_raw), sort_keys=True).encode()
    proposals = json.dumps(build_proposals(sample), sort_keys=True).encode()
    decisions = {"proposals_sha256": sha256(proposals).hexdigest(), "decisions": decision_manifest["decisions"]}
    adopted = bind_inputs(sample, proposals, decisions)
    calculated = calculate_orbital(json.dumps(adopted, sort_keys=True).encode(),
                                  decision_manifest.get("external_distances"))["pulsars"]
    for name, result in calculated.items():
        terms = result["result"]
        fields, errors = native_inputs(result["timing_fields"])
        uncertainty = result["timing_uncertainty"]
        row = rows.setdefault(name, {"pulsar": name})
        row.update(
            binary_acceleration_mm_s_yr=terms["line_of_sight_mm_s_yr"],
            binary_uncertainty_mm_s_yr=uncertainty["standard_uncertainty"],
            binary_uncertainty_method=uncertainty["method"],
            binary_status="approved_reference_fit",
            binary_parallax_mas=fields["PX"], binary_parallax_error_mas=errors["PX"],
            binary_distance_kpc=result["distance"]["value_kpc"],
            binary_period_days=fields["PB"], binary_period_derivative_s_s=terms["observed_pbdot"],
            binary_shklovskii_s_s=terms["shklovskii_pbdot"], binary_gr_s_s=terms["gr_pbdot"],
            binary_pm_ra_mas_yr=fields.get("PMRA"), binary_pm_dec_mas_yr=fields.get("PMDEC"),
            binary_pm_ecliptic_lon_mas_yr=fields.get("PMELONG"), binary_pm_ecliptic_lat_mas_yr=fields.get("PMELAT"),
            binary_pulsar_mass_solar=result["pulsar_mass_solar"], binary_companion_mass_solar=fields["M2"],
            binary_eccentricity=result["eccentricity_first_order"],
        )
        if sensitivity := decision_manifest["fit_sensitivity"].get(name):
            values = [estimate["acceleration_mm_s_yr"] for estimate in sensitivity["estimates"]]
            row.update(binary_fit_sensitivity_min_mm_s_yr=min(values), binary_fit_sensitivity_max_mm_s_yr=max(values))
            result["fit_sensitivity"] = sensitivity
        result["status"] = row["binary_status"]
        add_sky_position(row, "binary", entries[name], result)


def preview_timing_uncertainty(candidate, evaluator):
    fit = candidate["fit"]
    products = [
        product for product in candidate["correlation_products_for_review"]
        if (product.get("packaged_model_comparison") or {}).get("path") == fit["path"]
        and (product.get("packaged_model_comparison") or {}).get("sha256") == fit["sha256"]
        and product["source"] == fit["source"]
    ]
    return timing_uncertainty(candidate["timing_fields"], products, evaluator)


def build_candidate(review_raw, reference_raw, decision_raw=None):
    if sha256(reference_raw).hexdigest() != V3_SHA256:
        raise ValueError("expected the pinned Donlon v3 data.csv")
    root = Path(__file__).parent
    evidence_raw = (root / "j2043-review.json").read_bytes()
    evidence = json.loads(evidence_raw)
    binary = intact_ell1_candidate(evidence, review_raw)
    if any(flag["flag"] == "excluded_from_galactic_acceleration" for flag in binary["acceleration_context"]):
        binary["status"] = "diagnostic_apparent_acceleration"
    pairs = ("PMELONG", "PMELAT")
    binary["timing_uncertainty"] = preview_timing_uncertainty(binary, lambda v: ell1_central_terms(v, pairs))
    terms = binary["result"]
    fields = binary["timing_fields"]
    binary_row = {
        "pulsar": evidence["pulsar"],
        "binary_acceleration_mm_s_yr": terms["line_of_sight_mm_s_yr"],
        "binary_status": binary["status"],
        "binary_uncertainty_mm_s_yr": binary["timing_uncertainty"].get("standard_uncertainty"),
        "binary_uncertainty_method": binary["timing_uncertainty"]["method"],
        "binary_parallax_mas": fields["PX"]["value_token"],
        "binary_parallax_error_mas": fields["PX"]["trailing_tokens"][1],
        "binary_distance_kpc": binary["distance"]["value_kpc"],
        "binary_period_days": fields["PB"]["value_token"],
        "binary_period_derivative_s_s": terms["observed_pbdot"],
        "binary_shklovskii_s_s": terms["shklovskii_pbdot"], "binary_gr_s_s": terms["gr_pbdot"],
        "binary_pm_ecliptic_lon_mas_yr": fields["PMELONG"]["value_token"],
        "binary_pm_ecliptic_lat_mas_yr": fields["PMELAT"]["value_token"],
        "binary_pulsar_mass_solar": binary["pulsar_mass_solar"],
        "binary_companion_mass_solar": fields["M2"]["value_token"],
        "binary_eccentricity": binary["eccentricity_first_order"],
    }

    entries = json.loads(review_raw)["pulsars"]
    source = json.loads((root / "donlon-v3-accelerations.json").read_bytes())["source"]
    spin = next(row for row in csv.DictReader(StringIO(reference_raw.decode())) if row["NAME"] == SPIN_PULSAR)
    period = float(spin["PS"])
    motion = float(spin["PMTOT"]) * pi / (180 * 3600 * 1000 * SECONDS_PER_YEAR)
    shk = period * float(spin["DIST"]) * KPC_METRES * motion**2 / LIGHT_SPEED
    acceleration = CONVERSION / period * (float(spin["PSDOT_OBS"]) - shk - float(spin["MODEL_PSDOT_B"]))
    _, rounding_bounds = rounded_residual(spin, period, "PSDOT_OBS", "PSDOT_SHK", "MODEL_PSDOT_B")
    candidate = spin_fit_candidate(entries[SPIN_PULSAR], SPIN_FIT)
    candidate["timing_uncertainty"] = preview_timing_uncertainty(candidate, lambda v: spin_input_terms(v, pairs))
    terms = candidate["result"]
    if terms["status"] != "central_value_candidate_pending_review":
        raise ValueError(f"{SPIN_PULSAR}: {terms['status']}")
    px = candidate["timing_fields"]["PX"]
    spin_row = {
        "pulsar": SPIN_PULSAR, "spin_acceleration_mm_s_yr": terms["line_of_sight_mm_s_yr"],
        "spin_status": terms["status"],
        "spin_uncertainty_method": f"timing_only_{candidate['timing_uncertainty']['method']}",
        "spin_parallax_mas": px["value_token"], "spin_parallax_error_mas": px["trailing_tokens"][1],
        "spin_distance_kpc": candidate["distance_kpc"], "spin_period_s": candidate["period_s"],
        "spin_period_derivative_s_s": candidate["observed_derivative_s_s"],
        "spin_shklovskii_s_s": terms["shklovskii_s_s"], "spin_intrinsic_model_s_s": terms["intrinsic_model_s_s"],
        "spin_pm_total_mas_yr": candidate["proper_motion_mas_yr"],
        "spin_field_proxy_gauss": terms["field_proxy_gauss"],
        "spin_characteristic_age_proxy_gyr": terms["characteristic_age_proxy_gyr"],
    }
    candidate["published_comparison"] = {
        "source": source, "locator": "data.csv, J1909-3744 row", "reported_fields": spin,
        "using_reported_intrinsic_term_mm_s_yr": acceleration,
        "printed_derivative_rounding_bounds_mm_s_yr": rounding_bounds,
        "equations_9_to_12_using_printed_spin_inputs": spin_terms(
            period, float(spin["PSDOT_OBS"]), float(spin["PMTOT"]), float(spin["DIST"]),
        ),
        "equation_12_using_reported_field_s_s": (
            CALIBRATION["slope_per_gauss"] * float(spin["BSURF"]) + CALIBRATION["intercept_s_s"]
        ),
        "difference_mm_s_yr": terms["line_of_sight_mm_s_yr"] - float(spin["ALOS_PS"]),
        "discrepancy_status": "review_calibration_inputs",
    }
    for row, method, provenance in (
        (binary_row, "binary", binary),
        (spin_row, "spin", candidate),
    ):
        add_sky_position(row, method, entries[row["pulsar"]], provenance)
    rows = {row["pulsar"]: row for row in (binary_row, spin_row)}
    if decision_raw is None:
        decision_raw = (root / "primary-fit-decisions.json").read_bytes()
    add_reviewed_orbital_rows(rows, review_raw, entries, json.loads(decision_raw))
    return sorted(rows.values(), key=lambda row: row["pulsar"]), sha256(evidence_raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("donlon_csv", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--roster", type=Path, required=True, help="discovery roster used to build the primary review")
    args = parser.parse_args()
    try:
        review_raw = args.review.read_bytes()
        roster_raw = args.roster.read_bytes()
        inputs = json.loads(review_raw)["input_sha256"]
        if inputs.get("discovery_roster") != sha256(roster_raw).hexdigest():
            raise ValueError("the discovery roster does not match the primary review")
        supplemental = StringIO(newline="")
        export_dm_distances(roster_raw, supplemental)
        dm_data = supplemental.getvalue().encode()
        reference_raw = args.donlon_csv.read_bytes()
        decision_raw = Path(__file__).with_name("primary-fit-decisions.json").read_bytes()
        rows, evidence_sha = build_candidate(review_raw, reference_raw, decision_raw)
        output = StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        data = output.getvalue().encode()
        dictionary = (json.dumps(build_dictionary(), ensure_ascii=False, indent=2) + "\n").encode()
        methods = {
            name: sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ("release_candidate.py", "release_review.py", "review_binary.py", "spin_candidate.py",
                         "check_j1909_donlon.py", "adopted_orbital.py", "adopted_inputs.py", "sample_review.py",
                         "fit_proposals.py", "fit_decisions.py", "timing_uncertainty.py", "propagation.py",
                         "joint_uncertainty.py", "dm_distances.py", "csv_support.py")
        }
        manifest = json.dumps({
            "version": VERSION, "status": "release_candidate", "science_csv_sha256": sha256(data).hexdigest(),
            "data_dictionary_sha256": sha256(dictionary).hexdigest(),
            "joint_uncertainty": {"draws": "joint-draws.csv", "summary": "joint-uncertainty.json"},
            "dm_distances": {"file": "dm-distances.csv", "sha256": sha256(dm_data).hexdigest(), "model": "YMW16"},
            "methods_sha256": methods,
            "inputs": {**inputs, "primary_review": sha256(review_raw).hexdigest(),
                       "donlon_csv": V3_SHA256, "binary_evidence": evidence_sha,
                       "primary_fit_decisions": sha256(decision_raw).hexdigest()},
            "changelog": [
                "0.1.0-rc.1: Initial intact-fit binary estimate and published-input spin benchmark.",
                "0.1.0-rc.2: Apply the published spin calibration to a pinned timing fit and retain the benchmark for comparison.",
                "0.1.0-rc.3: Add the J1231−1411 published-fit diagnostic with a mass and covariance review flag.",
                "0.1.0-rc.4: Export sky coordinates, frame and reference epoch from each method's source fit.",
                "0.1.0-rc.5: Add source-linked acceleration context, distance methods, and the science data dictionary.",
                "0.1.0-rc.6: Bind the preview to the expanded timing snapshot and retain the three reviewed central-value calculations.",
                "0.1.0-rc.7: Bind the preview to the TRAPUM UHF timing and spider-binary evidence update.",
                "0.1.0-rc.8: Add the J1910−5320 timing solution and field-level Gaia astrometry roles to the review.",
                "0.1.0-rc.9: Record verified journal status and include the J0348+0432 and J0218+4232 external evidence in the timing snapshot.",
                "0.1.0-rc.10: Add eight checksum-verified TRAPUM UHF publisher parameter files.",
                "0.1.0-rc.11: Include approved binary reference fits for J0437−4715 and J1909−3744 with reported within-fit uncertainties and the J1909−3744 fit-sensitivity range.",
                "0.1.0-rc.12: Add aligned binary acceleration and spatial draws with 68% marginal intervals for approved reference fits.",
                "0.1.0-rc.13: Add equal-tailed 95% marginal intervals to the joint uncertainty summary.",
                "0.1.0-rc.14: Adopt the J1231−1411 Table 1 binary acceleration with diagonal timing uncertainty.",
                "0.1.0-rc.15: Package the ATNF YMW16 supplemental distance CSV.",
                "0.1.0-rc.16: Adopt the J1231−1411 helium white dwarf distance constraint and publish joint draws.",
                "0.1.0-rc.17: Add J2043−1711 binary timing uncertainty and joint diagnostics for the remaining preview estimates.",
                "0.1.0-rc.18: Retain J2043+1711 as an apparent acceleration diagnostic and exclude it from the default Galactic sample.",
                "0.1.0-rc.19: Bind the preview to the FAST cluster timing batch and the MeerTime Thousand Pulsar Array archive.",
                "0.1.0-rc.20: Index Terzan 5 and M62 timing tables with source-linked spider classifications.",
            ],
        }, indent=2, sort_keys=True) + "\n"
        if args.output.exists():
            raise FileExistsError(f"choose a new release directory: {args.output}")
        joint_draws, joint_report = export_joint_uncertainty(manifest.encode(), data, 10000, 0)
        with TemporaryDirectory(dir=args.output.parent, prefix=".pad-release-") as temp:
            stage = Path(temp) / "release"
            stage.mkdir()
            (stage / "science.csv").write_bytes(data)
            (stage / "dm-distances.csv").write_bytes(dm_data)
            (stage / "release.json").write_text(manifest)
            (stage / "data-dictionary.json").write_bytes(dictionary)
            (stage / "joint-draws.csv").write_bytes(joint_draws)
            (stage / "joint-uncertainty.json").write_text(json.dumps(joint_report, indent=2, sort_keys=True) + "\n")
            stage.rename(args.output)
    except (OSError, ValueError, KeyError, StopIteration) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
