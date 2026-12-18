"""Read-only access to a staged timing and correlation snapshot."""
from catalog.csv_support import dict_reader


from collections import defaultdict
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from flask import abort, render_template, request, send_file, url_for

from database.timing_inventory import (
    export_parameters, inspect_parameters, model_parameters, normalize_name, resolve_lineage, solution_key,
)
from .cluster_positions import cluster_position
from .literature_discovery import catalog_candidates
from .display import acceleration_details, comparison_fields, matching_fit_number, recorded_joint_intervals
from .release_browser import release_index
from .map_products import load_products

TIMING_FIELDS = (
    "F0", "F1", "F2", "P0", "P1", "BINARY", "PB", "PBDOT", "A1", "TASC", "ECC",
    "EPS1", "EPS2", "M2", "SINI", "PX", "RAJ", "DECJ", "ELONG", "ELAT",
    "PMRA", "PMDEC", "PMELONG", "PMELAT", "DM", "PEPOCH", "POSEPOCH",
    "EPHEM", "UNITS", "CLK", "CLOCK", "ECL", "START", "FINISH",
    "FB0", "FB1", "OM", "OMDOT", "GAMMA", "M1", "MTOT", "H3", "H4", "STIG", "VARSIGMA", "KIN", "XPBDOT",
)
SOURCE_NAMES = {
    "https://doi.org/10.3847/1538-4357/aab61d": "GBNCC II · Kawash et al. 2018",
    "https://doi.org/10.3847/1538-4357/ab0d21": "GBNCC IV · Aloisi et al. 2019",
    "https://doi.org/10.3847/1538-4357/ac142b": "GBNCC VI · Agazie et al. 2021",
    "https://doi.org/10.3847/1538-4357/ad11f0": "GBNCC IX · McEwen et al. 2024",
    "https://doi.org/10.3847/1538-4357/aabf8a": "GBNCC III · Lynch et al. 2018",
    "https://doi.org/10.3847/1538-4357/acb43f": "GBNCC VII · Swiggum et al. 2023",
    "https://doi.org/10.3847/1538-4357/aceef7": "GBNCC VIII · Fiore et al. 2023",
    "https://doi.org/10.1051/0004-6361/202142741": "van der Wateren et al. 2022",
    "https://doi.org/10.3847/1538-4357/ae3d95": "Cromartie et al. 2026",
    "https://doi.org/10.1088/1674-4527/ada3b8": "FAST GPPS binary survey",
    "https://doi.org/10.1093/mnras/stac1305": "Arecibo and FAST follow-up",
    "https://doi.org/10.1093/mnras/stae2572": "MeerKAT PTA 4.5-year",
    "https://doi.org/10.1093/mnras/stae937": "MeerTime Thousand Pulsar Array",
    "https://doi.org/10.1051/0004-6361/202449303": "Padmanabh et al. 2024 · Terzan 5",
    "https://doi.org/10.1093/mnras/stae816": "Vleeschower et al. 2024 · M62",
    "https://doi.org/10.3847/2041-8213/acda9a": "NANOGrav 15-yr",
    "https://www.aanda.org/articles/aa/full_html/2023/10/aa46841-23/aa46841-23.html": "EPTA DR2",
    "https://doi.org/10.1017/pasa.2022.46": "InPTA DR1",
    "https://doi.org/10.1017/pasa.2023.36": "Parkes PTA DR3",
    "https://doi.org/10.1017/pasa.2025.10066": "InPTA DR2",
    "https://arxiv.org/abs/2512.20455": "InPTA DR2 noise analysis",
    "https://doi.org/10.1046/j.1365-8711.2003.06392.x": "Freire et al. 2003",
    "https://doi.org/10.1093/mnras/stx1533": "Freire et al. 2017",
    "https://doi.org/10.3847/2041-8213/adc25e": "Saffer et al. 2025",
    "https://doi.org/10.3847/1538-4357/ab357e": "Nieder et al. 2019",
    "https://doi.org/10.1103/PhysRevX.11.041050": "Kramer et al. 2021",
    "https://doi.org/10.1051/0004-6361/202244654": "Geyer et al. 2023",
    "https://doi.org/10.1126/science.1132305": "Kramer et al. 2006",
    "https://doi.org/10.1051/0004-6361/202141450": "Guo et al. 2021",
    "https://doi.org/10.1051/0004-6361:200810076": "Janssen et al. 2008",
    "https://doi.org/10.3847/1538-4357/acee67": "Fermi LAT 3PC",
    "https://doi.org/10.3847/0004-637x/829/1/55": "Weisberg & Huang 2016",
    "https://doi.org/10.1093/mnras/stw483": "Desvignes et al. 2016",
    "https://doi.org/10.1093/mnras/staa874": "Bak Nielsen et al. 2020",
    "https://doi.org/10.1093/mnras/stag406": "TRAPUM UHF",
    "https://doi.org/10.1093/mnras/stae211": "Dodge et al. 2024",
    "https://doi.org/10.1093/mnras/stz2857": "IPTA DR2",
    "https://arxiv.org/abs/2611.07363v3": "Liu et al. 2026",
    "https://doi.org/10.3847/2041-8213/ae157c": "Zhang et al. 2025",
}


