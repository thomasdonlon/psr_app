"""Build a reproducible PAD timing snapshot from checksum-pinned local artifacts."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tarfile
from zipfile import BadZipFile

from catalog.discovery_roster import build_roster
from catalog.table_inventory import build_tables
from catalog.snapshot_check import verify_snapshot
from database.timing_inventory import (
    build_inventory, merge_inventories, resolve_lineage, write_inventory,
)


def build_snapshot(registry_path, artifacts, destination, include_correlations):
    if destination.exists():
        raise FileExistsError(f"choose a new snapshot directory: {destination}")
    registry_raw = registry_path.read_bytes()
    registry = json.loads(registry_raw)
    base = registry_path.parent
    manifests = registry["release_manifests"]

    with TemporaryDirectory(dir=destination.parent, prefix=".pad-snapshot-") as temp:
        stage = Path(temp) / "snapshot"
        stage.mkdir()
        work = Path(temp) / "inventories"
        work.mkdir()
        inventories = {}
        for filename in manifests:
            path = work / filename
            write_inventory(path, build_inventory(base / filename, artifacts))
            inventories[filename] = path
        table_manifests = registry["tables"]
        if isinstance(table_manifests, str):
            table_manifests = [table_manifests]
        tables = []
        for index, filename in enumerate(table_manifests):
            path = work / f"tables-{index}.json"
            write_inventory(path, build_tables((base / filename).read_bytes()))
            tables.append(path)
        merged = merge_inventories([*inventories.values(), *tables])
        if filename := registry.get("publication_status"):
            statuses = json.loads((base / filename).read_bytes())
            for source, entry in statuses.items():
                if entry["status"] not in {"published", "accepted_in_press", "preprint"}:
                    raise ValueError(f"unknown publication status for {source}")
            merged["publication_status"] = statuses
        timing = stage / "timing.json"
        write_inventory(timing, merged)

        lineage = (base / registry["lineage"]).read_bytes()
        resolve_lineage(merged, merged, json.loads(lineage))
        (stage / "field-lineage.json").write_bytes(lineage)

        roster = registry["roster"]
        pin = json.loads((base / roster["manifest"]).read_bytes())
        write_inventory(stage / "discovery-roster.json", build_roster(pin, artifacts / roster["archive"], [timing]))

        if include_correlations:
            from catalog.correlation_inventory import index_correlations

            spec = registry["correlations"]
            source = json.loads(inventories[spec["manifest"]].read_bytes())
            write_inventory(stage / "correlations.json", index_correlations(artifacts / spec["archive"], source))

        write_inventory(stage / "snapshot.json", {
            "source_registry_sha256": sha256(registry_raw).hexdigest(),
            "timing_inventory_manifest_sha256": merged["manifest_sha256"],
            "files_sha256": {
                file.name: sha256(file.read_bytes()).hexdigest() for file in sorted(stage.iterdir())
            },
        })
        verify_snapshot(stage)
        stage.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--registry", type=Path, default=Path(__file__).with_name("timing-snapshot-sources.json"))
    parser.add_argument("--with-correlations", action="store_true", help="include the HDF5 correlation index")
    args = parser.parse_args()
    try:
        build_snapshot(args.registry, args.artifacts, args.output, args.with_correlations)
    except (OSError, ValueError, KeyError, ImportError, tarfile.TarError, BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
