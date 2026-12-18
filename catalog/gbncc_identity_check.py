"""Verify GBNCC IX provisional identities against published Tables 1 and 2.

This checks source association only, using decimal rounding precision rather than
physical error bars. It neither converts time systems nor adopts timing fits.
"""
import argparse
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import tarfile

from database.timing_inventory import inspect_parameters, read_solution, write_inventory


class TableCells(HTMLParser):
    """Read visible table cells; omit TeX annotations, footnotes and phantom padding."""
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.cell = None
        self.text = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if self.skip:
            self.skip += 1
        elif tag in {'annotation', 'sup'} or 'ltx_phantom' in attrs.get('class', ''):
            self.skip = 1
        elif tag == 'td':
            self.cell = attrs.get('id')
            self.text = []

    def handle_endtag(self, tag):
        if self.skip:
            self.skip -= 1
        elif tag == 'td' and self.cell:
            self.cells[self.cell] = ''.join(self.text).strip().replace('−', '-')
            self.cell = None

    def handle_data(self, data):
        if self.cell and not self.skip:
            self.text.append(data)


def printed_match(reported, original):
    """Match to half the last printed decimal place; uncertainty digits aren't a tolerance."""
    match = re.fullmatch(r'([+-]?\d+(?:\.\d+)?)(?:\(\d+\))?', reported.strip())
    if not match:
        raise ValueError(f'unsupported printed identity token: {reported}')
    value = Decimal(match[1])
    try:
        actual = Decimal(original.upper().replace('D', 'E'))
    except InvalidOperation as error:
        raise ValueError('invalid original identity token') from error
    return actual.is_finite() and abs(actual - value) <= Decimal(5).scaleb(value.as_tuple().exponent - 1)


def check(html_raw, archive, manifest):
    parser = TableCells()
    parser.feed(html_raw.decode('utf-8'))
    tables = {}
    for cell, token in parser.cells.items():
        match = re.fullmatch(r'S4.T([12])\.3\.(\d+)\.(\d+)', cell)
        if match:
            table, row, column = map(int, match.groups())
            tables.setdefault(table, {}).setdefault(row, {})[column] = (cell, token)
    positions, frequencies = {}, {}
    for table, target in ((1, frequencies), (2, positions)):
        for cells in tables.get(table, {}).values():
            name = cells.get(1, ('', ''))[1]
            if re.fullmatch(r'J\d{4}[+-]\d{4}', name):
                if name in target:
                    raise ValueError(f'duplicate published identity: {name}')
                target[name] = cells
    # The v1 position table includes J2319+6411, absent from its spin table.
    if len(positions) != 39 or len(frequencies) != 38:
        raise ValueError(f'unexpected published table sizes: {len(positions)}, {len(frequencies)}')
    release = manifest['releases'][0]
    if sha256(archive.read_bytes()).hexdigest() != release['archive_sha256']:
        raise ValueError('archive checksum mismatch')
    verified, pending = [], []
    with tarfile.open(archive) as handle:
        candidates = [*manifest.get('verified_identity_associations', []),
                      *manifest.get('held_identity_associations', []), *manifest['pending_identity_associations']]
        paths = set()
        for candidate in candidates:
            entry = {key: candidate[key] for key in ('path', 'declared_names', 'pulsar', 'sha256', 'git_blob_sha1', 'expected_filename_identity')}
            if entry['path'] in paths:
                raise ValueError('duplicate candidate path')
            paths.add(entry['path'])
            name = entry['expected_filename_identity']
            if name not in positions or name not in frequencies:
                pending.append({**entry, 'reason': 'no identity row in published Tables 1 and 2'})
                continue
            raw = handle.extractfile(release['root'] + '/' + entry['path']).read()
            if sha256(raw).hexdigest() != entry['sha256']:
                raise ValueError(f"model checksum mismatch: {entry['path']}")
            model = read_solution(entry['path'], raw, {}, {})
            if model['declared_names'] != entry['declared_names']:
                raise ValueError(f"declared identity mismatch: {entry['path']}")
            fields = inspect_parameters(model, ('ELONG', 'ELAT', 'F0'))
            comparisons = []
            for parameter, cell in (('ELONG', positions[name][2]), ('ELAT', positions[name][3]), ('F0', frequencies[name][2])):
                hits = fields[parameter]
                if len(hits) != 1:
                    raise ValueError(f'{name}: ambiguous {parameter}')
                comparisons.append({'parameter': parameter, 'published_cell': cell[0], 'reported': cell[1],
                                    'original': hits[0], 'matches_printed_precision': printed_match(cell[1], hits[0]['value_token'])})
            row = {**entry, 'comparisons': comparisons}
            if all(c['matches_printed_precision'] for c in comparisons):
                verified.append({**row, 'status': 'published_coordinates_and_frequency_match'})
            else:
                pending.append({**row, 'reason': 'published and archived values do not all match printed precision'})
    return {'paper': 'https://arxiv.org/html/2312.07471v1', 'paper_sha256': sha256(html_raw).hexdigest(),
            'archive_sha256': release['archive_sha256'], 'generator_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
            'verified': sorted(verified, key=lambda row: row['path']),
            'pending': sorted(pending, key=lambda row: row['path']),
            'scope': 'Source identity evidence only; raw models unchanged, no physical tolerance or fit adoption.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paper', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        if args.output.resolve() in {p.resolve() for p in (args.paper, args.archive, args.manifest)}:
            raise ValueError('output must be separate from inputs')
        write_inventory(args.output, check(args.paper.read_bytes(), args.archive, json.loads(args.manifest.read_bytes())))
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
