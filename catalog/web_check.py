"""Check every indexed source page and download using Flask's local client."""
from catalog.csv_support import dict_reader


import argparse
from collections import defaultdict
import csv
from hashlib import sha256
from importlib.metadata import version
from io import StringIO
import json
from pathlib import Path
import platform
from urllib.parse import quote

from database.timing_inventory import write_inventory


def check_catalog(timing_path, release_path=None):
    from app import create_app

    raw = timing_path.read_bytes()
    inventory = json.loads(raw)
    options = {"TESTING": True, "TIMING_INVENTORY": str(timing_path)}
    if release_path:
        options['ACCELERATION_RELEASE'] = str(release_path)
    supporting_inputs = {}
    for key, name in (("FIELD_LINEAGE", "field-lineage.json"), ("CORRELATION_INVENTORY", "correlations.json")):
        path = timing_path.with_name(name)
        if path.exists():
            options[key] = str(path)
            supporting_inputs[name] = sha256(path.read_bytes()).hexdigest()
    config = type("CheckConfig", (), options)
    client = create_app(config).test_client()
    groups = defaultdict(list)
    for record in inventory["solutions"] + inventory.get("table_solutions", []):
        groups[record["pulsar"]].append(record)
    failures = []
    counts = {"solution_pages": 0, "timing_csvs": 0, "exact_par_downloads": 0, "catalog_pages": 0,
              "exact_embedded_model_downloads": 0, "comparison_pages": 0,
              "correlation_pages": 0, "correlation_evidence_exports": 0,
              "release_downloads":0, "acceleration_provenance_exports":0}

    def get(path):
        try:
            response = client.get(path)
            if response.status_code == 200:
                return response
            failures.append({"path": path, "status": response.status_code})
        except Exception as error:
            failures.append({"path": path, "error": str(error)})
        return None

    if not groups:
        failures.append({"error": "inventory has no source records"})
    for name, records in sorted(groups.items()):
        prefix = f"/pulsars/{quote(name, safe='')}"
        get(f'{prefix}/compare?left=1&right={len(records)}')
        counts['comparison_pages'] += 1
        for number, record in enumerate(records, 1):
            get(f"{prefix}?solution={number}")
            counts["solution_pages"] += 1
            if "timing_file" in record:
                path = f"{prefix}/solutions/{number}/par"
                response = get(path)
                counts["exact_par_downloads"] += 1
                if response is not None and sha256(response.data).hexdigest() != record["sha256"]:
                    failures.append({"path": path, "error": "source download differs from its pinned checksum"})
        path = f"{prefix}/timing.csv"
        response = get(path)
        counts["timing_csvs"] += 1
        if response is not None and not list(dict_reader(StringIO(response.text))):
            failures.append({"path": path, "error": "timing CSV contains no parameter rows"})
    for path in ("/?environment=full", "/accelerations", "/accelerations/binary", "/accelerations/spin", '/releases', '/health', '/maps', '/accelerations?display=both', '/accelerations/selection.csv?display=both', '/about', '/catalog.json'):
        get(path)
        counts["catalog_pages"] += 1
    if timing_path.with_name("discovery-roster.json").exists():
        get("/coverage")
        get("/coverage.csv?coverage=missing")
        counts["catalog_pages"] += 2
    if path := options.get("CORRELATION_INVENTORY"):
        matrices = defaultdict(list)
        for matrix in json.loads(Path(path).read_bytes())["correlations"]:
            matrices[matrix["pulsar"]].append(matrix)
        for name, records in matrices.items():
            for number, matrix in enumerate(records, 1):
                prefix = f"/pulsars/{quote(name, safe='')}/correlations/{number}"
                get(prefix)
                counts['correlation_pages'] += 1
                evidence = get(prefix + '/evidence.json')
                counts['correlation_evidence_exports'] += 1
                if evidence is not None and evidence.json.get('record') != matrix:
                    failures.append({'path':prefix+'/evidence.json','error':'compiled correlation evidence changed during export'})
                route = f"/pulsars/{quote(name, safe='')}/correlations/{number}/model"
                response = get(route)
                counts["exact_embedded_model_downloads"] += 1
                if response is not None and sha256(response.data).hexdigest() != matrix["embedded_model"]["sha256"]:
                    failures.append({"path": route, "error": "embedded model download differs from its pinned checksum"})
    if release_path:
        from catalog.release_browser import release_index
        entries = release_index(active=release_path)
        for release_version, entry in entries.items():
            get(f'/releases/{release_version}')
            if entry['dictionary']:
                get(f'/releases/{release_version}/dictionary')
            for filename, data in entry['files'].items():
                route = f'/releases/{release_version}/files/{filename}'
                response = get(route)
                counts['release_downloads'] += 1
                if response is not None and response.data != data:
                    failures.append({'path':route,'error':'compiled release download changed bytes'})
            for row in entry['rows']:
                for method in ('binary','spin'):
                    if row.get(method+'_acceleration_mm_s_yr','') == '':
                        continue
                    route = f"/pulsars/{quote(row['pulsar'],safe='')}/accelerations/{method}.json"
                    response = get(route)
                    counts['acceleration_provenance_exports'] += 1
                    if response is not None:
                        actual = response.json['record']
                        expected_provenance = json.loads(row[method+'_provenance_json']) if row.get(method+'_provenance_json') else None
                        if (actual['acceleration'] != row[method+'_acceleration_mm_s_yr']
                                or actual['uncertainty'] != row.get(method+'_uncertainty_mm_s_yr','')
                                or actual['provenance'] != expected_provenance):
                            failures.append({'path':route,'error':'compiled estimate/provenance differs from source row'})
        supporting_inputs['release.json'] = sha256((release_path/'release.json').read_bytes()).hexdigest()
    return {
        "status": "passed" if not failures else "failed", "counts": counts, "failures": failures,
        "timing_sha256": sha256(raw).hexdigest(), "generator_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "supporting_inputs_sha256": supporting_inputs,
        "python_version": platform.python_version(), "flask_version": version("flask"),
        "scope": "Local source rendering and exact downloads; not acceleration validation or scientific adoption.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timing_inventory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument('--release', type=Path, help='also validate an existing compiled acceleration bundle')
    args = parser.parse_args()
    try:
        protected = {args.timing_inventory.resolve()}
        protected.update(args.timing_inventory.with_name(name).resolve()
                         for name in ("field-lineage.json", "correlations.json", "discovery-roster.json"))
        for name in ("audit.json", "snapshot.json"):
            path = args.timing_inventory.parent / name
            if path.exists():
                protected.add(path.resolve())
                protected.update((path.parent / name).resolve() for name in json.loads(path.read_bytes())["files_sha256"])
        if args.output.resolve() in protected:
            raise ValueError("output must be separate from the source inventory and its pinned files")
        if args.release and args.output.resolve().is_relative_to(args.release.resolve()):
            raise ValueError('output must be outside the compiled release bundle')
        report = check_catalog(args.timing_inventory, args.release)
        write_inventory(args.output, report)
        if report["status"] != "passed":
            parser.exit(1, "catalog checks failed; inspect the report\n")
    except (OSError, ValueError, KeyError, TypeError, ImportError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
