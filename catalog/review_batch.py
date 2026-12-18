"""Prepare and apply one editable review packet for PAD fit decisions."""

import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from catalog.batch_accelerations import from_decisions, write_csv
from catalog.fit_proposals import build_proposals
from catalog.grouped_review import build_grouped
from catalog.sample_review import build_packet
from database.timing_inventory import write_inventory

COLUMNS = ("proposals_sha256", "pulsar", "method", "shortlisted_options",
           "review_flags", "decision", "option_number", "rationale")
APPROVALS = Path(__file__).with_name("approved-review-rules.json")


def prepare(primary, directory, approvals=APPROVALS):
    if directory.exists():
        raise FileExistsError(f"choose a new review packet directory: {directory}")
    primary_raw, approvals_raw = primary.read_bytes(), approvals.read_bytes()
    with TemporaryDirectory(dir=directory.parent, prefix=".pad-review-packet-") as temporary:
        stage = Path(temporary) / "packet"
        prepare_contents(primary_raw, stage, approvals_raw)
        stage.rename(directory)


def prepare_contents(primary_raw, directory, approvals_raw):
    sample = build_packet(primary_raw)
    directory.mkdir()
    (directory / "rule-approvals.json").write_bytes(approvals_raw)
    sample_path = directory / "sample-review.json"
    proposal_path = directory / "fit-proposals.json"
    write_inventory(sample_path, sample)
    sample_raw = sample_path.read_bytes()
    grouped = build_grouped(sample_raw, json.loads(approvals_raw))
    write_inventory(directory / "grouped-review.json", grouped)
    write_inventory(directory / "rule-decisions.json", {
        name: entry["decision"] or {"rule_sha256": entry["rule_sha256"], "decision": "", "rationale": ""}
        for name, entry in grouped["rules"].items()
    })
    proposals = build_proposals(sample_raw)
    write_inventory(proposal_path, proposals)
    fingerprint = sha256(proposal_path.read_bytes()).hexdigest()
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=COLUMNS)
    writer.writeheader()
    for name, methods in proposals["pulsars"].items():
        for method, entry in methods.items():
            shortlisted = [str(index) for index, option in enumerate(entry["options"], 1)
                           if option["identity"] in entry["intact_fit_shortlist"]]
            writer.writerow({
                "proposals_sha256": fingerprint, "pulsar": name, "method": method,
                "shortlisted_options": " ".join(shortlisted),
                "review_flags": " | ".join(entry["review_flags"]),
            })
    write_csv(directory / "decisions.csv", output.getvalue())
    write_inventory(directory / "packet.json", {
        "primary_review_sha256": sha256(primary_raw).hexdigest(),
        "rule_approvals_sha256": sha256(approvals_raw).hexdigest(),
        "files_sha256": {name: sha256((directory / name).read_bytes()).hexdigest()
                         for name in ("sample-review.json", "fit-proposals.json", "grouped-review.json", "rule-approvals.json")},
        "editable_files": ["decisions.csv", "rule-decisions.json"],
        "scope": "Recorded rule approvals are reused; candidate source requirements and individual fit decisions still need evidence.",
    })


