"""Build a PSRCAT discovery roster and report coverage by staged timing inventories."""

import argparse
from collections import Counter
from decimal import Decimal, InvalidOperation
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import tarfile

from database.timing_inventory import normalize_name
from catalog.cluster_positions import cluster_position

FIELD_LIMIT_GAUSS = Decimal("1e11")
DIPOLE_COEFFICIENT = Decimal("3.2e19")
ROSTER_FIELDS = {
    "PSRJ", "PSRB", "P0", "P1", "F0", "F1", "ASSOC", "TYPE", "RAJ", "DECJ",
    "PB", "PBDOT", "FB0", "FB1", "PX", "PMRA", "PMDEC", "PMELONG", "PMELAT",
    "DM", "DIST_DM", "DIST_DM1",
}
DATABASE_MEMBER = "psrcat_tar/psrcat.db"
REFERENCE_MEMBER = "psrcat_tar/psrcat_ref"


def read_release(manifest, archive_path):
    with archive_path.open("rb") as handle:
        if file_digest(handle, "sha256").hexdigest() != manifest["archive_sha256"]:
            raise ValueError("ATNF archive SHA-256 mismatch")
        handle.seek(0)
        with tarfile.open(fileobj=handle, mode="r:gz") as archive:
            with archive.extractfile(DATABASE_MEMBER) as database:
                raw = database.read()
            with archive.extractfile(REFERENCE_MEMBER) as reference_file:
                references = reference_file.read()
    expected_header = f"#CATALOGUE {manifest['version']}".encode()
    if raw.splitlines()[0] != expected_header:
        raise ValueError("ATNF database version mismatch")
    return raw, references


def read_entries(contents):
    fields = {}
    for number, line in enumerate(contents.splitlines(), 1):
        if line.startswith("@"):
            if fields:
                yield fields
                fields = {}
            continue
        columns = line.split()
        if len(columns) < 2 or columns[0] not in ROSTER_FIELDS:
            continue
        key, value, *suffix = columns
        if key in fields:
            raise ValueError(f"Duplicate {key} at line {number}")
        fields[key] = {"value_token": value, "trailing_tokens": suffix, "line": number}
    if fields:
        yield fields


def read_references(contents):
    entries = re.split(r"^\*\*\*(\S+)[ \t]+", contents, flags=re.M)
    references = {}
    for code, entry in zip(entries[1::2], entries[2::2]):
        prefix, separator, citation = entry.partition(":")
        if not separator or prefix.strip() != code or code in references:
            raise ValueError(f"invalid PSRCAT reference entry {code}")
        references[code] = " ".join(citation.split())
    if not references:
        raise ValueError("no references in PSRCAT reference file")
    return references


def dipole_proxy(fields):
    values = {}
    for key in {"P0", "P1", "F0", "F1"} & fields.keys():
        try:
            value = Decimal(fields[key]["value_token"].upper().replace("D", "E"))
        except InvalidOperation:
            continue
        if value.is_finite():
            values[key] = value
    if {"P0", "P1"} <= values.keys():
        inputs = ["P0", "P1"]
        period, derivative = values["P0"], values["P1"]
    elif {"F0", "F1"} <= values.keys() and values["F0"] > 0:
        inputs = ["F0", "F1"]
        period = 1 / values["F0"]
        derivative = -values["F1"] / values["F0"]**2
    else:
        return {"status": "unavailable", "reason": "no complete usable spin pair"}
    if period <= 0 or derivative <= 0:
        return {"status": "unavailable", "reason": "nonpositive period or derivative", "inputs": inputs}
    field = DIPOLE_COEFFICIENT * (period * derivative).sqrt()
    return {
        "status": "below_threshold" if field < FIELD_LIMIT_GAUSS else "at_or_above_threshold",
        "observed_dipole_proxy_gauss": str(field),
        "inputs": inputs,
    }


