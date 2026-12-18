"""Build and search a reproducible inventory of locally staged timing releases."""

import argparse
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from hashlib import file_digest, sha256
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
from tempfile import NamedTemporaryFile
import sys
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZipFile


def normalize_name(value):
    return re.sub(r"^PSR\s*", "", value.strip().upper())


def require_source(release):
    for key in ("publication", "artifact_url"):
        link = urlsplit(release[key])
        if link.scheme != "https" or not link.hostname:
            raise ValueError(f"{key} must be an HTTPS link")
    date.fromisoformat(release["retrieved"])
    if not release["version"].strip():
        raise ValueError("release version is required")
    return {key: release[key] for key in ("publication", "artifact_url", "version", "retrieved")}


def read_solution(path, raw, source, aliases):
    if b"\0" in raw:
        raise ValueError(f"{path}: binary data is not a timing parameter file")
    contents = raw.decode("utf-8")
    declared_names = set()
    for line in contents.splitlines():
        columns = line.split()
        if len(columns) >= 2 and columns[0].upper() in {"PSR", "PSRJ", "PSRB"}:
            declared_names.add(normalize_name(columns[1]))
    identities = {aliases.get(name, name) for name in declared_names}
    if len(identities) != 1 or "" in identities:
        raise ValueError(f"{path}: expected one pulsar identity, got {sorted(identities)}")
    return {
        "pulsar": identities.pop(),
        "declared_names": sorted(declared_names),
        "path": path,
        "sha256": sha256(raw).hexdigest(),
        "source": source,
        "timing_file": contents,
    }


def matching_members(members, release):
    """Select named members while their archive reader is positioned at them."""
    prefix = PurePosixPath(release["root"])
    patterns = dict.fromkeys(release["patterns"], False)
    selected = set()
    for name, member in members:
        path = PurePosixPath(name)
        if not path.is_relative_to(prefix):
            continue
        relative = path.relative_to(prefix)
        matched = [pattern for pattern in patterns if relative.full_match(pattern)]
        if not matched:
            continue
        if name in selected:
            raise ValueError(f"duplicate archive member {name}")
        selected.add(name)
        for pattern in matched:
            patterns[pattern] = True
        yield name, member
    for pattern, found in patterns.items():
        if not found:
            raise ValueError(f"no timing files match {pattern!r} in {release['archive']}")


def release_files(base, release):
    """Yield relative paths and raw files from a directory or a pinned archive."""
    root = base / release["root"]
    patterns = release["patterns"]
    if not patterns:
        raise ValueError(f"{root}: at least one timing file pattern is required")
    if "archive" in release:
        archive_path = base / release["archive"]
        with archive_path.open("rb") as artifact:
            if file_digest(artifact, "sha256").hexdigest() != release["archive_sha256"]:
                raise ValueError(f"{archive_path}: archive SHA-256 mismatch")
            artifact.seek(0)
            if archive_path.suffix.lower() == ".zip":
                with ZipFile(artifact) as archive:
                    members = ((member.filename, member) for member in archive.infolist()
                               if not member.is_dir())
                    files = [(name, archive.read(member))
                             for name, member in matching_members(members, release)]
            else:
                files = []
                with tarfile.open(fileobj=artifact, mode="r|*") as archive:
                    members = ((member.name, member) for member in archive if member.isfile())
                    for name, member in matching_members(members, release):
                        with archive.extractfile(member) as handle:
                            files.append((name, handle.read()))
            yield from sorted(files)
        return

    paths = set()
    for pattern in patterns:
        matches = {path for path in root.glob(pattern) if path.is_file()}
        if not matches:
            raise ValueError(f"{root}: no timing files match {pattern!r}")
        paths.update(matches)
    for path in sorted(paths):
        name = path.relative_to(root).as_posix()
        raw = path.read_bytes()
        if "files_sha256" in release and sha256(raw).hexdigest() != release["files_sha256"].get(name):
            raise ValueError(f"{path}: timing file SHA-256 mismatch or missing pin")
        yield name, raw


def manifest_aliases(manifest):
    aliases = {}
    for canonical, names in manifest.get("aliases", {}).items():
        canonical = normalize_name(canonical)
        for name in [canonical, *names]:
            alias = normalize_name(name)
            if not alias or not canonical or aliases.setdefault(alias, canonical) != canonical:
                raise ValueError(f"invalid or ambiguous pulsar alias: {name!r}")
    return aliases


