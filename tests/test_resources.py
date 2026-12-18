"""State and declared resources share the same archive read budget."""

from copy import deepcopy
import json
from pathlib import PurePosixPath
from unittest.mock import patch
from zipfile import ZipFile

from tests.helpers import CONTEXT, specimen, InputCase
from nmr_input.session import InputSession
from nmr_input.refs import SourceRef
from nmr_input.errors import InputReadError
from nmr_input.access import ScopeLimitError, SourceAccess


class ResourceBudgetTests(InputCase):
    def test_resolve_shares_the_current_budget_across_selected_members(self):
        self.upload('resource-embedded.nmrium.zip')
        inventory = self.discover(member='state.json')
        item = next(choice for choice in inventory.representations if len(choice.sources) == 2)
        access = self.access()
        selected = tuple(access.read(source) for source in item.sources)
        total = sum(len(read.contents) for read in selected)

        def resolve(limit):
            current = SourceAccess(self.snapshots, self.root, max_scope_bytes=limit, max_listing_bytes=0)

            return self.session.resolve(current, CONTEXT, item.id)

        for (limit, blocked) in ((0, item.sources[0]), (total - 1, item.sources[1])):
            with self.subTest(limit=limit):
                with self.assertRaises(InputReadError) as rejected:
                    resolve(limit)

                cause = rejected.exception.__cause__
                self.assertIsInstance(cause, ScopeLimitError)
                self.assertEqual(cause.source, blocked)
                self.assertEqual(cause.inspection_budget, limit)

        with patch('nmr_input.access.ZipFile', wraps=ZipFile) as open_archive:
            self.assertEqual(resolve(total).reads, selected)

        open_archive.assert_called_once()

    def test_parameter_member_selection_keeps_its_required_data_read_failure(self):
        cases = (
            ("procs", "bruker-procs.txt", "1r", "bruker-1r.bin"),
            ("acqus", "bruker-acqus.txt", "fid", "bruker-fid.bin"),
            ("procpar", "varian-procpar.txt", "fid", "varian-fid.bin"),
        )

        for (parameter_name, parameter_fixture, data_name, data_fixture) in cases:
            with self.subTest(parameter_name=parameter_name):
                parameters = specimen(parameter_fixture).read_bytes()
                data = specimen(data_fixture).read_bytes()
                inspection_budget = len(parameters) + len(data) - 1
                parameter_member = str(PurePosixPath("experiment", parameter_name))
                data_member = str(PurePosixPath("experiment", data_name))

                self.archive([
                    (parameter_member, parameters),
                    (data_member, data),
                ])
                access = SourceAccess(self.snapshots, self.root, max_scope_bytes=inspection_budget)
                facts = InputSession(token_key=b"test" * 8).discover(
                    access, CONTEXT, SourceRef("upload:sample", parameter_member),
                )

                self.assertFalse(facts.complete)
                self.assertEqual((), facts.representations)
                self.assert_issue_mentions(
                    facts, SourceRef("upload:sample", data_member),
                    f"{inspection_budget=}", "exceed",
                )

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

        self.assertFalse(facts.complete)
        resource = SourceRef('upload:sample', 'data/authored-proton/proton.jdx')

        self.assert_issue_mentions(facts, resource, f'{inspection_budget=}', 'exceed')
        self.assertFalse(any((resource in item.sources) for item in facts.representations))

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

        self.assertFalse(facts.complete)
        self.assert_issue_mentions(facts, first_resource, 'integrity')

        self.assert_issue_mentions(
            facts,
            second_resource,
            f'{inspection_budget=}',
            'exceed',
        )

    def test_a_late_companion_budget_failure_keeps_earlier_reads_and_selection_ids(self):
        with ZipFile(specimen('resource-embedded.nmrium.zip')) as fixture_archive:
            document = json.loads(fixture_archive.read('state.json'))
            proton_bytes = fixture_archive.read('data/authored-proton/proton.jdx')

        second_spectrum = deepcopy(document['data']['spectra'][0])
        second_spectrum['id'] = 'second-spectrum'
        second_spectrum['selector']['root'] = 'second-proton'
        document['data']['spectra'].append(second_spectrum)
        state_bytes = json.dumps(document).encode()

        self.archive([
            ('state.json', state_bytes),
            ('data/authored-proton/proton.jdx', proton_bytes),
            ('data/second-proton/proton.jdx', proton_bytes),
        ])

        session = InputSession(token_key=b'test' * 8)
        scope = SourceRef('upload:sample', 'state.json')
        full = session.discover(self.access(), CONTEXT, scope)
        budget_bytes = len(state_bytes) + 2 * len(proton_bytes) - 1
        access = SourceAccess(self.snapshots, self.root, max_scope_bytes=budget_bytes)
        partial = session.discover(access, CONTEXT, scope)
        first_resource = SourceRef('upload:sample', 'data/authored-proton/proton.jdx')
        failed_resource = SourceRef('upload:sample', 'data/second-proton/proton.jdx')
        full_choices = {item.id for item in full.representations if first_resource in item.sources}
        kept_choices = {item.id for item in partial.representations if first_resource in item.sources}

        self.assertTrue(full_choices)
        self.assertEqual(full_choices, kept_choices)
        self.assertFalse(partial.complete)
        self.assert_issue_mentions(partial, failed_resource, 'exceed')

        for choice in partial.representations:
            session.resolve(access, CONTEXT, choice.id)
