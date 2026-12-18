"""Consolidate completed collection searches into a publication retrieval queue."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from database.timing_inventory import write_inventory


def publication_key(value):
    value = value.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if value.startswith(prefix):
            return value[len(prefix):]
    return value.replace("http://arxiv.org/", "https://arxiv.org/")


def build_queue(raw):
    report = json.loads(raw)
    sources = {}
    catalog_sources = {}
    for name, entry in report["pulsars"].items():
        if not entry["indexed_records"]:
            for citation in entry.get("catalog_citations", []):
                fields = sorted(set(citation["catalog_fields"]) & {"F1", "P1", "PBDOT", "FB1"})
                if not fields:
                    continue
                code = citation["reference_code"]
                source = catalog_sources.setdefault(code, {
                    "reference_code": code, "citation": citation["citation"], "pulsar_fields": {},
                })
                source["pulsar_fields"][name] = fields
        for query in entry["metadata_queries"]:
            if query["status"] != "searched":
                continue
            for candidate in query.get("candidates", []):
                cluster_query = query.get("match_scope") == "cluster" or "cluster" in query
                if not (candidate.get("name_in_title_or_abstract")
                        or cluster_query and candidate.get("cluster_in_title_or_abstract")):
                    continue
                identifier = candidate.get("doi") or candidate.get("url")
                if not identifier:
                    continue
                key = publication_key(identifier)
                source = sources.setdefault(key, {
                    "identifier": key, "titles": [], "urls": [], "pulsars": [],
                    "providers": [], "cluster_search_members": [], "indexed_pulsars": [], "status": "awaiting_source_verification",
                })
                for field, value in (
                    ("titles", candidate.get("title")), ("urls", candidate.get("url")),
                    ("cluster_search_members" if cluster_query else "pulsars", name),
                    ("providers", query["provider"]),
                ):
                    if value and value not in source[field]:
                        source[field].append(value)
    for name, entry in report["pulsars"].items():
        for record in entry["indexed_records"]:
            key = publication_key(record["publication"])
            if key in sources and name not in sources[key]["indexed_pulsars"]:
                sources[key]["indexed_pulsars"].append(name)
    for source in sources.values():
        source["pulsars"].sort()
        source["indexed_pulsars"].sort()
        source["pulsars_without_indexed_publication"] = sorted(
            set(source["pulsars"]) - set(source["indexed_pulsars"])
        )
        if source["pulsars"] and not source["pulsars_without_indexed_publication"]:
            source["status"] = "publication_already_indexed_requires_update_check"
        elif not source["pulsars"]:
            source["status"] = "cluster_lead_requires_member_verification"
    ordered = sorted(sources.values(), key=lambda row: (
        -len(row["pulsars_without_indexed_publication"]), row["identifier"],
    ))
    return {
        "collection_report_sha256": sha256(raw).hexdigest(),
        "source_count": len(ordered),
        "status_counts": dict(Counter(row["status"] for row in ordered)),
        "limitations": [
            "Exact pulsar-name matches in metadata are leads requiring source verification.",
            "DOI matches merge across providers. Records without a shared identifier can remain duplicated.",
            "Existing publication coverage does not establish that every fit or supplement has been collected.",
        ],
        "publications": ordered,
        "catalog_derivative_leads": sorted(
            catalog_sources.values(), key=lambda row: (-len(row["pulsar_fields"]), row["reference_code"])
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        write_inventory(args.output, build_queue(args.review.read_bytes()))
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
