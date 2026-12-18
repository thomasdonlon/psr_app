"""Verify candidate release provenance and report remaining primary review work."""
from catalog.csv_support import dict_reader


import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from math import isfinite
from pathlib import Path

from catalog.joint_uncertainty import verify_companion
from database.timing_inventory import write_inventory


def fit_matches(fit, record):
    if "path" in fit:
        return all(fit[key] == record.get(key) for key in ("path", "sha256", "source"))
    return all(fit[key] == record.get(key) for key in (
        "publication", "artifact_url", "table", "column", "transcription_sha256",
    ))


def review_release(directory, review_raw):
    manifest_raw = (directory / "release.json").read_bytes()
    manifest = json.loads(manifest_raw)
    dataset = (directory / "science.csv").read_bytes()
    for raw, expected, label in (
        (dataset, manifest["science_csv_sha256"], "science CSV"),
        (review_raw, manifest["inputs"]["primary_review"], "primary review"),
    ):
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f"{label} checksum mismatch")
    if joint := manifest.get("joint_uncertainty"):
        verify_companion(manifest_raw, dataset, (directory / joint["draws"]).read_bytes(),
                         (directory / joint["summary"]).read_bytes())
    if dm := manifest.get("dm_distances"):
        if sha256((directory / dm["file"]).read_bytes()).hexdigest() != dm["sha256"]:
            raise ValueError("supplemental DM distance checksum mismatch")
    review = json.loads(review_raw)
    reader = dict_reader(StringIO(dataset.decode()))
    if expected := manifest.get("data_dictionary_sha256"):
        dictionary_raw = (directory / "data-dictionary.json").read_bytes()
        if sha256(dictionary_raw).hexdigest() != expected:
            raise ValueError("science data dictionary checksum mismatch")
        dictionary = json.loads(dictionary_raw)
        if dictionary["release_version"] != manifest["version"] or [
            column["name"] for column in dictionary["columns"]
        ] != reader.fieldnames:
            raise ValueError("science data dictionary differs from the release schema")
    for name, checksum in review["input_sha256"].items():
        if manifest["inputs"].get(name) != checksum:
            raise ValueError(f"release input checksum differs for {name}")

    rows = {}
    for row in reader:
        pulsar = row["pulsar"]
        if pulsar in rows:
            raise ValueError(f"duplicate science CSV entry for {pulsar}")
        entry = review["pulsars"][pulsar]
        if "acceleration_context_json" in row and json.loads(row["acceleration_context_json"]) != entry["acceleration_context"]:
            raise ValueError(f"{pulsar}: acceleration context differs from its source")
        if "galactic_sample_excluded" in row:
            excluded = any(flag["flag"] == "excluded_from_galactic_acceleration"
                           for flag in entry["acceleration_context"])
            if row["galactic_sample_excluded"] != str(excluded).lower():
                raise ValueError(f"{pulsar}: Galactic sample membership differs from its source")
        methods = {}
        for method in ("binary", "spin"):
            estimate = row[f"{method}_acceleration_mm_s_yr"]
            if estimate == "":
                continue
            provenance = json.loads(row[f"{method}_provenance_json"])
            result = provenance["result"]
            value = float(estimate)
            if not isfinite(value) or value != result["line_of_sight_mm_s_yr"]:
                raise ValueError(f"{pulsar} {method}: acceleration differs from its provenance")
            matches = [record for record in entry["timing_candidates"] if fit_matches(provenance["fit"], record)]
            if len(matches) != 1:
                raise ValueError(f"{pulsar} {method}: expected one input fit")
            source = matches[0]
            for name, field in provenance["timing_fields"].items():
                original = source["fields"].get(name)
                if field != original and not (isinstance(original, list) and field in original):
                    raise ValueError(f"{pulsar} {method}: field {name} differs from its source")
            for name, value in provenance.get("sky_position", {}).items():
                if row.get(f"{method}_{name}") != value:
                    raise ValueError(f"{pulsar} {method}: {name} differs from its provenance")
            status = row.get(f"{method}_status") or provenance.get("status") or result["status"]
            needs_review = []
            if status == "approved_reference_fit":
                uncertainty = provenance["timing_uncertainty"]
                if (float(row[f"{method}_uncertainty_mm_s_yr"]) != uncertainty["standard_uncertainty"]
                        or row[f"{method}_uncertainty_method"] != uncertainty["method"]):
                    raise ValueError(f"{pulsar} {method}: uncertainty differs from its provenance")
                sensitivity = provenance.get("fit_sensitivity")
                if sensitivity:
                    estimates = sensitivity["estimates"]
                    if any(sum(fit_matches(estimate["fit"], record) for record in entry["timing_candidates"]) != 1
                           for estimate in estimates):
                        raise ValueError(f"{pulsar} {method}: sensitivity comparison source is missing or ambiguous")
                    values = [estimate["acceleration_mm_s_yr"] for estimate in estimates]
                    if (float(row[f"{method}_fit_sensitivity_min_mm_s_yr"]) != min(values)
                            or float(row[f"{method}_fit_sensitivity_max_mm_s_yr"]) != max(values)):
                        raise ValueError(f"{pulsar} {method}: fit-sensitivity range differs from its provenance")
            else:
                needs_review.extend(("fit_adoption", "astrometry_and_covariance"))
            if not row[f"{method}_uncertainty_mm_s_yr"]:
                needs_review.append("acceleration_uncertainty")
            if status == "diagnostic_mass_and_covariance_pending_review":
                needs_review.append("mass_and_inclination_inputs")
            comparison = provenance.get("published_comparison", {})
            if comparison.get("discrepancy_status"):
                needs_review.append("published_comparison")
            methods[method] = {
                "status": status, "fit": provenance["fit"],
                "timing_fields_verified": sorted(provenance["timing_fields"]),
                "position_fields_in_fit": sorted(
                    name for name in ("RAJ", "DECJ", "ELONG", "ELAT", "POSEPOCH")
                    if source["fields"].get(name)
                ),
                "position_fields_in_acceleration_provenance": sorted(
                    name for name in ("RAJ", "DECJ", "ELONG", "ELAT", "POSEPOCH")
                    if name in provenance["timing_fields"]
                ),
                "review_items": needs_review,
            }
        if not methods:
            raise ValueError(f"{pulsar}: missing both acceleration methods")
        rows[pulsar] = methods
    if not rows:
        raise ValueError("science CSV contains no acceleration rows")
    return {
        "release_version": manifest["version"],
        "science_csv_sha256": manifest["science_csv_sha256"],
        "primary_review_sha256": manifest["inputs"]["primary_review"],
        "status": "provenance_verified_pending_science_review",
        "pulsars": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("primary_review", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        write_inventory(args.output, review_release(args.release, args.primary_review.read_bytes()))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
