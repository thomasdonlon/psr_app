"""Group recurring PAD review decisions and carry rule approvals between snapshots."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from database.timing_inventory import write_inventory

RULES = Path(__file__).with_name("review_rules.json")
EXCEPTIONS = {
    "shared_orbit_pair", "no_indexed_orbital_pair", "possible_local_perturber",
    "transitional_accretion", "wide_companion", "historical_spin_harmonic",
    "excluded_from_galactic_acceleration",
}
DOCUMENTED_CASES = {
    "J1231-1411": "mass_inclination_and_covariance_dependency",
    "J1909-3744": "spin_calibration_benchmark_discrepancy",
}


def build_grouped(sample_raw, approvals=None):
    sample = json.loads(sample_raw)
    rules = json.loads(RULES.read_bytes())
    approvals = {} if approvals is None else approvals
    if set(approvals) - rules.keys():
        raise ValueError("approval refers to an unknown review rule")
    groups = {}
    for name, definition in rules.items():
        digest = sha256(json.dumps(definition, sort_keys=True).encode()).hexdigest()
        decision = approvals.get(name)
        if decision is not None and decision["rule_sha256"] != digest:
            raise ValueError(f"invalid or stale approval for {name}")
        if decision and not (decision["decision"].strip() or decision["rationale"].strip()):
            decision = None
        if decision and (decision["decision"] not in {"approve", "defer", "reject"}
                         or not decision["rationale"].strip()):
            raise ValueError(f"expected a decision and rationale for {name}")
        groups[name] = {**definition, "rule_sha256": digest, "decision": decision, "pulsars": {}}

    exceptions = {}
    for name, entry in sample["pulsars"].items():
        orbital = entry["orbital"]
        spin = entry["spin"]
        flags = set(entry["review_flags"])
        context = {item["flag"] for item in entry["system_context"]}
        selected = {}
        if orbital or spin:
            selected["intact_fit"] = "timing inputs available for comparison"
        if orbital and orbital["fits"]:
            masses = [set(fit["evidence"]["mass_related_fields"]) for fit in orbital["fits"]]
            if not any("M2" in fields and (
                {"M1", "MTOT"} & fields or {"A1", "SINI"} <= fields
            ) for fields in masses):
                selected["external_mass"] = "no indexed fit with the screened mass inputs"
                selected["missing_mass_gr"] = "screen candidate if compatible masses remain unavailable"
            selected["covariance"] = "orbital derivative and correction uncertainty"
        if spin and spin["fits"]:
            selected["spin_calibration"] = "indexed spin inputs"
            selected["covariance"] = "acceleration uncertainty and dependence between inputs"
        if flags & {"nonpositive_parallax_in_indexed_evidence",
                    "no_same_record_positive_parallax_and_proper_motion_for_spin"}:
            selected["external_astrometry"] = "signed parallax or same-record astrometry gap"
        if context & {"black_widow", "redback"} or "higher_orbital_frequency_terms" in flags:
            selected["spider_orbit"] = "spider classification or higher orbital terms"
        if context & {"globular_cluster_potential"} or (spin or orbital or {}).get("cluster"):
            selected["cluster_environment"] = "indexed cluster context"
        for rule, reason in selected.items():
            approval = groups[rule]["decision"]
            status = {
                "approve": "check_approved_rule_requirements",
                "defer": "rule_deferred",
                "reject": "rule_rejected",
            }.get(approval["decision"] if approval else None, "rule_requires_decision")
            groups[rule]["pulsars"][name] = {
                "reason": reason,
                "status": status,
            }
        special = sorted((flags | context) & EXCEPTIONS)
        if orbital and orbital["standalone_derivative_measurements"]:
            special.append("standalone_derivative_measurement")
        if name in DOCUMENTED_CASES:
            special.append(DOCUMENTED_CASES[name])
        if special:
            exceptions[name] = special
    return {
        "sample_review_sha256": sha256(sample_raw).hexdigest(),
        "timing_sha256": sample["timing_sha256"],
        "rules": groups,
        "individual_exceptions": exceptions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--approvals", type=Path)
    args = parser.parse_args()
    try:
        approvals = json.loads(args.approvals.read_bytes()) if args.approvals else None
        write_inventory(args.output, build_grouped(args.sample.read_bytes(), approvals))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
