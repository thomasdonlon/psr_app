"""Index retained compiled releases for read-only display and exact downloads."""
from catalog.csv_support import dict_reader

from hashlib import sha256
import csv
from io import StringIO
import json
from pathlib import Path
import re
from database.timing_inventory import normalize_name


def science_records(raw, version):
    """Validate CSV and embedded-JSON structure without interpreting scientific values."""
    reader = dict_reader(StringIO(raw.decode()), strict=True)
    columns = reader.fieldnames or []
    if 'pulsar' not in columns or len(columns) != len(set(columns)):
        raise ValueError(f'{version}: science CSV has missing or duplicate column names')
    try:
        rows = list(reader)
    except csv.Error as error:
        raise ValueError(f'{version}: malformed science CSV') from error
    names = set()
    def invalid_constant(value):
        raise ValueError(f'nonstandard JSON constant {value}')
    for row in rows:
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f'{version}: science CSV row does not match its columns')
        name = normalize_name(row['pulsar'])
        if not name or name in names:
            raise ValueError(f'{version}: science CSV contains missing or duplicate pulsar identifiers')
        names.add(name)
        for key,value in row.items():
            if value and (key.endswith('provenance_json') or key == 'acceleration_context_json'):
                try:
                    parsed = json.loads(value, parse_constant=invalid_constant)
                except (ValueError, TypeError) as error:
                    raise ValueError(f'{version}: invalid embedded JSON in {key} for {name}') from error
                if key.endswith('provenance_json') and not isinstance(parsed,dict):
                    raise ValueError(f'{version}: {key} must contain an object for {name}')
                if key == 'acceleration_context_json' and not isinstance(parsed,(dict,list)):
                    raise ValueError(f'{version}: acceleration context must contain an object or array')
    return columns, rows


def release_index(active=None, archive=None):
    paths = ([Path(active)] if active else [])
    if archive:
        root = Path(archive)
        if not root.is_dir():
            raise ValueError('configured release archive must be an existing directory')
        paths.extend(sorted(path.parent for path in root.glob('*/release.json')))
    releases = {}
    for path in dict.fromkeys(p.resolve() for p in paths):
        metadata_raw = (path / 'release.json').read_bytes()
        metadata = json.loads(metadata_raw)
        version = metadata['version']
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', version):
            raise ValueError('invalid compiled release version')
        if version in releases:
            raise ValueError(f'duplicate compiled release version: {version}')
        files = {'release.json':metadata_raw, 'science.csv':(path / 'science.csv').read_bytes()}
        if sha256(files['science.csv']).hexdigest() != metadata['science_csv_sha256']:
            raise ValueError(f'{version}: science CSV checksum mismatch')
        columns, rows = science_records(files['science.csv'],version)
        dictionary = None
        if expected := metadata.get('data_dictionary_sha256'):
            files['data-dictionary.json'] = (path / 'data-dictionary.json').read_bytes()
            if sha256(files['data-dictionary.json']).hexdigest() != expected:
                raise ValueError(f'{version}: data dictionary checksum mismatch')
            dictionary = json.loads(files['data-dictionary.json'])
            if dictionary.get('release_version') != version:
                raise ValueError(f'{version}: data dictionary belongs to a different release')
            descriptions = dictionary.get('columns')
            if not isinstance(descriptions,list) or any(not isinstance(column,dict) or
                    not isinstance(column.get('name'),str) or not isinstance(column.get('description'),str)
                    for column in descriptions):
                raise ValueError(f'{version}: invalid data dictionary columns')
            names = [column['name'] for column in descriptions]
            if len(names)!=len(set(names)) or set(names)!=set(columns):
                raise ValueError(f'{version}: data dictionary and science CSV columns differ')
        def companion(filename):
            target = path / filename
            if (Path(filename).name != filename or filename in files
                    or not target.resolve().is_relative_to(path)):
                raise ValueError(f'{version}: unsafe or duplicate companion filename')
            files[filename] = target.read_bytes()
            return files[filename]

        if distance := metadata.get('dm_distances'):
            raw = companion(distance['file'])
            if sha256(raw).hexdigest() != distance['sha256']:
                raise ValueError(f'{version}: supplemental distance checksum mismatch')
        if joint := metadata.get('joint_uncertainty'):
            from catalog.joint_uncertainty import verify_companion

            draws = companion(joint['draws'])
            summary = companion(joint['summary'])
            verify_companion(metadata_raw, files['science.csv'], draws, summary)
        releases[version] = {'metadata':metadata, 'files':files, 'columns':columns, 'rows':rows, 'dictionary':dictionary,
                             'active':bool(active and path == Path(active).resolve())}
    return releases
