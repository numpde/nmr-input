"""Bound member access to acquired files without trusting archive output paths."""

from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from functools import cache
from importlib.resources import files
from io import BytesIO
from lzma import LZMAError
import json
from pathlib import Path
import stat
import struct
import sys
import tomllib
import warnings
import zipfile
from zipfile import BadZipFile, ZipExtFile, ZipFile, ZipInfo, is_zipfile
import zlib
from nmr_diagnostics import Sensitivity, sensitivity

from nmr_input.refs import SourceRef
from nmr_input.errors import InputReadError


try:
    from compression.zstd import ZstdError
except ImportError:
    _ZSTD_DECODING_ERRORS: tuple[type[Exception], ...] = ()
else:
    _ZSTD_DECODING_ERRORS = (ZstdError,)


@cache
def _default_limits() -> dict[str, int]:
    return tomllib.loads(files('nmr_input').joinpath('defaults.toml').read_text(encoding='utf-8'))['source']


def _source_limit(name: str, override: int | None) -> int:
    limit = _default_limits()[name] if override is None else override

    if (type(limit) is not int) or (limit < 0):
        raise ValueError(f"Cannot configure source access: {name=} must be a nonnegative integer")

    return limit


def _is_archive(contents: bytes) -> bool:
    """Translate ZIP detection refusals at the source-input boundary."""

    try:
        return is_zipfile(BytesIO(contents))
    except (BadZipFile, ValueError) as cause:
        raise InputReadError("Cannot inspect this source scope: ZIP metadata is invalid or unsupported") from cause


@dataclass(frozen=True, slots=True)
class SourceEntry:
    """A source identity and its declared byte length, independent of host paths."""

    source: SourceRef
    byte_length: int


@dataclass(frozen=True, slots=True)
class ReadSource:
    """Bytes and identity established by SourceAccess."""

    source: SourceRef
    contents: bytes
    digest: str


class ScopeLimitError(InputReadError):
    """One attributed source would exceed the aggregate inspection budget."""

    def __init__(self, source: SourceRef, inspection_budget: int):
        super().__init__(t"Cannot read this source because the combined reads would exceed {inspection_budget=}.")

        self.source = source
        self.inspection_budget = inspection_budget


class ScopeReader:
    """Materialize one discovery scope under a shared expanded-byte limit."""

    def __init__(
        self,
        access: "SnapshotAccess",
        root: SourceRef,
        entries: tuple[SourceEntry, ...],
        archive: ZipFile | None = None,
        members: dict[str, tuple[ZipInfo, ...]] | None = None,
    ):
        self._access = access
        self._root = root
        self.entries = entries
        self._archive = archive
        self._members_by_name = members
        self._remaining = access.max_scope_bytes

    @sensitivity(Sensitivity.INPUT, independent=True)
    def read(self, source: SourceRef) -> ReadSource:
        (entry, member_info) = self._entry(source)

        if entry.byte_length > self._remaining:
            raise ScopeLimitError(source, self._access.max_scope_bytes)

        self._remaining -= entry.byte_length
        read_budget_bytes = entry.byte_length + self._remaining

        try:
            if member_info is None:
                source_read = self._access.read(source, scope_bytes=read_budget_bytes)
            else:
                source_read = self._access._read_member(
                    self._archive,
                    member_info,
                    source,
                    read_budget_bytes,
                )
        except ScopeLimitError:
            self._remaining = 0

            raise

        additional_bytes = len(source_read.contents) - entry.byte_length

        if additional_bytes > self._remaining:
            raise ScopeLimitError(source, self._access.max_scope_bytes)

        self._remaining -= max(0, additional_bytes)

        if member_info is not None:
            _require_member_length(source_read, member_info)

        return source_read

    def _entry(self, source: SourceRef) -> tuple[SourceEntry, ZipInfo | None]:
        if (self._archive is not None) and (source.upload_ref == self._root.upload_ref) and (source.member is not None):
            member_info = self._access._indexed_member(self._members_by_name, source.member)

            return (SourceEntry(source, member_info.file_size), member_info)

        if source.member is None:
            return (SourceEntry(source, len(self._access._upload(source.upload_ref))), None)

        return (self._access.scope(source)[0], None)


