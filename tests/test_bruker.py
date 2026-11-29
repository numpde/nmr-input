"""Bruker decoding rejects unusable scientific metadata and point counts."""

from itertools import product
import struct

import numpy as np
from nmr_diagnostics import Sensitivity, render

from nmr_input.bruker import read_bruker_pdata
from tests.helpers import InputCase, specimen


class BrukerReaderTests(InputCase):
    def test_reader_rejections_explain_required_metadata_and_point_count(self):
        parameters = specimen('bruker-procs.txt').read_text().replace('##$SI= 64', '##$SI= 2')
        cases = (
            ('##$AXNUC= <1H>', '##$AXNUC= <13C>', struct.pack('<2i', 1, 1),
             ("nucleus='13C'", "required_nucleus='1H'")),
            ('##$PPARMOD= 0', '##$PPARMOD= 1', struct.pack('<2i', 1, 1),
             ("dimension=2", "required_dimension=1")),
            ('##$SI= 2', '##$SI= 4', struct.pack('<2i', 1, 1),
             ("expected_points=4", "got_points=2")),
            ('##$DTYPP= 0', '##$DTYPP= 2', struct.pack('<2d', 1, float('nan')),
             ("nonfinite_intensity_count=1",)),
        )

        for (original, replacement, data, evidence) in cases:
            with self.subTest(evidence=evidence):
                (self.root / 'procs').write_text(parameters.replace(original, replacement))
                (self.root / '1r').write_bytes(data)

                with self.assertRaises(ValueError) as caught:
                    read_bruker_pdata(self.root, required_nucleus="1H")

                for fact in evidence:
                    self.assertIn(fact, render(caught.exception, allowed=frozenset({Sensitivity.INPUT})))

    def test_selected_pair_preserves_binary_encoding_scaling_and_ppm_axis(self):
        parameters = specimen('bruker-procs.txt').read_text().replace('##$SI= 64', '##$SI= 4')
        values = (1, -2, 3, 4)

        for byte_order, data_type, scaling in product((0, 1), (0, 2), (-2, 0, 2)):
            with self.subTest(byte_order=byte_order, data_type=data_type, scaling=scaling):
                procs = parameters.replace('##$BYTORDP= 0', f'##$BYTORDP= {byte_order}')
                procs = procs.replace('##$DTYPP= 0', f'##$DTYPP= {data_type}')
                procs = procs.replace('##$NC_proc= 0', f'##$NC_proc= {scaling}')
                encoding = ('<' if byte_order == 0 else '>') + ('4i' if data_type == 0 else '4d')

                (self.root / 'procs').write_text(procs)
                (self.root / '1r').write_bytes(struct.pack(encoding, *values))
                spectrum = read_bruker_pdata(self.root)

                np.testing.assert_array_equal(spectrum.intensities, np.array(values) * 2.0 ** scaling)
                np.testing.assert_array_equal(spectrum.ppm, np.linspace(10, 0, 4))
