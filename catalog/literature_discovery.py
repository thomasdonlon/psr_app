"""Queue and run pulsar timing literature queries against public metadata."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
from time import sleep
from urllib.parse import urlencode
from urllib.request import urlopen
from xml.etree import ElementTree

from database.timing_inventory import normalize_name, write_inventory

CROSSREF = "https://api.crossref.org/works"
ARXIV = "https://export.arxiv.org/api/query"
ATOM_NAMESPACES = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
    "opensearch": "http://a9.com/-/spec/opensearch/1.1/",
}
QUERY_TERMS = "pulsar timing"
TEXT_FIELDS = ("DOI", "title", "abstract", "published", "URL")


def query_plan(roster, names, limit, offset=0, include_indexed=False, name_only=False):
    published_aliases = {}
    for alias, canonical in roster.get("aliases", {}).items():
        if alias != canonical:
            published_aliases.setdefault(canonical, []).append(alias)
    if names:
        aliases = {**{name: name for name in roster["pulsars"]}, **roster.get("aliases", {})}
        for canonical, row in roster["pulsars"].items():
            for field in ("PSRJ", "PSRB"):
                if field in row["atnf_fields"]:
                    aliases[normalize_name(row["atnf_fields"][field]["value_token"])] = canonical
        selected = list(dict.fromkeys(aliases[normalize_name(name)] for name in names))
    else:
        selected = [
            name for name, row in sorted(roster["pulsars"].items())
            if row["field_screen"]["status"] in {"below_threshold", "unavailable"}
            and (include_indexed or not (
                row["timing_files_in_searched_inventories"]
                or row.get("timing_table_columns_in_searched_inventories", 0)
            ))
        ]
        selected = selected[offset:] if limit is None else selected[offset:offset + limit]
    queries = []
    for name in selected:
        fields = roster["pulsars"][name]["atnf_fields"]
        spellings = [name]
        if "PSRB" in fields:
            spellings.append(normalize_name(fields["PSRB"]["value_token"]))
        spellings.extend(published_aliases.get(name, []))
        # Prefer a verified paper spelling over a catalog identifier with a database-only suffix.
        if name.endswith("_P") and name[:-2] in spellings:
            spellings.remove(name)
        for spelling in dict.fromkeys(spellings):
            queries.append({
                "pulsar": name, "name": spelling,
                "query": spelling if name_only else f"{QUERY_TERMS} {spelling}",
            })
        if name_only:
            continue
        association = fields.get("ASSOC", {}).get("value_token", "")
        if cluster := re.search(r"(?:^|,)GC:([A-Za-z0-9]+)", association):
            compact = cluster[1]
            spaced = re.sub(r"(?<=\d)(?=[A-Za-z])|(?<=[A-Za-z])(?=\d)", " ", compact)
            queries.append({
                "pulsar": name, "name": name, "cluster": spaced,
                "query": f"{QUERY_TERMS} {spaced}",
            })
    return queries


def catalog_candidates(fields, references):
    fields_by_code = {}
    for name, field in fields.items():
        tokens = set(field["trailing_tokens"])
        tokens.update(re.findall(r"\[([^\[\]]+)\]", field["value_token"]))
        for code in sorted(tokens & references.keys()):
            fields_by_code.setdefault(code, []).append(name)
    return [
        {"reference_code": code, "citation": references[code], "catalog_fields": field_names,
         "status": "unverified_candidate"}
        for code, field_names in sorted(fields_by_code.items())
    ]


def name_in_metadata(text, spelling):
    text = re.sub(r"\$([+\-])\$", r"\1", text)
    name = spelling.replace("−", "-")
    expression = re.escape(name).replace(r"\-", "[-−–—]").replace(r"\+", "[+＋]")
    return bool(re.search(rf"(?<![A-Z0-9])(?:PSR\s*)?{expression}(?![A-Z0-9])", text, re.I))


def crossref_candidate(work, rank, spelling, cluster=None):
    title = next(iter(work.get("title", [])), "")
    abstract = work.get("abstract", "")
    metadata_text = unescape(re.sub(r"<[^>]+>", "", f"{title} {abstract}"))
    if spelling is None:
        metadata_text = re.sub(r"\$([+\-])\$", r"\1", metadata_text)
        names = re.findall(r"\b[JB]\d{4}[+\-−–]\d{2,4}[A-Z]?(?!\w)", metadata_text, re.I)
        return {
            "doi": work.get("DOI"), "title": title, "published": work.get("published"),
            "url": work.get("URL"), "rank": rank,
            "mentioned_pulsars": sorted({name.upper().replace("−", "-").replace("–", "-") for name in names}),
        }
    return {
        "doi": work.get("DOI"),
        "title": title,
        "published": work.get("published"),
        "url": work.get("URL"),
        "rank": rank,
        "name_in_title_or_abstract": name_in_metadata(metadata_text, spelling),
        "cluster_in_title_or_abstract": cluster_in_metadata(metadata_text, cluster),
        "status": "unverified_candidate",
    }


def cluster_in_metadata(text, cluster):
    if not cluster:
        return False
    # Cluster names in metadata commonly omit the space (e.g. NGC6517).
    parts = re.findall(r"[A-Za-z]+|\d+", cluster)
    expression = r"[\s-]*".join(map(re.escape, parts))
    return bool(parts and re.search(rf"(?<![A-Z0-9]){expression}(?![A-Z0-9])", text, re.I))


def search_crossref(query, rows):
    params = {
        "query.bibliographic": query["query"],
        "rows": rows,
        "select": ",".join(TEXT_FIELDS),
    }
    if "publication_dates" in query:
        start, end = query["publication_dates"]
        params["filter"] = f"from-pub-date:{start},until-pub-date:{end}"
    url = f"{CROSSREF}?{urlencode(params)}"
    try:
        with urlopen(url, timeout=12) as response:
            message = json.load(response)["message"]
        return {
            **query,
            "status": "searched",
            "request_url": url,
            "reported_total_results": message["total-results"],
            "candidates": [
                crossref_candidate(work, rank, query["name"], query.get("cluster"))
                for rank, work in enumerate(message["items"], 1)
            ],
        }
    except (OSError, ValueError, KeyError) as exc:
        return {**query, "status": "query_failed", "request_url": url, "error": str(exc)}


def search_arxiv(query, rows):
    name = query["name"]
    if not re.fullmatch(r"[JB]?[0-9]+[+-][0-9]+[A-Z]*(?:_P)?", name):
        return {**query, "status": "query_failed", "error": "unsupported arXiv name syntax"}
    target = query.get("cluster", name)
    terms = f'all:"{target}"'
    if query["query"] != name:
        terms += " AND (all:timing OR all:ephemeris OR all:pulsations)"
    url = f"{ARXIV}?{urlencode({'search_query': terms, 'max_results': rows})}"
    try:
        with urlopen(url, timeout=12) as response:
            feed = ElementTree.parse(response).getroot()
        count = int(feed.findtext("opensearch:totalResults", namespaces=ATOM_NAMESPACES))
        candidates = []
        for rank, entry in enumerate(feed.findall("atom:entry", ATOM_NAMESPACES), 1):
            title = " ".join(entry.findtext("atom:title", "", ATOM_NAMESPACES).split())
            abstract = entry.findtext("atom:summary", "", ATOM_NAMESPACES)
            candidates.append({
                "doi": entry.findtext("arxiv:doi", namespaces=ATOM_NAMESPACES),
                "title": title,
                "published": entry.findtext("atom:published", namespaces=ATOM_NAMESPACES),
                "url": entry.findtext("atom:id", "", ATOM_NAMESPACES).replace("http://", "https://", 1),
                "rank": rank,
                "name_in_title_or_abstract": name_in_metadata(f"{title} {abstract}", name),
                "cluster_in_title_or_abstract": cluster_in_metadata(f"{title} {abstract}", query.get("cluster")),
                "status": "unverified_candidate",
            })
        return {
            **query, "query": terms, "status": "searched", "request_url": url,
            "reported_total_results": count, "candidates": candidates,
        }
    except (OSError, ValueError, TypeError, ElementTree.ParseError) as exc:
        return {**query, "query": terms, "status": "query_failed", "request_url": url, "error": str(exc)}


def run_queries(queries, rows, provider, previous=(), checkpoint=None, stop_on_provider_error=False,
                max_requests=None):
    if max_requests is not None and max_requests <= 0:
        raise ValueError("max_requests must be positive")
    search = search_arxiv if provider == "arxiv" else search_crossref
    results = {row["query_index"]: row for row in previous}
    requested = False
    request_count = 0
    for index, query in enumerate(queries):
        previous_result = results.get(index, {})
        if previous_result.get("status") == "searched":
            if not query.get("cluster") or all("cluster_in_title_or_abstract" in candidate
                                               for candidate in previous_result.get("candidates", [])):
                continue
        if max_requests is not None and request_count >= max_requests:
            break
        if requested:
            sleep(3)
        results[index] = {
            **search(query, rows),
            "query_index": index,
            "queried_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        requested = True
        request_count += 1
        if checkpoint is not None:
            checkpoint([results[key] for key in sorted(results)])
        error = results[index].get("error", "").lower()
        if stop_on_provider_error and results[index]["status"] == "query_failed" and any(
            marker in error for marker in ("http error 429", "429:", "nodename nor servname", "name or service not known",
                                           "temporary failure in name resolution")
        ):
            break
    return [results[index] for index in sorted(results)]


def positive_int(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster", type=Path)
    parser.add_argument("output", type=Path)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--pulsar", action="append")
    selection.add_argument("--limit", type=positive_int, default=10)
    selection.add_argument("--all", action="store_true", help="queue all uncovered provisional candidates")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--provider", choices=["arxiv", "crossref", "atnf"], default="arxiv")
    parser.add_argument("--rows", type=positive_int, default=8)
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--resume", action="store_true", help="reuse successful queries from a matching saved run")
    parser.add_argument("--include-indexed", action="store_true", help="also search pulsars with timing records")
    parser.add_argument("--name-only", action="store_true", help="search individual names and aliases without timing keywords")
    args = parser.parse_args()
    if args.offset < 0 or (args.pulsar and args.offset):
        parser.error("--offset must be nonnegative and applies to roster selection only")
    if args.resume and (args.plan_only or args.provider == "atnf"):
        parser.error("--resume applies to live arXiv and Crossref searches")
    try:
        raw = args.roster.read_bytes()
        roster = json.loads(raw)
        queries = query_plan(
            roster, args.pulsar, None if args.all else args.limit, args.offset,
            include_indexed=args.include_indexed, name_only=args.name_only or args.provider == "atnf",
        )
        metadata = {
            "roster_sha256": sha256(raw).hexdigest(),
            "provider": args.provider,
            "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "rows_per_query": args.rows,
            "include_indexed": args.include_indexed,
            "name_only": args.name_only,
        }
        if args.provider == "atnf":
            if not roster.get("references"):
                raise ValueError("rebuild the discovery roster to include the PSRCAT reference index")
            queries = [
                {"pulsar": name, "status": "catalog_citations_checked", "candidates": catalog_candidates(
                    roster["pulsars"][name]["atnf_fields"], roster["references"]
                )}
                for name in dict.fromkeys(query["pulsar"] for query in queries)
            ]
            by_reference = {}
            for query in queries:
                for candidate in query["candidates"]:
                    code = candidate["reference_code"]
                    summary = by_reference.setdefault(code, {
                        "reference_code": code, "citation": candidate["citation"], "pulsars": [],
                    })
                    summary["pulsars"].append(query["pulsar"])
            metadata.update({
                "catalog_reference_sha256": roster["reference_sha256"],
                "by_reference": sorted(by_reference.values(), key=lambda row: (-len(row["pulsars"]), row["reference_code"])),
            })
        elif not args.plan_only:
            metadata["plan_sha256"] = sha256(json.dumps(queries, sort_keys=True).encode()).hexdigest()
            metadata["planned_query_count"] = len(queries)
            previous = []
            if args.resume and args.output.exists():
                saved = json.loads(args.output.read_bytes())
                keys = ("roster_sha256", "provider", "rows_per_query", "plan_sha256")
                if any(saved.get(key) != metadata[key] for key in keys):
                    raise ValueError("saved search does not match this roster, provider, row limit, and query plan")
                previous = saved["queries"]
                metadata["created_utc"] = saved["created_utc"]

            def checkpoint(results):
                write_inventory(args.output, {**metadata, "queries": results})

            queries = run_queries(queries, args.rows, args.provider, previous, checkpoint)
        write_inventory(args.output, {**metadata, "queries": queries})
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
