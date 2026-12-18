"""Run bounded, resumable publication-window discovery, including names outside ATNF."""
import argparse
from datetime import date, datetime, timezone
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
from time import sleep
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from catalog.literature_discovery import ARXIV, CROSSREF, ATOM_NAMESPACES as NS, positive_int
from catalog.publication_queue import publication_key
from catalog.snapshot_check import verify_snapshot
from database.timing_inventory import write_inventory


def mentioned_names(text):
    text = unescape(re.sub(r'<[^>]+>', ' ', text))
    text = re.sub(r'\$([+\-])\$', r'\1', text)
    text = text.translate(str.maketrans({'−':'-', '–':'-', '—':'-', '＋':'+'}))
    return sorted(set(re.findall(r'(?<!\w)[JB]\d{4}[+-]\d{2,4}(?:[A-Z]+|_P)?(?!\w)', text.upper())))


def configuration(snapshot, start, end, providers, rows):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if first > last:
        raise ValueError('start date must precede end date')
    if not 1 <= rows <= 100:
        raise ValueError('rows must be between 1 and 100')
    if not providers or any(p not in {'arxiv', 'crossref'} for p in providers):
        raise ValueError('unsupported discovery provider')
    verification = verify_snapshot(snapshot)
    return {'schema_version':1, 'start':first.isoformat(), 'end':last.isoformat(),
            'providers':list(dict.fromkeys(providers)), 'rows':rows,
            'snapshot_manifest_sha256':verification['snapshot_manifest_sha256'],
            'timing_sha256':verification['files_sha256']['timing.json'],
            'roster_sha256':verification['files_sha256']['discovery-roster.json'],
            'query_terms':'pulsar timing', 'parser_version':1}


def request_url(config, provider, offset):
    start, end = config['start'], config['end']
    if provider == 'crossref':
        params = {'query.bibliographic':config['query_terms'], 'rows':config['rows'], 'offset':offset,
                  'filter':f'from-pub-date:{start},until-pub-date:{end}', 'sort':'published', 'order':'asc'}
        return CROSSREF + '?' + urlencode(params)
    window = f"{start.replace('-', '')}0000 TO {end.replace('-', '')}2359"
    params = {'search_query':f'(all:pulsar AND all:timing) AND submittedDate:[{window}]',
              'start':offset, 'max_results':config['rows'], 'sortBy':'submittedDate', 'sortOrder':'ascending'}
    return ARXIV + '?' + urlencode(params)


def parse_response(raw, provider):
    if provider == 'crossref':
        message = json.loads(raw)['message']
        items = [{'doi':work.get('DOI'), 'url':work.get('URL'),
                  'title':next(iter(work.get('title', [])), ''), 'abstract':work.get('abstract', ''),
                  'published':work.get('published'), 'date_basis':'Crossref published metadata'}
                 for work in message['items']]
        total = message['total-results']
    else:
        feed = ET.fromstring(raw)
        total = int(feed.findtext('opensearch:totalResults', namespaces=NS))
        items = [{'doi':entry.findtext('arxiv:doi', namespaces=NS),
                  'url':entry.findtext('atom:id', '', NS).replace('http://', 'https://', 1),
                  'title':' '.join(entry.findtext('atom:title', '', NS).split()),
                  'abstract':entry.findtext('atom:summary', '', NS),
                  'published':entry.findtext('atom:published', '', NS),
                  'updated':entry.findtext('atom:updated', '', NS),
                  'date_basis':'arXiv initial submission (published), not revision date'}
                 for entry in feed.findall('atom:entry', NS)]
    if not isinstance(total, int) or total < 0:
        raise ValueError('invalid provider result count')
    for item in items:
        if not (item['doi'] or item['url']):
            raise ValueError('publication has no identifier')
        item['mentioned_pulsars'] = mentioned_names(item['title'] + ' ' + item['abstract'])
        item['status'] = 'unverified_metadata_lead'
    return total, items


def fetch(url):
    request = Request(url, headers={'User-Agent':'PAD-source-discovery/1.0'})
    with urlopen(request, timeout=15) as response:
        return response.read()