def verify_packet(directory):
    """Check immutable review evidence while leaving decision sheets editable."""
    raw = {name: (directory / name).read_bytes()
           for name in ("sample-review.json", "fit-proposals.json")}
    metadata = directory / "packet.json"
    if not metadata.exists():
        return raw  # Older packets retain the proposal/sample checks in from_decisions.
    raw["packet.json"] = metadata.read_bytes()
    packet = json.loads(raw["packet.json"])
    pins = packet["files_sha256"]
    if not {"sample-review.json", "fit-proposals.json", "grouped-review.json"} <= pins.keys():
        raise ValueError("review packet is missing immutable evidence")
    for name, fingerprint in pins.items():
        if Path(name).name != name or name in {".", "..", "packet.json", "decisions.csv", "rule-decisions.json"}:
            raise ValueError("unsafe immutable review packet member")
        raw[name] = (directory / name).read_bytes()
        if sha256(raw[name]).hexdigest() != fingerprint:
            raise ValueError(f"review packet checksum mismatch: {name}")
    sample = json.loads(raw["sample-review.json"])
    if sample["primary_review_sha256"] != packet["primary_review_sha256"]:
        raise ValueError("review packet primary review mismatch")
    for name in ("fit-proposals.json", "grouped-review.json"):
        entry = json.loads(raw[name])
        if (entry["sample_review_sha256"] != sha256(raw["sample-review.json"]).hexdigest()
                or entry["timing_sha256"] != sample["timing_sha256"]):
            raise ValueError(f"review packet input association mismatch: {name}")
    if "rule-approvals.json" in raw:
        if sha256(raw["rule-approvals.json"]).hexdigest() != packet["rule_approvals_sha256"]:
            raise ValueError("review packet rule approvals mismatch")
        expected = build_grouped(raw["sample-review.json"], json.loads(raw["rule-approvals.json"]))
        if expected != json.loads(raw["grouped-review.json"]):
            raise ValueError("review packet grouped rules mismatch")
    return raw


def apply(directory, sheet, output):
    if output.exists():
        raise FileExistsError(f"choose a new applied review directory: {output}")
    evidence = verify_packet(directory)
    proposal_raw = evidence["fit-proposals.json"]
    proposals = json.loads(proposal_raw)["pulsars"]
    fingerprint = sha256(proposal_raw).hexdigest()
    rows = []
    sheet_raw = sheet.read_bytes()
    with io.StringIO(sheet_raw.decode("utf-8-sig"), newline="") as handle:
        reader = csv.DictReader(handle)
        if not set(COLUMNS) <= set(reader.fieldnames or ()):
            raise ValueError("decision sheet is missing required columns")
        for row in reader:
            if row["proposals_sha256"] != fingerprint:
                raise ValueError("decision sheet belongs to a different proposal packet")
            name, method = row["pulsar"], row["method"]
            decision, number, rationale = (row[key].strip() for key in ("decision", "option_number", "rationale"))
            if not (decision or number or rationale):
                continue
            record = {"pulsar": name, "method": method, "decision": decision, "rationale": rationale}
            if decision == "adopt_intact_fit":
                options = proposals[name][method]["options"]
                if not number.isascii() or not number.isdecimal() or not 1 <= int(number) <= len(options):
                    raise ValueError(f"invalid option number for {name} {method}")
                record["identity"] = options[int(number) - 1]["identity"]
            elif number:
                raise ValueError(f"unexpected option number for {name} {method}")
            rows.append(record)
    if not rows:
        raise ValueError("decision sheet contains no decisions")
    decisions = {"proposals_sha256": fingerprint, "decisions": rows}
    raw = json.dumps(decisions, sort_keys=True).encode()
    data = from_decisions(evidence["sample-review.json"], proposal_raw, raw)
    with TemporaryDirectory(dir=output.parent, prefix=".pad-applied-review-") as temporary:
        stage = Path(temporary) / "review"
        stage.mkdir()
        (stage / "decisions.json").write_bytes(raw)
        write_csv(stage / "batch-accelerations.csv", data)
        write_inventory(stage / "applied-review.json", {
            "packet_files_sha256": {name: sha256(content).hexdigest() for name, content in evidence.items()},
            "decision_sheet_sha256": sha256(sheet_raw).hexdigest(),
            "files_sha256": {name: sha256((stage / name).read_bytes()).hexdigest()
                             for name in ("decisions.json", "batch-accelerations.csv")},
            "generator_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        })
        stage.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("prepare")
    create.add_argument("primary_review", type=Path)
    create.add_argument("directory", type=Path)
    create.add_argument("--approvals", type=Path, default=APPROVALS,
                        help="reuse checksum-matched recorded rule decisions (default: approved project rules)")
    use = commands.add_parser("apply")
    use.add_argument("directory", type=Path)
    use.add_argument("sheet", type=Path)
    use.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            prepare(args.primary_review, args.directory, args.approvals)
        else:
            apply(args.directory, args.sheet, args.output)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
