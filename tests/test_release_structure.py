"""Verify compiled release structure without scientific transformations."""
import csv
from io import StringIO
import json
import unittest

from catalog.release_browser import science_records


class ReleaseStructureTests(unittest.TestCase):
    def test_original_strings_and_missing_values_remain_unchanged(self):
        row={'pulsar':'J0000+0000','binary_acceleration_mm_s_yr':'-0.000000000123456789',
             'binary_uncertainty_mm_s_yr':'0','spin_acceleration_mm_s_yr':'',
             'binary_provenance_json':json.dumps({'timing_fields':{'F1':{'value_token':'-1.234D-16'}}}),
             'acceleration_context_json':'[]'}
        stream=StringIO(newline='');writer=csv.DictWriter(stream,fieldnames=row.keys());writer.writeheader();writer.writerow(row)
        columns,rows=science_records(stream.getvalue().encode(),'test')
        self.assertEqual(columns,list(row))
        self.assertEqual(rows,[row])

    def test_large_provenance_fields_survive_default_csv_limit(self):
        previous=csv.field_size_limit()
        try:
            csv.field_size_limit(131072)
            provenance=json.dumps({'source_evidence':'x'*200000})
            stream=StringIO(newline='');writer=csv.writer(stream)
            writer.writerow(('pulsar','binary_provenance_json'));writer.writerow(('J0000+0000',provenance))
            _,rows=science_records(stream.getvalue().encode(),'large-field')
            self.assertEqual(rows[0]['binary_provenance_json'],provenance)
        finally:
            csv.field_size_limit(previous)

    def test_duplicate_headers_ragged_rows_and_duplicate_names_are_rejected(self):
        for raw in (b'pulsar,pulsar\nJ0000+0000,J0001+0001\n',
                    b'pulsar,value\nJ0000+0000\n',b'pulsar,value\nJ0000+0000,1,extra\n',
                    b'pulsar\nJ0000+0000\nj0000+0000\n', b'pulsar\n"unterminated\n'):
            with self.subTest(raw=raw),self.assertRaises(ValueError):science_records(raw,'test')

    def test_provenance_json_is_checked_before_serving(self):
        for value in ('not-json','[]','null','{"x":NaN}','{"x":Infinity}'):
            stream=StringIO(newline='');writer=csv.writer(stream)
            writer.writerow(('pulsar','binary_provenance_json'));writer.writerow(('J0000+0000',value))
            with self.subTest(value=value),self.assertRaises(ValueError):
                science_records(stream.getvalue().encode(),'test')




class ReleaseDictionaryBindingTests(unittest.TestCase):
    def test_dictionary_version_and_columns_must_match_its_release(self):
        from hashlib import sha256
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from catalog.release_browser import release_index
        with TemporaryDirectory() as temporary:
            folder=Path(temporary);science=b'pulsar\nJ0000+0000\n'
            (folder/'science.csv').write_bytes(science)
            cases=[{'release_version':'another','columns':[{'name':'pulsar','description':'Identifier'}]},
                   {'release_version':'test','columns':[{'name':'other','description':'Wrong column'}]},
                   {'release_version':'test','columns':[{'name':'pulsar','description':'Identifier'}]*2},
                   {'release_version':'test','columns':[{'name':'pulsar'}]}]
            for dictionary in cases:
                raw=json.dumps(dictionary).encode();(folder/'data-dictionary.json').write_bytes(raw)
                (folder/'release.json').write_text(json.dumps({'version':'test',
                    'science_csv_sha256':sha256(science).hexdigest(),'data_dictionary_sha256':sha256(raw).hexdigest()}))
                with self.subTest(dictionary=dictionary),self.assertRaises(ValueError):release_index(active=folder)


if __name__=='__main__':unittest.main()