def build_inventory(manifest_path, artifact_dir=None):
    raw_manifest = manifest_path.read_bytes()
    manifest = json.loads(raw_manifest)
    aliases = manifest_aliases(manifest)

    solutions = []
    for release in manifest["releases"]:
        source = require_source(release)
        if "archive" in release:
            source["archive_sha256"] = release["archive_sha256"]
        for path, raw in release_files(artifact_dir or manifest_path.parent, release):
            solutions.append(read_solution(path, raw, source, aliases))
    if not solutions:
        raise ValueError("the manifest contains no timing solutions")
    return {
        "schema_version": 1,
        "manifest_sha256": sha256(raw_manifest).hexdigest(),
        "aliases": aliases,
        "solutions": solutions,
    }


def search(inventory, name):
    name = normalize_name(name)
    canonical = inventory["aliases"].get(name, name)
    return [solution for solution in inventory["solutions"] if solution["pulsar"] == canonical]


def search_tables(inventory, name):
    name = normalize_name(name)
    canonical = inventory["aliases"].get(name, name)
    return [row for row in inventory.get("table_solutions", []) if row["pulsar"] == canonical]


def merge_inventories(paths):
    aliases = {}
    inputs = []
    solutions = {}
    tables = {}
    for path in paths:
        raw = path.read_bytes()
        inventory = json.loads(raw)
        if inventory["schema_version"] != 1:
            raise ValueError(f"{path}: unsupported inventory schema version")
        inputs.append(sha256(raw).hexdigest())
        for alias, canonical in inventory["aliases"].items():
            if aliases.setdefault(alias, canonical) != canonical:
                raise ValueError(f"{path}: ambiguous merged alias {alias}")
        for solution in inventory["solutions"]:
            source = solution["source"]
            key = (source["artifact_url"], source["version"], solution["path"])
            previous = solutions.setdefault(key, solution)
            if any(previous[field] != solution[field] for field in (
                "source", "sha256", "timing_file", "declared_names",
            )):
                raise ValueError(f"{path}: conflicting archive member {solution['path']}")
        for row in inventory.get("table_solutions", []):
            key = (row["publication"], row["table"], row["pulsar"], row["column"]["label"])
            if tables.setdefault(key, row) != row:
                raise ValueError(f"{path}: conflicting timing table column {key}")
    for key, solution in solutions.items():
        names = {solution["pulsar"], *solution["declared_names"]}
        canonical = {aliases.get(name, name) for name in names}
        if len(canonical) != 1:
            raise ValueError(f"{solution['path']}: ambiguous merged pulsar identity")
        solutions[key] = {**solution, "pulsar": canonical.pop()}
    composition = json.dumps(sorted(set(inputs))).encode()
    return {
        "schema_version": 1,
        "manifest_sha256": sha256(composition).hexdigest(),
        "input_inventory_sha256": sorted(set(inputs)),
        "aliases": aliases,
        "solutions": [solutions[key] for key in sorted(solutions)],
        "table_solutions": [tables[key] for key in sorted(tables)],
    }


def model_parameters(solution, parameters):
    """Include reported spin/orbital derivatives and glitch terms without interpreting them."""
    requested = dict.fromkeys(parameters)
    for line in solution["timing_file"].splitlines():
        columns = line.split("#", 1)[0].split()
        if len(columns) >= 2 and re.fullmatch(r"(?:F\d+|FB\d+|GL[A-Z0-9]*_\d+)", columns[0].upper()):
            requested[columns[0].upper()] = None
    return tuple(requested)


def inspect_parameters(solution, parameters):
    """Locate exact parameter lines and their unconverted TEMPO2 tokens."""
    fields = {parameter: [] for parameter in parameters}
    for number, line in enumerate(solution["timing_file"].splitlines(), 1):
        columns = line.split("#", 1)[0].split()
        if len(columns) < 2 or columns[0].upper() not in fields:
            continue
        key, value, *suffix = columns
        fields[key.upper()].append({
            "line": number,
            "value_token": value,
            "trailing_tokens": suffix,
        })
    return fields


def formal_uncertainty(field):
    """Return a comparable positive error token, or None if ambiguous."""
    suffix = field["trailing_tokens"]
    if len(suffix) == 2 and suffix[0] in {"0", "1"}:
        token = suffix[1]
    elif len(suffix) == 1 and suffix[0] not in {"0", "1"}:
        token = suffix[0]
    else:
        return None
    try:
        value = Decimal(token.upper().replace("D", "E"))
    except InvalidOperation:
        return None
    return value if value.is_finite() and value > 0 else None


