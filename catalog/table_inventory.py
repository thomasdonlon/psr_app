"""Build a timing inventory from curated transcriptions of publication tables."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from database.timing_inventory import manifest_aliases, normalize_name, write_inventory


def build_tables(raw):
    solutions = []
    seen = set()
    digest = sha256(raw).hexdigest()
    manifest = json.loads(raw)
    aliases = manifest_aliases(manifest)
    for table in manifest["tables"]:
        pulsar = normalize_name(table["pulsar"])
        pulsar = aliases.get(pulsar, pulsar)
        columns = table["columns"]
        labels = {column["label"] for column in columns}
        if len(labels) != len(columns) or not labels:
            raise ValueError("table column labels must be nonempty and unique")
        for index, column in enumerate(columns):
            fields = {}
            for name, units, *values in table["rows"]:
                if name in fields or len(values) != len(columns):
                    raise ValueError(f"{table['table']}: duplicate field or wrong column count for {name}")
                value = values[index]
                cell = value if isinstance(value, dict) else {"reported": value}
                if cell.get("source_column") and cell["source_column"] not in labels:
                    raise ValueError(f"{table['table']}: unknown source column for {name}")
                fields[name] = {**cell, "units": units}
            key = (table["publication"], table["table"], pulsar, column["label"])
            if key in seen:
                raise ValueError(f"duplicate timing table column {key}")
            seen.add(key)
            solutions.append({
                "source_type": "publication_table",
                "pulsar": pulsar,
                "publication": table["publication"],
                "artifact_url": table["artifact_url"],
                "table": table["table"],
                "transcription_sha256": digest,
                "column": column,
                "context": table.get("context", {}),
                "fields": fields,
            })
    if not solutions:
        raise ValueError("no timing table columns found")
    return {
        "schema_version": 1,
        "manifest_sha256": digest,
        "aliases": aliases,
        "solutions": [],
        "table_solutions": solutions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transcription", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        write_inventory(args.output, build_tables(args.transcription.read_bytes()))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
