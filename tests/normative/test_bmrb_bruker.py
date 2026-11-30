"""Complete BMRB experiment folders expose their stored 1D spectra."""

from zipfile import ZipFile

import numpy as np

from tests.helpers import FIXTURES, InputCase


class BmrbBrukerTests(InputCase):
    def test_vanillin_processed_spectra_decode_from_complete_experiments(self):
        for entry in ('bmse000343', 'bmse000597'):
            self.upload(FIXTURES / f'bmrb/{entry}/{entry}-bruker.zip')

            for nucleus, points in (('1H', 65536), ('13C', 131072)):
                with self.subTest(entry=entry, nucleus=nucleus):
                    member = f'nmr/set01/{nucleus}/pdata/1/1r'
                    facts = self.discover(member=member)

                    self.assertTrue(facts.complete)
                    self.assertEqual(facts.issues, ())
                    item = self.one(facts, nucleus=nucleus)

                    self.assertEqual(item.metadata['dimension'], 1)
                    self.assertEqual(item.metadata['points'], points)
                    spectrum = self.decode(item).spectrum

                    self.assertEqual(spectrum.ppm.size, points)
                    self.assertEqual(spectrum.intensities.size, points)
                    self.assertTrue(np.all(np.isfinite(spectrum.intensities)))
                    self.assertTrue(np.all(np.diff(spectrum.ppm) < 0))
                    self.assertGreater(np.ptp(spectrum.intensities), 0)

    def test_bmse000343_stored_maxima_agree_with_bruker_peak_exports(self):
        path = FIXTURES / 'bmrb/bmse000343/bmse000343-bruker.zip'
        self.upload(path)

        with ZipFile(path) as archive:
            for nucleus, count in (('1H', 10), ('13C', 8)):
                directory = f'nmr/set01/{nucleus}/pdata/1'
                rows = [line.split() for line in archive.read(f'{directory}/peak.txt').decode().splitlines()]
                peaks = [float(row[3]) for row in rows if len(row) == 5 and row[0].isdigit()]
                self.assertEqual(len(peaks), count)
                facts = self.discover(member=f'{directory}/1r')
                spectrum = self.decode(self.one(facts, nucleus=nucleus)).spectrum
                step = abs(spectrum.ppm[1] - spectrum.ppm[0])

                for ppm in peaks:
                    with self.subTest(nucleus=nucleus, peak_ppm=ppm):
                        index = int(np.argmin(abs(spectrum.ppm - ppm)))
                        region = spectrum.intensities[index - 3:index + 4]
                        maximum = index - 3 + int(np.argmax(region))

                        self.assertLessEqual(abs(spectrum.ppm[maximum] - ppm), 2 * step)
                        self.assertGreater(spectrum.intensities[maximum], 0.02 * spectrum.intensities.max())
