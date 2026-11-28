"""Real 1D instrument datasets retain their scientific choices and provenance."""

from itertools import product

from tests.cheminfo import DATA, PROCESSED, CheminfoCase


class CheminfoDiscoveryTests(CheminfoCase):
    def test_mol_titles_survive_standalone_and_sdf_record_boundaries(self):
        contents = (DATA / 'zipped/ibuprofen/ibuprofen.mol').read_bytes()

        self.assertTrue(contents.startswith(b'\n'))

        for (title, separator) in product((b'', b'Price $$$$ sample'), (None, b'$$$$\n', b'$$$$\r\n')):
            with self.subTest(title=title, separator=separator):
                molecule = title + contents
                wrapped = molecule if separator is None else (molecule + separator) * 2

                self.upload('structures', contents=wrapped)
                facts = self.discover()

                self.assertTrue(facts['complete'])
                self.assertEqual(facts['issues'], [])
                items = facts['representations']
                count = 1 if separator is None else 2

                self.assertEqual(len(items), count)
                self.assertEqual(len({item['id'] for item in items}), count)

                for item in items:
                    self.assertEqual(item['kind'], 'structure')
                    self.assertEqual(item['metadata']['formula'], 'C13H18O2')

    def test_real_processed_choices_keep_exact_companions_and_metadata(self):
        for (path, expected) in PROCESSED:
            with self.subTest(archive=path):
                self.fixture('zipped/' + path)
                facts = self.discover()

                self.assertEqual(len(facts['representations']), len(expected))
                ids = set()

                for (directory, nucleus, points) in expected:
                    sources = [{'upload_ref': 'upload:sample', 'member': f'{directory}/{name}'}
                               for name in ('1r', 'procs')]

                    matches = [item for item in facts['representations'] if item['sources'] == sources]

                    self.assertEqual(len(matches), 1)
                    item = matches[0]

                    ids.add(item['id'])
                    self.assertEqual(item['kind'], 'spectrum')
                    self.assertEqual(item['metadata']['nucleus'], nucleus)
                    self.assertEqual(item['metadata']['dimension'], 1)
                    self.assertEqual(item['metadata']['points'], points)
                    self.assertGreater(item['metadata']['frequency_mhz'], 0)

                self.assertEqual(len(ids), len(expected))

    def test_exact_processed_member_does_not_import_unrelated_raw_fid_issues(self):
        self.fixture('zipped/cyclosporin/cyclosporin_1h.zip')

        for member in ('1r', 'procs'):
            with self.subTest(member=member):
                facts = self.discover(member=f'cyclosporin_1h/1/pdata/1/{member}')

                self.assertTrue(facts['complete'])
                self.assertEqual(facts['issues'], [])
                self.one(facts)
