"""Export source-pinned spin calibration targets from reviewed orbital fits."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from catalog.adopted_inputs import bind_inputs
from catalog.adopted_orbital import calculate
from catalog.fit_decisions import validate
from catalog.orbital_fit_audit import calibration_candidate
from database.timing_inventory import write_inventory


def assemble(audit_raw, sample_raw, proposal_raw, decisions, external_distances=None):
    audit, proposal = map(json.loads, (audit_raw, proposal_raw))
    pinned = validate(proposal_raw, decisions)
    if audit["timing_sha256"] != pinned["timing_sha256"]:
        raise ValueError("the orbital audit and decisions use different timing snapshots")
    if proposal["sample_review_sha256"] != sha256(sample_raw).hexdigest():
        raise ValueError("proposal packet and sample evidence differ")
    if audit["primary_review_sha256"] != json.loads(sample_raw)["primary_review_sha256"]:
        raise ValueError("the orbital audit and proposals use different primary reviews")
    adopted = bind_inputs(sample_raw, proposal_raw, decisions)
    table_bindings = {
        name: {"orbital": methods["orbital"]}
        for name, methods in adopted["adopted_inputs"].items()
        if methods.get("orbital", {}).get("fit", {}).get("type") == "publication_table"
    }
    orbital = calculate(json.dumps({**adopted, "adopted_inputs": table_bindings}).encode(),
                        external_distances)["pulsars"]
    sample = json.loads(sample_raw)
    rows = {}
    for decision in pinned["decisions"]:
        if decision["method"] != "orbital":
            continue
        name = decision["pulsar"]
        if decision["decision"] == "defer":
            rows[name] = {"status": "fit_deferred"}
            continue
        binding = adopted["adopted_inputs"][name]["orbital"]
        if any(flag["flag"] == "excluded_from_galactic_acceleration" for flag in binding["system_context"]):
            rows[name] = {"status": "excluded_from_galactic_acceleration", "fit_decision": decision}
            continue
        adopted_fit = binding["fit"]
        if adopted_fit["type"] == "publication_table" and "timing_fields" in orbital[name]:
            result = orbital[name]
            distance = result.get("external_distance")
            if name == "J1231-1411" and not distance:
                rows[name] = {"status": "adopted_external_distance_required", "fit": decision["identity"]}
                continue
            spin = sample["pulsars"][name].get("spin") or {}
            matches = [fit for fit in spin.get("fits", []) if fit["identity"] == decision["identity"]]
            if len(matches) != 1:
                rows[name] = {"status": "same_fit_spin_pair_unavailable", "fit": decision["identity"]}
                continue
            candidate = calibration_candidate(matches[0], result["timing_fields"],
                                              adopted_fit["evidence"]["proper_motion_pairs"][0], [], distance)
            rows[name] = {
                **candidate, "fit": decision["identity"], "orbital_timing_fields": result["timing_fields"],
                "system_context": binding["system_context"], "fit_decision": decision,
            }
            if distance:
                rows[name]["external_distance"] = distance
                rows[name]["candidate_status"] = rows[name]["status"]
                rows[name]["status"] = "external_distance_training_review"
            continue
        evidence = audit["pulsars"].get(name, {})
        options = [row for row in evidence.get("options", []) if row["fit"] == decision["identity"]]
        if len(options) != 1:
            rows[name] = {"status": "adopted_fit_not_in_intact_ell1_audit", "fit": decision["identity"]}
            continue
        fit = options[0]
        rows[name] = {
            **fit["spin_calibration_inputs"], "fit": fit["fit"],
            "orbital_timing_fields": fit["source_fields"],
            "system_context": evidence["system_context"],
            "fit_decision": decision,
        }
    return {
        "timing_sha256": audit["timing_sha256"],
        "orbital_audit_sha256": sha256(audit_raw).hexdigest(),
        "proposals_sha256": pinned["proposals_sha256"],
        "status": "calibration_training_inputs_for_validation",
        "pulsars": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("audit", "sample", "proposals", "decisions", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--distance-decisions", type=Path)
    args = parser.parse_args()
    try:
        inputs = (args.audit, args.sample, args.proposals, args.decisions)
        if args.distance_decisions:
            inputs += (args.distance_decisions,)
        if args.output.resolve() in {path.resolve() for path in inputs}:
            raise ValueError("output must be separate from its inputs")
        decisions_raw = args.decisions.read_bytes()
        distance_raw = args.distance_decisions.read_bytes() if args.distance_decisions else None
        result = assemble(args.audit.read_bytes(), args.sample.read_bytes(), args.proposals.read_bytes(),
                          json.loads(decisions_raw), json.loads(distance_raw)["external_distances"] if distance_raw else None)
        if distance_raw:
            result["distance_decisions_sha256"] = sha256(distance_raw).hexdigest()
        write_inventory(args.output, {**result, "decisions_sha256": sha256(decisions_raw).hexdigest()})
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