class SnapshotAccess:
    """Read immutable snapshot bytes and ZIP members without filesystem scratch."""

    def __init__(
        self,
        snapshots: dict[str, bytes],
        *,
        max_member_bytes: int | None = None,
        max_scope_bytes: int | None = None,
        max_members: int | None = None,
        max_listing_bytes: int | None = None,
        max_directory_bytes: int | None = None,
    ):
        snapshots = dict(snapshots)

        if any((type(contents) is not bytes) for contents in snapshots.values()):
            raise TypeError("Cannot create source access: every snapshot must contain immutable bytes")

        self.snapshots = snapshots

        self.max_member_bytes = _source_limit('max_member_bytes', max_member_bytes)
        self.max_scope_bytes = _source_limit('max_scope_bytes', max_scope_bytes)
        self.max_members = _source_limit('max_members', max_members)
        self.max_listing_bytes = _source_limit('max_listing_bytes', max_listing_bytes)
        self.max_directory_bytes = _source_limit('max_directory_bytes', max_directory_bytes)

    @sensitivity(Sensitivity.INPUT, independent=True)
    def members(self, upload_ref: str) -> tuple[SourceEntry, ...]:
        """List ZIP metadata without spending an expanded-byte discovery budget."""

        with self._archive(self._upload(upload_ref)) as archive:
            member_infos = archive.infolist()
            entries = _member_entries(upload_ref, member_infos, max_listing_bytes=self.max_listing_bytes)

        return entries

    @contextmanager
    def scope_reader(self, source: SourceRef):
        """Admit one inventory and reuse its archive index for the inspection."""

        with sensitivity(Sensitivity.INPUT, independent=True):
            contents = self._upload(source.upload_ref)

            if (source.member is None) and not _is_archive(contents):
                entries = (SourceEntry(source, len(contents)),)

                yield ScopeReader(self, source, entries)

                return

            with self._archive(contents) as archive:
                member_infos = archive.infolist()
                members_by_name = _member_index(member_infos)
                entries = self._scope_entries(source, member_infos, members_by_name)

                yield ScopeReader(self, source, entries, archive, members_by_name)

    @sensitivity(Sensitivity.INPUT, independent=True)
    def scope(self, source: SourceRef) -> tuple[SourceEntry, ...]:
        """Enumerate a root scope or admit one exact member without format policy."""
        contents = self._upload(source.upload_ref)

        if source.member is not None:
            with self._archive(contents) as archive:
                member_info = self._member(archive, source.member)

            return (SourceEntry(source, member_info.file_size),)

        if not _is_archive(contents):
            return (SourceEntry(source, len(contents)),)

        with self._archive(contents) as archive:
            member_infos = archive.infolist()

            return self._scope_entries(source, member_infos, _member_index(member_infos))

    @sensitivity(Sensitivity.INPUT)
    def _scope_entries(
        self,
        source: SourceRef,
        member_infos: list[ZipInfo],
        members_by_name: dict[str, tuple[ZipInfo, ...]],
    ) -> tuple[SourceEntry, ...]:
        if source.member is not None:
            member_info = self._indexed_member(members_by_name, source.member)

            return (SourceEntry(source, member_info.file_size),)

        entries = _member_entries(source.upload_ref, member_infos, max_listing_bytes=self.max_listing_bytes)

        if sum(entry.byte_length for entry in entries) > self.max_scope_bytes:
            inspection_budget = self.max_scope_bytes

            raise InputReadError(t"Cannot inspect this ZIP: its members exceed {inspection_budget=} bytes.")

        return entries

    @sensitivity(Sensitivity.INPUT, independent=True)
    def read(self, source: SourceRef, *, scope_bytes: int | None = None) -> ReadSource:
        """Read one admitted object once, enforcing the decoder byte limit."""

        if source.member is not None:
            with self._archive(self._upload(source.upload_ref)) as archive:
                member_info = self._member(archive, source.member)

                result = self._read_member(archive, member_info, source, scope_bytes)

                _require_member_length(result, member_info)

                return result

        with self.open(source) as stream:
            return self._read_stream(source, stream, scope_bytes)

    def _read_stream(self, source: SourceRef, stream, scope_bytes: int | None) -> ReadSource:
        chunks = []
        bytes_read = 0
        read_budget = self.max_member_bytes if scope_bytes is None else min(self.max_member_bytes, scope_bytes)

        while chunk := _read_chunk(stream, min(64 * 1024, max(1, read_budget + 1 - bytes_read))):
            bytes_read += len(chunk)

            if bytes_read > self.max_member_bytes:
                member_budget_bytes = self.max_member_bytes

                raise InputReadError(t"Cannot read the selected source: decoded content exceeds the member limit; {bytes_read=}, {member_budget_bytes=}.")

            if (scope_bytes is not None) and (bytes_read > scope_bytes):
                raise ScopeLimitError(source, self.max_scope_bytes)

            chunks.append(chunk)

        contents = b"".join(chunks)

        return ReadSource(source, contents, "sha256:" + sha256(contents).hexdigest())

    def _read_member(
        self,
        archive: ZipFile | None,
        member_info: ZipInfo,
        source: SourceRef,
        scope_bytes: int | None,
    ) -> ReadSource:
        assert archive is not None

        with self._member_stream(archive, member_info) as stream:
            return self._read_stream(source, stream, scope_bytes)

    @contextmanager
    def open(self, source: SourceRef):
        """Open selected bytes, rejecting ambiguous or nonregular ZIP members."""

        with sensitivity(Sensitivity.INPUT, independent=True):
            contents = self._upload(source.upload_ref)

            if source.member is None:
                with BytesIO(contents) as stream:
                    yield stream

                return

            with self._archive(contents) as archive:
                member_info = self._member(archive, source.member)

                with self._member_stream(archive, member_info) as stream:
                    yield stream

    @contextmanager
    def _member_stream(self, archive: ZipFile, member_info: ZipInfo):
        if (
            (sys.implementation.name == 'cpython') and
            (sys.version_info < (3, 14, 8)) and
            (member_info.compress_type in (zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA, zipfile.ZIP_ZSTANDARD))
        ):
            warnings.warn(
                'This Python runtime can allocate unbounded decoder output for BZip2, LZMA and Zstandard ZIP members. '
                'Source byte limits cannot bound that allocation. Python 3.14.8 or later fixes this limitation.',
                RuntimeWarning,
                stacklevel=2,
            )

        try:
            stream = archive.open(member_info)
        except (BadZipFile, NotImplementedError, RuntimeError, UnicodeDecodeError) as error:
            raise InputReadError(
                "Cannot read the selected ZIP member: decoding or integrity checking failed"
            ) from error

        with stream:
            yield stream

    def _upload(self, upload_ref: str) -> bytes:
        try:
            return self.snapshots[upload_ref]
        except KeyError:
            raise InputReadError(
                "Cannot read the selected source: its upload reference is not present in the supplied snapshots"
            ) from None

    @contextmanager
    def _archive(self, contents: bytes):
        try:
            self._preflight_archive(contents)
            archive = ZipFile(BytesIO(contents))
        except (BadZipFile, UnicodeDecodeError, NotImplementedError, OSError) as error:
            raise InputReadError(
                "Cannot inspect archive members: the selected Upload is not a readable ZIP or uses an unsupported ZIP version"
            ) from error

        with archive:
            if not (len(archive.infolist()) <= self.max_members):
                max_members = self.max_members

                raise InputReadError(t'Cannot inspect this ZIP: its member count exceeds the inspection limit. {max_members=}.')

            if any(('\0' in member_info.orig_filename) for member_info in archive.infolist()):
                raise InputReadError("Cannot inspect this ZIP: a member name contains a NUL character")

            yield archive

    def _preflight_archive(self, contents: bytes) -> None:
        """Bound actual directory records and bytes before ZipFile allocates its index."""

        with BytesIO(contents) as stream:
            # This package supports Python 3.14 only. Reuse its ZIP64 and
            # prepended-data handling instead of maintaining another EOCD parser.
            end_record = zipfile._EndRecData(stream)

            if end_record is None:
                return

            if (
                (end_record[zipfile._ECD_DISK_NUMBER]) or
                (end_record[zipfile._ECD_DISK_START]) or
                (end_record[zipfile._ECD_ENTRIES_THIS_DISK] != end_record[zipfile._ECD_ENTRIES_TOTAL])
            ):
                raise InputReadError("Cannot inspect this ZIP: multi-disk archives are unsupported")

            if end_record[zipfile._ECD_ENTRIES_TOTAL] > self.max_members:
                max_members = self.max_members

                raise InputReadError(t'Cannot inspect this ZIP: its declared member count exceeds the inspection limit. {max_members=}.')

            directory_bytes = end_record[zipfile._ECD_SIZE]

            if directory_bytes > self.max_directory_bytes:
                max_directory_bytes = self.max_directory_bytes

                raise InputReadError(t'Cannot inspect this ZIP: its directory exceeds the index budget. {directory_bytes=}, {max_directory_bytes=}.')

            directory_start = sum(zipfile._handle_prepended_data(end_record))
            directory_end = directory_start + directory_bytes

            if directory_start < 0:
                raise BadZipFile('Bad offset for central directory')

            stream.seek(directory_start)
            actual_members = 0

            while stream.tell() < directory_end:
                header = stream.read(zipfile.sizeCentralDir)

                if (len(header) != zipfile.sizeCentralDir) or not header.startswith(zipfile.stringCentralDir):
                    raise BadZipFile('Truncated or malformed central directory')

                actual_members += 1

                if actual_members > self.max_members:
                    max_members = self.max_members

                    raise InputReadError(t'Cannot inspect this ZIP: its actual member count exceeds the inspection limit. {actual_members=}, {max_members=}.')

                fields = struct.unpack(zipfile.structCentralDir, header)

                next_header = stream.tell() + sum(
                    fields[index]
                    for index in (
                        zipfile._CD_FILENAME_LENGTH,
                        zipfile._CD_EXTRA_FIELD_LENGTH,
                        zipfile._CD_COMMENT_LENGTH,
                    )
                )

                if next_header > directory_end:
                    raise BadZipFile('Truncated central directory')

                stream.seek(next_header)

    def _member(self, archive: ZipFile, zip_member_name: str) -> ZipInfo:
        return self._indexed_member(_member_index(archive.infolist()), zip_member_name)

    @sensitivity(Sensitivity.INPUT)
    def _indexed_member(
        self,
        members_by_name: dict[str, tuple[ZipInfo, ...]] | None,
        zip_member_name: str,
    ) -> ZipInfo:
        matching_members = () if members_by_name is None else members_by_name.get(zip_member_name, ())
        matching_member_count = len(matching_members)

        if matching_member_count != 1:
            if matching_member_count == 0:
                message = t"Cannot select ZIP content: the exact member name is missing; {zip_member_name=}, {matching_member_count=}."
            else:
                message = t"Cannot select ZIP content: the member name is repeated; {zip_member_name=}, {matching_member_count=}."

            raise InputReadError(message)

        member_info = matching_members[0]
        mode = member_info.external_attr >> 16

        if member_info.is_dir() or (stat.S_IFMT(mode) not in {0, stat.S_IFREG}):
            raise InputReadError("Cannot read the selected ZIP member: it is not a regular file")

        if member_info.flag_bits & 1:
            raise InputReadError("Cannot read the selected ZIP member: its contents are encrypted")

        if member_info.file_size > self.max_member_bytes:
            declared_member_bytes = member_info.file_size
            member_budget_bytes = self.max_member_bytes

            raise InputReadError(t"Cannot read the selected ZIP member: declared content exceeds the member limit; {declared_member_bytes=}, {member_budget_bytes=}.")

        return member_info


