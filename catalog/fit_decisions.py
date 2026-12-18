"""Validate explicit batch fit decisions against a pinned proposal packet."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from database.timing_inventory import write_inventory


def validate(proposal_raw, decisions):
    fingerprint = sha256(proposal_raw).hexdigest()
    if decisions["proposals_sha256"] != fingerprint:
        raise ValueError("decisions refer to a different proposal packet")
    proposals = json.loads(proposal_raw)
    validated = []
    seen = set()
    for row in decisions["decisions"]:
        name, method = row["pulsar"], row["method"]
        key = (name, method)
        if key in seen:
            raise ValueError(f"duplicate decision for {name} {method}")
        seen.add(key)
        if method not in proposals["pulsars"].get(name, {}):
            raise ValueError(f"unknown proposal for {name} {method}")
        status = row["decision"]
        if status not in {"adopt_intact_fit", "defer"} or not row["rationale"].strip():
            raise ValueError(f"expected a supported decision and rationale for {name} {method}")
        if status == "adopt_intact_fit":
            options = proposals["pulsars"][name][method]["options"]
            matching = [option for option in options if option["identity"] == row.get("identity")]
            if len(matching) != 1:
                raise ValueError(f"expected an exact, unique fit identity for {name} {method}")
        elif row.get("identity") is not None:
            raise ValueError(f"deferred decision includes a fit identity for {name} {method}")
        validated.append(row)
    return {
        "proposals_sha256": fingerprint,
        "timing_sha256": proposals["timing_sha256"],
        "decisions": validated,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proposals", type=Path)
    parser.add_argument("decisions", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.resolve() in {args.proposals.resolve(), args.decisions.resolve()}:
        parser.error("output must be separate from both inputs")
    try:
        result = validate(args.proposals.read_bytes(), json.loads(args.decisions.read_bytes()))
        write_inventory(args.output, result)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
