"""Find pulsar names absent from a pinned roster in recent Crossref metadata."""

import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

from catalog.literature_discovery import positive_int, run_queries
from database.timing_inventory import write_inventory

QUERIES = (
    "pulsar discovery phase connected timing solutions",
    "millisecond pulsars discovery timing ephemerides",
    "globular cluster pulsar discoveries timing solutions",
)


def discover(roster_path, output, start, end, rows):
    if start > end:
        raise ValueError("start date must precede or equal end date")
    raw = roster_path.read_bytes()
    roster = json.loads(raw)
    known = set(roster["pulsars"]) | set(roster["aliases"])
    plan = [{"query": terms, "name": None, "publication_dates": [str(start), str(end)]}
            for terms in QUERIES]
    inputs = {"roster_sha256": sha256(raw).hexdigest(), "plan": plan, "rows_per_query": rows}
    saved = json.loads(output.read_bytes()) if output.exists() else {}
    if saved and saved["inputs"] != inputs:
        raise ValueError("saved report belongs to different discovery inputs")

    def checkpoint(results):
        leads = {}
        for result in results:
            for candidate in result.get("candidates", []):
                for name in candidate["mentioned_pulsars"]:
                    if name not in known:
                        sources = leads.setdefault(name, [])
                        if candidate not in sources:
                            sources.append(candidate)
        complete = len(results) == len(plan) and all(row["status"] == "searched" for row in results)
        write_inventory(output, {
            "inputs": inputs, "queries": results, "requests_complete": complete,
            "results_truncated": any(row.get("reported_total_results", 0) > len(row.get("candidates", []))
                                     for row in results),
            "unverified_names": leads,
        })

    results = run_queries(plan, rows, "crossref", saved.get("queries", []), checkpoint,
                          stop_on_provider_error=True)
    checkpoint(results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--since", type=date.fromisoformat, required=True)
    parser.add_argument("--until", type=date.fromisoformat, required=True)
    parser.add_argument("--rows", type=positive_int, default=100)
    args = parser.parse_args()
    try:
        discover(args.roster, args.output, args.since, args.until, args.rows)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
