"""Build review evidence from available sources without claiming a full snapshot."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from catalog.fit_proposals import build_proposals
from catalog.discovery_roster import build_roster
from catalog.grouped_review import build_grouped
from catalog.primary_review import build_review
from catalog.sample_review import build_packet
from catalog.snapshot_check import preflight, verify_source_audit
from catalog.table_inventory import build_tables
from database.timing_inventory import build_inventory, merge_inventories, write_inventory


def audit_sources(registry_path, artifacts, destination, reference, context, shared_orbits, with_roster=False):
    if destination.exists():
        raise FileExistsError(f"choose a new audit directory: {destination}")
    registry_raw = registry_path.read_bytes()
    registry = json.loads(registry_raw)
    base = registry_path.parent
    staged = preflight(registry_path, artifacts)
    unavailable = {name for row in staged["artifacts"] if row["status"] != "available" for name in row["manifests"]}
    with TemporaryDirectory(dir=destination.parent, prefix=".pad-source-audit-") as temporary:
        work = Path(temporary)
        output = work / "report"
        output.mkdir()
        inputs, sources = [], []
        for index, name in enumerate(registry["release_manifests"]):
            if name in unavailable:
                sources.append({"manifest": name, "status": "artifacts_incomplete"})
                continue
            inventory = build_inventory(base / name, artifacts)
            path = work / f"release-{index}.json"
            write_inventory(path, inventory)
            inputs.append(path)
            sources.append({"manifest": name, "status": "indexed", "timing_files": len(inventory["solutions"])})
        tables = registry["tables"]
        if isinstance(tables, str):
            tables = [tables]
        for index, name in enumerate(tables):
            inventory = build_tables((base / name).read_bytes())
            path = work / f"table-{index}.json"
            write_inventory(path, inventory)
            inputs.append(path)
            sources.append({"manifest": name, "status": "indexed", "table_columns": len(inventory["table_solutions"])})
        timing = merge_inventories(inputs)
        if name := registry.get("publication_status"):
            timing["publication_status"] = json.loads((base / name).read_bytes())
        write_inventory(output / "timing.json", timing)
        roster_raw = None
        if with_roster:
            spec = registry["roster"]
            pin = json.loads((base / spec["manifest"]).read_bytes())
            roster = build_roster(pin, artifacts / spec["archive"], [output / "timing.json"])
            write_inventory(output / "discovery-roster.json", roster)
            roster_raw = (output / "discovery-roster.json").read_bytes()
        reference_raw, context_raw, shared_raw = (path.read_bytes() for path in (reference, context, shared_orbits))
        primary = build_review((output / "timing.json").read_bytes(), reference_raw,
                               context_raw=context_raw, shared_orbits_raw=shared_raw, roster_raw=roster_raw)
        write_inventory(output / "primary-review.json", primary)
        sample = build_packet((output / "primary-review.json").read_bytes())
        write_inventory(output / "sample-review.json", sample)
        sample_raw = (output / "sample-review.json").read_bytes()
        write_inventory(output / "fit-proposals.json", build_proposals(sample_raw))
        write_inventory(output / "grouped-review.json", build_grouped(sample_raw))
        write_inventory(output / "preflight.json", staged)
        report = {
            "status": "source_audit_not_a_full_snapshot", "source_registry_sha256": sha256(registry_raw).hexdigest(),
            "generator_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
            "source_status_counts": dict(Counter(row["status"] for row in sources)), "sources": sources,
            "timing_files": len(timing["solutions"]), "publication_table_columns": len(timing["table_solutions"]),
            "indexed_pulsars": len({row["pulsar"] for row in timing["solutions"] + timing["table_solutions"]}),
            "supporting_inputs_sha256": {"reference": sha256(reference_raw).hexdigest(),
                                         "acceleration_context": sha256(context_raw).hexdigest(),
                                         "shared_binary_orbits": sha256(shared_raw).hexdigest()},
            "roster_coverage": {"scope": "available_registered_sources_only",
                                "coverage_by_field_screen": roster["coverage_by_field_screen"]} if with_roster else None,
            "files_sha256": {path.name: sha256(path.read_bytes()).hexdigest() for path in sorted(output.iterdir())},
            "limitations": [
                "Only complete source manifests with available checksum-matched artifacts are indexed.",
                "This audit omits cross-release field lineage and correlation products.",
                "Roster coverage, when requested, describes available sources only; missing manifests remain unsearched here.",
                "Proposal evidence is not fit adoption, acceleration eligibility or a science release.",
                "Indexed pulsar counts describe these sources, not coverage of the full discovery roster.",
            ],
        }
        write_inventory(output / "audit.json", report)
        verify_source_audit(output)
        output.rename(destination)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--with-roster", action="store_true",
                        help="include a checksum-verified ATNF roster with coverage of available sources only")
    base = Path(__file__).parent
    parser.add_argument("--registry", type=Path, default=base / "timing-snapshot-sources.json")
    parser.add_argument("--reference", type=Path, default=base / "donlon-v3-accelerations.json")
    parser.add_argument("--acceleration-context", type=Path, default=base / "acceleration-context.json")
    parser.add_argument("--shared-orbits", type=Path, default=base / "shared-binary-orbits.json")
    args = parser.parse_args()
    try:
        audit_sources(args.registry, args.artifacts, args.output, args.reference, args.acceleration_context,
                      args.shared_orbits, args.with_roster)
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError, BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
