"""A URL-backed state cannot acquire missing bytes or borrow unrelated uploads."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import subprocess
import sys
from threading import Thread
from zipfile import ZipFile

from nmr_input.errors import InputReadError
from nmr_input.inspection import InspectionIssue
from nmr_input.refs import SourceRef
from tests.helpers import specimen, InputCase


class NmriumResourceTests(InputCase):
    def test_json_decoder_limits_are_localized_without_hiding_usable_siblings(self):
        previous_digit_limit = sys.get_int_max_str_digits()

        self.addCleanup(sys.set_int_max_str_digits, previous_digit_limit)
        sys.set_int_max_str_digits(sys.int_info.str_digits_check_threshold)
        nesting = 100_000
        prefix = b'{"version":21,"data":{"spectra":[]},"extra":'

        malformed_states = (
            (prefix + b'[' * nesting + b'0' + b']' * nesting + b'}', RecursionError),
            (prefix + b'1' * (sys.get_int_max_str_digits() + 1) + b'}', ValueError),
        )

        for (contents, cause_type) in malformed_states:
            with self.assertRaises(cause_type):
                json.loads(contents)

            for arrangement in ('upload', 'archive', 'exact-member'):
                with self.subTest(cause_type=cause_type.__name__, arrangement=arrangement):
                    if arrangement == 'upload':
                        self.upload('state.json', contents=contents)
                        member = None
                        source = SourceRef('upload:sample')
                    else:
                        self.archive(
                            [
                                ('state.json', contents),
                                ('valid.jdx', specimen('proton.jdx').read_bytes()),
                            ]
                        )

                        member = 'state.json' if arrangement == 'exact-member' else None
                        source = SourceRef('upload:sample', 'state.json')

                    facts = self.discover(member=member)

                    self.assertFalse(facts.complete)
                    self.assertEqual(1, len(facts.issues))
                    self.assert_issue_mentions(facts, source, 'JSON', 'decoder', cause_type.__name__)
                    self.assert_safe_issue(facts.issues[0])

                    if arrangement == 'archive':
                        valid_spectrum = self.one(facts)

                        self.assertEqual((SourceRef('upload:sample', 'valid.jdx'),), valid_spectrum.sources)
                        self.assertIsNotNone(self.decode(valid_spectrum))
                    else:
                        self.assertEqual((), facts.representations)

    def test_non_state_and_malformed_json_remain_unrecognized(self):
        for contents in (b'Laboratory notes', b'{"version":21,', b'\xff', b'{}'):
            with self.subTest(contents=contents):
                self.archive([('state.json', contents)])
                facts = self.discover(member='state.json')

                self.assertTrue(facts.complete)
                self.assertEqual((), facts.representations)
                self.assertEqual((), facts.issues)

    def test_integral_numeric_dimension_keeps_its_established_dimensionality(self):
        document = json.loads(specimen('mixed.nmrium').read_text())
        document['data']['spectra'][0]['info']['dimension'] = 1.0

        self.upload('spectrum.nmrium', contents=json.dumps(document))
        facts = self.discover()
        proton = self.one(facts)

        self.assertTrue(facts.complete)
        self.assertEqual(1, proton.metadata['dimension'])
        self.assertIsNotNone(self.decode(proton))

    def test_nonfinite_dimension_is_an_issue_without_poisoning_other_spectra(self):
        document = json.loads(specimen('mixed.nmrium').read_text())
        document['data']['spectra'][0]['info']['dimension'] = float('nan')

        self.upload('malformed.nmrium', contents=json.dumps(document))
        facts = self.discover()

        for item in facts.representations:
            json.dumps(item.metadata, allow_nan=False)

        self.assertFalse(facts.complete)
        self.assert_issue_mentions(facts, SourceRef('upload:sample', None), 'dimension=nan', 'positive integer')
        proton = self.one(facts)

        self.assertIsNone(proton.metadata['dimension'])
        carbon = self.one(facts, nucleus='13C')

        self.assertEqual(1, carbon.metadata['dimension'])
        self.assertIsNotNone(self.decode(carbon))

    def assert_unresolved_resource(self, facts, source):
        self.assertFalse(facts.complete, 'Inspection must disclose unresolved resources')
        self.assert_issue_mentions(facts, source, 'unavailable', 'proton.jdx')

    def test_same_name_file_does_not_satisfy_a_url_resource(self):
        wrapper = specimen('resource-wrapper.nmrium').read_bytes()
        proton = specimen('proton.jdx').read_bytes()

        for arrangement in ('separate_uploads', 'zip_siblings'):
            with self.subTest(arrangement=arrangement):
                self.snapshots.clear()

                if arrangement == 'separate_uploads':
                    self.upload('resource-wrapper.nmrium')
                    self.upload('proton.jdx', 'upload:proton')
                    state_source = SourceRef('upload:sample', None)
                    proton_source = SourceRef('upload:proton', None)
                else:
                    self.archive([('state.nmrium', wrapper), ('proton.jdx', proton)])
                    state_source = SourceRef('upload:sample', 'state.nmrium')
                    proton_source = SourceRef('upload:sample', 'proton.jdx')

                facts = self.discover()

                self.assert_unresolved_resource(facts, state_source)

                for item in facts.representations:
                    if state_source in item.sources:
                        self.assertNotIn(
                            proton_source,
                            item.sources,
                            'A matching filename is not a resource association'
                        )

                proton_facts = self.discover('upload:proton') if arrangement == 'separate_uploads' else facts

                self.assertTrue(
                    any(
                        ((item.kind == 'spectrum') and (item.sources == (proton_source,)))
                        for item in proton_facts.representations
                    )
                )

    def test_exact_native_state_resolves_only_its_declared_resource(self):
        self.upload('resource-embedded.nmrium.zip')
        facts = self.discover(member='state.json')

        self.assertTrue(facts.complete)
        choices = [item for item in facts.representations if len(item.sources) == 2]

        self.assertEqual(len(choices), 1)
        item = choices[0]

        self.assertEqual({source.member for source in item.sources}, {'state.json', 'data/authored-proton/proton.jdx'})

    def test_nested_native_state_resolves_its_resource_relative_to_the_state(self):
        with ZipFile(specimen('resource-embedded.nmrium.zip')) as source:
            state = source.read('state.json')
            proton = source.read('data/authored-proton/proton.jdx')

        self.archive(
            [
                ('experiment/state.json', state),
                ('experiment/data/authored-proton/proton.jdx', proton),
            ]
        )

        facts = self.discover(member='experiment/state.json')

        self.assertTrue(facts.complete)
        item = next(item for item in facts.representations if len(item.sources) == 2)

        self.assertEqual(
            {
                source.member
                for source in item.sources
            },
            {
                'experiment/state.json',
                'experiment/data/authored-proton/proton.jdx',
            },
        )

    def test_inspection_does_not_fetch_a_reachable_url_resource(self):
        connections = []
        proton = specimen('proton.jdx').read_bytes()

        class CanaryServer(HTTPServer):
            def get_request(self):
                (connection, address) = super().get_request()

                connection.settimeout(2)
                connections.append(address)

                return (connection, address)

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header('Content-Length', str(len(proton)))
                self.end_headers()
                self.wfile.write(proton)

            def log_message(self, *_arguments):
                pass

        server = CanaryServer(('127.0.0.1', 0), Handler)
        thread = Thread(target=server.serve_forever, kwargs={'poll_interval': 0.05})

        thread.start()

        try:
            base_url = f'http://127.0.0.1:{server.server_port}/'

            subprocess.run(
                [
                    sys.executable,
                    '-c',
                    'import sys, urllib.request; urllib.request.urlopen(sys.argv[1], timeout=2).read()',
                    base_url + 'probe',
                ],
                check=True,
                timeout=5,
                capture_output=True,
            )

            self.assertEqual(len(connections), 1, 'The resource canary must be reachable from another process')
            connections.clear()
            wrapper = json.loads(specimen('resource-wrapper.nmrium').read_text())

            self.assertEqual(len(wrapper['data']['sources']), 1)
            self.assertEqual(wrapper['data']['sources'][0]['baseURL'], 'https://fixture.invalid/')
            wrapper['data']['sources'][0]['baseURL'] = base_url

            self.upload('state.nmrium', contents=json.dumps(wrapper))
            facts = self.discover()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

        self.assertFalse(thread.is_alive(), 'The resource canary did not shut down')
        self.assertEqual(connections, [], 'Inspection contacted an external resource named by the uploaded state')
        self.assert_unresolved_resource(facts, SourceRef('upload:sample', None))

    def test_malformed_dense_state_is_partial_and_does_not_invent_dimension(self):
        base = json.loads(specimen('mixed.nmrium').read_text())
        spectrum = base['data']['spectra'][0]

        for (mutation, evidence) in (
            (lambda: spectrum['info'].pop('dimension'), None),
            (lambda: spectrum['data']['re'].pop(str(len(spectrum['data']['re']) - 1)), 'different lengths'),
        ):
            with self.subTest(evidence=evidence):
                document = json.loads(json.dumps(base))
                spectrum = document['data']['spectra'][0]

                mutation()
                self.upload('malformed.nmrium', contents=json.dumps(document))
                facts = self.discover()

                if evidence is None:
                    item = next(item for item in facts.representations if item.metadata.get('nucleus') == '1H')

                    self.assertIsNone(item.metadata['dimension'])
                else:
                    self.assertFalse(facts.complete)
                    self.assert_issue_mentions(facts, SourceRef('upload:sample', None), evidence)

    def test_only_the_qualified_nmrium_schema_version_is_recognized(self):
        for version in (20, 22):
            with self.subTest(version=version):
                document = json.loads(specimen('mixed.nmrium').read_text())
                document['version'] = version

                self.upload('unsupported.nmrium', contents=json.dumps(document))
                facts = self.discover()

                self.assertFalse(facts.complete)
                self.assertEqual(facts.representations, ())

                self.assert_issue_mentions(
                    facts,
                    SourceRef('upload:sample', None),
                    'schema_version',
                    str(version),
                    'version 21'
                )

    def test_huge_json_numbers_are_localized_input_issues(self):
        document = json.loads(specimen('mixed.nmrium').read_text())
        document['data']['spectra'][0]['data']['re']['0'] = 10**400

        self.upload('huge-number.nmrium', contents=json.dumps(document))
        facts = self.discover()

        self.assertFalse(facts.complete)

        self.assert_issue_mentions(facts, SourceRef('upload:sample', None), 'different lengths')

        document = json.loads(specimen('stored-shift.nmrium').read_text())
        document['data']['spectra'][0]['processings'][0]['settings'] = 10**400

        self.upload('huge-shift.nmrium', contents=json.dumps(document))
        facts = self.discover()
        item = self.one(facts)

        self.rejected_shift(item)

    def rejected_shift(self, item):
        with self.assertRaisesRegex(InputReadError, 'stored shift is malformed') as caught:
            self.decode(item)

        self.assert_safe_issue(InspectionIssue(SourceRef('upload:sample', None), caught.exception))

    def test_malformed_source_inventory_and_control_bearing_resource_are_safe_issues(self):
        document = json.loads(specimen('resource-wrapper.nmrium').read_text())
        document['data']['sources'] = 7

        self.upload('malformed.nmrium', contents=json.dumps(document))
        facts = self.discover()

        self.assertFalse(facts.complete)
        self.assert_issue_mentions(facts, SourceRef('upload:sample', None), 'source inventory', 'malformed')

        document = json.loads(specimen('resource-wrapper.nmrium').read_text())

        document['data']['spectra'][0]['selector']['files'] = [
            'missing\n'
            'forged.jdx'
        ]

        self.upload('malformed.nmrium', contents=json.dumps(document))
        facts = self.discover()

        self.assertFalse(facts.complete)
        self.assertTrue(all(self.issue_text(issue).isprintable() for issue in facts.issues))
