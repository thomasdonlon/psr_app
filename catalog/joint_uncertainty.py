"""Export aligned location and acceleration draws for approved PAD binary fits."""
from catalog.csv_support import dict_reader


import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from math import isfinite
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import numpy as np

from catalog.adopted_orbital import external_distance_inputs, external_distance_terms
from catalog.review_binary import ell1_central_terms
from catalog.spin_candidate import spin_input_terms
from catalog.timing_uncertainty import embedded_inputs, native_inputs
from database.timing_inventory import formal_uncertainty, write_inventory

MIN_PARALLAX_SNR = 10
QUANTILES = (0.16, 0.5, 0.84)
QUANTILES_95 = (0.025, 0.5, 0.975)
OUTPUTS = ("parallax_mas", "distance_kpc", "sky_lon_deg", "sky_lat_deg",
           "x_kpc", "y_kpc", "z_kpc", "acceleration_mm_s_yr")


def angle_errors(fields):
    """Return marginal sky angle errors in degrees."""
    if "ELONG" in fields and "ELAT" in fields:
        errors = [formal_uncertainty(fields[label]) for label in ("ELONG", "ELAT")]
        if all(error is not None and isfinite(float(error)) and error > 0 for error in errors):
            return list(map(float, errors))
        return None
    errors = []
    for label, units, scale in (("RAJ", "h:m:s (J2000)", 15), ("DECJ", "d:m:s (J2000)", 1)):
        field = fields.get(label, {})
        if "value_token" in field and ":" in field["value_token"]:
            error = formal_uncertainty(field)
        elif field.get("units") in {units, "hours (J2000)" if label == "RAJ" else "deg (J2000)"}:
            seconds = ":" in field["reported"]
            match = re.fullmatch(r"[+-]?\d+(?:\.(\d+))?\((\d+)\)", field["reported"].split(":")[-1])
            error = int(match[2]) * 10.0**-len(match[1] or "") if match else None
            if not seconds:
                scale *= 3600
        else:
            error = None
        if error is None or not isfinite(float(error)) or error <= 0:
            return None
        errors.append(float(error) * scale / 3600)
    return errors


def timing_model(provenance):
    all_fields = provenance["timing_fields"]
    timing = provenance["timing_uncertainty"]
    fields = {key: all_fields[key] for key in timing["input_standard_deviations"] if key != "distance_kpc"}
    if "BINARY" in all_fields:
        fields["BINARY"] = all_fields["BINARY"]
    if timing["method"] == "diagonal_only":
        if provenance.get("external_distance"):
            fields["PX"] = all_fields["PX"]
        values, errors = native_inputs(fields)
        if distance := provenance.get("external_distance"):
            values, errors = external_distance_inputs(values, errors, distance)
        correlation = np.eye(len(errors))
    elif timing["method"] == "full_covariance":
        product, = [p for p in provenance["correlation_products_for_review"]
                    if p["matrix_sha256"] == timing["matrix_sha256"]
                    and p["matrix_path"] == timing["matrix_path"]
                    and p["embedded_model_sha256"] == timing["embedded_model_sha256"]]
        _, values, errors, correlation = embedded_inputs(product, fields)
    else:
        raise ValueError("unsupported timing uncertainty method")
    return values, errors, np.asarray(correlation)


def sample_binary(provenance, count, rng, method="binary"):
    values, errors, correlation = timing_model(provenance)
    external = provenance.get("external_distance")
    if not all(isfinite(sigma) and sigma > 0 for sigma in errors.values()):
        raise ValueError("invalid timing or distance errors")
    if not external and values["PX"] / errors["PX"] < MIN_PARALLAX_SNR:
        raise ValueError("outside the high-precision reciprocal-parallax domain")
    labels = tuple(errors)
    samples = rng.multivariate_normal(np.zeros(len(labels)), correlation, size=count * (2 if external else 1),
                                      check_valid="raise")
    for i, name in enumerate(labels):
        samples[:, i] = values[name] + errors[name] * samples[:, i]
    pairs = ("PMRA", "PMDEC") if "PMRA" in values else ("PMELONG", "PMELAT")
    results = []
    rejected = 0
    for draw in samples:
        inputs = dict(zip(labels, draw))
        try:
            if method == "spin":
                result = spin_input_terms(inputs, pairs)
                if "line_of_sight_mm_s_yr" not in result["result"]:
                    raise ValueError(f"spin realization outside the calibration domain: {result['result']['status']}")
            elif external:
                result = external_distance_terms(inputs, pairs)
            else:
                result = ell1_central_terms(inputs, pairs)
        except ValueError:
            if not external:
                raise
            rejected += 1
            continue
        results.append(result)
        if len(results) == count:
            break
    if len(results) != count:
        raise ValueError("insufficient physical timing and distance draws")
    distance = np.array([result["distance_kpc"] if method == "spin" else result["distance"]["value_kpc"]
                         for result in results])
    acceleration = np.array([result["result"]["line_of_sight_mm_s_yr"] for result in results])
    position = provenance["sky_position"]
    sky = np.broadcast_to(
        [float(position["sky_lon_deg"]), float(position["sky_lat_deg"])], (count, 2)
    ).copy()
    uncertainty_method = provenance["timing_uncertainty"]["method"]
    angular_sigma = angle_errors(provenance["timing_fields"]) if uncertainty_method == "diagonal_only" else None
    if angular_sigma:
        sky += rng.normal(0, angular_sigma, size=sky.shape)
    if np.any(np.abs(sky[:, 1]) > 90) or np.any((sky[:, 0] < 0) | (sky[:, 0] >= 360)):
        raise ValueError("angular realizations cross a coordinate boundary")
    lon, lat = np.deg2rad(sky).T
    xyz = distance[:, None] * np.column_stack((np.cos(lat) * np.cos(lon),
                                              np.cos(lat) * np.sin(lon), np.sin(lat)))
    draws = np.column_stack((1 / distance, distance, sky, xyz, acceleration))
    if not np.isfinite(draws).all():
        raise ValueError("nonfinite derived realizations")
    return draws, {
        "fit": provenance["fit"],
        "timing_uncertainty_method": uncertainty_method,
        "timing_uncertainty_source": provenance["timing_uncertainty"]["source"],
        "angular_uncertainty_method": "diagonal_only" if angular_sigma else "fixed_at_reference_coordinates",
        "angular_sigma_deg": angular_sigma,
        "sampled_inputs": labels,
        "distance_method": provenance["distance_method"] if method == "spin" else provenance["distance"]["method"],
        "calibration_uncertainty": "fixed_published_calibration_timing_only" if method == "spin" else None,
        "external_distance": external,
        "nonphysical_proposals_rejected": rejected,
        "reference_position": position,
        "intervals": dict(zip(OUTPUTS, np.quantile(draws, QUANTILES, axis=0).T.tolist())),
        "intervals_95": dict(zip(OUTPUTS, np.quantile(draws, QUANTILES_95, axis=0).T.tolist())),
        "distance_acceleration_correlation": float(np.corrcoef(distance, acceleration)[0, 1]),
    }


