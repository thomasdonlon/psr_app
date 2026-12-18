"""Check source identity parsing without physical matching tolerances."""
import unittest
import io
import tarfile
from tempfile import TemporaryDirectory
from pathlib import Path
from hashlib import sha256
from catalog.gbncc_identity_check import TableCells, check, printed_match


class SourceIdentityTests(unittest.TestCase):
    def test_rounding_uses_printed_digits_not_reported_uncertainty(self):
        self.assertTrue(printed_match('0.719311913668(6)', '0.71931191366786306133'))
        self.assertFalse(printed_match('0.719311913668(999)', '0.719311913670'))
        self.assertTrue(printed_match('-27.40(2)', '-2.7404D1'))
        self.assertFalse(printed_match('-27.40(2)', '27.40'))
        self.assertFalse(printed_match('1.0(2)', 'NaN'))
        for value in ('', '1 or 2', '1.0(1) extra'):
            with self.assertRaises(ValueError):
                printed_match(value, '1')

    def test_html_removes_only_nonvisible_padding_and_duplicate_tex(self):
        parser = TableCells()
        parser.feed('<table><tr><td id="name">J0120<math><mo>−</mo><annotation>-</annotation></math>1837<sup>†</sup></td>'
                    '<td id="value"><span class="ltx_phantom"><span>000</span></span>0.761(2)</td></tr></table>')
        self.assertEqual(parser.cells, {'name':'J0120-1837','value':'0.761(2)'})

    def test_identity_evidence_checks_original_bytes_and_retains_mismatches(self):
        rows = []
        for table, count in ((1, 38), (2, 39)):
            for number in range(count):
                values = [f'J{number:04d}+0000', '1.234(2)', '2.345(2)']
                rows.append('<tr>' + ''.join(f'<td id="S4.T{table}.3.{number+3}.{column}">{value}</td>'
                            for column, value in enumerate(values, 1)) + '</tr>')
        html = ('<table>' + ''.join(rows) + '</table>').encode()
        model = b'PSRJ J0000+00\nF0 1.23401\nELONG 1.23401\nELAT 2.34501\n'
        with TemporaryDirectory() as temporary:
            archive = Path(temporary) / 'models.tar'
            with tarfile.open(archive, 'w') as handle:
                member = tarfile.TarInfo('root/source.par')
                member.size = len(model)
                handle.addfile(member, io.BytesIO(model))
            manifest = {'releases':[{'root':'root','archive_sha256':sha256(archive.read_bytes()).hexdigest()}],
                        'pending_identity_associations':[{'path':'source.par', 'declared_names':['J0000+00'],
                         'pulsar':'J0000+00', 'expected_filename_identity':'J0000+0000',
                         'sha256':sha256(model).hexdigest(), 'git_blob_sha1':'fixture'}]}
            result = check(html, archive, manifest)
            self.assertEqual(len(result['verified']), 1)
            wrong = html.replace(b'2.345(2)', b'3.345(2)')
            result = check(wrong, archive, manifest)
            self.assertEqual(len(result['verified']), 0)
            self.assertIn('do not all match', result['pending'][0]['reason'])
            manifest['pending_identity_associations'][0]['sha256'] = 'stale'
            with self.assertRaisesRegex(ValueError, 'model checksum mismatch'):
                check(html, archive, manifest)
            manifest['releases'][0]['archive_sha256'] = 'stale'
            with self.assertRaisesRegex(ValueError, 'archive checksum mismatch'):
                check(html, archive, manifest)


if __name__ == '__main__':
    unittest.main()
