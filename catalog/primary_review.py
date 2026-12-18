"""Prepare a source-linked input review for PAD's first primary catalog."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from pathlib import Path
import re

from database.timing_inventory import (
    formal_uncertainty, inspect_parameters, model_parameters, normalize_name, resolve_lineage, solution_key, write_inventory,
)

FIELDS = (
    "F0", "F1", "P0", "P1", "PB", "PBDOT", "FB0", "FB1", "BINARY", "ECC",
    "EPS1", "EPS2", "A1", "SINI", "KIN", "M1", "M2", "MTOT", "H3", "H4", "STIG", "VARSIGMA",
    "MASS_FUNCTION", "SHAPIRO_RANGE", "OMDOT", "GAMMA", "XPBDOT",
    "PX", "DIST", "DIST_DM", "DIST_DM_NE2001", "DIST_DM_YMW16", "DIST_PBDOT", "DIST_PX_PBDOT_EDSD",
    "RAJ", "DECJ", "ELONG", "ELAT", "ECL", "PMRA", "PMDEC", "PMELONG", "PMELAT",
    "TASC", "PEPOCH", "POSEPOCH", "EPHEM", "UNITS", "CLK", "CLOCK", "START", "FINISH",
)

ORBITAL_PAIRS = (("PB", "PBDOT"), ("FB0", "FB1"))
PROPER_MOTION_PAIRS = (("PMRA", "PMDEC"), ("PMELONG", "PMELAT"))
MASS_FIELDS = (
    "M1", "M2", "MTOT", "MASS_FUNCTION", "A1", "SINI", "KIN", "SHAPIRO_RANGE",
    "H3", "H4", "STIG", "VARSIGMA", "OMDOT", "GAMMA",
)
TABLE_ERROR = re.compile(r"[+-]?\d+(?:\.\d*)?\s*\((?:\d+|\+\d+(?:\.\d+)?,-\d+(?:\.\d+)?)\)(?:[eEdD][+-]?\d+)?")


def parallax_value(token):
    central = re.sub(r"\([^()]*\)", "", token).split("±", 1)[0].strip()
    try:
        value = Decimal(central.replace("−", "-").upper().replace("D", "E"))
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def nonpositive_parallax(tokens):
    return any(value is not None and value <= 0 for value in map(parallax_value, tokens))


def input_groups(present):
    """Report field presence without interpreting errors, fit flags or suitability."""
    return {
        "spin_period_and_derivative": {"F0", "F1"} <= present or {"P0", "P1"} <= present,
        "orbital_period_and_derivative": {"PB", "PBDOT"} <= present or {"FB0", "FB1"} <= present,
        "proper_motion_pair": {"PMRA", "PMDEC"} <= present or {"PMELONG", "PMELAT"} <= present,
        "parallax_or_distance": bool({"PX", "DIST"} & present),
        "eccentricity_or_laplace_pair": "ECC" in present or {"EPS1", "EPS2"} <= present,
        "two_explicit_mass_constraints": "M2" in present and bool({"M1", "MTOT"} & present),
    }


def file_candidate(record, lineage):
    requested = model_parameters(record, FIELDS)
    fields = {name: hits for name, hits in inspect_parameters(record, requested).items() if hits}
    for hits in fields.values():
        for hit in hits:
            key = (*solution_key(record), hit["line"])
            if key in lineage:
                hit["lineage"] = lineage[key]
    return {
        "type": "timing_file",
        "path": record["path"], "sha256": record["sha256"], "source": record["source"],
        "input_groups": input_groups(fields.keys()),
        "nonpositive_parallax": nonpositive_parallax(hit["value_token"] for hit in fields.get("PX", [])),
        "fields": fields,
    }


def table_candidate(record):
    fields = record["fields"]
    present = {name for name, field in fields.items() if field["reported"] is not None}
    return {
        "type": "publication_table", **record, "input_groups": input_groups(present),
        "nonpositive_parallax": "PX" in present and nonpositive_parallax([fields["PX"]["reported"]]),
    }


def binary_input_review(candidate):
    """Locate review evidence within one record and preserve published error tokens."""
    fields = candidate["fields"]
    is_table = candidate["type"] == "publication_table"
    if is_table:
        present = {name for name, field in fields.items() if field["reported"] is not None}
    else:
        present = fields.keys()

    orbital_pairs = [pair for pair in ORBITAL_PAIRS if set(pair) <= present]
    motion_pairs = [pair for pair in PROPER_MOTION_PAIRS if set(pair) <= present]
    distance = [name for name in ("PX", "DIST") if name in present]
    masses = [name for name in MASS_FIELDS if name in present]
    relevant = set(distance + masses)
    for pair in orbital_pairs + motion_pairs:
        relevant.update(pair)
    errors = {}
    for name in sorted(relevant):
        if is_table:
            has_error = TABLE_ERROR.fullmatch(fields[name]["reported"])
            label = "published_parenthetical_token"
        else:
            hits = fields[name]
            has_error = len(hits) == 1 and formal_uncertainty(hits[0]) is not None
            label = "single_positive_formal_error_token"
        errors[name] = label if has_error else "requires_source_review"
    derivatives = {}
    unflagged_zero_derivatives = []
    for _, name in orbital_pairs:
        if is_table:
            status = {
                "derived": "published_derived_value",
                "upper_limit": "published_upper_limit",
                "separate_fit": "published_separate_fit",
            }.get(fields[name].get("role"), "published_value_requires_context")
        else:
            hits = fields[name]
            if len(hits) != 1:
                status = "multiple_parameter_lines"
            else:
                suffix = hits[0]["trailing_tokens"]
                flags = {"0": "explicitly_fixed", "1": "explicitly_fit"}
                status = flags.get(suffix[0], "no_explicit_fit_flag") if suffix else "no_explicit_fit_flag"
                if status == "no_explicit_fit_flag":
                    try:
                        value = Decimal(hits[0]["value_token"].upper().replace("D", "E"))
                    except InvalidOperation:
                        value = None
                    if value is not None and value.is_zero():
                        unflagged_zero_derivatives.append(name)
        derivatives[name] = status
    return {
        "orbital_pairs": orbital_pairs,
        "orbital_derivative_fit_evidence": derivatives,
        "unflagged_zero_derivatives": unflagged_zero_derivatives,
        "higher_orbital_frequency_terms": sorted(
            name for name in present if re.fullmatch(r"FB(?:[2-9]|[1-9]\d+)", name)
        ),
        "proper_motion_pairs": motion_pairs,
        "parallax_field": "PX" if "PX" in present else None,
        "reported_astrometry_roles": {
            name: fields[name]["role"]
            for name in ("PX", "PMRA", "PMDEC", "PMELONG", "PMELAT")
            if is_table and name in present and fields[name].get("role")
        },
        "reported_distance_field": "DIST" if "DIST" in present else None,
        "parallax_or_distance_fields": distance,
        "orbital_decay_distance_fields": [name for name in ("DIST_PBDOT", "DIST_PX_PBDOT_EDSD") if name in present],
        "mass_related_fields": masses,
        "uncertainty_tokens": errors,
    }


def build_review(timing_raw, reference_raw, lineage_raw=None, correlations_raw=None,
                 shared_orbits_raw=None, roster_raw=None, context_raw=None):
    timing = json.loads(timing_raw)
    reference = json.loads(reference_raw)
    roster = json.loads(roster_raw)["pulsars"] if roster_raw else {}
    aliases = timing["aliases"]

    def canonical(name):
        name = normalize_name(name)
        return aliases.get(name, name)

    context = defaultdict(list)
    if context_raw:
        for group in json.loads(context_raw)["evidence_groups"]:
            evidence = {key: value for key, value in group.items() if key != "pulsars"}
            for pulsar in group["pulsars"]:
                name = canonical(pulsar)
                if evidence not in context[name]:
                    context[name].append(evidence)

    lineage = resolve_lineage(timing, timing, json.loads(lineage_raw)) if lineage_raw else {}
    reference_rows = defaultdict(dict)
    for method in ("binary", "spin"):
        for row in reference[method]:
            name = canonical(row["pulsar"])
            if method in reference_rows[name]:
                raise ValueError(f"multiple {method} reference rows for {name}")
            reference_rows[name][method] = row

    candidates = defaultdict(list)
    for record in timing["solutions"]:
        candidates[record["pulsar"]].append(file_candidate(record, lineage))
    for record in timing.get("table_solutions", []):
        candidates[record["pulsar"]].append(table_candidate(record))

    shared_orbits = {}
    for system in json.loads(shared_orbits_raw)["systems"] if shared_orbits_raw else []:
        members = [canonical(member) for member in system["members"]]
        owner = canonical(system["orbital_timing_pulsar"])
        if len(set(members)) != len(members) or len(members) < 2 or owner not in members:
            raise ValueError(f"invalid members for shared orbit {system['system']}")
        for member in members:
            if member in shared_orbits:
                raise ValueError(f"multiple shared binary orbits for {member}")
            shared_orbits[member] = {**system, "members": members, "orbital_timing_pulsar": owner}

    matrices = defaultdict(list)
    if correlations_raw:
        for record in json.loads(correlations_raw)["correlations"]:
            name = canonical(record["pulsar"])
            if name in reference_rows or name in candidates:
                model = record["embedded_model"]
                matrices[name].append({
                    "matrix_path": record["matrix_path"], "matrix_sha256": record["matrix_sha256"],
                    "matrix_parameters": record.get("matrix_parameters"),
                    "matrix_diagnostics": record.get("matrix_diagnostics"),
                    "tracked_coefficients": record.get("tracked_coefficients"),
                    "source": model["source"], "embedded_model_sha256": model["sha256"],
                    "embedded_fields": {key: hits for key, hits in inspect_parameters(model, FIELDS).items() if hits},
                    "packaged_model_comparison": record.get("packaged_model_comparison"),
                })

    review = {}
    coverage = Counter()
    for name in sorted(reference_rows.keys() | candidates.keys()):
        methods = reference_rows.get(name, {})
        records = candidates[name]
        coverage["pulsars"] += 1
        coverage["with_timing_records"] += bool(records)
        coverage["with_correlation_products"] += bool(matrices[name])
        has_orbital_pair = any(row["input_groups"]["orbital_period_and_derivative"] for row in records)
        has_spin_pair = any(row["input_groups"]["spin_period_and_derivative"] for row in records)
        if not methods:
            coverage["outside_reference_pulsars"] += 1
            coverage["outside_reference_with_orbital_pair"] += has_orbital_pair
            coverage["outside_reference_with_spin_pair"] += has_spin_pair
        coverage["outside_binary_reference_with_orbital_pair"] += "binary" not in methods and has_orbital_pair
        coverage["outside_spin_reference_with_spin_pair"] += "spin" not in methods and has_spin_pair
        review_binary = "binary" in methods or has_orbital_pair or name in shared_orbits
        if review_binary:
            coverage["binary_reference_pulsars"] += "binary" in methods
            coverage["binary_reference_with_orbital_pair"] += "binary" in methods and has_orbital_pair
            coverage["binary_with_orbital_pair"] += has_orbital_pair
            system = shared_orbits.get(name)
            if has_orbital_pair:
                orbital_status = "same_record_pair"
            elif system and any(
                row["input_groups"]["orbital_period_and_derivative"]
                for row in candidates[system["orbital_timing_pulsar"]]
            ):
                orbital_status = "shared_orbit_pair"
            else:
                orbital_status = "no_indexed_orbital_pair"
            coverage["binary_with_shared_orbit_pair"] += orbital_status == "shared_orbit_pair"
            binary_candidates = []
            for row in records:
                if row["input_groups"]["orbital_period_and_derivative"]:
                    diagnostic = binary_input_review(row)
                    row["binary_input_review"] = diagnostic
                    binary_candidates.append(diagnostic)
            coverage["binary_with_same_record_distance_and_motion"] += any(
                row["parallax_or_distance_fields"] and row["proper_motion_pairs"]
                for row in binary_candidates
            )
            coverage["binary_with_same_record_parallax_and_motion"] += any(
                row["parallax_field"] and row["proper_motion_pairs"] for row in binary_candidates
            )
            coverage["binary_with_same_record_explicit_component_masses"] += any(
                {"M1", "M2"} <= set(row["mass_related_fields"])
                for row in binary_candidates
            )
            coverage["binary_with_orbital_uncertainty_tokens"] += any(
                all(row["uncertainty_tokens"][name] != "requires_source_review" for name in pair)
                for row in binary_candidates for pair in row["orbital_pairs"]
            )
        if "spin" in methods:
            coverage["spin_reference_pulsars"] += 1
            coverage["spin_with_spin_pair"] += has_spin_pair
        review[name] = {
            "status": "awaiting_input_review" if records else "no_indexed_timing_records",
            "published_reference": methods, "timing_candidates": records,
            "correlation_products": matrices[name],
            "field_screen": roster.get(name, {}).get("field_screen"),
            "cluster": roster.get(name, {}).get("cluster"),
            "acceleration_context": context.get(name, []),
        }
        if review_binary:
            review[name]["orbital_input_status"] = orbital_status
            if system:
                review[name]["shared_binary_orbit"] = system
    inputs = {"timing": timing_raw, "reference": reference_raw}
    if lineage_raw is not None:
        inputs["field_lineage"] = lineage_raw
    if correlations_raw is not None:
        inputs["correlations"] = correlations_raw
    if shared_orbits_raw is not None:
        inputs["shared_binary_orbits"] = shared_orbits_raw
    if roster_raw is not None:
        inputs["discovery_roster"] = roster_raw
    if context_raw is not None:
        inputs["acceleration_context"] = context_raw
    return {
        "input_sha256": {key: sha256(raw).hexdigest() for key, raw in inputs.items()},
        "reference_source": reference["source"], "coverage": dict(coverage), "pulsars": review,
        "publication_status": timing.get("publication_status", {}),
        "acceleration_context_without_review_entry": {
            name: evidence for name, evidence in context.items() if name not in review
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--reference", type=Path, default=Path(__file__).with_name("donlon-v3-accelerations.json"))
    parser.add_argument("--shared-orbits", type=Path, default=Path(__file__).with_name("shared-binary-orbits.json"))
    parser.add_argument("--acceleration-context", type=Path, default=Path(__file__).with_name("acceleration-context.json"))
    args = parser.parse_args()
    try:
        root = args.snapshot
        if (root / "snapshot.json").exists():
            from catalog.snapshot_check import verify_snapshot

            verify_snapshot(root)
        elif (root / "audit.json").exists():
            from catalog.snapshot_check import verify_source_audit

            verify_source_audit(root)
        lineage = root / "field-lineage.json"
        correlations = root / "correlations.json"
        roster = root / "discovery-roster.json"
        report = build_review(
            (root / "timing.json").read_bytes(), args.reference.read_bytes(),
            lineage.read_bytes() if lineage.exists() else None,
            correlations.read_bytes() if correlations.exists() else None,
            args.shared_orbits.read_bytes(),
            roster.read_bytes() if roster.exists() else None,
            args.acceleration_context.read_bytes(),
        )
        write_inventory(args.output, report)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