def build_roster(manifest, archive_path, inventories):
    raw, references = read_release(manifest, archive_path)
    centers_raw = Path(__file__).with_name("cluster-centers.json").read_bytes()
    centers = json.loads(centers_raw)
    # The archive contains legacy non-UTF-8 text.
    entries = list(read_entries(raw.decode("latin-1")))
    aliases = {}
    for fields in entries:
        canonical = normalize_name(fields["PSRJ"]["value_token"])
        for key in {"PSRJ", "PSRB"} & fields.keys():
            alias = normalize_name(fields[key]["value_token"])
            if aliases.setdefault(alias, canonical) != canonical:
                raise ValueError(f"Ambiguous catalog alias {alias}")

    matches = Counter()
    table_matches = Counter()
    outside_roster = set()
    inventory_inputs = []
    verified_aliases = {}
    for path in inventories:
        inventory_raw = path.read_bytes()
        inventory = json.loads(inventory_raw)
        inventory_inputs.append({
            "inventory_sha256": sha256(inventory_raw).hexdigest(),
            "manifest_sha256": inventory["manifest_sha256"],
        })
        for alias, canonical in inventory["aliases"].items():
            known = aliases.get(canonical)
            if known is None:
                continue
            if alias in aliases and aliases[alias] != known:
                raise ValueError(f"timing alias conflicts with PSRCAT: {alias}")
            if verified_aliases.setdefault(alias, known) != known:
                raise ValueError(f"conflicting timing aliases: {alias}")
        for solution in inventory["solutions"]:
            names = {solution["pulsar"], *solution["declared_names"]}
            canonical = {aliases[name] for name in names if name in aliases}
            if len(canonical) > 1:
                raise ValueError(f"Ambiguous timing solution identity: {solution['path']}")
            if canonical:
                matches[canonical.pop()] += 1
            else:
                outside_roster.add(solution["pulsar"])
        for row in inventory.get("table_solutions", []):
            canonical = aliases.get(row["pulsar"])
            if canonical:
                table_matches[canonical] += 1
            else:
                outside_roster.add(row["pulsar"])

    rows = {}
    for fields in entries:
        name = normalize_name(fields["PSRJ"]["value_token"])
        if name in rows:
            raise ValueError(f"Duplicate canonical ATNF name {name}")
        rows[name] = {
            "atnf_fields": fields, "field_screen": dipole_proxy(fields),
            "cluster": cluster_position(fields, centers),
            "timing_files_in_searched_inventories": matches[name],
            "timing_table_columns_in_searched_inventories": table_matches[name],
        }
    coverage = {}
    for name, row in rows.items():
        status = row["field_screen"]["status"]
        counts = coverage.setdefault(status, {
            "roster_count": 0, "with_timing_files": 0, "with_timing_data": 0,
        })
        counts["roster_count"] += 1
        counts["with_timing_files"] += bool(matches[name])
        counts["with_timing_data"] += bool(matches[name] or table_matches[name])
    return {
        "atnf_release": manifest,
        "cluster_centers_sha256": sha256(centers_raw).hexdigest(),
        "database_member": DATABASE_MEMBER,
        "database_sha256": sha256(raw).hexdigest(),
        "reference_member": REFERENCE_MEMBER,
        "reference_sha256": sha256(references).hexdigest(),
        "references": read_references(references.decode("latin-1")),
        "aliases": {**aliases, **verified_aliases},
        "observed_dipole_threshold_gauss": str(FIELD_LIMIT_GAUSS),
        "searched_inventories": inventory_inputs,
        "outside_atnf_candidates": sorted(outside_roster),
        "coverage_by_field_screen": coverage,
        "pulsars": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("inventories", nargs="*", type=Path)
    args = parser.parse_args()
    try:
        manifest = json.loads(args.manifest.read_bytes())
        roster = build_roster(manifest, args.archive, args.inventories)
    except (OSError, ValueError, KeyError, tarfile.TarError) as error:
        parser.error(str(error))
    print(json.dumps(roster, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