def compare(inventory, name, requested):
    context = ("BINARY", "PEPOCH", "POSEPOCH", "EPHEM", "UNITS", "CLK", "START", "FINISH")
    parameters = dict.fromkeys([*requested, *context])
    comparison = []
    for solution in search(inventory, name):
        fields = inspect_parameters(solution, parameters)
        for key in requested:
            hits = fields[key]
            if len(hits) == 1 and (error := formal_uncertainty(hits[0])) is not None:
                hits[0]["formal_uncertainty_native_units"] = str(error)
        comparison.append({
            "path": solution["path"],
            "sha256": solution["sha256"],
            "source": solution["source"],
            "fields": fields,
        })
    for row in search_tables(inventory, name):
        comparison.append({
            **row, "fields": {key: row["fields"][key] for key in requested if key in row["fields"]},
        })
    return comparison


def solution_key(solution):
    return solution["path"], solution["sha256"]


LINEAGE_COLUMNS = (
    "lineage_status", "antecedent_publication", "antecedent_artifact_url",
    "antecedent_file_path", "antecedent_file_sha256", "antecedent_line",
    "lineage_evidence", "lineage_methods_reference",
)


def resolve_lineage(inventory, source_inventory, manifest):
    """Verify proposed antecedents against exact values in two pinned inventories."""
    targets = {solution_key(row): row for row in inventory["solutions"]}
    sources = {solution_key(row): row for row in source_inventory["solutions"]}
    lineage = {}
    for link in manifest["links"]:
        source = sources[solution_key(link["antecedent"])]
        parameters = link["parameters"]
        source_fields = inspect_parameters(source, parameters)
        for ref in link["targets"]:
            target = targets[solution_key(ref)]
            if target["pulsar"] != link["pulsar"] or source["pulsar"] != link["pulsar"]:
                raise ValueError("lineage records must refer to the same pulsar")
            for solution in (source, target):
                if sha256(solution["timing_file"].encode("utf-8")).hexdigest() != solution["sha256"]:
                    raise ValueError(f"{solution['path']}: timing file SHA-256 mismatch")
            target_fields = inspect_parameters(target, parameters)
            for name in parameters:
                first, second = source_fields[name], target_fields[name]
                if (len(first) != 1 or len(second) != 1
                        or first[0]["value_token"] != second[0]["value_token"]
                        or formal_uncertainty(first[0]) is None
                        or first[0]["trailing_tokens"][-1:] != second[0]["trailing_tokens"][-1:]
                        or formal_uncertainty(second[0]) is None):
                    raise ValueError(f"{target['path']}: unmatched or ambiguous lineage for {name}")
                key = (*solution_key(target), second[0]["line"])
                if key in lineage:
                    raise ValueError(f"{target['path']}: duplicate lineage for {name}")
                lineage[key] = {
                    "lineage_status": "inferred_exact_match",
                    "antecedent_publication": source["source"]["publication"],
                    "antecedent_artifact_url": source["source"]["artifact_url"],
                    "antecedent_file_path": source["path"],
                    "antecedent_file_sha256": source["sha256"],
                    "antecedent_line": first[0]["line"],
                    "lineage_evidence": link["evidence"],
                    "lineage_methods_reference": link["methods_reference"],
                }
    return lineage


