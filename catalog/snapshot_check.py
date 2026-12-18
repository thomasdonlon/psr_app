"""Check staged build inputs or verify a completed timing snapshot offline."""

import argparse
from collections import Counter
from hashlib import file_digest, sha256
import json
from pathlib import Path

from catalog.table_inventory import build_tables
from database.timing_inventory import resolve_lineage, write_inventory


def preflight(registry_path, artifacts):
    raw = registry_path.read_bytes()
    registry = json.loads(raw)
    base = registry_path.parent
    inputs, files = [], {}

    def artifact(name, expected, manifest):
        path = artifacts / name
        if Path(name).is_absolute() or not path.resolve().is_relative_to(artifacts.resolve()):
            raise ValueError(f"artifact outside staging directory: {name}")
        if ".." in Path(name).parts:
            raise ValueError(f"artifact outside staging directory: {name}")
        row = files.setdefault(name, {"path": name, "expected_sha256": expected, "manifests": []})
        if row["expected_sha256"] != expected:
            raise ValueError(f"conflicting artifact checksums for {name}")
        row["manifests"].append(manifest)

    for name in registry["release_manifests"]:
        manifest_raw = (base / name).read_bytes()
        inputs.append({"path": name, "sha256": sha256(manifest_raw).hexdigest()})
        for release in json.loads(manifest_raw)["releases"]:
            if "archive" in release:
                artifact(release["archive"], release["archive_sha256"], name)
            else:
                if not release.get("files_sha256"):
                    raise ValueError(f"{name}: individual timing files need checksum pins")
                for filename, checksum in release["files_sha256"].items():
                    artifact((Path(release["root"]) / filename).as_posix(), checksum, name)
    roster = registry["roster"]
    roster_raw = (base / roster["manifest"]).read_bytes()
    inputs.append({"path": roster["manifest"], "sha256": sha256(roster_raw).hexdigest()})
    artifact(roster["archive"], json.loads(roster_raw)["archive_sha256"], roster["manifest"])
    tables = registry["tables"]
    if isinstance(tables, str):
        tables = [tables]
    columns = 0
    for name in tables:
        table_raw = (base / name).read_bytes()
        columns += len(build_tables(table_raw)["table_solutions"])
        inputs.append({"path": name, "sha256": sha256(table_raw).hexdigest()})
    for key in ("lineage", "publication_status"):
        if name := registry.get(key):
            content = (base / name).read_bytes()
            json.loads(content)
            inputs.append({"path": name, "sha256": sha256(content).hexdigest()})
    for row in files.values():
        path = artifacts / row["path"]
        try:
            with path.open("rb") as handle:
                row["sha256"] = file_digest(handle, "sha256").hexdigest()
            row["status"] = "available" if row["sha256"] == row["expected_sha256"] else "checksum_mismatch"
        except FileNotFoundError:
            row["status"] = "missing"
        except OSError as error:
            row.update(status="unreadable", error=str(error))
    counts = Counter(row["status"] for row in files.values())
    return {
        "source_registry_sha256": sha256(raw).hexdigest(),
        "status": "ready_for_build" if all(row["status"] == "available" for row in files.values()) else "inputs_incomplete",
        "artifact_status_counts": dict(counts), "artifacts": list(files.values()),
        "source_inputs": inputs, "publication_table_columns": columns,
        "limitations": ["Checks pins and table structure; the snapshot build still validates archive members, identities and lineage."],
    }


def verify_snapshot(directory):
    manifest_raw = (directory / "snapshot.json").read_bytes()
    manifest = json.loads(manifest_raw)
    pins = manifest["files_sha256"]
    required = {"timing.json", "discovery-roster.json", "field-lineage.json"}
    if not required <= pins.keys():
        raise ValueError("snapshot manifest omits required files")
    contents = {}
    for name, expected in pins.items():
        path = directory / name
        if Path(name).name != name or not path.resolve().is_relative_to(directory.resolve()):
            raise ValueError("snapshot member must be a local filename")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f"snapshot checksum mismatch: {name}")
        contents[name] = json.loads(raw)
    # Optional inputs must be pinned if downstream commands will read them.
    if (directory / "correlations.json").exists() and "correlations.json" not in pins:
        raise ValueError("snapshot correlation inventory is not pinned")
    timing = contents["timing.json"]
    if timing["manifest_sha256"] != manifest["timing_inventory_manifest_sha256"]:
        raise ValueError("snapshot timing inventory fingerprint mismatch")
    for record in timing["solutions"]:
        if sha256(record["timing_file"].encode()).hexdigest() != record["sha256"]:
            raise ValueError(f"timing model checksum mismatch: {record['path']}")
    roster = contents["discovery-roster.json"]
    if not any(row["inventory_sha256"] == pins["timing.json"]
               and row["manifest_sha256"] == timing["manifest_sha256"]
               for row in roster["searched_inventories"]):
        raise ValueError("discovery roster belongs to a different timing inventory")
    resolve_lineage(timing, timing, contents["field-lineage.json"])
    return {
        "status": "snapshot_verified", "snapshot_manifest_sha256": sha256(manifest_raw).hexdigest(),
        "files_sha256": pins, "timing_files": len(timing["solutions"]),
        "publication_table_columns": len(timing.get("table_solutions", [])),
        "indexed_pulsars": len({row["pulsar"] for row in timing["solutions"] + timing.get("table_solutions", [])}),
        "coverage_by_field_screen": roster["coverage_by_field_screen"],
        "limitations": ["Integrity verification does not establish scientific eligibility or primary-release approval."],
    }