class SourceAccess(SnapshotAccess):
    """Snapshot access with caller-owned scratch for scientific format parsers."""

    def __init__(
        self,
        snapshots: dict[str, bytes],
        directory: Path,
        *,
        max_member_bytes: int | None = None,
        max_scope_bytes: int | None = None,
        max_members: int | None = None,
        max_listing_bytes: int | None = None,
        max_directory_bytes: int | None = None,
    ):
        super().__init__(
            snapshots,
            max_member_bytes=max_member_bytes,
            max_scope_bytes=max_scope_bytes,
            max_members=max_members,
            max_listing_bytes=max_listing_bytes,
            max_directory_bytes=max_directory_bytes,
        )

        self.directory = directory


def _member_entries(upload_ref: str, member_infos: list[ZipInfo], *, max_listing_bytes: int) -> tuple[SourceEntry, ...]:
    entries = []
    encoder = json.JSONEncoder(ensure_ascii=False)
    member_listing_size_bytes = len(b'{"members": []}')

    _require_listing_budget(member_listing_size_bytes, max_listing_bytes)

    for info in member_infos:
        if info.is_dir():
            continue

        if entries:
            member_listing_size_bytes += len(b', ')

            _require_listing_budget(member_listing_size_bytes, max_listing_bytes)

        for fragment in encoder.iterencode({'name': info.filename, 'byte_length': info.file_size}):
            member_listing_size_bytes += len(fragment.encode('utf-8'))

            _require_listing_budget(member_listing_size_bytes, max_listing_bytes)

        entries.append(SourceEntry(SourceRef(upload_ref, info.filename), info.file_size))

    return tuple(entries)