def export(release_raw, science_raw, count, seed):
    release = json.loads(release_raw)
    if sha256(science_raw).hexdigest() != release["science_csv_sha256"]:
        raise ValueError("science CSV checksum mismatch")
    if count < 1000 or seed < 0:
        raise ValueError("at least 1000 draws and a nonnegative seed are required")
    version = release["version"]
    report = {"release_version": version, "science_csv_sha256": release["science_csv_sha256"],
              "release_manifest_sha256": sha256(release_raw).hexdigest(),
              "generator_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
              "numpy_version": np.__version__, "seed": seed, "draws_per_estimate": count,
              "minimum_parallax_signal_to_noise": MIN_PARALLAX_SNR, "interval_quantiles": QUANTILES,
              "interval_quantiles_95": QUANTILES_95,
              "model": "Local Gaussian timing errors with reciprocal positive timing parallax or an approved external distance model. The parallax column is the reciprocal of each adopted distance. Cartesian position uses native sky axes relative to the Solar System barycentre.",
              "estimates": {}}
    buffer = StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(("release_version", "pulsar", "method", "draw", *OUTPUTS))
    for row in dict_reader(StringIO(science_raw.decode())):
        name = row["pulsar"]
        methods = {}
        for method in ("binary", "spin"):
            if not row[f"{method}_acceleration_mm_s_yr"]:
                continue
            methods[method] = {"status": "pending_model_or_input_review"}
            provenance = json.loads(row[f"{method}_provenance_json"])
            if (provenance.get("timing_uncertainty") or {}).get("method") not in {"diagonal_only", "full_covariance"}:
                continue
            key = int.from_bytes(sha256(f"{seed}:{method}:{name}".encode()).digest(), "big")
            try:
                draws, metadata = sample_binary(provenance, count, np.random.default_rng(key), method)
            except ValueError as error:
                methods[method]["reason"] = str(error)
            else:
                writer.writerows((version, name, method, index, *draw)
                                 for index, draw in enumerate(draws))
                status = "available" if method == "binary" and row["binary_status"] == "approved_reference_fit" else "diagnostic"
                methods[method] = {"status": status,
                                   "galactic_sample_excluded": row.get("galactic_sample_excluded") == "true",
                                   **metadata}
        report["estimates"][name] = methods
    data = buffer.getvalue().encode()
    return data, {**report, "draws_csv_sha256": sha256(data).hexdigest()}


def verify_companion(release_raw, science_raw, draws, report_raw):
    release = json.loads(release_raw)
    report = json.loads(report_raw)
    if (report["release_version"] != release["version"]
            or report["release_manifest_sha256"] != sha256(release_raw).hexdigest()
            or report["science_csv_sha256"] != sha256(science_raw).hexdigest()
            or report["draws_csv_sha256"] != sha256(draws).hexdigest()):
        raise ValueError("joint uncertainty product does not match the PAD release")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--draws", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    try:
        release_raw = (args.release / "release.json").read_bytes()
        science_raw = (args.release / "science.csv").read_bytes()
        data, report = export(release_raw, science_raw, args.draws, args.seed)
        if args.output.exists():
            raise FileExistsError(f"choose a new output directory: {args.output}")
        with TemporaryDirectory(dir=args.output.parent, prefix=".pad-joint-") as temp:
            stage = Path(temp) / "joint"
            stage.mkdir()
            (stage / "draws.csv").write_bytes(data)
            write_inventory(stage / "joint-uncertainty.json", report)
            stage.rename(args.output)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
