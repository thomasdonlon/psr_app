"""Bind reviewed intact-fit decisions to the exact source fields in the sample."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from catalog.fit_decisions import validate
from database.timing_inventory import write_inventory


def bind_inputs(sample_raw, proposal_raw, decisions):
    validated = validate(proposal_raw, decisions)
    proposals = json.loads(proposal_raw)
    sample = json.loads(sample_raw)
    sample_hash = sha256(sample_raw).hexdigest()
    if proposals["sample_review_sha256"] != sample_hash or validated["timing_sha256"] != sample["timing_sha256"]:
        raise ValueError("proposal packet and sample evidence refer to different inputs")
    adopted = {}
    deferred = []
    for row in validated["decisions"]:
        name, method = row["pulsar"], row["method"]
        if row["decision"] == "defer":
            deferred.append(row)
            continue
        entry = sample["pulsars"][name]
        matches = [fit for fit in entry[method]["fits"] if fit["identity"] == row["identity"]]
        if len(matches) != 1:
            raise ValueError(f"expected one matching sample fit for {name} {method}")
        identity = row["identity"]
        products = entry.get("correlation_products", (entry.get("spin") or {}).get("correlation_products", []))
        matching_products = []
        for product in products:
            comparison = product.get("packaged_model_comparison") or {}
            if (
                comparison.get("path") == identity.get("path")
                and comparison.get("sha256") == identity.get("sha256")
                and comparison.get("sha256")
                and product["source"] == identity.get("source")
            ):
                matching_products.append(product)
        adopted.setdefault(name, {})[method] = {
            "decision": row,
            "fit": matches[0],
            "review_flags": entry["review_flags"],
            "system_context": entry["system_context"],
            "correlation_products_for_review": matching_products,
        }
    return {
        "sample_review_sha256": sample_hash,
        "proposals_sha256": validated["proposals_sha256"],
        "timing_sha256": sample["timing_sha256"],
        "adopted_inputs": adopted,
        "deferred": deferred,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("proposals", type=Path)
    parser.add_argument("decisions", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.resolve() in {path.resolve() for path in (args.sample, args.proposals, args.decisions)}:
        parser.error("output must be separate from the inputs")
    try:
        decisions_raw = args.decisions.read_bytes()
        result = bind_inputs(args.sample.read_bytes(), args.proposals.read_bytes(), json.loads(decisions_raw))
        write_inventory(args.output, {**result, "decisions_sha256": sha256(decisions_raw).hexdigest()})
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
