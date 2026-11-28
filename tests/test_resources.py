"""State and declared resources share the same archive read budget."""

from copy import deepcopy
import json
from zipfile import ZipFile

from tests.helpers import CONTEXT, specimen, InputCase
from nmr_input.session import InputSession
from nmr_input.refs import SourceRef
from nmr_input.errors import InputReadError
from nmr_input.access import SourceAccess


class ResourceBudgetTests(InputCase):
    def test_exact_native_state_and_resources_share_one_expanded_byte_budget(self):
        with ZipFile(specimen('resource-embedded.nmrium.zip')) as fixture_archive:
            state_bytes = fixture_archive.read('state.json')
            proton_bytes = fixture_archive.read('data/authored-proton/proton.jdx')

        self.archive(
            [
                ('state.json', state_bytes),
                ('data/authored-proton/proton.jdx', proton_bytes),
            ],
        )

        archive_bytes = bytearray(self.snapshots['upload:sample'])
        proton_offset = archive_bytes.index(proton_bytes)
        archive_bytes[proton_offset] ^= 1
        self.snapshots['upload:sample'] = bytes(archive_bytes)

        inspection_budget = len(state_bytes) + len(proton_bytes) - 1

        access = SourceAccess(
            {'upload:sample': self.snapshots['upload:sample']},
            self.root,
            max_scope_bytes=inspection_budget,
        )

        first_resource = SourceRef('upload:sample', 'data/authored-proton/proton.jdx')

        with self.assertRaisesRegex(InputReadError, 'integrity'):
            access.read(first_resource)

        facts = InputSession(token_key=b'test' * 8).discover(
            access,
            CONTEXT,
            SourceRef('upload:sample', 'state.json'),
        )

        self.assertFalse(facts['complete'])
        resource = {'upload_ref': 'upload:sample', 'member': 'data/authored-proton/proton.jdx'}

        self.assert_issue_mentions(facts, resource, f'{inspection_budget=}', 'exceed')
        self.assertFalse(any((resource in item['sources']) for item in facts['representations']))

    def test_failed_companion_reads_still_consume_the_expanded_byte_budget(self):
        with ZipFile(specimen('resource-embedded.nmrium.zip')) as fixture_archive:
            document = json.loads(fixture_archive.read('state.json'))
            proton_bytes = fixture_archive.read('data/authored-proton/proton.jdx')

        second_spectrum = deepcopy(document['data']['spectra'][0])
        second_spectrum['id'] = 'second-spectrum'
        second_spectrum['selector']['root'] = 'second-proton'

        document['data']['spectra'].append(second_spectrum)
        state_bytes = json.dumps(document).encode()

        self.archive(
            [
                ('state.json', state_bytes),
                ('data/authored-proton/proton.jdx', proton_bytes),
                ('data/second-proton/proton.jdx', proton_bytes),
            ],
        )

        archive_bytes = bytearray(self.snapshots['upload:sample'])
        proton_offset = archive_bytes.index(proton_bytes)
        archive_bytes[proton_offset] ^= 1
        self.snapshots['upload:sample'] = bytes(archive_bytes)

        inspection_budget = len(state_bytes) + 2 * len(proton_bytes) - 1

        access = SourceAccess(
            {'upload:sample': self.snapshots['upload:sample']},
            self.root,
            max_scope_bytes=inspection_budget,
        )

        first_resource = SourceRef('upload:sample', 'data/authored-proton/proton.jdx')

        with self.assertRaisesRegex(InputReadError, 'integrity'):
            access.read(first_resource)

        facts = InputSession(token_key=b'test' * 8).discover(
            access,
            CONTEXT,
            SourceRef('upload:sample', 'state.json'),
        )

        second_resource = SourceRef('upload:sample', 'data/second-proton/proton.jdx')

        self.assertFalse(facts['complete'])

        state = {'upload_ref': 'upload:sample', 'member': 'state.json'}
        self.assert_issue_mentions(facts, state, 'unavailable resource')

        self.assert_issue_mentions(
            facts,
            {'upload_ref': second_resource.upload_ref, 'member': second_resource.member},
            f'{inspection_budget=}',
            'exceed',
        )