def verify_source_audit(directory):
    raw = (directory / "audit.json").read_bytes()
    audit = json.loads(raw)
    if audit["status"] != "source_audit_not_a_full_snapshot":
        raise ValueError("unrecognized source audit scope")
    pins = audit["files_sha256"]
    required = {"timing.json", "preflight.json", "primary-review.json", "sample-review.json",
                "fit-proposals.json", "grouped-review.json"}
    if not required <= pins.keys():
        raise ValueError("source audit omits required files")
    contents = {}
    for name, expected in pins.items():
        path = directory / name
        if Path(name).name != name or not path.resolve().is_relative_to(directory.resolve()):
            raise ValueError("source audit member must be a local filename")
        data = path.read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"source audit checksum mismatch: {name}")
        contents[name] = json.loads(data)
    if (directory / "discovery-roster.json").exists() and "discovery-roster.json" not in pins:
        raise ValueError("source audit roster is not pinned")
    timing = contents["timing.json"]
    for record in timing["solutions"]:
        if sha256(record["timing_file"].encode()).hexdigest() != record["sha256"]:
            raise ValueError(f"timing model checksum mismatch: {record['path']}")
    if contents["preflight.json"]["source_registry_sha256"] != audit["source_registry_sha256"]:
        raise ValueError("source audit and preflight use different registries")
    primary = contents["primary-review.json"]
    if primary["input_sha256"]["timing"] != pins["timing.json"]:
        raise ValueError("source audit primary review uses a different timing inventory")
    for name, expected in audit["supporting_inputs_sha256"].items():
        if primary["input_sha256"].get(name) != expected:
            raise ValueError(f"source audit primary review uses different {name}")
    if "discovery-roster.json" in pins:
        roster = contents["discovery-roster.json"]
        if not any(row["inventory_sha256"] == pins["timing.json"]
                   and row["manifest_sha256"] == timing["manifest_sha256"]
                   for row in roster["searched_inventories"]):
            raise ValueError("source audit roster uses a different timing inventory")
        if primary["input_sha256"].get("discovery_roster") != pins["discovery-roster.json"]:
            raise ValueError("source audit primary review uses a different roster")
    if contents["sample-review.json"]["primary_review_sha256"] != pins["primary-review.json"]:
        raise ValueError("source audit sample uses a different primary review")
    for name in ("sample-review.json", "fit-proposals.json", "grouped-review.json"):
        if contents[name]["timing_sha256"] != pins["timing.json"]:
            raise ValueError(f"source audit timing association differs: {name}")
    for name in ("fit-proposals.json", "grouped-review.json"):
        if contents[name]["sample_review_sha256"] != pins["sample-review.json"]:
            raise ValueError(f"source audit sample association differs: {name}")
    return {"status": "source_audit_verified", "source_audit_sha256": sha256(raw).hexdigest(),
            "coverage_scope": "available_registered_sources_only", "files_sha256": pins}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("preflight", help="report all missing or mismatched staged artifacts")
    check.add_argument("artifacts", type=Path)
    check.add_argument("output", type=Path)
    check.add_argument("--registry", type=Path, default=Path(__file__).with_name("timing-snapshot-sources.json"))
    verify = commands.add_parser("verify", help="verify a completed snapshot and its roster association")
    verify.add_argument("snapshot", type=Path)
    verify.add_argument("output", type=Path)
    audit = commands.add_parser("verify-audit", help="verify an available-source audit and its review associations")
    audit.add_argument("snapshot", type=Path)
    audit.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "preflight":
            result = preflight(args.registry, args.artifacts)
            protected = [args.registry, *(args.registry.parent / row["path"] for row in result["source_inputs"]),
                         *(args.artifacts / row["path"] for row in result["artifacts"])]
        else:
            result = verify_source_audit(args.snapshot) if args.command == "verify-audit" else verify_snapshot(args.snapshot)
            protected = [args.snapshot / name for name in ("snapshot.json", "audit.json", *result["files_sha256"])]
        if args.output.resolve() in {path.resolve() for path in protected}:
            raise ValueError("output must be separate from the checked inputs")
        write_inventory(args.output, result)
        if result["status"] == "inputs_incomplete":
            parser.exit(1, "staged inputs are incomplete; inspect the preflight report\n")
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
