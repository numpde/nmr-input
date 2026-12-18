"""Archive members are source identities, never extraction paths."""

from pathlib import Path
from contextlib import ExitStack
import errno
import inspect
import json
import struct
import sys
import zipfile
from io import BytesIO
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
import warnings

from zipfile import (
    BadZipFile,
    ZipFile,
    ZipInfo,
    ZipExtFile,
    ZIP_STORED,
    ZIP_DEFLATED,
    ZIP_BZIP2,
    ZIP_LZMA,
    ZIP_ZSTANDARD,
    is_zipfile,
)

from nmr_diagnostics import Sensitivity, render, sensitivity, snapshot

from nmr_input.refs import SourceRef
from nmr_input.errors import InputReadError
from nmr_input.access import ScopeLimitError, SnapshotAccess, SourceAccess, _read_chunk


class SourceAccessTests(unittest.TestCase):
    def test_resource_limits_are_admitted_before_source_inspection(self):
        limit_names = tuple(name for name in inspect.signature(SnapshotAccess).parameters if name.startswith('max_'))

        with TemporaryDirectory() as directory:
            for (access_type, arguments) in ((SnapshotAccess, ()), (SourceAccess, (Path(directory),))):
                for limit_name in limit_names:
                    for invalid_limit in (-1, True, False, 1.5, float('inf'), float('nan'), 'private-value'):
                        with self.subTest(
                            access_type=access_type.__name__,
                            limit_name=limit_name,
                            invalid_limit=invalid_limit
                        ):
                            with self.assertRaisesRegex(ValueError, f'{limit_name}.*nonnegative integer') as rejection:
                                access_type({}, *arguments, **{limit_name: invalid_limit})

                            self.assertNotIn('private-value', str(rejection.exception))

                    for admitted_limit in (0, 1, 1 << 64):
                        access = access_type({}, *arguments, **{limit_name: admitted_limit})

                        self.assertEqual(admitted_limit, getattr(access, limit_name))

    def test_configured_archive_limits_apply_before_zip_indexing(self):
        for zip64_limit in (1, 2**31 - 1):
            archive_bytes = BytesIO()

            with patch('zipfile.ZIP64_LIMIT', zip64_limit), ZipFile(archive_bytes, 'w') as archive:
                for member_name in ('first', 'second', 'third'):
                    archive.writestr(member_name, b'x')

            with TemporaryDirectory() as directory:
                for (access_type, arguments) in ((SnapshotAccess, ()), (SourceAccess, (Path(directory),))):
                    for (forged_count, limits, limit_fact) in (
                        (False, {'max_members': 2}, 'max_members=2'),
                        (True, {'max_members': 2}, 'max_members=2'),
                        (False, {'max_directory_bytes': 1}, 'max_directory_bytes=1'),
                    ):
                        contents = bytearray(archive_bytes.getvalue())

                        if forged_count:
                            if zip64_limit == 1:
                                struct.pack_into('<QQ', contents, contents.rindex(b'PK\x06\x06') + 24, 1, 1)
                            else:
                                struct.pack_into('<HH', contents, contents.rindex(b'PK\x05\x06') + 8, 1, 1)

                        access = access_type({'upload:chosen': bytes(contents)}, *arguments, **limits)

                        inspection_guard = patch(
                            'nmr_input.access.ZipFile',
                            autospec=True,
                            side_effect=AssertionError('Index was allocated.'),
                        )

                        with (
                            self.subTest(
                                access_type=access_type.__name__,
                                zip64_limit=zip64_limit,
                                forged_count=forged_count
                            ),
                            inspection_guard,
                        ):
                            for (operation, argument) in (
                                (access.members, 'upload:chosen'),
                                (access.scope, SourceRef('upload:chosen')),
                                (access.scope, SourceRef('upload:chosen', 'first')),
                                (access.read, SourceRef('upload:chosen', 'first')),
                            ):
                                with self.assertRaises(InputReadError) as rejection:
                                    operation(argument)

                                self.assertIn(
                                    limit_fact,
                                    render(rejection.exception, allowed=frozenset({Sensitivity.INPUT}))
                                )

                            with self.assertRaises(InputReadError):
                                with access.scope_reader(SourceRef('upload:chosen')):
                                    self.fail('Oversized index entered the discovery scope.')

                            with self.assertRaises(InputReadError):
                                with access.open(SourceRef('upload:chosen', 'first')):
                                    self.fail('Oversized index exposed a member stream.')

    def test_configured_listing_limit_preserves_exact_member_reads(self):
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, 'w') as archive:
            archive.writestr('spectrum.jdx', b'spectrum')

        with TemporaryDirectory() as directory:
            for (access_type, arguments) in ((SnapshotAccess, ()), (SourceAccess, (Path(directory),))):
                access = access_type({'upload:chosen': archive_bytes.getvalue()}, *arguments, max_listing_bytes=1)

                with self.subTest(access_type=access_type.__name__):
                    for (operation, argument) in (
                        (access.members, 'upload:chosen'),
                        (access.scope, SourceRef('upload:chosen')),
                    ):
                        with self.assertRaisesRegex(InputReadError, 'inspection limit') as rejection:
                            operation(argument)

                        self.assertIn(
                            'max_listing_bytes=1',
                            render(rejection.exception, allowed=frozenset({Sensitivity.INPUT}))
                        )

                    with self.assertRaisesRegex(InputReadError, 'inspection limit'):
                        with access.scope_reader(SourceRef('upload:chosen')):
                            self.fail('Oversized listing entered the discovery scope.')

                    self.assertEqual(b'spectrum', access.read(SourceRef('upload:chosen', 'spectrum.jdx')).contents)

    def test_listing_limit_stops_encoding_before_entries_are_materialized(self):
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, 'w') as archive:
            archive.writestr('spectrum.jdx', b'spectrum')

        def encoded_fragments():
            yield 'xx'
            raise AssertionError('Encoding continued after the listing budget was exceeded.')

        access = SnapshotAccess({'upload:chosen': archive_bytes.getvalue()}, max_listing_bytes=16)

        with (
            patch.object(json.JSONEncoder, 'iterencode', autospec=True, return_value=encoded_fragments()),
            patch('nmr_input.access.SourceEntry', side_effect=AssertionError('An oversized entry was materialized.')),
        ):
            with self.assertRaisesRegex(InputReadError, 'inspection limit'):
                access.members('upload:chosen')

    def test_listing_budget_matches_complete_utf8_json_for_empty_and_escaped_names(self):
        for member_names in (
            (),
            (
            'ascii',
            'λ"\n'
            '.jdx'
        )
        ):
            archive_bytes = BytesIO()

            with ZipFile(archive_bytes, 'w') as archive:
                archive.writestr('folder/', b'')

                for member_name in member_names:
                    archive.writestr(member_name, b'x')

            listing = {'members': [{'name': name, 'byte_length': 1} for name in member_names]}
            listing_bytes = len(json.dumps(listing, ensure_ascii=False).encode('utf-8'))

            with self.subTest(member_names=member_names):
                admitted = SnapshotAccess({'input': archive_bytes.getvalue()}, max_listing_bytes=listing_bytes)

                self.assertEqual(member_names, tuple(entry.source.member for entry in admitted.members('input')))
                refused = SnapshotAccess({'input': archive_bytes.getvalue()}, max_listing_bytes=listing_bytes - 1)

                with self.assertRaises(InputReadError):
                    refused.members('input')

    def test_listing_overflow_stops_before_encoding_another_member(self):
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, 'w') as archive:
            archive.writestr('first', b'x')
            archive.writestr('second', b'x')

        first_listing = {'members': [{'name': 'first', 'byte_length': 1}]}
        limit = len(json.dumps(first_listing).encode('utf-8'))
        access = SnapshotAccess({'input': archive_bytes.getvalue()}, max_listing_bytes=limit)
        iterencode = json.JSONEncoder.iterencode

        def encode_first(encoder, member):
            if member['name'] != 'first':
                raise AssertionError('Encoding began after the listing budget was exceeded.')

            return iterencode(encoder, member)

        with patch.object(json.JSONEncoder, 'iterencode', autospec=True, side_effect=encode_first):
            with self.assertRaises(InputReadError):
                access.members('input')

    def test_directory_preflight_preserves_zip64_comments_and_prepended_archives(self):
        for zip64_limit in (1, 2**31 - 1):
            for prefix in (b'', b'prepended transport data'):
                archive_bytes = BytesIO(prefix)

                with patch('zipfile.ZIP64_LIMIT', zip64_limit):
                    with ZipFile(archive_bytes, 'a') as archive:
                        archive.comment = b'archive comment'

                        archive.writestr('spectrum.jdx', b'spectrum')

                access = SnapshotAccess({'input': archive_bytes.getvalue()})

                with self.subTest(zip64_limit=zip64_limit, prepended=bool(prefix)):
                    self.assertEqual('spectrum.jdx', access.members('input')[0].source.member)
                    self.assertEqual(b'spectrum', access.read(SourceRef('input', 'spectrum.jdx')).contents)

    def test_overflow_probe_reads_only_one_byte_past_the_selected_budget(self):
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, "w") as archive:
            archive.writestr("spectrum.jdx", b"x")

        access = SnapshotAccess({"upload:chosen": archive_bytes.getvalue()}, max_member_bytes=65536)
        source = SourceRef("upload:chosen", "spectrum.jdx")

        for (scope_bytes, requests) in ((None, [65536, 1]), (3, [4])):
            with self.subTest(scope_bytes=scope_bytes):
                stream = BytesIO(b"x" * 65537)
                stream.read = Mock(wraps=stream.read)

                with patch.object(ZipFile, "open", return_value=stream):
                    with self.assertRaises(InputReadError):
                        access.read(source, scope_bytes=scope_bytes)

                self.assertEqual(requests, [call.args[0] for call in stream.read.call_args_list])

    def test_unsupported_zip_version_is_a_read_rejection_with_original_cause(self):
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, "w") as archive:
            archive.writestr("spectrum.jdx", b"spectrum")

        contents = bytearray(archive_bytes.getvalue())

        struct.pack_into("<H", contents, contents.index(b"PK\x01\x02") + 6, 1000)
        access = SnapshotAccess({"upload:chosen": bytes(contents)})

        with self.assertRaisesRegex(InputReadError, "unsupported ZIP version") as caught:
            access.members("upload:chosen")

        self.assertIsInstance(caught.exception.__cause__, NotImplementedError)

    def test_archive_probe_rejections_are_known_input_failures(self):
        archive_bytes = BytesIO()

        with patch('zipfile.ZIP64_LIMIT', 1), ZipFile(archive_bytes, 'w') as archive:
            archive.writestr('spectrum.jdx', b'spectrum')

        contents = bytearray(archive_bytes.getvalue())

        struct.pack_into('<I', contents, contents.rindex(b'PK\x06\x07') + 4, 1)
        malformed_archives = {'multidisk': bytes(contents)}
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, 'w') as archive:
            archive.writestr('spectrum.jdx', b'spectrum')

        contents = bytearray(archive_bytes.getvalue())

        struct.pack_into('<I', contents, contents.rindex(b'PK\x05\x06') + 12, len(contents) + 1)
        malformed_archives['negative-directory-offset'] = bytes(contents)
        source = SourceRef('input')

        for (malformation, contents) in malformed_archives.items():
            native_probe_rejected = False

            try:
                is_zipfile(BytesIO(contents))
            except (BadZipFile, ValueError):
                native_probe_rejected = True

            with TemporaryDirectory() as directory:
                for (access_type, arguments) in ((SnapshotAccess, ()), (SourceAccess, (Path(directory),))):
                    access = access_type({'input': contents}, *arguments)

                    for scoped_reader in (False, True):
                        with self.subTest(
                            malformation=malformation,
                            access_type=access_type.__name__,
                            scoped_reader=scoped_reader
                        ):
                            try:
                                with ExitStack() as scope:
                                    entries = (
                                        scope.enter_context(access.scope_reader(source)).entries
                                        if scoped_reader
                                        else access.scope(source)
                                    )
                            except InputReadError as rejection:
                                self.assertIsInstance(rejection.__cause__, (BadZipFile, ValueError))
                            else:
                                # Native probing may classify invalid archives as raw bytes.
                                self.assertFalse(native_probe_rejected)

                                self.assertEqual(
                                    [(source, len(contents))],
                                    [
                                        (entry.source, entry.byte_length)
                                        for entry in entries
                                    ],
                                )

    def test_forged_low_entry_count_does_not_admit_an_excessive_exact_read(self):
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, "w") as archive:
            for index in range(4097):
                archive.writestr(str(index), b"x")

        contents = bytearray(archive_bytes.getvalue())

        struct.pack_into("<HH", contents, contents.rindex(b"PK\x05\x06") + 8, 1, 1)
        access = SnapshotAccess({"upload:chosen": bytes(contents)})

        with patch.object(ZipFile, "open", side_effect=AssertionError("Excessive index opened a decoder")):
            with self.assertRaisesRegex(InputReadError, 'inspection limit'):
                access.read(SourceRef("upload:chosen", "0"))

    def test_snapshot_metadata_does_not_require_scratch_or_expand_member_budgets(self):
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, "w") as archive:
            archive.writestr("large.jdx", b"large")
            archive.writestr("small.jdx", b"x")
            archive.writestr("folder/", b"")

        access = SnapshotAccess({"upload:chosen": archive_bytes.getvalue()}, max_member_bytes=1, max_scope_bytes=1)
        entries = access.members("upload:chosen")

        self.assertEqual(
            [("large.jdx", 5), ("small.jdx", 1)],
            [
                (entry.source.member, entry.byte_length)
                for entry in entries
            ]
        )

        self.assertEqual(b"x", access.read(SourceRef("upload:chosen", "small.jdx")).contents)

        with self.assertRaises(InputReadError):
            access.scope(SourceRef("upload:chosen"))

        with patch.object(ZipFile, "open", side_effect=AssertionError("Oversized member decoded")):
            with self.assertRaises(InputReadError):
                access.read(SourceRef("upload:chosen", "large.jdx"))

        with self.assertRaises(InputReadError):
            SnapshotAccess({"upload:plain": b"plain"}).members("upload:plain")

    def test_length_mismatch_still_charges_decoded_bytes_to_the_scope(self):
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, "w") as archive:
            archive.writestr("spectrum.jdx", b"x")
            archive.writestr("empty", b"")

        source = SourceRef("archive", "spectrum.jdx")
        uploads = {"archive": archive_bytes.getvalue(), "plain": b"x"}

        with TemporaryDirectory() as directory:
            access = SourceAccess(uploads, Path(directory), max_scope_bytes=3)

            for root in ("archive", "plain"):
                with (
                    self.subTest(root=root),
                    patch("nmr_input.access.ZipFile", wraps=ZipFile) as opened,
                    access.scope_reader(SourceRef(root)) as reader,
                ):
                    with (
                        patch.object(ZipFile, "open", return_value=BytesIO(b"xxx")),
                        self.assertRaisesRegex(InputReadError, "decoded length"),
                    ):
                        reader.read(source)

                    opened.assert_called_once()
                    self.assertEqual(b"", reader.read(SourceRef("archive", "empty")).contents)

                    with (
                        patch.object(ZipFile, "open", side_effect=AssertionError("Exhausted scope opened a decoder")),
                        self.assertRaises(ScopeLimitError),
                    ):
                        reader.read(source)

    def test_full_member_reads_require_declared_length_but_open_allows_partial_reads(self):
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, "w") as archive:
            archive.writestr("spectrum.jdx", b"spectrum")

        with TemporaryDirectory() as directory:
            access = SourceAccess({"upload:chosen": archive_bytes.getvalue()}, Path(directory))
            source = SourceRef("upload:chosen", "spectrum.jdx")

            with access.open(source) as stream:
                self.assertEqual(b"s", stream.read(1))

            self.assertEqual(b"spectrum", access.read(source).contents)

            for decoded in (b"short", b"longer than declared"):
                with self.subTest(decoded=decoded):
                    with patch.object(ZipFile, "open", return_value=BytesIO(decoded)):
                        with self.assertRaisesRegex(InputReadError, "decoded length"):
                            access.read(source)

                    with access.scope_reader(SourceRef("upload:chosen")) as reader:
                        with patch.object(ZipFile, "open", return_value=BytesIO(decoded)):
                            with self.assertRaisesRegex(InputReadError, "decoded length"):
                                reader.read(source)

    def test_nul_truncated_member_names_are_never_offered_or_selected(self):
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, "w") as archive:
            archive.writestr("privateXmember.jdx", b"spectrum")

        contents = archive_bytes.getvalue().replace(b"privateXmember.jdx", b"private\0member.jdx")

        with TemporaryDirectory() as directory:
            access = SourceAccess({"upload:chosen": contents}, Path(directory))
            source = SourceRef("upload:chosen")
            selected = SourceRef("upload:chosen", "private")

            with self.assertRaisesRegex(InputReadError, "NUL"):
                access.members("upload:chosen")

            with self.assertRaisesRegex(InputReadError, "NUL"):
                access.scope(source)

            with self.assertRaisesRegex(InputReadError, "NUL"):
                with access.scope_reader(source):
                    self.fail("A truncated member name must not enter the scope inventory.")

            with self.assertRaisesRegex(InputReadError, "NUL"):
                access.scope(selected)

            with self.assertRaisesRegex(InputReadError, "NUL"):
                access.read(selected)

    def test_nested_direct_opens_do_not_disclose_the_previous_sources_member_name(self):
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, "w"):
            pass

        with TemporaryDirectory() as directory:
            access = SourceAccess({"upload:chosen": archive_bytes.getvalue()}, Path(directory))

            with sensitivity(Sensitivity.INPUT, independent=True):
                try:
                    with access.open(SourceRef("upload:chosen", "first-private-member.jdx")):
                        self.fail("The first missing member should be rejected.")
                except InputReadError:
                    try:
                        with access.open(SourceRef("upload:chosen", "second-member.jdx")):
                            self.fail("The second missing member should be rejected.")
                    except InputReadError as error:
                        diagnostic = snapshot(error)

        rendered = render(diagnostic, allowed=frozenset({Sensitivity.INPUT}), origins=frozenset({diagnostic.origin}))

        self.assertIn("second-member.jdx", rendered)
        self.assertIn("matching_member_count=0", rendered)
        self.assertNotIn("first-private-member.jdx", rendered)
        self.assertNotEqual(diagnostic.origin, diagnostic.context.origin)

    def test_member_selection_reports_missing_names_and_duplicate_entries(self):
        with TemporaryDirectory() as directory:
            archive_bytes = BytesIO()
            long_member_name = "x" * 200 + ".jdx"

            with ZipFile(archive_bytes, "w") as archive:
                archive.writestr("spectrum.jdx", b"first")

                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    archive.writestr("spectrum.jdx", b"second")

                archive.writestr(long_member_name, b"long name")

            access = SourceAccess({"upload:chosen": archive_bytes.getvalue()}, Path(directory))

            self.assertEqual(
                2,
                sum(
                    (entry.source.member == "spectrum.jdx")
                    for entry in access.members("upload:chosen")
                )
            )

            for (zip_member_name, matching_member_count) in (
                ("missing.jdx", 0),
                ("spectrum.jdx", 2),
            ):
                with self.subTest(zip_member_name=zip_member_name):
                    with self.assertRaises(InputReadError) as rejection:
                        access.read(SourceRef("upload:chosen", zip_member_name))

                    reason = "missing" if matching_member_count == 0 else "repeated"

                    self.assertIn(reason, str(rejection.exception))
                    private = render(rejection.exception, allowed=frozenset({Sensitivity.INPUT}))

                    self.assertIn(f"{zip_member_name=}", private)
                    self.assertIn(f"{matching_member_count=}", private)
                    self.assertNotIn(zip_member_name, str(rejection.exception))

            self.assertEqual(
                b"long name",
                access.read(SourceRef("upload:chosen", long_member_name)).contents,
            )

            with self.assertRaises(InputReadError) as rejection:
                access.read(SourceRef("upload:chosen", "\n" * 1000))

            message = render(rejection.exception, allowed=frozenset({Sensitivity.INPUT}))

            self.assertNotIn("\n", message)
            self.assertIn("matching_member_count=0", message)
            self.assertTrue(message.isprintable())

    def test_caller_mapping_changes_do_not_change_existing_access(self):
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, 'w') as archive:
            archive.writestr('spectrum.jdx', b'spectrum')

        for (contents, source) in (
            (b'spectrum', SourceRef('chosen')),
            (archive_bytes.getvalue(), SourceRef('chosen', 'spectrum.jdx')),
        ):
            with TemporaryDirectory() as directory:
                for (access_type, arguments) in ((SnapshotAccess, ()), (SourceAccess, (Path(directory),))):
                    with self.subTest(access_type=access_type.__name__, source=source):
                        snapshots = {'chosen': contents, 'removed': b'original'}
                        access = access_type(snapshots, *arguments)

                        with access.scope_reader(SourceRef('chosen')) as reader:
                            snapshots['chosen'] = b'replaced'

                            del snapshots['removed']
                            snapshots['added'] = b'new'

                            self.assertEqual(b'spectrum', reader.read(source).contents)
                            self.assertEqual(b'spectrum', access.read(source).contents)
                            self.assertEqual(b'original', access.read(SourceRef('removed')).contents)

                            with self.assertRaises(InputReadError):
                                access.read(SourceRef('added'))

                        updated = access_type(snapshots, *arguments)

                        self.assertEqual(b'replaced', updated.read(SourceRef('chosen')).contents)
                        self.assertEqual(b'new', updated.read(SourceRef('added')).contents)

                        with self.assertRaises(InputReadError):
                            updated.read(SourceRef('removed'))

    def test_snapshot_does_not_follow_file_changes_and_repeated_reads_spend_scope_budget(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "upload"

            path.write_bytes(b"x")

            access = SourceAccess(
                {"upload:chosen": path.read_bytes()},
                root,
                max_member_bytes=16,
                max_scope_bytes=2,
            )

            with access.scope_reader(SourceRef("upload:chosen")) as reader:
                path.write_bytes(b"grown")
                self.assertEqual(b"x", reader.read(SourceRef("upload:chosen")).contents)
                self.assertEqual(b"x", reader.read(SourceRef("upload:chosen")).contents)

                with self.assertRaises(ScopeLimitError) as rejection:
                    reader.read(SourceRef("upload:chosen"))

                self.assertEqual(2, rejection.exception.inspection_budget)

                self.assertIn(
                    "inspection_budget=2",
                    render(rejection.exception, allowed=frozenset({Sensitivity.INPUT}))
                )

    def test_scoped_raw_uploads_use_their_own_bytes_and_size(self):
        uploads = {'plain': b'x'}

        for member_contents in (None, b'x'):
            archive_bytes = BytesIO()

            with ZipFile(archive_bytes, 'w') as archive:
                if member_contents is not None:
                    archive.writestr('member', member_contents)

            uploads['empty_zip' if member_contents is None else 'zip'] = archive_bytes.getvalue()

        with TemporaryDirectory() as directory:
            for (access_type, arguments) in ((SnapshotAccess, ()), (SourceAccess, (Path(directory),))):
                for (upload_ref, contents) in uploads.items():
                    for root_ref in ('plain', upload_ref):
                        with self.subTest(access_type=access_type, upload_ref=upload_ref, root_ref=root_ref):
                            access = access_type(uploads, *arguments, max_scope_bytes=len(contents))
                            source = SourceRef(upload_ref)

                            with access.scope_reader(SourceRef(root_ref)) as reader:
                                self.assertEqual(contents, reader.read(source).contents)

                                with self.assertRaises(ScopeLimitError):
                                    reader.read(source)

                    with self.subTest(access_type=access_type, oversized_upload=upload_ref):
                        access = access_type(uploads, *arguments, max_scope_bytes=len(contents) - 1)

                        with access.scope_reader(SourceRef('plain')) as reader:
                            with patch.object(
                                access,
                                'read',
                                side_effect=AssertionError(
                                    f'{len(contents)=} exceeds {access.max_scope_bytes=} before opening {upload_ref=}'
                                ),
                            ):
                                with self.assertRaises(ScopeLimitError):
                                    reader.read(SourceRef(upload_ref))

    def test_scoped_raw_zip_reads_do_not_apply_member_inspection_limits(self):
        archive_bytes = BytesIO()

        with ZipFile(archive_bytes, 'w', compression=ZIP_DEFLATED) as archive:
            archive.writestr('large-member', b'x' * 4096)

        contents = archive_bytes.getvalue()

        with TemporaryDirectory() as directory:
            for (access_type, arguments) in ((SnapshotAccess, ()), (SourceAccess, (Path(directory),))):
                with self.subTest(access_type=access_type):
                    access = access_type(
                        {'anchor': b'x', 'archive': contents},
                        *arguments,
                        max_scope_bytes=len(contents),
                        max_members=0,
                        max_listing_bytes=0,
                        max_directory_bytes=0,
                    )

                    source = SourceRef('archive')

                    self.assertEqual(contents, access.read(source).contents)

                    with access.scope_reader(SourceRef('anchor')) as reader:
                        self.assertEqual(contents, reader.read(source).contents)

                        with self.assertRaises(ScopeLimitError):
                            reader.read(source)

    def test_maximum_zip_inventory_accepts_the_last_member(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "upload"

            with ZipFile(path, "w") as archive:
                for index in range(4096):
                    archive.writestr(str(index), str(index).encode())

            access = SourceAccess({"upload:chosen": path.read_bytes()}, root)

            with access.scope_reader(SourceRef("upload:chosen")) as reader:
                self.assertEqual(4096, len(reader.entries))
                self.assertEqual(b"4095", reader.read(SourceRef("upload:chosen", "4095")).contents)

    def test_oversized_inventory_is_rejected_without_disabling_exact_member_access(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "upload"

            with ZipFile(path, "w") as archive:
                for index in range(33):
                    member = "x" * 64000 + str(index)

                    archive.writestr(member, "spectrum")

            access = SourceAccess({"upload:chosen": path.read_bytes()}, root)

            with self.assertRaisesRegex(InputReadError, 'member listing exceeds'):
                access.scope(SourceRef("upload:chosen"))

            with self.assertRaisesRegex(InputReadError, 'member listing exceeds') as rejection:
                access.members("upload:chosen")

            self.assertIn(
                f'max_listing_bytes={access.max_listing_bytes}',
                render(rejection.exception, allowed=frozenset({Sensitivity.INPUT})),
            )

            self.assertEqual(b"spectrum", access.read(SourceRef("upload:chosen", member)).contents)

    def test_corrupt_compressed_members_are_input_rejections(self):
        for (compression, offset) in (
            (ZIP_STORED, 0),
            (ZIP_DEFLATED, 0),
            (ZIP_BZIP2, 0),
            (ZIP_LZMA, 4),
            (ZIP_ZSTANDARD, 0),
        ):
            with self.subTest(compression=compression), TemporaryDirectory() as directory:
                root = Path(directory)
                data = BytesIO()

                with ZipFile(data, "w", compression=compression) as archive:
                    archive.writestr("spectrum.jdx", "spectrum " * 300)

                raw = bytearray(data.getvalue())

                # Damage the codec header, leaving the ZIP directory readable.
                payload = 30 + int.from_bytes(raw[26:28], "little") + int.from_bytes(raw[28:30], "little")

                raw[payload + offset] ^= 255
                path = root / "upload"

                path.write_bytes(raw)
                access = SourceAccess({"upload:chosen": path.read_bytes()}, root)
                source = SourceRef("upload:chosen", "spectrum.jdx")

                with self.assertRaises(InputReadError):
                    access.read(source)

    def test_member_reads_report_native_decoder_bounds(self):
        native_decoder = zipfile._get_decompressor
        payload = b'x' * 65536
        decoder_limits = []
        test_case = self
        bounded_runtime = (sys.implementation.name != 'cpython') or (sys.version_info >= (3, 14, 8))

        class ObservedDecoder:
            def __init__(self, decoder):
                self.decoder = decoder

            def __getattr__(self, attribute_name):
                return getattr(self.decoder, attribute_name)

            def decompress(self, data, max_length=-1):
                decoder_limits.append(max_length)

                if bounded_runtime or (compression == ZIP_DEFLATED):
                    test_case.assertGreater(max_length, 0, msg=f'{max_length=} must bound native decoder output')
                    test_case.assertLessEqual(max_length, len(payload) + 1)

                return self.decoder.decompress(data) if max_length == -1 else self.decoder.decompress(data, max_length)

        for compression in (ZIP_STORED, ZIP_DEFLATED, ZIP_BZIP2, ZIP_LZMA, ZIP_ZSTANDARD):
            with self.subTest(compression=compression):
                archive_bytes = BytesIO()

                with ZipFile(archive_bytes, 'w', compression=compression) as archive:
                    archive.writestr('spectrum.jdx', payload)

                access = SnapshotAccess({'input': archive_bytes.getvalue()}, max_member_bytes=len(payload))

                decoder_limits.clear()

                with (
                    warnings.catch_warnings(record=True) as emitted_warnings,
                    patch(
                        'zipfile._get_decompressor',
                        side_effect=lambda method: (
                            None if method == ZIP_STORED else ObservedDecoder(native_decoder(method))
                        ),
                    ),
                ):
                    warnings.simplefilter('always')
                    self.assertEqual(payload, access.read(SourceRef('input', 'spectrum.jdx')).contents)

                affected_codec = (compression in (ZIP_BZIP2, ZIP_LZMA, ZIP_ZSTANDARD))

                if affected_codec and (not bounded_runtime):
                    self.assertEqual([-1], decoder_limits)
                    self.assertEqual(1, len(emitted_warnings))
                    self.assertIs(emitted_warnings[0].category, RuntimeWarning)
                    self.assertIn('Python 3.14.8', str(emitted_warnings[0].message))
                else:
                    self.assertEqual([], emitted_warnings)

                self.assertEqual(compression != ZIP_STORED, bool(decoder_limits))

    def test_filesystem_read_errors_are_not_bad_input(self):
        for (stream, error) in (
            (Mock(spec=ZipExtFile), OSError(errno.EIO, "disk read failed")),
            (Mock(), OSError("unclassified read failure")),
        ):
            with self.subTest(error=error):
                stream.read.side_effect = error

                with self.assertRaises(OSError) as caught:
                    _read_chunk(stream, 1024)

                self.assertIs(caught.exception, error)

    def test_malformed_zip_name_encoding_is_a_source_rejection(self):
        for damaged_header in (b"PK\x01\x02", b"PK\x03\x04"):
            with self.subTest(header=damaged_header), TemporaryDirectory() as directory:
                root = Path(directory)
                path = root / "upload"

                with ZipFile(path, "w") as archive:
                    archive.writestr("é.jdx", "spectrum")

                raw = bytearray(path.read_bytes())
                name_start = raw.index("é.jdx".encode(), raw.index(damaged_header))
                raw[name_start] = 0xFF

                path.write_bytes(raw)
                access = SourceAccess({"upload:chosen": path.read_bytes()}, root)

                with self.assertRaises(InputReadError):
                    access.read(SourceRef("upload:chosen", "é.jdx"))

    def test_member_limit_applies_before_exact_member_central_directory_loading(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "upload"

            with ZipFile(path, "w") as archive:
                for index in range(4097):
                    archive.writestr(str(index), "spectrum")

            access = SourceAccess({"upload:chosen": path.read_bytes()}, root)

            with self.assertRaisesRegex(InputReadError, "inspection limit"):
                access.scope(SourceRef("upload:chosen"))

            with self.assertRaisesRegex(InputReadError, "inspection limit"):
                access.read(SourceRef("upload:chosen", "4096"))

            expanded_access = SourceAccess({'upload:chosen': path.read_bytes()}, root, max_members=4097)

            self.assertEqual(4097, len(expanded_access.members('upload:chosen')))

    def test_inspection_keeps_multiple_experiments_and_materializes_only_the_choice(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            archive_path = root / "upload"

            with ZipFile(archive_path, "w") as archive:
                archive.writestr("first/pdata/1/procs", "carbon")
                archive.writestr("second/pdata/1/procs", "proton")

            access = SourceAccess({"upload:chosen": archive_path.read_bytes()}, root)
            entries = access.scope(SourceRef("upload:chosen"))

            self.assertEqual(
                ["first/pdata/1/procs", "second/pdata/1/procs"],
                [
                    entry.source.member
                    for entry in entries
                ],
            )

            self.assertEqual(
                b"proton",
                access.read(SourceRef("upload:chosen", "second/pdata/1/procs")).contents,
            )

    def test_source_member_names_cannot_control_output_paths(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "upload"

            with ZipFile(path, "w") as archive:
                archive.writestr("../../escape", "selected bytes")

            access = SourceAccess({"upload:chosen": path.read_bytes()}, root)

            self.assertEqual(
                b"selected bytes",
                access.read(SourceRef("upload:chosen", "../../escape")).contents,
            )

            self.assertEqual({path}, set(root.iterdir()))

    def test_symlink_and_overlarge_members_are_not_readable_files(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "upload"

            with ZipFile(path, "w") as archive:
                link = ZipInfo("link")
                link.external_attr = 0o120777 << 16

                archive.writestr(link, "/etc/passwd")
                archive.writestr("large", "x" * 20)

            access = SourceAccess({"upload:chosen": path.read_bytes()}, root, max_member_bytes=10)

            for member in ("link", "large", "missing"):
                with self.subTest(member=member), self.assertRaises(InputReadError) as caught:
                    access.read(SourceRef("upload:chosen", member))

                if member == "large":
                    message = render(caught.exception, allowed=frozenset({Sensitivity.INPUT}))
                    public = str(caught.exception)

                    self.assertIn("member limit", public)
                    self.assertNotIn("declared_member_bytes=20", public)
                    self.assertNotIn("member_budget_bytes=10", public)
                    self.assertIn("declared_member_bytes=20", message)
                    self.assertIn("member_budget_bytes=10", message)

    def test_consumer_bug_is_not_translated_to_a_reading_rejection(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "upload"

            with ZipFile(path, "w") as archive:
                archive.writestr("member", "text")

            access = SourceAccess({"upload:chosen": path.read_bytes()}, root)

            with self.assertRaisesRegex(RuntimeError, "consumer bug"):
                with access.open(SourceRef("upload:chosen", "member")):
                    raise RuntimeError("consumer bug")
