"""Index NANOGrav correlation products with the exact model embedded in each."""

import argparse
from collections import Counter
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import tarfile

import h5py
import numpy as np

from database.timing_inventory import (
    inspect_parameters, normalize_name, read_solution, write_inventory,
)

MATRIX_SUFFIX = ".correlation.hdf5"
COMPARISON_FIELDS = (
    "F0", "F1", "PB", "PBDOT", "PX", "PMRA", "PMDEC", "PMELONG", "PMELAT",
    "A1", "M2", "SINI", "EPS1", "EPS2", "TASC",
    "BINARY", "PEPOCH", "POSEPOCH", "EPHEM", "UNITS", "CLK",
)


def model_lines(contents):
    return Counter(tuple(line.split()) for line in contents.splitlines()
                   if line.strip() and not line.lstrip().startswith("#"))


def compare_models(embedded, candidate):
    left = inspect_parameters(embedded, COMPARISON_FIELDS)
    right = inspect_parameters(candidate, COMPARISON_FIELDS)
    values = {}
    for name in COMPARISON_FIELDS:
        if len(left[name]) != 1 or len(right[name]) != 1:
            continue
        original, packaged = left[name][0], right[name][0]
        values[name] = {
            "same_value_token": original["value_token"] == packaged["value_token"],
            "same_trailing_tokens": original["trailing_tokens"] == packaged["trailing_tokens"],
        }
    return {
        "path": candidate["path"],
        "sha256": candidate["sha256"],
        "same_noncomment_tokens": model_lines(embedded["timing_file"]) == model_lines(candidate["timing_file"]),
        "fields": values,
    }


def matrix_diagnostics(values):
    matrix = np.asarray(values, dtype=float)
    tolerance = 1e-8
    if not matrix.size or not np.isfinite(matrix).all():
        return {"status": "empty_or_nonfinite", "absolute_tolerance": tolerance}
    asymmetry = float(np.max(np.abs(matrix - matrix.T)))
    diagonal_error = float(np.max(np.abs(np.diag(matrix) - 1)))
    max_coefficient = float(np.max(np.abs(matrix)))
    minimum_eigenvalue = float(np.linalg.eigvalsh((matrix + matrix.T) / 2)[0])
    return {
        "status": "passes_numerical_checks" if (
            max(asymmetry, diagonal_error, max_coefficient - 1, -minimum_eigenvalue) <= tolerance
        ) else "requires_numerical_review",
        "absolute_tolerance": tolerance,
        "max_asymmetry": asymmetry,
        "max_unit_diagonal_error": diagonal_error,
        "max_absolute_coefficient": max_coefficient,
        "minimum_eigenvalue": minimum_eigenvalue,
    }


def tracked_coefficients(matrix, labels):
    counts = Counter(labels)
    selected = [(i, label) for i, label in enumerate(labels)
                if label in COMPARISON_FIELDS and counts[label] == 1]
    return [
        {"parameters": [left, right], "coefficient": float(matrix[i, j])}
        for offset, (i, left) in enumerate(selected)
        for j, right in selected[offset + 1:]
        if np.isfinite(matrix[i, j])
    ]


def index_correlations(archive_path, inventory):
    archive_sha = file_digest_for_path(archive_path)
    by_name = {}
    for row in inventory["solutions"]:
        if row["source"].get("archive_sha256") != archive_sha:
            continue
        path = PurePosixPath(row["path"])
        key = (path.parts[1], path.stem)
        if key in by_name:
            raise ValueError(f"multiple timing files with key {key}")
        by_name[key] = row
    if not by_name:
        raise ValueError("archive SHA-256 is absent from the supplied timing inventory")
    source = next(iter(by_name.values()))["source"]
    records = []
    with tarfile.open(archive_path, "r|gz") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            if not member.isfile() or not path.name.endswith(MATRIX_SUFFIX) or "correlations" not in path.parts:
                continue
            with archive.extractfile(member) as handle:
                raw = handle.read()
            with h5py.File(BytesIO(raw)) as matrix_file:
                dataset = matrix_file["correlation"]
                attrs = dataset.attrs
                params = attrs["params"]
                if dataset.shape != (len(params), len(params)) or (
                    len(attrs["sigmas"]) != len(params) or len(attrs["units"]) != len(params)
                ):
                    raise ValueError(f"{path}: inconsistent correlation metadata dimensions")
                embedded = read_solution(str(path), attrs["parfile"].encode(), source, inventory["aliases"])
                if normalize_name(attrs["name"]) not in embedded["declared_names"]:
                    raise ValueError(f"{path}: matrix name differs from embedded model")
                candidate = by_name.get((path.parent.name, path.name.removesuffix(MATRIX_SUFFIX)))
                if candidate and candidate["pulsar"] != embedded["pulsar"]:
                    raise ValueError(f"{path}: packaged model identity differs")
                matrix = dataset[...]
                records.append({
                    "pulsar": embedded["pulsar"],
                    "matrix_path": str(path),
                    "matrix_sha256": sha256(raw).hexdigest(),
                    "shape": dataset.shape,
                    "matrix_diagnostics": matrix_diagnostics(matrix),
                    "tracked_coefficients": tracked_coefficients(matrix, params),
                    "matrix_parameters": [
                        {"label": label, "sigma": float(sigma), "units": units}
                        for label, sigma, units in zip(params, attrs["sigmas"], attrs["units"])
                    ],
                    "model_git_hash": attrs["git_hash"],
                    "model_config": attrs["yaml"],
                    "embedded_model": embedded,
                    "packaged_model_comparison": compare_models(embedded, candidate) if candidate else None,
                })
    if not records:
        raise ValueError("no correlation products found in the archive")
    return {
        "source": source, "timing_inventory_manifest_sha256": inventory["manifest_sha256"],
        "aliases": inventory["aliases"],
        "correlations": sorted(records, key=lambda row: row["matrix_path"]),
    }


def file_digest_for_path(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build")
    build.add_argument("archive", type=Path)
    build.add_argument("timing_inventory", type=Path)
    build.add_argument("output", type=Path)
    search = commands.add_parser("search")
    search.add_argument("correlations", type=Path)
    search.add_argument("pulsar")
    args = parser.parse_args()
    try:
        if args.command == "build":
            inventory = json.loads(args.timing_inventory.read_bytes())
            write_inventory(args.output, index_correlations(args.archive, inventory))
        else:
            index = json.loads(args.correlations.read_bytes())
            name = normalize_name(args.pulsar)
            name = index["aliases"].get(name, name)
            print(json.dumps([row for row in index["correlations"] if row["pulsar"] == name], indent=2))
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
