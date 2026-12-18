"""Reassess saved date-window leads against a new snapshot without repeating searches."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from catalog import recent_discovery as discovery
from database.timing_inventory import write_inventory


def reassess(snapshot, run, output):
    if any(output.resolve().is_relative_to(root.resolve()) for root in (snapshot, run)):
        raise ValueError('output must stay outside both snapshot and saved discovery run')
    verification = discovery.verify_snapshot(snapshot)
    state_raw = (run / 'run.json').read_bytes()
    state = json.loads(state_raw)
    roster = json.loads((snapshot / 'discovery-roster.json').read_bytes())
    timing = json.loads((snapshot / 'timing.json').read_bytes())
    packet = discovery.build_queue(state['configuration'], state, run, roster, timing)
    config = packet.pop('configuration')
    packet['search_configuration'] = config
    packet['assessment_snapshot'] = {
        'snapshot_manifest_sha256':verification['snapshot_manifest_sha256'],
        'timing_sha256':verification['files_sha256']['timing.json'],
        'roster_sha256':verification['files_sha256']['discovery-roster.json']}
    packet['discovery_run_sha256'] = sha256(state_raw).hexdigest()
    packet['reassessment_generator_sha256'] = sha256(Path(__file__).read_bytes()).hexdigest()
    packet['scope'] = 'Only roster and indexed-source associations change; provider results, dates and incomplete search status are preserved. No source verification or scientific adoption is inferred.'
    write_inventory(output, packet)
    return packet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('run', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        reassess(args.snapshot, args.run, args.output)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
