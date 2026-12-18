"""Evaluate apparent orbital accelerations using source-linked cluster astrometry."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from catalog.gr_screen import ASSUMED_MASSES, THRESHOLD
from catalog.review_binary import CONVERSION, KPC_METRES, LIGHT_SPEED, SECONDS_PER_DAY, SECONDS_PER_YEAR, gr_orbital_derivative
from catalog.timing_uncertainty import native_inputs
from database.timing_inventory import write_inventory

MOTION = ("PMRA", "PMDEC")
SHK_SCALE = KPC_METRES * (np.pi / (180 * 3600 * 1000 * SECONDS_PER_YEAR))**2 / LIGHT_SPEED


def evaluate(record, shared, astrometry, context, rng):
    fields = record["fields"]
    if "PX" in fields:
        raise ValueError("review individual parallax before substituting cluster distance")
    keys = ("PB", "PBDOT")
    if [fields[key]["units"] for key in keys] != ["day", "s/s"]:
        raise ValueError("unexpected orbital units")
    inputs, errors = native_inputs({key: fields[key] for key in keys})
    centers = dict(zip(MOTION, astrometry["proper_motion"]["mean"]))
    motion = dict(zip(MOTION, shared[:, 1:].T))
    adopted = {}
    for key in MOTION:
        field = fields.get(key)
        if field is None or field.get("role") == "fixed_to_cluster_proper_motion":
            if field and not np.isclose(float(field["reported"]), centers[key]):
                raise ValueError(f"fixed {key} differs from the verified cluster input")
            adopted[key] = "host_cluster_systemic_motion"
        else:
            if field.get("role") or field["units"] != "mas/yr":
                raise ValueError(f"review measurement role or units for {key}")
            measured, sigma = native_inputs({key: field})
            centers[key] = measured[key]
            motion[key] = rng.normal(measured[key], sigma[key], len(shared))
            adopted[key] = "individual_timing_measurement"
    period_s = inputs["PB"] * SECONDS_PER_DAY
    distance = astrometry["distance"]["mean"]
    shk = CONVERSION * SHK_SCALE * distance * sum(value**2 for value in centers.values())
    apparent = CONVERSION * inputs["PBDOT"] / period_s - shk
    pb = rng.normal(inputs["PB"], errors["PB"], len(shared)) * SECONDS_PER_DAY
    pbdot = rng.normal(inputs["PBDOT"], errors["PBDOT"], len(shared))
    draws = CONVERSION * (pbdot / pb - SHK_SCALE * shared[:, 0] * sum(motion[key]**2 for key in MOTION))
    if period_s <= 0 or (pb <= 0).any() or not np.isfinite(draws).all():
        raise ValueError("nonphysical timing draws")
    sigma = float(np.std(draws, ddof=1))
    flags = {flag["flag"] for flag in context}
    status = "component_masses_or_gr_screen_require_review"
    gr = None
    try:
        eccentricity_fields = ("ECC",) if "ECC" in fields else ("EPS1", "EPS2")
        eccentricity_inputs = {key: fields[key] for key in eccentricity_fields}
        if any(field.get("role") == "requires_source_review" for field in eccentricity_inputs.values()):
            raise ValueError("orbital shape marked for source review")
        shape, shape_error = native_inputs(eccentricity_inputs)
        eccentricity = float(np.linalg.norm(list(shape.values())))
        if not 0 <= eccentricity < 1:
            raise ValueError("nonphysical eccentricity")
        mass = ASSUMED_MASSES["unclassified"]
        correction = -CONVERSION * gr_orbital_derivative(period_s, eccentricity, mass, mass) / period_s
        trial = apparent + correction
        fraction = correction / abs(trial) if trial else None
        shape_draws = rng.normal(list(shape.values()), list(shape_error.values()), (len(shared), len(shape)))
        eccentricity_draws = np.linalg.norm(shape_draws, axis=1)
        if (eccentricity_draws >= 1).any():
            raise ValueError("nonphysical eccentricity draws")
        trial_draws = draws - CONVERSION * np.array([
            gr_orbital_derivative(period, ecc, mass, mass)
            for period, ecc in zip(pb, eccentricity_draws, strict=True)
        ]) / pb
        trial_sigma = float(np.std(trial_draws, ddof=1))
        gr = {"trial_component_masses_solar": [mass, mass], "trial_effect_mm_s_yr": correction,
              "fraction_of_trial_corrected_acceleration": fraction,
              "trial_corrected_acceleration_mm_s_yr": trial,
              "trial_corrected_standard_uncertainty_mm_s_yr": trial_sigma}
        if fraction is not None and fraction < THRESHOLD and abs(trial) > trial_sigma:
            status = "provisional_gr_omission_passes"
    except (ValueError, KeyError):
        status = "orbital_shape_or_gr_inputs_require_review"
    if flags & {"black_widow", "redback", "orbital_variability"}:
        status = "orbital_stability_requires_review"
    if status == "provisional_gr_omission_passes":
        gr["omitted_gr_systematic_mm_s_yr"] = gr["trial_effect_mm_s_yr"]
    return {
        "status": status, "timing_publication": record["publication"], "timing_table": record["table"],
        "timing_column": record["column"], "timing_transcription_sha256": record["transcription_sha256"],
        "source_fields": {key: fields[key] for key in ("PB", "PBDOT", *MOTION, "ECC", "EPS1", "EPS2") if key in fields},
        "proper_motion_sources": adopted, "distance_kpc": distance,
        "apparent_before_gr_mm_s_yr": apparent, "standard_uncertainty_before_gr_mm_s_yr": sigma,
        "interval_95_before_gr_mm_s_yr": np.quantile(draws, [0.025, 0.975]).tolist(),
        "gr_screen": gr,
    }, draws


def build(review, astrometry, count=10000, seed=0):
    rng = np.random.default_rng(seed)
    output = {}
    for cluster, measurement in sorted(astrometry.items()):
        center = [measurement["distance"]["mean"], *measurement["proper_motion"]["mean"]]
        errors = [measurement["distance"]["sigma"], *measurement["proper_motion"]["sigma"]]
        shared = rng.normal(center, errors, (count, 3))
        if (shared[:, 0] <= 0).any():
            raise ValueError(f"{cluster}: nonpositive cluster distance draws")
        rows, draws = {}, {}
        for name, entry in sorted(review["pulsars"].items()):
            if (entry.get("cluster") or {}).get("id") != cluster:
                continue
            for record in entry["timing_candidates"]:
                if (record["type"] == "publication_table" and record["publication"] == measurement["timing_publication"]
                        and "PBDOT" in record["fields"]):
                    if name in rows:
                        raise ValueError(f"{name}: multiple source columns require explicit selection")
                    try:
                        rows[name], draws[name] = evaluate(record, shared, measurement, entry["acceleration_context"], rng)
                    except (ValueError, KeyError) as error:
                        rows[name] = {"status": "requires_input_review", "reason": str(error)}
        covariance = np.atleast_2d(np.cov(list(draws.values()))).tolist() if draws else []
        output[cluster] = {"astrometry": measurement, "estimates": rows,
                           "covariance_order": list(draws), "covariance_before_gr_mm_s_yr_squared": covariance}
    return {"status": "review_only_cluster_orbital_pilot", "draws": count, "seed": seed,
            "numpy_version": np.__version__, "clusters": output,
            "uncertainty_method": "diagonal reported marginals with cluster astrometry shared across members"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary_review", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.primary_review.resolve() == args.output.resolve():
            raise ValueError("output must be separate from the primary review")
        review_raw = args.primary_review.read_bytes()
        astrometry_raw = Path(__file__).with_name("cluster-astrometry.json").read_bytes()
        report = build(json.loads(review_raw), json.loads(astrometry_raw))
        write_inventory(args.output, {**report, "review_sha256": sha256(review_raw).hexdigest(),
                                      "astrometry_sha256": sha256(astrometry_raw).hexdigest()})
    except (ValueError, KeyError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