def _require_listing_budget(member_listing_size_bytes: int, max_listing_bytes: int) -> None:
    if member_listing_size_bytes > max_listing_bytes:
        raise InputReadError(
            t'Cannot inspect this ZIP: its member listing exceeds the inspection limit. {max_listing_bytes=}. '
            t'An exact member can still be inspected if known.'
        )


def _require_member_length(result: ReadSource, member_info: ZipInfo) -> None:
    if len(result.contents) != member_info.file_size:
        raise InputReadError("Cannot read the selected ZIP member: decoded length differs from its declared size")


def _member_index(member_infos: list[ZipInfo]) -> dict[str, tuple[ZipInfo, ...]]:
    members_by_name: dict[str, list[ZipInfo]] = {}

    for member_info in member_infos:
        members_by_name.setdefault(member_info.filename, []).append(member_info)

    return {member_name: tuple(matching_members) for (member_name, matching_members) in members_by_name.items()}


def _read_chunk(stream, size: int) -> bytes:
    """Translate failures only while decoding bytes, not around the consumer."""

    try:
        return stream.read(size)
    except (BadZipFile, zlib.error, LZMAError, EOFError, OSError, *_ZSTD_DECODING_ERRORS) as error:
        # bz2 reports corrupt compressed data as an errno-less OSError.
        # Translate that form only for ZIP decoding; filesystem errors and
        # unclassified errors from direct-file reads remain operational.
        if isinstance(error, OSError) and (not isinstance(stream, ZipExtFile) or (error.errno is not None)):
            raise

        raise InputReadError("Cannot read the selected ZIP member: decoding or integrity checking failed") from error
