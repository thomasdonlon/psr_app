"""Run resumable catalog-wide discovery and assemble one evidence review packet."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from database.timing_inventory import normalize_name, write_inventory
from .build_snapshot import build_snapshot
from .literature_discovery import catalog_candidates, positive_int, query_plan, run_queries
from .publication_queue import build_queue, publication_key
from .resolve import resolve
from .roster_delta import compare
from .retrieve import retrieve
from .snapshot_check import verify_snapshot, verify_source_audit


def read_json(path):
    return json.loads(path.read_bytes())


def build_packet(roster, timing, plans, reports, names, known_sources):
    aliases = roster.get("aliases", {})

    def canonical(name):
        name = normalize_name(name)
        name = timing.get("aliases", {}).get(name, name)
        return aliases.get(name, name)

    collected = defaultdict(list)
    for record in timing["solutions"]:
        collected[canonical(record["pulsar"])].append({
            **record["source"], "member": record["path"], "sha256": record["sha256"],
        })
    for record in timing.get("table_solutions", []):
        collected[canonical(record["pulsar"])].append({key: record[key] for key in (
            "publication", "artifact_url", "table", "column", "transcription_sha256",
        )})
    known = defaultdict(list)
    for source in known_sources:
        for name in source["pulsars"]:
            known[canonical(name)].append({key: value for key, value in source.items() if key != "pulsars"})
    searches = defaultdict(list)
    for provider, plan in plans.items():
        results = {row["query_index"]: row for row in reports.get(provider, [])}
        for index, query in enumerate(plan):
            row = results.get(index, {"status": "pending"})
            for name in query.get("cluster_members", [query["pulsar"]]):
                searches[name].append({
                    "provider": provider, "planned_query": query["query"], **row,
                    "pulsar": name, "match_scope": "cluster" if "cluster" in query else "pulsar",
                })
    pulsars = {}
    counts = Counter()
    for name in names:
        queries = searches[name]
        citations = catalog_candidates(roster["pulsars"][name]["atnf_fields"], roster["references"])
        missing = [
            source for source in known[name]
            if not any(publication_key(row["publication"]) == publication_key(source["publication"])
                       and (not source.get("artifact_url") or row["artifact_url"] == source["artifact_url"])
                       and "member" in row for row in collected[name])
        ]
        incomplete = not queries or any(row["status"] != "searched" for row in queries)
        leads = any(row.get("candidates") or row.get("reported_total_results", 0) for row in queries)
        statuses = []
        if collected[name]:
            statuses.append("collected")
        if missing:
            statuses.append("known_data_unretrieved")
        if incomplete:
            statuses.append("search_incomplete")
        if any(row.get("reported_total_results", 0) > len(row.get("candidates", [])) for row in queries):
            statuses.append("search_results_truncated")
        if leads or citations:
            statuses.append("leads_pending_verification")
        if not statuses:
            statuses.append("search_completed_no_relevant_data_found")
        counts.update(statuses)
        pulsars[name] = {
            "statuses": statuses, "indexed_records": collected[name], "known_unretrieved": missing,
            "catalog_citations": citations, "metadata_queries": queries,
        }
    return {"scope_count": len(names), "status_counts": dict(counts), "pulsars": pulsars}


def collect(snapshot, run, rows, limit, offline, providers, registry, previous=None, previous_roster=None,
            unindexed=False, offset=0, field_screen=None, max_queries=None):
    audit_scope = None
    if (snapshot / "snapshot.json").exists():
        verify_snapshot(snapshot)
    elif (snapshot / "audit.json").exists():
        audit_scope = verify_source_audit(snapshot)
    timing_path = snapshot / "timing.json"
    roster_path = snapshot / "discovery-roster.json"
    roster, timing = read_json(roster_path), read_json(timing_path)
    if not roster.get("references"):
        raise ValueError("the snapshot must include the ATNF reference index")
    delta = compare(previous_roster.read_bytes(), roster_path.read_bytes()) if previous_roster else None
    if offset < 0:
        raise ValueError("offset must be nonnegative")
    selected = delta["search_names"] if delta is not None else sorted(roster["pulsars"])
    selected = [name for name in selected
                if roster["pulsars"][name]["field_screen"]["status"] in (
                    {field_screen} if field_screen else {"below_threshold", "unavailable"})
                and (not unindexed or not (
                    roster["pulsars"][name]["timing_files_in_searched_inventories"]
                    or roster["pulsars"][name].get("timing_table_columns_in_searched_inventories", 0)))]
    selected = selected[offset:] if limit is None else selected[offset:offset + limit]
    name_queries = query_plan(roster, selected, None, include_indexed=True, name_only=True) if selected else []
    names = list(dict.fromkeys(row["pulsar"] for row in name_queries))
    timing_queries = query_plan(roster, selected, None, include_indexed=True) if selected else []
    # Search each cluster once and retain the member mapping for review.
    clusters = {}
    for query in timing_queries:
        if cluster := query.get("cluster"):
            grouped = clusters.setdefault(cluster, {**query, "cluster_members": []})
            grouped["cluster_members"].append(query["pulsar"])
    plan = name_queries + list(clusters.values())
    plans = {provider: plan for provider in providers}
    known_raw = registry.read_bytes()
    known_sources = json.loads(known_raw)["known_unretrieved"]
    baseline_raw = previous.read_bytes() if previous else None
    baseline = json.loads(baseline_raw)["pulsars"] if baseline_raw else None
    metadata = {
        "schema_version": 1,
        "snapshot_timing_sha256": sha256(timing_path.read_bytes()).hexdigest(),
        "snapshot_roster_sha256": sha256(roster_path.read_bytes()).hexdigest(),
        "plan_sha256": sha256(json.dumps(plans, sort_keys=True).encode()).hexdigest(),
        "known_sources_sha256": sha256(known_raw).hexdigest(),
        "rows_per_query": rows,
        "baseline_sha256": sha256(baseline_raw).hexdigest() if baseline_raw else None,
    }
    if audit_scope:
        metadata.update({key: audit_scope[key] for key in ("coverage_scope", "source_audit_sha256")})
    run.mkdir(exist_ok=True, parents=True)
    state_path = run / "run.json"
    if state_path.exists() and read_json(state_path) != metadata:
        raise ValueError("saved run uses different snapshot, sources, search plan, or row limit; choose a new run directory")
    write_inventory(state_path, metadata)
    if delta is not None:
        write_inventory(run / "roster-delta.json", delta)
    reports = {
        provider: read_json(run / f"{provider}.json")
        for provider in providers if (run / f"{provider}.json").exists()
    }

    def write_packet():
        packet = build_packet(roster, timing, plans, reports, names, known_sources)
        if baseline is not None:
            for name, entry in packet["pulsars"].items():
                prior_records = baseline.get(name, {}).get("indexed_records", [])
                entry["new_indexed_records"] = [
                    record for record in entry["indexed_records"] if record not in prior_records
                ]
        write_inventory(run / "review.json", {**metadata, **packet})
        write_inventory(run / "publications.json", build_queue((run / "review.json").read_bytes()))

    write_packet()
    if offline:
        return
    try:
        for provider, queries in plans.items():
            def checkpoint(results):
                write_inventory(run / f"{provider}.json", results)
                reports[provider] = results

            run_queries(queries, rows, provider, reports.get(provider, []), checkpoint,
                        stop_on_provider_error=True, max_requests=max_queries)
    finally:
        write_packet()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("--artifacts", type=Path, help="build a missing snapshot from checksum-pinned local artifacts")
    parser.add_argument("--limit", type=positive_int, help="limit the provisional roster for a pilot")
    parser.add_argument("--offset", type=int, default=0, help="skip this many selected pulsars before --limit")
    parser.add_argument("--unindexed", action="store_true", help="search only pulsars without indexed timing data")
    parser.add_argument("--field-screen", choices=("below_threshold", "unavailable"),
                        help="select one existing discovery-screen category")
    parser.add_argument("--max-queries", type=positive_int,
                        help="maximum live requests per provider in this invocation; rerun to resume")
    parser.add_argument("--rows", type=positive_int, default=8)
    parser.add_argument("--provider", choices=("arxiv", "crossref"), action="append")
    parser.add_argument("--offline", action="store_true", help="compile the packet without live searches")
    parser.add_argument("--registry", type=Path, default=Path(__file__).with_name("collection-sources.json"))
    parser.add_argument("--previous", type=Path, help="prior review.json for identifying newly indexed records")
    parser.add_argument("--previous-roster", type=Path, help="search only new or newly in-scope ATNF entries")
    parser.add_argument("--retrieve-manifest", type=Path, action="append",
                        help="retrieve artifacts from a verified manifest before building or reading the snapshot")
    parser.add_argument("--resolve-limit", type=positive_int, help="inspect this many publications for supplements")
    args = parser.parse_args()
    try:
        if args.resolve_limit and args.offline:
            parser.error("--resolve-limit requires live source access")
        if args.retrieve_manifest:
            if args.artifacts is None or args.offline:
                parser.error("--retrieve-manifest requires --artifacts and live retrieval")
            args.run.mkdir(parents=True, exist_ok=True)
            retrievals = []
            for manifest in args.retrieve_manifest:
                report_name = "retrieval-" + sha256(str(manifest.resolve()).encode()).hexdigest()[:16] + ".json"
                state = retrieve(manifest, args.artifacts, args.run / report_name)
                retrievals.append({"manifest": str(manifest), "report": report_name,
                                   "artifacts": state["artifacts"]})
            write_inventory(args.run / "retrieval.json", {"sources": retrievals})
            if any(item["status"] != "available" for result in retrievals
                   for item in result["artifacts"].values()):
                parser.error("artifact retrieval is incomplete; inspect retrieval.json and rerun to retry")
        if args.artifacts and not args.snapshot.exists():
            build_snapshot(Path(__file__).with_name("timing-snapshot-sources.json"),
                           args.artifacts, args.snapshot, include_correlations=False)
        collect(args.snapshot, args.run, args.rows, args.limit, args.offline,
                tuple(dict.fromkeys(args.provider or ["arxiv", "crossref"])), args.registry,
                args.previous, args.previous_roster, args.unindexed, args.offset, args.field_screen,
                args.max_queries)
        if args.resolve_limit:
            queue = args.run / "publications.json"
            fingerprint = sha256(queue.read_bytes()).hexdigest()[:16]
            resolve(queue, args.run / f"resolution-{fingerprint}.json", args.resolve_limit)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