def build_queue(config, state, run, roster, timing):
    aliases = {**{name:name for name in roster['pulsars']}, **roster['aliases']}
    indexed = {row['pulsar'] for row in [*timing['solutions'], *timing.get('table_solutions', [])]}
    known_publications = {publication_key(identifier)
                          for row in [*timing['solutions'], *timing.get('table_solutions', [])]
                          if (identifier := row.get('publication') or row.get('source', {}).get('publication'))}
    publications, coverage = {}, {}
    for provider in config['providers']:
        pages = state['pages'][provider]
        offset, total = 0, None
        for page in pages:
            if page['offset'] != offset or page['request_url'] != request_url(config, provider, offset):
                raise ValueError('saved page sequence does not match query plan')
            name = page['response_file']
            if Path(name).name != name:
                raise ValueError('unsafe response filename')
            raw = (run / name).read_bytes()
            if sha256(raw).hexdigest() != page['response_sha256']:
                raise ValueError('saved provider response checksum mismatch')
            total, items = parse_response(raw, provider)
            if not items and offset < total:
                raise ValueError('provider returned an empty page before its reported end')
            offset += len(items)
            for rank, item in enumerate(items, page['offset'] + 1):
                identifier = item['doi'] or item['url']
                if not identifier:
                    raise ValueError('publication has no identifier')
                key = publication_key(identifier)
                row = publications.setdefault(key, {'identifier':key, 'status':'source_verification_required',
                                                    'metadata':[], 'mentioned_pulsars':{}})
                row['metadata'].append({**item, 'provider':provider, 'rank':rank,
                                        'response_file':name, 'response_sha256':page['response_sha256']})
                for spelling in item['mentioned_pulsars']:
                    canonical = aliases.get(spelling)
                    row['mentioned_pulsars'][spelling] = {
                        'roster_identity':canonical,
                        'roster_status':'in_pinned_roster' if canonical else 'outside_pinned_roster',
                        'has_indexed_timing':(canonical or spelling) in indexed}
        coverage[provider] = {'retrieved_records':offset, 'reported_total_results':total,
                              'status':'query_window_exhausted' if total is not None and offset >= total
                                       else 'incomplete_search',
                              'last_error':state['errors'].get(provider)}
    return {'configuration':config, 'provider_coverage':coverage,
            'publications':sorted([
                {**row, 'urls':sorted({entry['url'] for entry in row['metadata'] if entry['url']}),
                 'matching_indexed_publications':sorted(known_publications & {
                     publication_key(identifier) for entry in row['metadata']
                     for identifier in (entry['doi'], entry['url']) if identifier}),
                 'publication_already_indexed':bool(known_publications & {
                     publication_key(identifier) for entry in row['metadata']
                     for identifier in (entry['doi'], entry['url']) if identifier})}
                for row in publications.values()],
                key=lambda row:(not any(entry['roster_status'] == 'outside_pinned_roster'
                                       for entry in row['mentioned_pulsars'].values()),
                                not bool(row['mentioned_pulsars']), row['identifier'])),
            'publication_count':len(publications),
            'generator_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),
            'limitations':['Metadata mentions are source leads, not verified discoveries or timing solutions.',
                          'Names absent from this pinned roster may have aliases or appear in newer catalogs.',
                          'Provider dates differ; arXiv uses first submission and Crossref uses publication metadata.',
                          'Query-window exhaustion does not establish complete literature coverage. Metadata can change between pages; overlap date windows when updating.',
                          'No field-screen, eligibility or scientific fit decisions are inferred.']}


def discover(snapshot, run, start, end, providers=('arxiv', 'crossref'), rows=25, max_requests=2, offline=False):
    if not 1 <= max_requests <= 10:
        raise ValueError('max_requests must be between 1 and 10; resume for additional bounded requests')
    config = configuration(snapshot, start, end, providers, rows)
    if run.resolve().is_relative_to(snapshot.resolve()):
        raise ValueError('run directory must be outside the immutable snapshot')
    state_path = run / 'run.json'
    if state_path.exists():
        state = json.loads(state_path.read_bytes())
        if state['configuration'] != config:
            raise ValueError('saved run belongs to different snapshot, dates, providers or row limit')
    else:
        if run.exists() and any(run.iterdir()):
            raise ValueError('new run directory must be empty')
        run.mkdir(parents=True, exist_ok=True)
        state = {'configuration':config, 'pages':{p:[] for p in config['providers']}, 'errors':{}, 'attempts':[]}
    roster = json.loads((snapshot / 'discovery-roster.json').read_bytes())
    timing = json.loads((snapshot / 'timing.json').read_bytes())
    packet = build_queue(config, state, run, roster, timing)  # Verify saved response pins before requesting.
    write_inventory(state_path, state)
    write_inventory(run / 'publications.json', packet)
    if offline:
        return packet
    requests = 0
    for provider in config['providers']:
        while requests < max_requests:
            coverage = packet['provider_coverage'][provider]
            if coverage['status'] == 'query_window_exhausted':
                break
            offset = coverage['retrieved_records']
            if offset >= (10000 if provider == 'crossref' else 30000):
                state['errors'][provider] = 'Provider paging limit reached; narrow the date window.'
                break
            if requests:
                sleep(3)
            url = request_url(config, provider, offset)
            requests += 1
            attempt = {'provider':provider, 'offset':offset, 'request_url':url,
                       'queried_utc':datetime.now(timezone.utc).isoformat(timespec='seconds')}
            try:
                raw = fetch(url)
                total, items = parse_response(raw, provider)
                if not items and offset < total:
                    raise ValueError('provider returned an empty page before its reported end')
                filename = f'{provider}-{offset:06d}.response'
                (run / filename).write_bytes(raw)
                state['pages'][provider].append({**attempt, 'response_file':filename,
                                                'response_sha256':sha256(raw).hexdigest()})
                state['errors'].pop(provider, None)
                attempt['status'] = 'searched'
            except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as error:
                state['errors'][provider] = str(error)
                attempt.update(status='query_failed', error=str(error))
            state['attempts'].append(attempt)
            write_inventory(state_path, state)
            packet = build_queue(config, state, run, roster, timing)
            write_inventory(run / 'publications.json', packet)
            if attempt['status'] == 'query_failed':
                break
    packet = build_queue(config, state, run, roster, timing)
    write_inventory(state_path, state)
    write_inventory(run / 'publications.json', packet)
    return packet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('run', type=Path)
    parser.add_argument('--start', required=True)
    parser.add_argument('--end', required=True)
    parser.add_argument('--provider', choices=('arxiv', 'crossref'), action='append')
    parser.add_argument('--rows', type=positive_int, default=25)
    parser.add_argument('--max-requests', type=positive_int, default=2)
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    try:
        discover(args.snapshot, args.run, args.start, args.end, args.provider or ('arxiv', 'crossref'),
                 args.rows, args.max_requests, args.offline)
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