def load_json(path):
    return json.loads(Path(path).read_bytes())


def text_file(text, name, mimetype="text/plain"):
    return send_file(BytesIO(text.encode("utf-8")), mimetype=mimetype, as_attachment=True, download_name=name)


def timing_role(record):
    source = record.get("source", {})
    if source.get("publication") == "https://doi.org/10.1093/mnras/stae937":
        return "Full timing model" if record["path"].endswith("_full.par") else "Simplified timing model"
    if source.get("publication") == "https://doi.org/10.3847/1538-4357/acee67":
        if record["path"].endswith("_Beyond3PC.par"):
            return "Beyond 3PC ephemeris"
        return "3PC phase ephemeris"
    if source.get("publication") == "https://doi.org/10.1093/mnras/stz2857":
        timescale = "TDB" if record["path"].endswith(".IPTADR2.TDB.par") else "TCB"
        return f"{source['version']} · {timescale}"
    if source.get("publication") != "https://doi.org/10.3847/2041-8213/acda9a":
        return None
    directory = PurePosixPath(record["path"]).parts[1:-1]
    return {
        ("narrowband", "par"): "Primary narrowband fit",
        ("wideband", "par"): "Primary wideband fit",
        ("narrowband", "alternate", "tempo2"): "Alternate TEMPO2 model",
        ("narrowband", "alternate", "predictive"): "Predictive ephemeris for folding",
        ("narrowband", "alternate", "NoRedNoisePars"): "Alternate no-red-noise model",
    }.get(directory)


def source_display(record, publication_status):
    source = record.get("source", record)
    link = urlsplit(source["artifact_url"])
    parts = PurePosixPath(link.path).parts
    version = source.get("version", "")
    release_label, release_url = version, source["artifact_url"]
    edition = ""
    if link.hostname == "zenodo.org" and len(parts) >= 3 and parts[1] == "records" and parts[2].isdigit():
        release_label = f"Zenodo {parts[2]}"
        release_url = f"https://zenodo.org/records/{parts[2]}"
        if ", " in version:
            edition = version.split(", ", 1)[1]
    return {
        "name": SOURCE_NAMES.get(source["publication"], version or record.get("table")),
        "edition": edition,
        "release_label": release_label,
        "release_url": release_url,
        "publication_status": publication_status.get(source["publication"], {}),
    }


