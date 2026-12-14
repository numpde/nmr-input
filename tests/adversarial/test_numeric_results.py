"""Selected dense spectra cannot expose nonfinite numerical results."""

from copy import deepcopy
import json
import struct
import warnings
from zipfile import ZipFile

from nmr_diagnostics import Sensitivity, render
from nmr_input.errors import InputReadError, SpectrumReadError
from nmr_input.inspection import InspectionIssue
from tests.helpers import InputCase, specimen


class NumericResultTests(InputCase):
    def test_selected_fid_sampling_underflow_keeps_its_native_cause(self):
        parameters = specimen('bruker-acqus.txt').read_text()
        parameters = parameters.replace('##$SFO1= 400\n', '##$SFO1= 1e-308\n').replace('##$SW= 10\n', '##$SW= 1e-308\n')

        self.archive(
            [
                ('sample/fid', specimen('bruker-fid.bin').read_bytes()),
                ('sample/acqus', parameters),
            ]
        )

        selected = self.one(self.discover(), 'fid')

        with self.assertRaises(SpectrumReadError) as rejection:
            self.decode(selected, processing='auto')

        self.assertIsInstance(rejection.exception.__cause__, ZeroDivisionError)
        issue = InspectionIssue(selected.sources[0], rejection.exception)

        self.assert_safe_issue(issue)
        reason = self.issue_text(issue)

        self.assertIn('sampling', reason)
        self.assertIn('sweep_ppm=', reason)
        self.assertIn('frequency_mhz=', reason)
        self.assertNotIn('1e-308', render(issue.diagnostic, allowed=frozenset({Sensitivity.PUBLIC})))

    def test_fid_sampling_underflow_keeps_healthy_discovery_siblings(self):
        contents = specimen('fid.jdx').read_text()
        contents = contents.replace('##$BF1=400\n', '##$BF1=1e-308\n').replace('##$SW=12\n', '##$SW=1e-308\n')

        self.archive(
            [
                ('broken.jdx', contents),
                ('healthy.jdx', specimen('alternate.jdx').read_bytes()),
            ]
        )

        inventory = self.discover()

        self.assertFalse(inventory.complete)
        self.assertEqual('healthy.jdx', self.one(inventory).sources[0].member)
        (issue,) = inventory.issues

        self.assertEqual('broken.jdx', issue.source.member)
        self.assert_safe_issue(issue)
        self.assertIn('sampling', self.issue_text(issue))
        self.assertIn('ZeroDivisionError', self.issue_text(issue))

    def test_selected_decoding_refuses_nonfinite_results_across_formats(self):
        cases = []
        stored_state = json.loads(specimen('stored-shift.nmrium').read_bytes())

        for fault in ('combined shift', 'shifted axis'):
            document = deepcopy(stored_state)
            spectrum = document['data']['spectra'][0]
            operation = spectrum['processings'][0]
            operation['settings'] = 1e308

            if fault == 'combined shift':
                spectrum['processings'].append(deepcopy(operation))
            else:
                spectrum['data']['x'] = [1e308, 1.1e308]
                spectrum['data']['re'] = [0.0, 1.0]

            cases.append((f'NMRium {fault}', [('state.nmrium', json.dumps(document).encode())], 1))

        with ZipFile(specimen('resource-embedded.nmrium.zip')) as archive:
            members = [(name, archive.read(name)) for name in archive.namelist() if not name.endswith('/')]

        document = json.loads(dict(members)['state.json'])
        spectrum = document['data']['spectra'][0]
        operation = spectrum['processings'][0]
        operation['settings'] = 1e308

        spectrum['processings'].append(deepcopy(operation))

        members = [
            (name, json.dumps(document).encode() if name == 'state.json' else contents)
            for (name, contents) in members
        ]

        cases.append(('NMRium resource shift', members, 2))
        jeol = specimen('synthetic.jdf').read_bytes()
        data_offset = struct.unpack_from('>I', jeol, 1284)[0]

        for nonfinite_intensity in (float('nan'), float('inf'), -float('inf')):
            contents = bytearray(jeol)

            struct.pack_into('>d', contents, data_offset, nonfinite_intensity)
            cases.append((f'JEOL {nonfinite_intensity=}', [('spectrum.jdf', bytes(contents))], 1))

        contents = bytearray(jeol)

        struct.pack_into('>d', contents, 272, 1e308)
        struct.pack_into('>d', contents, 336, -1e308)
        cases.append(('JEOL axis overflow', [('spectrum.jdf', bytes(contents))], 1))
        parameters = specimen('bruker-procs.txt').read_text()

        self.assertIn('##$SF= 400\n', parameters)
        self.assertIn('##$SW_p= 4000\n', parameters)

        parameters = (
            parameters
            .replace('##$SF= 400\n', '##$SF= 1e-308\n')
            .replace(
                '##$SW_p= 4000\n',
                '##$SW_p= 1e308\n'
            )
        )

        cases.append(
            (
                'Bruker axis overflow',
                [('sample/1r', specimen('bruker-1r.bin').read_bytes()), ('sample/procs', parameters.encode())],
                2,
            )
        )

        for (case_name, members, component_count) in cases:
            with self.subTest(case_name=case_name), warnings.catch_warnings(record=True):
                self.archive(members)
                inventory = self.discover()

                candidates = [
                    representation
                    for representation in inventory.representations
                    if (representation.kind == 'spectrum') and (len(representation.sources) == component_count)
                ]

                self.assertEqual(1, len(candidates), f'{case_name=} must expose one selected spectrum')
                (selected,) = candidates

                with self.assertRaises(InputReadError) as rejection:
                    self.decode(selected)

                issue = InspectionIssue(selected.sources[0], rejection.exception)

                self.assert_safe_issue(issue)
                reason = self.issue_text(issue)
                count_fact = r'nonfinite_(?:shift|intensity)_count=[1-9][0-9]*'

                self.assertIn('finite', reason)
                self.assertRegex(reason, count_fact)
                self.assertNotRegex(render(issue.diagnostic, allowed=frozenset({Sensitivity.PUBLIC})), count_fact)