def export_parameters(inventory, parameters, output, pulsar=None, lineage=None, cluster=None):
    """Write one row per parameter occurrence in each intact solution."""
    if lineage is None:
        lineage = {}
    columns = (
        "pulsar", "publication", "artifact_url", "release_version", "file_path",
        "file_sha256", "line", "parameter", "value_token", "trailing_tokens",
        "source_type", "table", "table_column", "reported", "units", "role",
        "source_column", "transcription_sha256", "table_context",
        "publication_status", "journal_url", "publication_status_evidence", "publication_status_checked",
        *LINEAGE_COLUMNS,
    )
    metadata = {}
    if cluster:
        metadata = {
            "globular_cluster": cluster["label"],
            "cluster_center_offset_arcmin": cluster.get("offset_arcmin"),
            "cluster_offset_provenance": json.dumps(cluster, sort_keys=True),
        }
        columns += tuple(metadata)
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    statuses = inventory.get("publication_status", {})

    def publication_metadata(url):
        status = statuses.get(url, {})
        return {
            "publication_status": status.get("status"),
            "journal_url": status.get("journal_url"),
            "publication_status_evidence": status.get("evidence_url"),
            "publication_status_checked": status.get("checked"),
        }

    solutions = inventory["solutions"] if pulsar is None else search(inventory, pulsar)
    for solution in solutions:
        source = solution["source"]
        for parameter, fields in inspect_parameters(solution, dict.fromkeys(parameters)).items():
            for field in fields:
                writer.writerow({
                    "pulsar": solution["pulsar"],
                    "publication": source["publication"],
                    "artifact_url": source["artifact_url"],
                    "release_version": source["version"],
                    "file_path": solution["path"],
                    "file_sha256": solution["sha256"],
                    "line": field["line"],
                    "parameter": parameter,
                    "value_token": field["value_token"],
                    "trailing_tokens": json.dumps(field["trailing_tokens"]),
                    "source_type": "timing_file",
                    **metadata,
                    **publication_metadata(source["publication"]),
                    **lineage.get((*solution_key(solution), field["line"]),
                                  {"lineage_status": "file_source_only"}),
                })
    tables = inventory.get("table_solutions", []) if pulsar is None else search_tables(inventory, pulsar)
    for row in tables:
        for parameter in dict.fromkeys(parameters):
            field = row["fields"].get(parameter)
            if field is None:
                continue
            antecedent = row["column"].get("antecedent_publication")
            writer.writerow({
                "pulsar": row["pulsar"],
                **metadata,
                **publication_metadata(row["publication"]),
                "publication": row["publication"],
                "artifact_url": row["artifact_url"],
                "parameter": parameter,
                "source_type": row["source_type"],
                "table": row["table"],
                "table_column": row["column"]["label"],
                "transcription_sha256": row["transcription_sha256"],
                "table_context": json.dumps(row["context"], sort_keys=True),
                "lineage_status": "column_attribution" if antecedent else "table_source_only",
                "antecedent_publication": antecedent,
                "reported": field["reported"],
                "units": field["units"],
                "role": field.get("role"),
                "source_column": field.get("source_column"),
            })


def write_inventory(path, inventory):
    # A failed build leaves any previous inventory readable.
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temporary:
        temporary_path = Path(temporary.name)
        try:
            json.dump(inventory, temporary, indent=2, sort_keys=True)
            temporary.write("\n")
            temporary.flush()
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build")
    build.add_argument("manifest", type=Path)
    build.add_argument("output", type=Path)
    build.add_argument("--artifacts", type=Path, help="directory containing staged source artifacts")
    merge = commands.add_parser("merge", help="combine source inventories for cross-release lookup")
    merge.add_argument("output", type=Path)
    merge.add_argument("inventories", nargs="+", type=Path)
    lookup = commands.add_parser("search")
    lookup.add_argument("inventory", type=Path)
    lookup.add_argument("pulsar")
    comparison = commands.add_parser("compare")
    comparison.add_argument("inventory", type=Path)
    comparison.add_argument("pulsar")
    comparison.add_argument("parameters", nargs="+", type=str.upper)
    export = commands.add_parser("export", help="write published parameter tokens as CSV")
    export.add_argument("inventory", type=Path)
    export.add_argument("parameters", nargs="+", type=str.upper)
    export.add_argument("--pulsar")
    export.add_argument("--lineage", type=Path)
    export.add_argument("--source-inventory", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "build":
            if args.output.resolve() == args.manifest.resolve():
                raise ValueError("output must be separate from the source manifest")
            write_inventory(args.output, build_inventory(args.manifest, args.artifacts))
        elif args.command == "merge":
            write_inventory(args.output, merge_inventories(args.inventories))
        elif args.command == "search":
            inventory = json.loads(args.inventory.read_bytes())
            matches = search(inventory, args.pulsar) + search_tables(inventory, args.pulsar)
            print(json.dumps(matches, indent=2))
        elif args.command == "compare":
            matches = compare(json.loads(args.inventory.read_bytes()), args.pulsar, args.parameters)
            print(json.dumps(matches, indent=2))
        else:
            inventory = json.loads(args.inventory.read_bytes())
            if bool(args.lineage) != bool(args.source_inventory):
                parser.error("--lineage and --source-inventory must be supplied together")
            lineage = None
            if args.lineage:
                lineage = resolve_lineage(
                    inventory, json.loads(args.source_inventory.read_bytes()),
                    json.loads(args.lineage.read_bytes()),
                )
            export_parameters(
                inventory, args.parameters, sys.stdout, args.pulsar, lineage,
            )
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError, BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
