"""Companion names do not grant permission to merge experiments or Uploads."""

import struct
from unittest.mock import patch

from tests.helpers import specimen, InputCase
from nmr_input.bruker import read_bruker_pdata
from nmr_input.refs import SourceRef


class VendorCompanionTests(InputCase):
    def test_lost_bruker_scratch_files_are_operational_failures(self):
        for phase in ('discovery', 'decoding'):
            for missing_file in ('1r', 'procs'):
                with self.subTest(phase=phase, missing_file=missing_file):
                    self.archive([
                        ('experiment/1r', specimen('bruker-1r.bin').read_bytes()),
                        ('experiment/procs', specimen('bruker-procs.txt').read_bytes()),
                        ('proton.jdx', specimen('proton.jdx').read_bytes()),
                    ])
                    facts = self.discover()
                    selected = next(item for item in facts.representations
                                    if item.sources[0].member == 'experiment/1r')

                    def remove_scratch_file(directory, **options):
                        (directory / missing_file).unlink()
                        return read_bruker_pdata(directory, **options)

                    with patch('nmr_input.formats.read_bruker_pdata', side_effect=remove_scratch_file):
                        with self.assertRaises(FileNotFoundError):
                            if phase == 'discovery':
                                self.discover()
                            else:
                                self.decode(selected)

    def test_truncated_jeol_does_not_turn_into_a_complete_inventory(self):
        self.upload('truncated.jdf', contents=specimen('synthetic.jdf').read_bytes()[:4096])
        facts = self.discover()

        self.assertFalse(facts.complete)

        self.assert_issue_mentions(
            facts, SourceRef('upload:sample', None),
            'incomplete', 'spectrum data')

    def test_jeol_dimension_and_axis_unit_are_read_from_the_file(self):
        for (offset, value, evidence) in ((12, 2, 'dimension=2'), (33, 13, 'axis_unit=13')):
            with self.subTest(offset=offset):
                contents = bytearray(specimen('synthetic.jdf').read_bytes())
                contents[offset] = value

                self.upload('unsupported.jdf', contents=bytes(contents))
                facts = self.discover()

                self.assertFalse(facts.complete)
                self.assertEqual(facts.representations, ())

                self.assert_issue_mentions(
                    facts, SourceRef('upload:sample', None), evidence)

    def test_unqualified_vendor_fid_processing_profiles_are_reported(self):
        cases = (
            ('acqus', specimen('bruker-acqus.txt').read_text().replace('##$GRPDLY= 0', '##$GRPDLY= 44.75'),
             'digital-filter profile'),
            ('procpar', specimen('varian-procpar.txt').read_text().replace('\n1 2000\n', '\n1 2200\n', 1),
             'chemical-shift reference profile'),
        )

        for (parameter, text, evidence) in cases:
            with self.subTest(parameter=parameter):
                vendor = 'bruker' if parameter == 'acqus' else 'varian'

                self.archive([
                    ('experiment/fid', specimen(f'{vendor}-fid.bin').read_bytes()),
                    (f'experiment/{parameter}', text.encode()),
                ])

                facts = self.discover()

                self.assertFalse(facts.complete)
                self.assertEqual(facts.representations, ())
                self.assertTrue(any((evidence in self.issue_text(issue)) for issue in facts.issues))
                self.snapshots.clear()

    def test_nonfinite_or_zero_vendor_metadata_is_a_localized_input_issue(self):
        cases = (
            ('processed-bruker', [('experiment/1r', specimen('bruker-1r.bin').read_bytes()),
                                  ('experiment/procs', specimen('bruker-procs.txt').read_text().replace('##$SF= 400', '##$SF= nan').encode())]),
            ('bruker-fid', [('experiment/fid', specimen('bruker-fid.bin').read_bytes()),
                            ('experiment/acqus', specimen('bruker-acqus.txt').read_text().replace('##$SFO1= 400', '##$SFO1= 0').encode())]),
            ('varian-fid', [('experiment/fid', specimen('varian-fid.bin').read_bytes()),
                            ('experiment/procpar', specimen('varian-procpar.txt').read_text().replace('\n1 400\n', '\n1 nan\n', 1).encode())]),
        )

        for (name, members) in cases:
            with self.subTest(name=name):
                self.archive(members)
                facts = self.discover()

                self.assertFalse(facts.complete)
                self.assertEqual(facts.representations, ())

                self.assertTrue(any(('malformed or incomplete' in self.issue_text(issue))
                                    for issue in facts.issues))

                self.snapshots.clear()

    def test_malformed_processed_bruker_data_is_partial_at_discovery(self):
        parameters = specimen('bruker-procs.txt').read_text()

        cases = (
            ('empty', b'', parameters, ('got_points=0', 'at least two')),
            ('truncated', specimen('bruker-1r.bin').read_bytes()[:-1], parameters, ('could not be decoded', 'ValueError')),
            ('nonfinite', struct.pack('<2d', float('nan'), 1.0),
             parameters.replace('##$SI= 64', '##$SI= 2').replace('##$DTYPP= 0', '##$DTYPP= 2'),
             ('nonfinite_intensity_count=1',)),
        )

        for (name, data, procs, evidence) in cases:
            with self.subTest(name=name):
                self.archive([('experiment/1r', data), ('experiment/procs', procs.encode())])
                facts = self.discover()

                self.assertFalse(facts.complete)
                self.assertEqual(facts.representations, ())

                self.assert_issue_mentions(
                    facts, SourceRef('upload:sample', 'experiment/1r'),
                    *evidence)

                self.snapshots.clear()

    def test_processed_bruker_decoding_parameters_are_attributed_to_procs(self):
        parameters = specimen('bruker-procs.txt').read_text().replace('##$DTYPP= 0', '##$DTYPP= 7')

        self.archive([
            ('experiment/1r', specimen('bruker-1r.bin').read_bytes()),
            ('experiment/procs', parameters.encode()),
        ])

        facts = self.discover()

        self.assertFalse(facts.complete)
        self.assertEqual(facts.representations, ())

        self.assert_issue_mentions(
            facts, SourceRef('upload:sample', 'experiment/procs'),
            'procs', 'malformed or incomplete')

    def test_processed_bruker_discovery_preserves_nonproton_metadata(self):
        parameters = specimen('bruker-procs.txt').read_text().replace('##$AXNUC= <1H>', '##$AXNUC= <13C>')

        self.archive([
            ('experiment/1r', specimen('bruker-1r.bin').read_bytes()),
            ('experiment/procs', parameters.encode()),
        ])

        facts = self.discover()

        self.assertTrue(facts.complete)
        self.one(facts, nucleus='13C')

    def test_processed_bruker_discovery_preserves_unknown_nucleus_and_decoder_defaults(self):
        parameters = specimen('bruker-procs.txt').read_text()

        for line in ('##$AXNUC= <1H>\n', '##$BYTORDP= 0\n',
                     '##$DTYPP= 0\n', '##$NC_proc= 0\n'):
            parameters = parameters.replace(line, '')

        self.archive([
            ('experiment/1r', specimen('bruker-1r.bin').read_bytes()),
            ('experiment/procs', parameters.encode()),
        ])

        facts = self.discover()

        self.assertTrue(facts.complete)
        item = self.one(facts, nucleus=None)

        self.assertIsNone(item.metadata['nucleus'])

    def missing_procs(self, facts, source):
        self.assertFalse(facts.complete)
        self.assert_issue_mentions(facts, source, 'unavailable', 'procs')

    def test_separate_uploads_do_not_supply_implicit_bruker_companions(self):
        self.archive([('sample/pdata/1/1r', specimen('bruker-1r.bin').read_bytes())], 'upload:data')
        self.archive([('sample/pdata/1/procs', specimen('bruker-procs.txt').read_bytes())], 'upload:parameters')

        for ref in ('upload:data', 'upload:parameters'):
            with self.subTest(upload=ref):
                facts = self.discover(ref)

                for item in facts.representations:
                    self.assertTrue(all((source.upload_ref == ref) for source in item.sources))

        facts = self.discover('upload:data')

        self.missing_procs(facts, SourceRef('upload:data', 'sample/pdata/1/1r'))

    def test_other_experiment_parameters_do_not_complete_a_bruker_pair(self):
        self.archive([('sample/1/pdata/1/1r', specimen('bruker-1r.bin').read_bytes()),
                      ('sample/2/pdata/1/procs', specimen('bruker-procs.txt').read_bytes())])

        facts = self.discover()

        for item in facts.representations:
            experiments = {source.member.split('/')[1] for source in item.sources}

            self.assertLessEqual(len(experiments), 1, 'A representation combined separate experiments')

        self.missing_procs(facts, SourceRef('upload:sample', 'sample/1/pdata/1/1r'))

    def test_truncated_varian_data_reports_the_affected_member(self):
        self.archive([('sample/fid', specimen('varian-fid.bin').read_bytes()[:60]),
                      ('sample/procpar', specimen('varian-procpar.txt').read_bytes())])

        facts = self.discover()

        self.assertFalse(facts.complete)

        self.assert_issue_mentions(
            facts, SourceRef('upload:sample', 'sample/fid'),
            'incomplete', 'FID data')

    def test_truncated_bruker_and_malformed_vendor_parameters_are_partial(self):
        cases = (
            ('bruker', 'acqus', specimen('bruker-fid.bin').read_bytes()[:16],
             specimen('bruker-acqus.txt').read_bytes(), 'incomplete FID data'),
            ('bruker', 'acqus', specimen('bruker-fid.bin').read_bytes(), b'bad acqus', 'acqus'),
            ('varian', 'procpar', specimen('varian-fid.bin').read_bytes(), b'bad procpar', 'procpar'),
        )

        for (vendor, parameter, fid, parameters, evidence) in cases:
            with self.subTest(vendor=vendor, evidence=evidence):
                self.archive([('sample/fid', fid), (f'sample/{parameter}', parameters)])
                facts = self.discover()

                self.assertFalse(facts.complete)

                self.assertTrue(any((evidence.lower() in self.issue_text(issue).lower())
                                    for issue in facts.issues))

                self.snapshots.clear()
