"""Exercise catalog lookup, source downloads and release sample controls."""

import csv
from hashlib import sha256
from importlib.util import find_spec
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from database.timing_inventory import read_solution


@unittest.skipUnless(find_spec("flask"), "Flask is needed for catalog route checks")
class CatalogWebTests(unittest.TestCase):
    def setUp(self):
        from app import create_app

        self.create_app = create_app
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        source = {"publication": "https://example.org/paper", "artifact_url": "https://example.org/source.par",
                  "version": "test", "retrieved": "2026-11-30"}
        self.model = b"PSRJ J0000+0000\nF0 100 1 0.01\nF1 -1e-16 1 1e-18\n"
        self.inventory = {"schema_version": 1, "manifest_sha256": "test",
                          "aliases": {"B0000+00": "J0000+0000"},
                          "solutions": [read_solution("source.par", self.model, source, {})]}
        self.timing = self.base / "timing.json"
        self.timing.write_text(json.dumps(self.inventory))

    def client(self, release=None):
        config = type("TestConfig", (), {"TESTING": True, "TIMING_INVENTORY": str(self.timing),
                                        "ACCELERATION_RELEASE": str(release) if release else None})
        return self.create_app(config).test_client()

    def test_alias_lookup_exact_download_and_missing_records(self):
        client = self.client()
        self.assertIn(b"J0000+0000", client.get("/?q=B0000%2B00").data)
        self.assertEqual(client.get("/pulsars/B0000+00").status_code, 200)
        response = client.get("/pulsars/B0000+00/solutions/1/par")
        self.assertEqual(response.data, self.model)
        self.assertIn("source.par", response.headers["Content-Disposition"])
        response = client.get("/pulsars/B0000+00/timing.csv")
        rows = list(csv.DictReader(StringIO(response.text)))
        self.assertEqual({row["value_token"] for row in rows if row["parameter"] == "F1"}, {"-1e-16"})
        for path in ("/pulsars/missing", "/pulsars/J0000+0000?solution=0",
                     "/pulsars/J0000+0000/solutions/2/par", "/accelerations/invalid"):
            self.assertEqual(client.get(path).status_code, 404, path)

    def test_empty_search_and_reference_method_filters(self):
        client = self.client()
        self.assertIn(b"No pulsars match", client.get("/?q=absent").data)
        for suffix, expected in (("?environment=full", 53), ("/binary.csv?environment=full", 27),
                                 ("/spin.csv?environment=full", 41), ("?filter=1", 0)):
            path = "/accelerations" + suffix if ".csv" in suffix else "/accelerations.csv" + suffix
            rows = list(csv.DictReader(StringIO(client.get(path).text)))
            self.assertEqual(len(rows), expected, path)
        self.assertEqual(client.get("/accelerations").status_code, 200)
        self.assertEqual(client.get("/accelerations/release.json").status_code, 404)

    def test_reported_clock_derivatives_and_glitch_tokens_remain_exact(self):
        from catalog.primary_review import file_candidate

        model = self.model + (b"CLOCK TT(BIPM2015)\nUNITS TCB\nFB12 0 0\nF3 -2D-30 1 1D-32\n"
                              b"GLEP_1 58000 0\nGLF0_1 0 0\nGLF0_1 1D-9 1 2D-11\n"
                              b"# FB99 ignored\n")
        record = read_solution("source.par", model, self.inventory["solutions"][0]["source"], {})
        self.inventory["solutions"] = [record]
        self.timing.write_text(json.dumps(self.inventory))
        client = self.client()
        page = client.get("/pulsars/J0000+0000").text
        for token in ("CLOCK", "TT(BIPM2015)", "FB12", "F3", "GLEP_1", "GLF0_1"):
            self.assertIn(token, page)
        rows = list(csv.DictReader(StringIO(client.get("/pulsars/J0000+0000/timing.csv").text)))
        self.assertEqual([row["value_token"] for row in rows if row["parameter"] == "GLF0_1"], ["0", "1D-9"])
        fields = file_candidate(record, {})["fields"]
        self.assertEqual(fields["FB12"][0]["trailing_tokens"], ["0"])
        self.assertEqual(fields["F3"][0]["value_token"], "-2D-30")
        self.assertEqual(len(fields["GLF0_1"]), 2)
        self.assertNotIn("FB99", fields)
        self.assertEqual(client.get("/pulsars/J0000+0000/solutions/1/par").data, model)

    def test_release_exclusion_controls_and_exact_full_download(self):
        release = self.base / "release"
        release.mkdir()
        columns = ("pulsar", "binary_acceleration_mm_s_yr", "binary_uncertainty_mm_s_yr",
                   "spin_acceleration_mm_s_yr", "spin_uncertainty_mm_s_yr", "galactic_sample_excluded")
        output = StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        for name, excluded in (("J0000+0000", "false"), ("J2043+1711", "true")):
            writer.writerow({"pulsar": name, "binary_acceleration_mm_s_yr": 1,
                             "binary_uncertainty_mm_s_yr": 0.1, "galactic_sample_excluded": excluded})
        raw = output.getvalue().encode()
        (release / "science.csv").write_bytes(raw)
        manifest = {"version": "test", "science_csv_sha256": sha256(raw).hexdigest(),
                    "inputs": {"timing": sha256(self.timing.read_bytes()).hexdigest()}}
        (release / "release.json").write_text(json.dumps(manifest))
        client = self.client(release)
        default = client.get("/accelerations").text
        self.assertIn("J0000+0000", default)
        self.assertNotIn("J2043+1711", default)
        self.assertIn("J2043+1711", client.get("/accelerations?include_apparent=1").text)
        self.assertEqual(client.get("/accelerations.csv").data, raw)
        selected = list(csv.DictReader(StringIO(client.get("/accelerations.csv?sample=galactic").text)))
        self.assertEqual([row["pulsar"] for row in selected], ["J0000+0000"])
        (release / "science.csv").write_bytes(raw + b"changed")
        self.assertEqual(client.get('/accelerations.csv').data,raw)
        self.assertEqual(client.get('/releases/test/files/science.csv').data,raw)

        with self.assertRaisesRegex(ValueError, "checksum"):
            self.client(release)

    def test_comparison_preserves_duplicate_tokens_units_context_and_missing_values(self):
        model=self.model+b"F1 0 0\nCLOCK TT(TAI)\n"
        self.inventory['solutions']=[read_solution('source.par',model,self.inventory['solutions'][0]['source'],{})]
        self.inventory['table_solutions']=[{'source_type':'publication_table','pulsar':'J0000+0000',
            'publication':'https://example.org/table','artifact_url':'https://example.org/table.html',
            'table':'Table 1','column':{'label':'Printed fit'},'transcription_sha256':'tablehash',
            'context':{'fit':'Separate table fit <script>bad</script>'},
            'fields':{'F1':{'reported':'-1.0(1)e-16','units':'Hz/s'},'PB':{'reported':None,'units':'day'}}}]
        self.timing.write_text(json.dumps(self.inventory))
        client=self.client()
        response=client.get('/pulsars/B0000+00/compare?left=1&right=2')
        self.assertEqual(response.status_code,200)
        for token in ('-1e-16','-1.0(1)e-16','Hz/s','Fit/error tokens: 0','Not reported','Not present','TT(TAI)'):
            self.assertIn(token,response.text)
        self.assertIn('&lt;script&gt;',response.text)
        self.assertNotIn('<script>bad</script>',response.text)
        self.assertEqual(client.get('/pulsars/J0000+0000/compare?right=3').status_code,404)
        self.assertEqual(client.get('/pulsars/J0000+0000/solutions/1/par').data,model)

    def test_acceleration_components_both_methods_zero_and_provenance_download(self):
        release=self.base/'release';release.mkdir()
        provenance={'fit':{'path':'source.par','sha256':self.inventory['solutions'][0]['sha256'],
                           'source':self.inventory['solutions'][0]['source']},
                    'note':'<script>untrusted</script>'}
        row={'pulsar':'J0000+0000','binary_acceleration_mm_s_yr':'0','binary_uncertainty_mm_s_yr':'0',
             'spin_acceleration_mm_s_yr':'1.23456789','spin_uncertainty_mm_s_yr':'',
             'binary_period_derivative_s_s':'-1.234e-12','binary_shklovskii_s_s':'0',
             'binary_gr_s_s':'-1.0e-12','binary_distance_method':'recorded estimator',
             'binary_sky_lon_deg':'0','binary_sky_lat_deg':'-12.3456789',
             'binary_sky_frame':'equatorial (J2000)','binary_sky_epoch_mjd':'58000.0000',
             'binary_sky_epoch_timescale':'TCB',
             'binary_provenance_json':json.dumps(provenance),'spin_provenance_json':'{}',
             'binary_status':'diagnostic_pending','spin_status':'review_pending','galactic_sample_excluded':'true'}
        output=StringIO(newline='');writer=csv.DictWriter(output,fieldnames=row.keys());writer.writeheader();writer.writerow(row)
        raw=output.getvalue().encode();(release/'science.csv').write_bytes(raw)
        (release/'release.json').write_text(json.dumps({'version':'test','science_csv_sha256':sha256(raw).hexdigest(),
            'inputs':{'timing':sha256(self.timing.read_bytes()).hexdigest()},'changelog':['Display fixture']}))
        client=self.client(release);page=client.get('/pulsars/J0000+0000').text
        for text in ('Binary · test','Spin · test','Shklovskii contribution','GR contribution','-1.234e-12',
                     'recorded estimator','Excluded from Galactic sample','1.23456789','&lt;script&gt;',
                     'Recorded position','-12.3456789','58000.0000','TCB','Exact source timing record'):
            self.assertIn(text,page)
        self.assertNotIn('<script>untrusted</script>',page)
        response=client.get('/pulsars/B0000+00/accelerations/binary.json')
        self.assertEqual(response.json['record']['provenance'],provenance)
        self.assertEqual(response.json['record']['acceleration'],'0')
        from catalog.web_check import check_catalog
        checked=check_catalog(self.timing,release)
        self.assertEqual(checked['status'],'passed')
        self.assertEqual(checked['counts']['acceleration_provenance_exports'],2)
        self.assertEqual(checked['counts']['release_downloads'],2)

        self.assertEqual(response.json['record']['uncertainty'],'0')
        self.assertEqual(client.get('/pulsars/J0000+0000/accelerations/invalid.json').status_code,404)
        self.assertIn('Display fixture',client.get('/releases/test').text)
        self.assertEqual(client.get('/releases/test/files/science.csv').data,raw)
        listing=client.get('/accelerations?include_apparent=1&display=both').text
        self.assertIn('1.23456789',listing)
        selected=list(csv.DictReader(StringIO(client.get('/accelerations/selection.csv',query_string={
            'q':'B0000+00','include_apparent':'1','display':'both','page':99}).text)))
        self.assertEqual(selected,[row])
        self.assertEqual(list(csv.DictReader(StringIO(client.get('/accelerations/selection.csv').text))),[])
        self.assertEqual(client.get('/accelerations.csv').data,raw)


    def test_reference_pulsar_displays_both_methods_without_invented_components(self):
        model=self.model.replace(b'J0000+0000',b'J0437-4715')
        self.inventory['solutions']=[read_solution('source.par',model,self.inventory['solutions'][0]['source'],{})]
        self.inventory['aliases']={};self.timing.write_text(json.dumps(self.inventory))
        page=self.client().get('/pulsars/J0437-4715').text
        self.assertIn('Binary · Donlon v3',page);self.assertIn('Spin · Donlon v3',page)
        self.assertIn('Correction components are not supplied',page)
        self.assertIn('No compiled acceleration releases',self.client().get('/releases').text)

    def test_release_archive_preserves_historical_inputs_and_rejects_tampering(self):
        archive=self.base/'releases';old=archive/'old';old.mkdir(parents=True)
        raw=b'pulsar,binary_acceleration_mm_s_yr\nJ0000+0000,1\n'
        (old/'science.csv').write_bytes(raw)
        (old/'release.json').write_text(json.dumps({'version':'old','science_csv_sha256':sha256(raw).hexdigest(),
                                                 'inputs':{'timing':'historical-snapshot'},'changelog':['Historical entry']}))
        config=type('ArchiveConfig',(),{'TESTING':True,'TIMING_INVENTORY':str(self.timing),
                                      'ACCELERATION_RELEASES':str(archive)})
        client=self.create_app(config).test_client()
        self.assertIn('Historical entry',client.get('/releases/old').text)
        self.assertIn('historical-snapshot',client.get('/releases/old').text)
        self.assertEqual(client.get('/releases/old/files/science.csv').data,raw)
        self.assertEqual(client.get('/releases/old/files/secret.txt').status_code,404)
        self.assertEqual(client.get('/releases/absent').status_code,404)
        newer=archive/'newer';newer.mkdir()
        new_raw=raw.replace(b',1\n',b',2.0000\n')
        (newer/'science.csv').write_bytes(new_raw)
        (newer/'release.json').write_text(json.dumps({'version':'newer','science_csv_sha256':sha256(new_raw).hexdigest(),
                                                    'inputs':{'timing':'another-historical-snapshot'}}))
        client=self.create_app(config).test_client()
        comparison=client.get('/releases/compare?left=old&right=newer')
        self.assertEqual(comparison.status_code,200)
        self.assertIn('2.0000',comparison.text)
        self.assertIn('Unavailable',comparison.text)
        self.assertEqual(client.get('/releases/compare?left=missing').status_code,404)
        (old/'science.csv').write_bytes(raw+b'changed')
        with self.assertRaisesRegex(ValueError,'checksum mismatch'):self.create_app(config)

    def test_catalog_pagination_sorting_and_type_filters(self):
        source=self.inventory['solutions'][0]['source']
        self.inventory['solutions']=[read_solution(f'{n}.par',self.model.replace(b'J0000+0000',f'J{n:04d}+0000'.encode()),source,{})
                                    for n in range(60)]
        self.timing.write_text(json.dumps(self.inventory));client=self.client()
        page=client.get('/?per_page=25').text
        self.assertIn('60 matching pulsars',page);self.assertIn('J0024+0000',page);self.assertNotIn('J0025+0000',page)
        page=client.get('/?per_page=25&page=2').text
        self.assertIn('J0025+0000',page);self.assertNotIn('J0000+0000',page)
        self.assertEqual(client.get('/?per_page=25&page=4').status_code,404)
        self.assertIn('No pulsars match',client.get('/?record_type=tables').text)
        self.inventory['solutions'].append({**self.inventory['solutions'][-1],'path':'extra.par'})
        self.timing.write_text(json.dumps(self.inventory));page=self.client().get('/?sort=records&per_page=25').text
        self.assertLess(page.index('>J0059+0000</a>'),page.index('>J0000+0000</a>'))

    def test_recorded_positions_fit_identity_and_health_are_display_only(self):
        from catalog.display import acceleration_details, matching_fit_number
        record=self.inventory['solutions'][0]
        provenance={'fit':{key:record[key] for key in ('path','sha256','source')}}
        self.assertEqual(matching_fit_number(provenance,[record]),1)
        self.assertIsNone(matching_fit_number(provenance,[record,record]))
        self.assertIsNone(matching_fit_number({'fit':{'path':record['path']}},[record]))
        provenance['fit']['sha256']='wrong'
        self.assertIsNone(matching_fit_number(provenance,[record]))
        row={'pulsar':'J0000+0000','binary_acceleration_mm_s_yr':'0',
             'binary_sky_lon_deg':'0','binary_sky_lat_deg':'-12.3456789','binary_sky_frame':'equatorial (J2000)',
             'binary_sky_epoch_mjd':'58000.0000','binary_sky_epoch_timescale':'TCB'}
        result=acceleration_details('J0000+0000',{},None,{'version':'example'},[row])[0]
        self.assertEqual([p['value'] for p in result['position']],['0','-12.3456789','equatorial (J2000)','58000.0000','TCB'])
        response=self.client().get('/health')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json['timing_inventory_sha256'],sha256(self.timing.read_bytes()).hexdigest())
        self.assertEqual(response.json['indexed_pulsars'],1)
        self.assertEqual(response.json['acceleration_dataset'],'published_reference')
        self.assertNotIn(str(self.base),response.text)

    def test_correlation_details_retain_scales_selected_coefficients_and_embedded_fit(self):
        embedded=read_solution('embedded.par',self.model+b'PX 0 0\n',self.inventory['solutions'][0]['source'],{})
        matrix={'pulsar':'J0000+0000','embedded_model':embedded,'matrix_path':'source.correlation.hdf5',
                'shape':[2,2],'matrix_sha256':'matrix-fingerprint',
                'matrix_parameters':[{'label':'PX','sigma':0,'units':'original-unit <script>'}],
                'tracked_coefficients':[{'parameters':['PX','F0'],'coefficient':-0.123456789}],
                'packaged_model_comparison':{'fields':{'F0':{'same_value_token':True,'same_trailing_tokens':False}}}}
        path=self.base/'correlations.json';path.write_text(json.dumps({'correlations':[matrix]}))
        config=type('MatrixConfig',(),{'TESTING':True,'TIMING_INVENTORY':str(self.timing),'CORRELATION_INVENTORY':str(path)})
        client=self.create_app(config).test_client()
        response=client.get('/pulsars/B0000+00/correlations/1')
        self.assertEqual(response.status_code,200)
        for value in ('-0.123456789','original-unit &lt;script&gt;','matrix-fingerprint','Embedded timing-model fields'):
            self.assertIn(value,response.text)
        self.assertNotIn('original-unit <script>',response.text)
        response=client.get('/pulsars/J0000+0000/correlations/1/evidence.json')
        self.assertEqual(response.json['record'],matrix)
        self.assertEqual(client.get('/pulsars/J0000+0000/correlations/1/model').data,embedded['timing_file'].encode())
        self.assertEqual(client.get('/pulsars/J0000+0000/correlations/2').status_code,404)

    @unittest.skipUnless(find_spec('numpy'),'NumPy needed to load the existing companion verifier')
    def test_archive_companions_are_exact_pinned_and_cannot_escape_bundle(self):
        from catalog.release_browser import release_index
        archive=self.base/'archive';release=archive/'old';release.mkdir(parents=True)
        science=b'pulsar\nJ0000+0000\n';distance=b'pulsar,distance_kpc\nJ0000+0000,1.234\n'
        draws=b'pulsar,draw\nJ0000+0000,0\n'
        metadata={'version':'old','science_csv_sha256':sha256(science).hexdigest(),
                  'dm_distances':{'file':'distances.csv','sha256':sha256(distance).hexdigest()},
                  'joint_uncertainty':{'draws':'draws.csv','summary':'joint.json'}}
        raw=json.dumps(metadata).encode()
        summary={'release_version':'old','release_manifest_sha256':sha256(raw).hexdigest(),
                 'science_csv_sha256':sha256(science).hexdigest(),'draws_csv_sha256':sha256(draws).hexdigest()}
        for name,data in {'release.json':raw,'science.csv':science,'distances.csv':distance,
                          'draws.csv':draws,'joint.json':json.dumps(summary).encode()}.items():(release/name).write_bytes(data)
        config=type('ArchiveConfig',(),{'TESTING':True,'TIMING_INVENTORY':str(self.timing),'ACCELERATION_RELEASES':str(archive)})
        client=self.create_app(config).test_client()
        self.assertEqual(client.get('/releases/old/files/draws.csv').data,draws)
        self.assertEqual(client.get('/releases/old/files/distances.csv').data,distance)
        (release/'draws.csv').write_bytes(draws+b'changed')
        with self.assertRaisesRegex(ValueError,'does not match'):release_index(archive=archive)
        metadata['dm_distances']['file']='../outside.csv'
        (release/'release.json').write_text(json.dumps(metadata))
        with self.assertRaisesRegex(ValueError,'unsafe'):release_index(archive=archive)

    def test_public_catalog_factory_requires_snapshot_and_has_no_live_calculation_routes(self):
        from app import create_catalog_app
        with self.assertRaisesRegex(ValueError,'PSR_TIMING_INVENTORY is required'):
            create_catalog_app(type('Missing',(),{}))
        config=type('Public',(),{'TESTING':True,'TIMING_INVENTORY':str(self.timing)})
        client=create_catalog_app(config).test_client()
        self.assertEqual(client.get('/health').json['status'],'ready')
        self.assertEqual(client.post('/generate-field',json={'pulsars':['J0000+0000']}).status_code,404)
        self.assertEqual(client.get('/field-map').status_code,404)
        self.assertEqual(client.get('/pulsars/J0000+0000').status_code,200)

    def map_fixture(self):
        import base64
        from catalog import web
        folder=self.base/'plots';folder.mkdir()
        data=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aEuoAAAAASUVORK5CYII=')
        (folder/'plot.png').write_bytes(data)
        reference=Path(web.__file__).with_name('donlon-v3-accelerations.json').read_bytes()
        manifest={'inputs':{'timing_inventory_sha256':sha256(self.timing.read_bytes()).hexdigest(),
                            'acceleration_dataset_sha256':sha256(reference).hexdigest()},
                  'products':[{'id':'fixture','title':'Existing plot <script>',
                               'caption':'Recorded caption <script>','file':'plot.png',
                               'sha256':sha256(data).hexdigest(),'provenance':{'source':'Saved test product'}}]}
        path=folder/'maps.json';path.write_text(json.dumps(manifest))
        config=type('MapConfig',(),{'TESTING':True,'TIMING_INVENTORY':str(self.timing),'COMPILED_MAPS':str(path)})
        return path,manifest,data,config

    def test_compiled_map_display_download_and_provenance_preserve_original(self):
        path,manifest,data,config=self.map_fixture()
        client=self.create_app(config).test_client()
        page=client.get('/maps/fixture')
        self.assertEqual(page.status_code,200)
        self.assertIn('Existing plot &lt;script&gt;',page.text)
        self.assertIn('src="/maps/fixture/plot"',page.text)
        self.assertNotIn('Existing plot <script>',page.text)
        self.assertEqual(client.get('/maps/fixture/plot').data,data)
        self.assertNotIn('attachment',client.get('/maps/fixture/plot').headers['Content-Disposition'])
        download=client.get('/maps/fixture/download')
        self.assertEqual(download.data,data)
        self.assertIn('attachment',download.headers['Content-Disposition'])
        evidence=client.get('/maps/fixture/provenance.json').json
        self.assertEqual(evidence['record'],manifest['products'][0])
        self.assertEqual(evidence['inputs'],manifest['inputs'])
        self.assertEqual(evidence['manifest_sha256'],sha256(path.read_bytes()).hexdigest())
        self.assertEqual(client.get('/health').json['compiled_maps'],1)
        self.assertEqual(client.get('/maps/missing').status_code,404)
        self.assertEqual(client.get('/maps/missing/plot').status_code,404)
        self.assertIn('No compatible compiled map products',self.client().get('/maps').text)

    def test_compiled_map_input_mismatch_and_corruption_rejected_before_serving(self):
        path,manifest,data,config=self.map_fixture()
        for key in ('timing_inventory_sha256','acceleration_dataset_sha256'):
            original=manifest['inputs'][key];manifest['inputs'][key]='wrong'
            path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError,'inputs do not match'):self.create_app(config)
            manifest['inputs'][key]=original
        path.write_text(json.dumps(manifest));(path.parent/'plot.png').write_bytes(data+b'changed')
        with self.assertRaisesRegex(ValueError,'checksum mismatch'):self.create_app(config)

    def test_compiled_maps_reject_path_escape_duplicate_ids_and_wrong_formats(self):
        path,manifest,data,config=self.map_fixture()
        original=manifest['products'][0].copy()
        manifest['products'][0]['file']='../plot.png';path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError,'within its manifest'):self.create_app(config)
        manifest['products']=[original,original];path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError,'unique safe'):self.create_app(config)
        manifest['products']=[{**original,'file':'plot.jpg'}]
        (path.parent/'plot.jpg').write_bytes(data);path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError,'signature'):self.create_app(config)
        manifest['products']=[{**original,'file':'plot.svg'}]
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError,'PNG, JPEG or PDF'):self.create_app(config)

    def test_joint_display_preserves_recorded_quantiles_and_refuses_cross_fit_intervals(self):
        from flask import render_template
        from catalog.display import recorded_joint_intervals, acceleration_details
        record=self.inventory['solutions'][0]
        fit={key:record[key] for key in ('path','sha256','source')}
        row={'pulsar':'J0000+0000','binary_acceleration_mm_s_yr':'0',
             'binary_provenance_json':json.dumps({'fit':fit})}
        estimate=acceleration_details('J0000+0000',{},None,{'version':'fixture'},[row])[0]
        stored={'status':'diagnostic','fit':fit,'intervals':{'acceleration_mm_s_yr':[-0.123456789,0,0.987654321]},
                'intervals_95':{'distance_kpc':[1.01,2.02,3.03]}}
        report={'model':'Recorded model <script>','interval_quantiles':[0.16,0.5,0.84],
                'interval_quantiles_95':[0.025,0.5,0.975],'estimates':{'B0000+00':{'binary':stored}}}
        joint=recorded_joint_intervals(report,'J0000+0000',self.inventory['aliases'],estimate)
        self.assertEqual(joint['groups'][0]['rows'],stored['intervals'])
        self.assertEqual(joint['groups'][1]['quantiles'],report['interval_quantiles_95'])
        estimate['joint']=joint
        app=self.client().application
        with app.test_request_context():
            page=render_template('catalog/acceleration_details.html',name='J0000+0000',accelerations=[estimate])
        for value in ('Quantile 0.025','-0.123456789','0.987654321','Recorded model &lt;script&gt;'):
            self.assertIn(value,page)
        changed={**stored,'fit':{**fit,'sha256':'another-fit'}}
        report['estimates']['B0000+00']['binary']=changed
        refused=recorded_joint_intervals(report,'J0000+0000',self.inventory['aliases'],estimate)
        self.assertEqual(refused['groups'],[])
        self.assertIn('mismatch',refused['status'])
        report['estimates']['B0000+00']['binary']={**stored,'intervals':{'distance_kpc':[1,2]}}
        self.assertIn('layout',recorded_joint_intervals(report,'J0000+0000',self.inventory['aliases'],estimate)['status'])

    def test_acceleration_search_both_methods_paging_and_complete_selection_export(self):
        self.inventory['aliases']['B0000+00']='J0437-4715'
        self.timing.write_text(json.dumps(self.inventory));client=self.client()
        params=[('filter','1'),('methods','binary'),('methods','spin'),('display','both'),('per_page','25')]
        page=client.get('/accelerations',query_string=params)
        self.assertEqual(page.status_code,200)
        self.assertIn('68 estimates for 53 pulsars',page.text)
        self.assertIn('Page 1 of 3',page.text)
        self.assertIn('methods=binary',page.text);self.assertIn('methods=spin',page.text)
        self.assertEqual(client.get('/accelerations',query_string=params+[('page','2')]).status_code,200)
        self.assertEqual(client.get('/accelerations',query_string=params+[('page','4')]).status_code,404)
        rows=list(csv.DictReader(StringIO(client.get('/accelerations/selection.csv',query_string=params+[('page','999')]).text)))
        self.assertEqual(len(rows),68)
        aliases=list(csv.DictReader(StringIO(client.get('/accelerations/selection.csv',query_string={'q':'B0000+00','display':'both'}).text)))
        self.assertEqual([row['method'] for row in aliases],['binary','spin'])
        self.assertTrue(all(row['pulsar']=='J0437-4715' for row in aliases))
        self.assertIn('2 estimates for 1 pulsar',client.get('/accelerations',query_string={'q':'B0000+00','display':'both'}).text)
        self.assertEqual(len(list(csv.DictReader(StringIO(client.get('/accelerations.csv').text)))),53)

    def test_coverage_paging_does_not_truncate_selected_csv(self):
        roster=self.coverage_roster()
        for number in range(4000,4055):
            roster['pulsars'][f'J{number}+0000']={'field_screen':{'status':'below_threshold'},'atnf_fields':{},
                'timing_files_in_searched_inventories':0,'timing_table_columns_in_searched_inventories':0}
        (self.base/'discovery-roster.json').write_text(json.dumps(roster))
        client=self.client();query={'coverage':'missing','per_page':25}
        page=client.get('/coverage',query_string=query).text
        self.assertIn('56 matching entries',page);self.assertIn('Page 1 of 3',page)
        self.assertNotIn('J4024+0000',page)
        second=client.get('/coverage',query_string={**query,'page':2}).text
        self.assertIn('J4024+0000',second)
        self.assertIn('coverage=missing',second)
        rows=list(csv.DictReader(StringIO(client.get('/coverage.csv',query_string={**query,'page':2}).text)))
        self.assertEqual(len(rows),56)
        self.assertEqual(client.get('/coverage',query_string={**query,'page':4}).status_code,404)

    def test_acceleration_only_pulsar_has_details_without_mutating_timing_counts(self):
        client=self.client();before=client.get('/health').json
        page=client.get('/pulsars/J0437-4715')
        self.assertEqual(page.status_code,200)
        self.assertIn('No timing records are indexed',page.text)
        self.assertIn('Binary · Donlon v3',page.text);self.assertIn('Spin · Donlon v3',page.text)
        self.assertEqual(client.get('/pulsars/J0437-4715/accelerations/binary.json').status_code,200)
        self.assertEqual(client.get('/pulsars/J0437-4715/compare').status_code,404)
        self.assertEqual(client.get('/pulsars/J0437-4715/solutions/1/par').status_code,404)
        self.assertEqual(client.get('/health').json,before)
        self.assertIn('/pulsars/J0437-4715',client.get('/accelerations',query_string={'q':'J0437'}).text)

    def test_release_comparison_paging_name_search_and_literal_record_changes(self):
        archive=self.base/'versions';archive.mkdir()
        for version in ('left','right'):
            folder=archive/version;folder.mkdir()
            output=StringIO(newline='');writer=csv.DictWriter(output,fieldnames=('pulsar','binary_acceleration_mm_s_yr'))
            writer.writeheader()
            for number in range(57):
                writer.writerow({'pulsar':f'J{number:04d}+0000','binary_acceleration_mm_s_yr':
                                 '0.000000000123456' if version=='right' and number==56 else '0'})
            raw=output.getvalue().encode();(folder/'science.csv').write_bytes(raw)
            (folder/'release.json').write_text(json.dumps({'version':version,'science_csv_sha256':sha256(raw).hexdigest()}))
        config=type('Versions',(),{'TESTING':True,'TIMING_INVENTORY':str(self.timing),'ACCELERATION_RELEASES':str(archive)})
        client=self.create_app(config).test_client()
        page=client.get('/releases/compare?left=left&right=right&per_page=25').text
        self.assertIn('57 matching pulsars',page);self.assertNotIn('J0056+0000',page)
        self.assertIn('J0056+0000',client.get('/releases/compare?left=left&right=right&per_page=25&page=3').text)
        changed=client.get('/releases/compare?left=left&right=right&changed=1').text
        self.assertIn('1 matching pulsar',changed);self.assertIn('0.000000000123456',changed)
        self.assertIn('0 matching pulsars',client.get('/releases/compare?left=left&right=right&q=absent').text)

    def test_active_release_structure_errors_fail_at_startup(self):
        cases=[({'pulsar':'J0000+0000'},'missing acceleration or uncertainty columns'),
               ({'pulsar':'J0000+0000','binary_acceleration_mm_s_yr':'0','binary_uncertainty_mm_s_yr':'',
                 'spin_acceleration_mm_s_yr':'','spin_uncertainty_mm_s_yr':'',
                 'binary_provenance_json':'not-json'},'invalid embedded JSON')]
        for index,(row,message) in enumerate(cases):
            folder=self.base/f'release-{index}';folder.mkdir()
            output=StringIO(newline='');writer=csv.DictWriter(output,fieldnames=row.keys());writer.writeheader();writer.writerow(row)
            raw=output.getvalue().encode();(folder/'science.csv').write_bytes(raw)
            (folder/'release.json').write_text(json.dumps({'version':f'test-{index}',
                'science_csv_sha256':sha256(raw).hexdigest(),'inputs':{'timing':sha256(self.timing.read_bytes()).hexdigest()}}))
            with self.subTest(message=message),self.assertRaisesRegex(ValueError,message):self.client(folder)

    def test_dataset_overview_describes_actual_inputs_without_local_paths(self):
        client=self.client();response=client.get('/catalog.json')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json['indexed_pulsars'],1)
        self.assertEqual(response.json['timing_files'],1)
        self.assertEqual(response.json['table_columns'],0)
        self.assertEqual(response.json['publication_identifiers'],1)
        self.assertEqual(response.json['verification'],'standalone_inventory')
        self.assertEqual(response.json['acceleration_version'],'Donlon v3')
        self.assertEqual(response.json['timing_inventory_sha256'],sha256(self.timing.read_bytes()).hexdigest())
        page=client.get('/about')
        self.assertEqual(page.status_code,200)
        self.assertIn('published Donlon v3 comparison values',page.text)
        self.assertIn(response.json['timing_inventory_sha256'],page.text)
        self.assertNotIn(str(self.base),page.text+response.text)
        self.assertEqual(client.post('/catalog.json',json={}).status_code,405)

    def test_release_dictionary_page_retains_definitions_and_exact_json(self):
        archive=self.base/'archive';folder=archive/'example';folder.mkdir(parents=True)
        science=b'pulsar\nJ0000+0000\n'
        dictionary={'release_version':'example','missing_value':'An empty cell means unavailable.',
                    'columns':[{'name':'pulsar','description':'Recorded identifier <script>unsafe</script>'}]}
        raw=json.dumps(dictionary).encode()
        metadata={'version':'example','science_csv_sha256':sha256(science).hexdigest(),
                  'data_dictionary_sha256':sha256(raw).hexdigest()}
        (folder/'release.json').write_text(json.dumps(metadata));(folder/'science.csv').write_bytes(science)
        (folder/'data-dictionary.json').write_bytes(raw)
        config=type('DictionaryConfig',(),{'TESTING':True,'TIMING_INVENTORY':str(self.timing),
                                          'ACCELERATION_RELEASES':str(archive)})
        client=self.create_app(config).test_client()
        page=client.get('/releases/example/dictionary')
        self.assertEqual(page.status_code,200)
        self.assertIn('Recorded identifier &lt;script&gt;',page.text)
        self.assertNotIn('<script>unsafe</script>',page.text)
        self.assertIn('An empty cell means unavailable.',page.text)
        self.assertIn('Read the data dictionary',client.get('/releases/example').text)
        self.assertEqual(client.get('/releases/example/files/data-dictionary.json').data,raw)
        self.assertEqual(client.get('/releases/missing/dictionary').status_code,404)

    def test_whole_catalog_checker_reports_download_mismatch(self):
        from catalog.web_check import check_catalog

        report = check_catalog(self.timing)
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["counts"]["exact_par_downloads"], 1)
        self.inventory["solutions"][0]["sha256"] = "incorrect"
        self.timing.write_text(json.dumps(self.inventory))
        report = check_catalog(self.timing)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(len(report["failures"]), 1)
        self.assertIn("checksum", report["failures"][0]["error"])

    def test_whole_catalog_checker_loads_and_checks_embedded_models(self):
        from catalog.web_check import check_catalog

        embedded = self.inventory["solutions"][0]
        matrix = {"pulsar": "J0000+0000", "matrix_path": "fit.correlation.hdf5", "shape": [1, 1],
                  "embedded_model": embedded}
        path = self.base / "correlations.json"
        path.write_text(json.dumps({"correlations": [matrix]}))
        report = check_catalog(self.timing)
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["counts"]["exact_embedded_model_downloads"], 1)
        matrix["embedded_model"] = {**embedded, "sha256": "incorrect"}
        path.write_text(json.dumps({"correlations": [matrix]}))
        report = check_catalog(self.timing)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(len(report["failures"]), 1)
        self.assertIn("embedded model", report["failures"][0]["error"])

    def coverage_roster(self):
        def entry(status, files=0, cluster=False):
            fields = {"F1": {"value_token": "-1e-16", "trailing_tokens": ["demo"], "line": 1}}
            if cluster:
                fields["ASSOC"] = {"value_token": "GC:Demo", "trailing_tokens": [], "line": 2}
            return {"field_screen": {"status": status}, "atnf_fields": fields,
                    "timing_files_in_searched_inventories": files,
                    "timing_table_columns_in_searched_inventories": 0}
        roster = {"aliases": {"B1111+11": "J1111+1111"}, "references": {"demo": "A <script>alert(1)</script> citation"},
                  "database_sha256": "synthetic-roster", "atnf_release": {"version": "test"},
                  "observed_dipole_threshold_gauss": "1e11",
                  "searched_inventories": [{"inventory_sha256": sha256(self.timing.read_bytes()).hexdigest()}],
                  "pulsars": {"J0000+0000": entry("below_threshold", files=1),
                              "J1111+1111": entry("below_threshold", cluster=True),
                              "J2222+2222": entry("unavailable"), "J3333+3333": entry("at_or_above_threshold")}}
        (self.base / "discovery-roster.json").write_text(json.dumps(roster))
        return roster

    def test_coverage_page_and_csv_share_scope_and_preserve_provenance(self):
        self.coverage_roster()
        client = self.client()
        response = client.get("/coverage")
        self.assertEqual(response.status_code, 200)
        self.assertIn("1 indexed", response.text)
        self.assertIn("1 without indexed timing", response.text)
        self.assertNotIn("<script>alert", response.text)
        self.assertIn("&lt;script&gt;", response.text)
        rows = list(csv.DictReader(StringIO(client.get("/coverage.csv").text)))
        self.assertEqual([r["pulsar"] for r in rows], ["J0000+0000", "J1111+1111"])
        self.assertTrue(all(r["timing_inventory_sha256"] == sha256(self.timing.read_bytes()).hexdigest() for r in rows))
        self.assertEqual(rows[1]["coverage"], "no_indexed_timing")
        self.assertIn("demo", rows[1]["derivative_references_json"])

    def test_coverage_filters_include_unindexed_clusters_aliases_and_uncertain_fields(self):
        self.coverage_roster()
        client = self.client()
        cases = {"?coverage=missing": ["J1111+1111"], "?environment=field": ["J0000+0000"],
                 "?environment=cluster%3ADemo&q=B1111%2B11": ["J1111+1111"],
                 "?screen=unavailable": ["J2222+2222"], "?screen=all&coverage=indexed": ["J0000+0000"],
                 "?q=absent": []}
        for query, names in cases.items():
            rows = list(csv.DictReader(StringIO(client.get("/coverage.csv" + query).text)))
            self.assertEqual([row["pulsar"] for row in rows], names, query)

    def test_coverage_hidden_without_roster_and_mismatched_roster_rejected(self):
        client = self.client()
        self.assertEqual(client.get("/coverage").status_code, 404)
        self.assertNotIn('href="/coverage"', client.get("/").text)
        roster = self.coverage_roster()
        roster["searched_inventories"] = [{"inventory_sha256": "wrong"}]
        (self.base / "discovery-roster.json").write_text(json.dumps(roster))
        with self.assertRaisesRegex(ValueError, "different snapshots"):
            self.client()


if __name__ == "__main__":
    unittest.main()