def register_catalog(app):
    timing_path = Path(app.config["TIMING_INVENTORY"])
    verification = None
    if timing_path.name == "timing.json" and (timing_path.parent / "snapshot.json").exists():
        from catalog.snapshot_check import verify_snapshot

        verification = verify_snapshot(timing_path.parent)
    elif timing_path.name == "timing.json" and (timing_path.parent / "audit.json").exists():
        from catalog.snapshot_check import verify_source_audit

        verification = verify_source_audit(timing_path.parent)
    raw = timing_path.read_bytes()
    inventory = json.loads(raw)
    snapshot_id = sha256(raw).hexdigest()
    if verification and snapshot_id != verification['files_sha256']['timing.json']:
        raise ValueError('timing inventory changed after snapshot verification')
    supporting_inputs = {}

    def supporting_index(config_key, filename):
        explicit = app.config.get(config_key)
        path = Path(explicit) if explicit else timing_path.with_name(filename)
        if not explicit and not path.is_file():
            return None
        data = path.read_bytes()
        fingerprint = sha256(data).hexdigest()
        if verification and fingerprint != verification['files_sha256'].get(filename):
            raise ValueError(f'{filename}: configured index differs from the verified snapshot')
        supporting_inputs[filename] = fingerprint
        return json.loads(data)
    lineage = {}
    if (lineage_data := supporting_index("FIELD_LINEAGE", "field-lineage.json")) is not None:
        lineage = resolve_lineage(inventory, inventory, lineage_data)
    groups = defaultdict(list)
    for record in inventory["solutions"] + inventory.get("table_solutions", []):
        groups[record["pulsar"]].append(record)
    aliases = inventory["aliases"]
    aliases_by_name = defaultdict(list)
    for alias, canonical in aliases.items():
        if alias != canonical:
            aliases_by_name[canonical].append(alias)

    centers = load_json(Path(__file__).with_name("cluster-centers.json"))
    roster_data = supporting_index("DISCOVERY_ROSTER", "discovery-roster.json") or {}
    if "searched_inventories" in roster_data and not any(
        item["inventory_sha256"] == snapshot_id for item in roster_data["searched_inventories"]
    ):
        raise ValueError("discovery roster and timing inventory use different snapshots")
    roster = roster_data.get("pulsars", {})
    roster_aliases_by_name = defaultdict(list)
    for alias, name in roster_data.get("aliases", {}).items():
        roster_aliases_by_name[name].append(alias)

    @app.context_processor
    def catalog_context():
        return {"has_discovery_coverage": bool(roster)}
    clusters = {}
    for name, row in roster.items():
        cluster = row.get("cluster") or cluster_position(row["atnf_fields"], centers)
        if cluster:
            clusters[aliases.get(name, name)] = {
                **cluster, "pulsar_position_catalog": roster_data.get("atnf_release"),
            }
    for name, records in groups.items():
        if name not in clusters and any(
            row.get("source", {}).get("artifact_url", "").startswith(
                "https://www3.mpifr-bonn.mpg.de/staff/pfreire/47Tuc/"
            ) for row in records
        ):
            clusters[name] = {"id": "47Tuc", "label": centers["47Tuc"]["label"]}

    correlations = defaultdict(list)
    if (correlation_data := supporting_index("CORRELATION_INVENTORY", "correlations.json")) is not None:
        for record in correlation_data["correlations"]:
            correlations[record["pulsar"]].append(record)
    reference = load_json(Path(__file__).with_name("donlon-v3-accelerations.json"))
    reference_methods = ("binary", "spin")
    release = None
    data_dictionary = None
    dm_distances = None
    joint_downloads = {}
    joint_summary = {}
    science_rows = []
    retained_releases = release_index(app.config.get('ACCELERATION_RELEASE'), app.config.get('ACCELERATION_RELEASES'))
    active = next((entry for entry in retained_releases.values() if entry['active']), None)
    if active:
        release = active['metadata']
        release_raw = active['files']['release.json']
        science_csv = active['files']['science.csv']
        if release['inputs']['timing'] != snapshot_id:
            raise ValueError('PAD acceleration release and timing inventory use different snapshots')
        data_dictionary = active['files'].get('data-dictionary.json')
        if dm := release.get('dm_distances'):
            dm_distances = active['files'][dm['file']]
        if joint := release.get('joint_uncertainty'):
            draws = active['files'][joint['draws']]
            summary = active['files'][joint['summary']]
            joint_summary = json.loads(summary)
            joint_downloads = {'joint-draws.csv':(draws,'text/csv'),
                               'joint-uncertainty.json':(summary,'application/json')}
        science_rows = active['rows']
        required = {f'{method}_{field}' for method in ('binary','spin')
                    for field in ('acceleration_mm_s_yr','uncertainty_mm_s_yr')}
        if not required <= set(active['columns']):
            raise ValueError('active science CSV is missing acceleration or uncertainty columns')

    catalog_names = set(groups)
    acceleration_dataset_sha256 = (release['science_csv_sha256'] if release else
        sha256(Path(__file__).with_name('donlon-v3-accelerations.json').read_bytes()).hexdigest())
    compiled_maps = load_products(app.config.get('COMPILED_MAPS'), snapshot_id, acceleration_dataset_sha256)

    @app.get('/maps')
    def catalog_maps():
        return render_template('catalog/maps.html', products=compiled_maps, snapshot_id=snapshot_id,
                               acceleration_sha256=acceleration_dataset_sha256)

    @app.get('/maps/<identifier>')
    def catalog_map_detail(identifier):
        if identifier not in compiled_maps:
            abort(404)
        return render_template('catalog/map.html', identifier=identifier, product=compiled_maps[identifier])

    @app.get('/maps/<identifier>/plot')
    @app.get('/maps/<identifier>/download', endpoint='catalog_map_download')
    def catalog_map_plot(identifier):
        if identifier not in compiled_maps:
            abort(404)
        product = compiled_maps[identifier]
        return send_file(BytesIO(product['data']), mimetype=product['mimetype'],
                         as_attachment=request.path.endswith('/download'),
                         download_name=product['record']['file'])

    @app.get('/maps/<identifier>/provenance.json')
    def catalog_map_provenance(identifier):
        if identifier not in compiled_maps:
            abort(404)
        product = compiled_maps[identifier]
        evidence = {key:product[key] for key in ('record','inputs','manifest_sha256')}
        return text_file(json.dumps(evidence,indent=2), f'{identifier}-provenance.json','application/json')


    @app.get('/releases')
    def catalog_releases():
        return render_template('catalog/releases.html', releases=retained_releases)

    @app.get('/releases/<version>')
    def catalog_release_detail(version):
        if version not in retained_releases:
            abort(404)
        return render_template('catalog/release.html', version=version, entry=retained_releases[version])

    @app.get('/releases/<version>/dictionary')
    def catalog_release_dictionary_page(version):
        if version not in retained_releases or retained_releases[version]['dictionary'] is None:
            abort(404)
        return render_template('catalog/dictionary.html',version=version,
                               dictionary=retained_releases[version]['dictionary'])

    @app.get('/releases/compare')
    def catalog_release_compare():
        versions = list(retained_releases)
        if not versions:
            abort(404)
        left = request.args.get('left', versions[0])
        right = request.args.get('right', versions[-1])
        if left not in retained_releases or right not in retained_releases:
            abort(404)
        tables = []
        for version in (left, right):
            rows = retained_releases[version]['rows']
            tables.append({row['pulsar']:row for row in rows})
        query = request.args.get('q','').strip()
        names = [name for name in sorted(set(tables[0]) | set(tables[1])) if normalize_name(query) in normalize_name(name)]
        changed = request.args.get('changed') == '1'
        if changed:
            names = [name for name in names if tables[0].get(name)!=tables[1].get(name)]
        pagination = page_rows(names)
        shown = pagination.pop('rows')
        return render_template('catalog/release_compare.html', releases=retained_releases,
                               left=left, right=right, tables=tables, names=shown,
                               query=query, changed=changed, **pagination)

    @app.get('/releases/<version>/files/<filename>')
    def catalog_release_file(version, filename):
        entry = retained_releases.get(version)
        if not entry or filename not in entry['files']:
            abort(404)
        return send_file(BytesIO(entry['files'][filename]), as_attachment=True,
                         download_name=f'pad-{version}-{filename}',
                         mimetype='text/csv' if filename.endswith('.csv') else 'application/json')
    acceleration_rows = science_rows if release else reference["binary"] + reference["spin"]
    for row in acceleration_rows:
        name = normalize_name(row["pulsar"])
        catalog_names.add(aliases.get(name, name))
    cluster_labels = {clusters[name]["id"]: clusters[name]["label"] for name in catalog_names & clusters.keys()}
    environments = {
        "field": "Field pulsars", "all_clusters": "All clusters", "full": "Full catalog",
        **{f"cluster:{key}": label for key, label in sorted(cluster_labels.items(), key=lambda item: item[1])},
    }

    def selected_environment(choices=None, default="field"):
        choices = environments if choices is None else choices
        environment = request.args.get("environment", default)
        return environment if environment in choices else default

    def in_environment(name, environment):
        cluster = clusters.get(name)
        if environment == "full":
            return True
        if environment == "field":
            return cluster is None
        return cluster is not None and (
            environment == "all_clusters" or environment == f"cluster:{cluster['id']}"
        )

    def release_rows(methods, include_apparent=False, both=False):
        for row in science_rows:
            if not include_apparent and row.get("galactic_sample_excluded") == "true":
                continue
            for method in methods:
                value = row[f"{method}_acceleration_mm_s_yr"]
                if value != "":
                    name = row["pulsar"]
                    uncertainty = row[f"{method}_uncertainty_mm_s_yr"]
                    yield {
                        "pulsar": name, "canonical": aliases.get(name, name), "method": method,
                        "acceleration": value,
                        "uncertainty": uncertainty if uncertainty else "Unavailable",
                        "diagnostic": row.get(f"{method}_status", "").startswith("diagnostic_"),
                    }
                    if not both:
                        break

    def selected_methods(method):
        if method is not None:
            if method not in reference_methods:
                abort(404)
            return (method,)
        if "filter" not in request.args and "methods" not in request.args:
            return reference_methods
        return tuple(item for item in reference_methods if item in request.args.getlist("methods"))

    def reference_rows(methods, both=False):
        selected = {}
        all_rows = []
        for method in methods:
            for row in reference[method]:
                name = normalize_name(row["pulsar"])
                canonical = aliases.get(name, name)
                selected.setdefault(canonical, {**row, "method": method, "canonical": canonical})
                all_rows.append({**row, 'method':method, 'canonical':canonical})
        return sorted(all_rows,key=lambda row:(row['canonical'],row['method'])) if both else [selected[name] for name in sorted(selected)]

    def page_rows(rows):
        size = request.args.get('per_page',50,type=int)
        size = size if size in (25,50,100) else 50
        pages = max(1,(len(rows)+size-1)//size)
        page = request.args.get('page',1,type=int)
        if not 1 <= page <= pages:
            abort(404)
        def link(number):
            args = {key:value for key,value in request.args.to_dict(flat=False).items() if not key.startswith('_')}
            args['page'] = number
            args['per_page'] = size
            return url_for(request.endpoint, **{**args, **(request.view_args or {})})
        return {'rows':rows[(page-1)*size:page*size], 'page':page,'pages':pages,
                'per_page':size,'total_rows':len(rows),
                'previous_page':link(page-1) if page>1 else None,
                'next_page':link(page+1) if page<pages else None}

    def acceleration_selection(method=None):
        methods = selected_methods(method)
        environment = selected_environment()
        apparent = request.args.get('include_apparent')=='1'
        both = request.args.get('display')=='both'
        query = request.args.get('q','').strip()
        normalized = normalize_name(query)
        rows = list(release_rows(methods,apparent,both)) if release else reference_rows(methods,both)
        rows = [row for row in rows if in_environment(row['canonical'],environment)
                and (not normalized or any(normalized in spelling for spelling in
                    (row['pulsar'],row['canonical'],*aliases_by_name[row['canonical']])))]
        return {'rows':rows,'methods':methods,'environment':environment,'include_apparent':apparent,
                'query':query,'display':'both' if both else 'preferred',
                'pulsar_count':len({row['canonical'] for row in rows})}

    def canonical_name(name, timing_required=True):
        normalized = normalize_name(name)
        canonical = aliases.get(normalized, normalized)
        if canonical not in catalog_names or (timing_required and canonical not in groups):
            abort(404)
        return canonical

    def pulsar_accelerations(canonical):
        estimates = acceleration_details(canonical, aliases, reference, release, science_rows)
        for estimate in estimates:
            estimate['fit_number'] = matching_fit_number(estimate.get('provenance'), groups.get(canonical,[]))
            estimate['joint'] = recorded_joint_intervals(joint_summary, canonical, aliases, estimate)
        return estimates

    @app.get('/health')
    def catalog_health():
        return {'status':'ready', 'mode':'compiled_catalog', 'timing_inventory_sha256':snapshot_id,
                'indexed_pulsars':len(groups), 'timing_records':sum(map(len,groups.values())),
                'active_acceleration_version':release['version'] if release else None,
                'acceleration_dataset':'compiled_release' if release else 'published_reference',
                'acceleration_dataset_sha256':acceleration_dataset_sha256,
                'compiled_maps':len(compiled_maps), 'retained_releases':len(retained_releases),
                'correlation_products':sum(map(len,correlations.values())), 'lineage_field_links':len(lineage),
                'supporting_indexes_sha256':dict(supporting_inputs)}

    def dataset_overview():
        publications = {row.get('publication') or row.get('source',{}).get('publication')
                        for records in groups.values() for row in records}
        publications.discard(None)
        return {'schema_version':1, 'timing_inventory_sha256':snapshot_id,
                'verification':verification.get('status') if verification else 'standalone_inventory',
                'indexed_pulsars':len(groups),'timing_files':len(inventory['solutions']),
                'table_columns':len(inventory.get('table_solutions',[])),
                'publication_identifiers':len(publications),
                'correlation_products':sum(map(len,correlations.values())), 'lineage_links':len(lineage),
                'supporting_indexes_sha256':dict(supporting_inputs),
                'acceleration_dataset':'compiled_release' if release else 'published_reference',
                'acceleration_version':release['version'] if release else 'Donlon v3',
                'acceleration_dataset_sha256':acceleration_dataset_sha256,
                'compiled_maps':len(compiled_maps)}

    @app.get('/about')
    def catalog_about():
        return render_template('catalog/about.html',dataset=dataset_overview())

    @app.get('/catalog.json')
    def catalog_dataset_json():
        return dataset_overview()

    @app.get('/pulsars/<name>/accelerations/<method>.json')
    def catalog_acceleration_provenance(name, method):
        canonical = canonical_name(name, timing_required=False)
        matches = [row for row in pulsar_accelerations(canonical) if row['method'] == method]
        if len(matches) != 1:
            abort(404)
        payload = {"pulsar":canonical, "timing_inventory_sha256":snapshot_id,
                "release_science_csv_sha256":release['science_csv_sha256'] if release else None,
                "record":matches[0]}
        return text_file(json.dumps(payload, indent=2), f'{canonical}-{method}-provenance.json', 'application/json')

    @app.get('/pulsars/<name>/compare')
    def catalog_compare(name):
        canonical = canonical_name(name)
        records = groups[canonical]
        left = request.args.get('left', 1, type=int)
        right = request.args.get('right', min(2, len(records)), type=int)
        if not all(1 <= number <= len(records) for number in (left, right)):
            abort(404)
        fields = [comparison_fields(records[number - 1], TIMING_FIELDS) for number in (left, right)]
        return render_template('catalog/compare.html', name=canonical, records=records,
                               left=left, right=right, compared=[records[left-1], records[right-1]],
                               fields=fields, parameters=sorted(set(fields[0]) | set(fields[1])),
                               snapshot_id=snapshot_id)

    screen_labels = {"below_threshold": "Below field threshold", "unavailable": "Field estimate unavailable",
                     "at_or_above_threshold": "At or above field threshold", "all": "All field estimates"}
    coverage_labels = {"all": "All entries", "missing": "No indexed timing", "indexed": "Indexed timing"}

    def coverage_selection():
        if not roster:
            abort(404)
        cluster_choices = {row["id"]: row["label"] for row in clusters.values()}
        choices = {"full": "Full catalog", "field": "Field pulsars", "all_clusters": "All clusters",
                   **{f"cluster:{key}": value for key, value in sorted(cluster_choices.items(), key=lambda item: item[1])}}
        environment = selected_environment(choices, default="full")
        screen = request.args.get("screen", "below_threshold")
        screen = screen if screen in screen_labels else "below_threshold"
        coverage = request.args.get("coverage", "all")
        coverage = coverage if coverage in coverage_labels else "all"
        query = request.args.get("q", "").strip()
        normalized = normalize_name(query)
        rows = []
        for name, entry in sorted(roster.items()):
            canonical = aliases.get(name, name)
            names = {name, canonical, *aliases_by_name[canonical]}
            names.update(roster_aliases_by_name[name])
            if normalized and not any(normalized in spelling for spelling in names):
                continue
            status = entry["field_screen"]["status"]
            if (screen != "all" and status != screen) or not in_environment(canonical, environment):
                continue
            files = entry["timing_files_in_searched_inventories"]
            tables = entry.get("timing_table_columns_in_searched_inventories", 0)
            citations = [row for row in catalog_candidates(entry["atnf_fields"], roster_data.get("references", {}))
                         if set(row["catalog_fields"]) & {"F1", "P1", "PBDOT", "FB1"}]
            rows.append({"pulsar": name, "canonical": canonical, "aliases": sorted(names - {name}),
                         "screen": status, "field_proxy_gauss": entry["field_screen"].get("observed_dipole_proxy_gauss", ""),
                         "timing_files": files, "table_columns": tables, "indexed": bool(files or tables),
                         "cluster": clusters.get(canonical), "citations": citations})
        scope_total = len(rows)
        indexed_count = sum(row["indexed"] for row in rows)
        selected = [row for row in rows if coverage == "all" or row["indexed"] == (coverage == "indexed")]
        return {"rows": selected, "scope_total": scope_total, "indexed_count": indexed_count,
                "missing_count": scope_total - indexed_count, "query": query,
                "screen": screen, "screen_labels": screen_labels,
                "coverage": coverage, "coverage_labels": coverage_labels,
                "environment": environment, "environments": choices}

    @app.get("/coverage")
    def catalog_coverage():
        selection = coverage_selection()
        pagination = page_rows(selection.pop('rows'))
        return render_template("catalog/coverage.html", **selection, **pagination, groups=groups,
                               threshold=roster_data.get("observed_dipole_threshold_gauss"), snapshot_id=snapshot_id)

    @app.get("/coverage.csv")
    def catalog_coverage_csv():
        selection = coverage_selection()
        output = StringIO(newline="")
        columns = ("pulsar", "aliases", "field_screen", "observed_dipole_proxy_gauss", "cluster",
                   "coverage", "timing_files", "table_columns", "derivative_references_json",
                   "atnf_version", "atnf_database_sha256", "timing_inventory_sha256")
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        for row in selection["rows"]:
            writer.writerow({"pulsar": row["pulsar"], "aliases": " | ".join(row["aliases"]),
                             "field_screen": row["screen"], "observed_dipole_proxy_gauss": row["field_proxy_gauss"],
                             "cluster": (row["cluster"] or {}).get("label", ""),
                             "coverage": "indexed" if row["indexed"] else "no_indexed_timing",
                             "timing_files": row["timing_files"], "table_columns": row["table_columns"],
                             "derivative_references_json": json.dumps(row["citations"], ensure_ascii=False),
                             "atnf_version": roster_data.get("atnf_release", {}).get("version", ""),
                             "atnf_database_sha256": roster_data.get("database_sha256", ""),
                             "timing_inventory_sha256": snapshot_id})
        return text_file(output.getvalue(), f"pad-{selection['screen']}-{selection['coverage']}-coverage.csv", "text/csv")

    @app.get("/")
    def catalog_index():
        query = request.args.get("q", "").strip()
        normalized = normalize_name(query)
        environment = selected_environment()
        scoped_names = [name for name in sorted(groups) if in_environment(name, environment)]
        names = [
            name for name in scoped_names
            if normalized in name or any(normalized in alias for alias in aliases_by_name[name])
        ]
        record_type = request.args.get('record_type', 'all')
        record_type = record_type if record_type in ('all', 'files', 'tables') else 'all'
        if record_type != 'all':
            names = [name for name in names if any(
                ('timing_file' in row) == (record_type == 'files') for row in groups[name])]
        sort = request.args.get('sort', 'name')
        sort = sort if sort in ('name', 'records') else 'name'
        if sort == 'records':
            names.sort(key=lambda name:(-len(groups[name]), name))
        count = len(names)
        per_page = request.args.get('per_page', 50, type=int)
        per_page = per_page if per_page in (25, 50, 100) else 50
        pages = max(1, (count + per_page - 1) // per_page)
        page = request.args.get('page', 1, type=int)
        if not 1 <= page <= pages:
            abort(404)
        names = names[(page-1)*per_page:page*per_page]
        return render_template(
            "catalog/index.html", query=query, names=names, groups=groups,
            aliases=aliases_by_name, total=len(scoped_names), snapshot_id=snapshot_id,
            environment=environment, environments=environments, clusters=clusters,
            page=page, pages=pages, per_page=per_page, matching_count=count,
            sort=sort, record_type=record_type,
        )

    @app.get("/pulsars/<name>")
    def catalog_pulsar(name):
        canonical = canonical_name(name, timing_required=False)
        records = groups.get(canonical,[])
        if not records:
            return render_template('catalog/acceleration_pulsar.html', name=canonical,
                                   accelerations=pulsar_accelerations(canonical))
        selected = request.args.get("solution", 1, type=int)
        if not 1 <= selected <= len(records):
            abort(404)
        record = records[selected - 1]
        fields = record.get("fields")
        if fields is None:
            fields = {key: entries for key, entries in inspect_parameters(record, model_parameters(record, TIMING_FIELDS)).items()
                      if entries}
            for entries in fields.values():
                for field in entries:
                    field["lineage"] = lineage.get((*solution_key(record), field["line"]))
        return render_template(
            "catalog/pulsar.html", name=canonical, records=records, selected=selected, record=record,
            fields=fields, aliases=aliases_by_name[canonical], matrices=correlations[canonical],
            roles=[timing_role(row) for row in records],
            sources=[source_display(row, inventory.get("publication_status", {})) for row in records],
            cluster=clusters.get(canonical), position_source=roster_data.get("atnf_release", {}).get("collection"),
            accelerations=pulsar_accelerations(canonical), acceleration_release=release,
        )

    @app.get("/accelerations")
    @app.get("/accelerations/<method>")
    def catalog_accelerations(method=None):
        selection = acceleration_selection(method)
        paged = page_rows(selection.pop('rows'))
        return render_template(
            "catalog/accelerations.html", **selection, **paged,
            source=reference["source"], groups=groups, detail_names=catalog_names, release=release,
            has_dictionary=data_dictionary is not None,
            has_dm_distances=dm_distances is not None,
            has_apparent=bool(release and any(row.get("galactic_sample_excluded") == "true" for row in science_rows)),
            has_joint_uncertainty=bool(joint_downloads),
            environments=environments, clusters=clusters,
        )

    @app.get('/accelerations/selection.csv')
    def catalog_acceleration_selection_csv():
        selection = acceleration_selection()
        output = StringIO(newline='')
        if release:
            columns = dict_reader(StringIO(science_csv.decode())).fieldnames
            names = {row['canonical'] for row in selection['rows']}
            writer = csv.DictWriter(output,fieldnames=columns,lineterminator='\n')
            writer.writeheader()
            writer.writerows(row for row in science_rows if aliases.get(row['pulsar'],row['pulsar']) in names)
            filename = f"pad-{release['version']}-selection.csv"
        else:
            columns = ('pulsar','acceleration','uncertainty','units','method','publication','dataset')
            writer = csv.DictWriter(output,fieldnames=columns)
            writer.writeheader()
            for row in selection['rows']:
                writer.writerow({key:row[key] for key in ('pulsar','acceleration','uncertainty','method')} |
                                {key:reference['source'][key] for key in ('units','publication','dataset')})
            filename = 'donlon-v3-selection.csv'
        response = text_file(output.getvalue(),filename,'text/csv')
        response.headers['X-PAD-Acceleration-Dataset-SHA256'] = acceleration_dataset_sha256
        response.headers['X-PAD-Timing-Inventory-SHA256'] = snapshot_id
        return response

    @app.get("/accelerations.csv")
    @app.get("/accelerations/<method>.csv")
    def catalog_acceleration_csv(method=None):
        methods = selected_methods(method)
        if release:
            if request.args.get("sample") == "galactic":
                output = StringIO(newline="")
                writer = csv.DictWriter(output, fieldnames=dict_reader(StringIO(science_csv.decode())).fieldnames,
                                        lineterminator="\n")
                writer.writeheader()
                writer.writerows(row for row in science_rows if row.get("galactic_sample_excluded") != "true")
                return text_file(output.getvalue(), f"pad-{release['version']}-galactic-sample.csv", "text/csv")
            return send_file(BytesIO(science_csv), mimetype="text/csv", as_attachment=True,
                             download_name=f"pad-{release['version']}-science.csv")
        environment = selected_environment()
        rows = [row for row in reference_rows(methods) if in_environment(row["canonical"], environment)]
        output = StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=(
            "pulsar", "acceleration", "uncertainty", "units", "method", "publication", "dataset",
        ))
        writer.writeheader()
        source = reference["source"]
        for row in rows:
            writer.writerow({key: row[key] for key in ("pulsar", "acceleration", "uncertainty", "method")} | {
                key: source[key] for key in ("units", "publication", "dataset")
            })
        suffix = "-".join(methods) or "empty"
        return text_file(output.getvalue(), f"donlon-v3-{suffix}-accelerations.csv", "text/csv")

    @app.get("/accelerations/release.json")
    def catalog_acceleration_release():
        if not release:
            abort(404)
        return release

    @app.get("/accelerations/data-dictionary.json")
    def catalog_acceleration_dictionary():
        if data_dictionary is None:
            abort(404)
        return send_file(BytesIO(data_dictionary), mimetype="application/json", as_attachment=True,
                         download_name=f"pad-{release['version']}-data-dictionary.json")

    @app.get("/accelerations/joint/<filename>")
    def catalog_joint_uncertainty(filename):
        if filename not in joint_downloads:
            abort(404)
        data, mimetype = joint_downloads[filename]
        return send_file(BytesIO(data), mimetype=mimetype, as_attachment=True,
                         download_name=f"pad-{release['version']}-{filename}")

    @app.get("/accelerations/dm-distances.csv")
    def catalog_dm_distances():
        if dm_distances is None:
            abort(404)
        return send_file(BytesIO(dm_distances), mimetype="text/csv", as_attachment=True,
                         download_name=f"pad-{release['version']}-dm-distances.csv")

    @app.get("/pulsars/<name>/timing.csv")
    def catalog_csv(name):
        canonical = canonical_name(name)
        output = StringIO(newline="")
        table_fields = [field for row in groups[canonical] for field in row.get("fields", {})]
        file_fields = [field for row in groups[canonical] if "timing_file" in row
                       for field in model_parameters(row, TIMING_FIELDS)]
        export_parameters(inventory, [*TIMING_FIELDS, *file_fields, *table_fields], output, pulsar=canonical,
                          lineage=lineage, cluster=clusters.get(canonical))
        return text_file(output.getvalue(), f"{canonical}-timing.csv", "text/csv")

    @app.get("/pulsars/<name>/solutions/<int:number>/par")
    def catalog_par(name, number):
        canonical = canonical_name(name)
        records = groups[canonical]
        if not 1 <= number <= len(records) or "timing_file" not in records[number - 1]:
            abort(404)
        record = records[number - 1]
        return text_file(record["timing_file"], PurePosixPath(record["path"]).name)

    @app.get("/pulsars/<name>/correlations/<int:number>/model")
    def catalog_matrix_model(name, number):
        canonical = canonical_name(name)
        records = correlations[canonical]
        if not 1 <= number <= len(records):
            abort(404)
        record = records[number - 1]
        basename = PurePosixPath(record["matrix_path"]).name.removesuffix(".correlation.hdf5")
        return text_file(record["embedded_model"]["timing_file"], f"{basename}.embedded.par")

    def matrix_record(name, number):
        canonical = canonical_name(name)
        if not 1 <= number <= len(correlations[canonical]):
            abort(404)
        return canonical, correlations[canonical][number-1]

    @app.get('/pulsars/<name>/correlations/<int:number>')
    def catalog_matrix_detail(name, number):
        canonical, matrix = matrix_record(name, number)
        return render_template('catalog/correlation.html', name=canonical, number=number,
                               matrix=matrix, snapshot_id=snapshot_id,
                               model_fields=inspect_parameters(matrix['embedded_model'],
                                   model_parameters(matrix['embedded_model'], TIMING_FIELDS)))

    @app.get('/pulsars/<name>/correlations/<int:number>/evidence.json')
    def catalog_matrix_evidence(name, number):
        canonical, matrix = matrix_record(name, number)
        return text_file(json.dumps({'timing_inventory_sha256':snapshot_id, 'record':matrix}, indent=2),
                         f'{canonical}-correlation-{number}-evidence.json', 'application/json')

    @app.errorhandler(404)
    def catalog_not_found(error):
        return render_template("catalog/error.html"), 404
