"""Compare pinned ATNF rosters and plan searches for new or newly in-scope pulsars."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from catalog.literature_discovery import query_plan
from database.timing_inventory import write_inventory

IN_SCOPE = {"below_threshold", "unavailable"}


def compare(previous_raw, current_raw):
    previous, current = map(json.loads, (previous_raw, current_raw))
    old_names = previous["pulsars"]
    old_aliases = {**{name: name for name in old_names}, **previous["aliases"]}
    current_aliases = {name: {name} for name in current["pulsars"]}
    for alias, name in current["aliases"].items():
        if name in current_aliases:
            current_aliases[name].add(alias)
    matches = {
        name: sorted({old_aliases[alias] for alias in aliases if alias in old_aliases})
        for name, aliases in current_aliases.items()
    }
    successors = {}
    for name, candidates in matches.items():
        for candidate in candidates:
            successors.setdefault(candidate, []).append(name)

    changes = {}
    search_names = []
    for name, candidates in sorted(matches.items()):
        status = current["pulsars"][name]["field_screen"]["status"]
        if not candidates:
            changes[name] = {"status": "new_entry", "field_screen": status}
        elif len(candidates) != 1 or len(successors[candidates[0]]) != 1:
            changes[name] = {"status": "ambiguous_identity", "previous_candidates": candidates}
            continue
        else:
            old = candidates[0]
            old_status = old_names[old]["field_screen"]["status"]
            if name == old and status == old_status:
                continue
            changes[name] = {
                "status": "matched_entry_changed",
                "previous_name": old, "previous_field_screen": old_status, "field_screen": status,
            }
            if old_status in IN_SCOPE:
                continue
        if status in IN_SCOPE:
            search_names.append(name)

    return {
        "previous_sha256": sha256(previous_raw).hexdigest(),
        "current_sha256": sha256(current_raw).hexdigest(),
        "changes": changes,
        "previous_entries_without_match": sorted(set(old_names) - successors.keys()),
        "search_names": search_names,
        "queries": query_plan(current, search_names, None, name_only=True) if search_names else [],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        write_inventory(args.output, compare(args.previous.read_bytes(), args.current.read_bytes()))
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
