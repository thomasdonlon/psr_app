"""Verify bounded update searches, raw evidence pins and out-of-roster leads."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from catalog.recent_discovery import discover, mentioned_names, parse_response, request_url


def response(total=2, suffix='0001', doi='10.1/example'):
    return json.dumps({'message':{'total-results':total,'items':[
        {'DOI':doi,'URL':'https://doi.org/'+doi,'title':[f'Timing PSR J{suffix}+0000 and B0000+00'],
         'published':{'date-parts':[[2026,11,4]]}}]}}).encode()


class RecentDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.snapshot=self.base/'snapshot';self.snapshot.mkdir()
        (self.snapshot/'timing.json').write_text(json.dumps({'solutions':[{'pulsar':'J0000+0000'}]}))
        (self.snapshot/'discovery-roster.json').write_text(json.dumps({
            'pulsars':{'J0000+0000':{}},'aliases':{'B0000+00':'J0000+0000'}}))
        self.run=self.base/'run'
        verifier=patch('catalog.recent_discovery.verify_snapshot',return_value={
            'snapshot_manifest_sha256':'snapshot','files_sha256':{'timing.json':'timing','discovery-roster.json':'roster'}})
        verifier.start();self.addCleanup(verifier.stop)
        sleeper=patch('catalog.recent_discovery.sleep');sleeper.start();self.addCleanup(sleeper.stop)

    def search(self, **kwargs):
        return discover(self.snapshot,self.run,'2026-11-01','2026-11-30',providers=('crossref',),rows=1,**kwargs)

    def test_budget_resume_dedup_alias_and_outside_roster(self):
        with patch('catalog.recent_discovery.fetch',return_value=response()) as fetch:
            packet=self.search(max_requests=1)
            self.assertEqual(fetch.call_count,1)
        self.assertEqual(packet['provider_coverage']['crossref']['status'],'incomplete_search')
        names=packet['publications'][0]['mentioned_pulsars']
        self.assertEqual(names['J0001+0000']['roster_status'],'outside_pinned_roster')
        self.assertTrue(names['B0000+00']['has_indexed_timing'])
        with patch('catalog.recent_discovery.fetch',return_value=response(suffix='0002')) as fetch:
            packet=self.search(max_requests=1)
            self.assertIn('offset=1',fetch.call_args.args[0])
        self.assertEqual(packet['publication_count'],1)
        self.assertEqual(packet['publications'][0]['urls'],['https://doi.org/10.1/example'])
        self.assertEqual(len(packet['publications'][0]['metadata']),2)
        self.assertEqual(packet['provider_coverage']['crossref']['status'],'query_window_exhausted')
        with patch('catalog.recent_discovery.fetch') as fetch:
            self.search(max_requests=1);fetch.assert_not_called()

    def test_failures_are_recorded_and_retried_without_advancing(self):
        with patch('catalog.recent_discovery.fetch',side_effect=OSError('rate limit')):
            packet=self.search(max_requests=1)
        self.assertEqual(packet['provider_coverage']['crossref']['retrieved_records'],0)
        self.assertIn('rate limit',packet['provider_coverage']['crossref']['last_error'])
        with patch('catalog.recent_discovery.fetch',return_value=response(total=1)) as fetch:
            packet=self.search(max_requests=1)
            self.assertIn('offset=0',fetch.call_args.args[0])
        self.assertEqual(packet['provider_coverage']['crossref']['status'],'query_window_exhausted')
        self.assertEqual(len(json.loads((self.run/'run.json').read_bytes())['attempts']),2)

    def test_failed_provider_does_not_prevent_second_provider_within_budget(self):
        with patch('catalog.recent_discovery.fetch', side_effect=[OSError('arxiv unavailable'),response(total=1)]) as fetch:
            packet=discover(self.snapshot,self.run,'2026-11-01','2026-11-30',rows=1,max_requests=2)
        self.assertEqual(fetch.call_count,2)
        self.assertEqual(packet['provider_coverage']['crossref']['status'],'query_window_exhausted')
        self.assertEqual(packet['provider_coverage']['arxiv']['retrieved_records'],0)
        with patch('catalog.recent_discovery.fetch') as fetch:
            discover(self.snapshot,self.run,'2026-11-01','2026-11-30',rows=1,offline=True)
            fetch.assert_not_called()

    def test_saved_response_tamper_rejected_before_requests(self):
        with patch('catalog.recent_discovery.fetch',return_value=response()):self.search(max_requests=1)
        next(self.run.glob('*.response')).write_bytes(b'altered')
        with patch('catalog.recent_discovery.fetch') as fetch:
            with self.assertRaisesRegex(ValueError,'checksum mismatch'):self.search(max_requests=1)
            fetch.assert_not_called()

    def test_reassessment_uses_cached_evidence_without_mutating_search(self):
        from catalog.discovery_reassessment import reassess

        raw=json.loads(response())
        raw['message']['items'][0]['URL']='https://arxiv.org/abs/2611.12345v1'
        with patch('catalog.recent_discovery.fetch',return_value=json.dumps(raw).encode()):self.search(max_requests=1)
        state=(self.run/'run.json').read_bytes()
        (self.snapshot/'timing.json').write_text(json.dumps({'solutions':[
            {'pulsar':'J0001+0000','source':{'publication':'https://arxiv.org/abs/2611.12345v1'}}]}))
        output=self.base/'reassessed.json'
        with patch('catalog.recent_discovery.fetch') as fetch:
            report=reassess(self.snapshot,self.run,output)
            fetch.assert_not_called()
        self.assertEqual((self.run/'run.json').read_bytes(),state)
        self.assertTrue(report['publications'][0]['publication_already_indexed'])
        self.assertEqual(report['publications'][0]['matching_indexed_publications'],['https://arxiv.org/abs/2611.12345v1'])
        self.assertTrue(report['publications'][0]['mentioned_pulsars']['J0001+0000']['has_indexed_timing'])
        self.assertEqual(report['provider_coverage']['crossref']['status'],'incomplete_search')
        self.assertIn('assessment_snapshot',report)
        self.assertIn('search_configuration',report)
        self.assertNotIn('configuration',report)
        with self.assertRaisesRegex(ValueError,'outside both'):
            reassess(self.snapshot,self.run,self.run/'overwrite.json')
        next(self.run.glob('*.response')).write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'checksum mismatch'):
            reassess(self.snapshot,self.run,self.base/'bad-reassessment.json')
        self.assertFalse((self.base/'bad-reassessment.json').exists())

    def test_changed_configuration_and_snapshot_writes_rejected(self):
        self.search(offline=True)
        with self.assertRaisesRegex(ValueError,'different snapshot'):
            discover(self.snapshot,self.run,'2026-10-01','2026-11-30',providers=('crossref',),rows=1,offline=True)
        with self.assertRaisesRegex(ValueError,'immutable snapshot'):
            discover(self.snapshot,self.snapshot/'run','2026-11-01','2026-11-30',offline=True)
        for start,end in [('2026-12-01','2026-11-30'),('not-a-date','2026-11-30')]:
            with self.assertRaises(ValueError):discover(self.snapshot,self.run,start,end,offline=True)

    def test_empty_premature_page_is_failed_not_complete(self):
        raw=json.dumps({'message':{'total-results':5,'items':[]}}).encode()
        with patch('catalog.recent_discovery.fetch',return_value=raw):packet=self.search(max_requests=1)
        self.assertEqual(packet['provider_coverage']['crossref']['status'],'incomplete_search')
        self.assertIn('empty page',packet['provider_coverage']['crossref']['last_error'])

    def test_provider_date_semantics_and_names_are_preserved(self):
        config={'start':'2026-11-01','end':'2026-11-30','rows':25,'query_terms':'pulsar timing'}
        params=parse_qs(urlsplit(request_url(config,'arxiv',25)).query)
        self.assertIn('submittedDate:[202611010000 TO 202611302359]',params['search_query'][0])
        params=parse_qs(urlsplit(request_url(config,'crossref',25)).query)
        self.assertEqual(params['filter'],['from-pub-date:2026-11-01,until-pub-date:2026-11-30'])
        raw=b'''<feed xmlns="http://www.w3.org/2005/Atom" xmlns:o="http://a9.com/-/spec/opensearch/1.1/">
        <o:totalResults>1</o:totalResults><entry><id>http://arxiv.org/abs/2611.12345v2</id>
        <title>Timing J1748-2446aa</title><summary>PSR J0437$-$4715</summary>
        <published>2026-11-02T00:00:00Z</published><updated>2026-12-02T00:00:00Z</updated></entry></feed>'''
        total,items=parse_response(raw,'arxiv')
        self.assertEqual(items[0]['mentioned_pulsars'],['J0437-4715','J1748-2446AA'])
        self.assertEqual(items[0]['published'],'2026-11-02T00:00:00Z')
        self.assertEqual(items[0]['updated'],'2026-12-02T00:00:00Z')
        self.assertEqual(mentioned_names('J1234+56789 XJ1234+56 J1234+56x J0000\u22120000'),['J0000-0000','J1234+56X'])


if __name__=='__main__':unittest.main()
