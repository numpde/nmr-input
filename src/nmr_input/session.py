"""Bind discovered choices to source bytes within one inspection context."""

from base64 import urlsafe_b64encode
from copy import deepcopy
from dataclasses import dataclass
import hmac
import json
from pathlib import Path
import secrets

from nmr_input.access import ReadSource, ScopeLimitError, SourceAccess
from nmr_input.errors import InputReadError

from nmr_input.formats import (
    DiscoveredRepresentation,
    decode_representation,
    discover_representations,
    read_declared_companions,
)

from nmr_input.refs import SourceRef, source_document
from nmr_input.source import DecodedSpectrum


_TOKEN_PREFIX = "nmr-input-v1."
_MAX_INVENTORY_BYTES = 256 * 1024


@dataclass(frozen=True, slots=True)
class ResolvedRepresentation:
    """A discovered choice and the current bytes verified against its sources."""

    representation: DiscoveredRepresentation
    reads: tuple[ReadSource, ...]

    def decode(self, directory: Path, *, processing: str) -> DecodedSpectrum:
        return decode_representation(
            directory,
            self.representation,
            self.reads,
            processing=processing,
        )


class InputSession:
    """Own discovery identities and reject selections from changed sources."""

    def __init__(self, *, token_key: bytes | None = None):
        self._token_key = token_key if token_key is not None else secrets.token_bytes(32)
        self._context_ref: str | None = None
        self._claims: dict[str, DiscoveredRepresentation] = {}

    def discover(self, access: SourceAccess, context_ref: str, scope: SourceRef) -> dict:
        """Return every recognized representation in the requested source scope."""

        if context_ref != self._context_ref:
            self._context_ref = context_ref

            self._claims.clear()

        with access.scope_reader(scope) as reader:
            read_sources: list[ReadSource] = []
            issues = []
            complete = True

            for entry in reader.entries:
                try:
                    read_sources.append(reader.read(entry.source))
                except InputReadError as error:
                    complete = False

                    issues.append({"source": source_document(entry.source), "reason": str(error)})

            if (scope.member is not None) and read_sources:
                try:
                    read_sources.extend(read_declared_companions(reader, read_sources[0]))
                except ScopeLimitError as error:
                    complete = False

                    issues.append({"source": source_document(error.source), "reason": str(error)})

        (discovered_representations, discovery_issues) = discover_representations(access, read_sources)

        if discovery_issues:
            complete = False

            issues.extend(discovery_issues)

        representation_ids = {
            representation.key: self._register(context_ref, representation)
            for representation in discovered_representations
        }

        representations = []

        for representation in discovered_representations:
            representations.append(
                {
                    "id": representation_ids[representation.key],
                    "kind": representation.kind,
                    "sources": [
                        source_document(component.source)
                        for component in representation.components
                    ],
                    "metadata": deepcopy(representation.metadata),
                    "related_ids": [
                        representation_ids[related_key]
                        for related_key in representation.related_keys
                        if related_key in representation_ids
                    ],
                },
            )

        inventory = {"representations": representations, "complete": complete, "issues": issues}

        inventory_json = json.dumps(inventory, ensure_ascii=False, separators=(",", ":"))
        inventory_size_bytes = len(inventory_json.encode("utf-8"))

        if inventory_size_bytes > _MAX_INVENTORY_BYTES:
            raise InputReadError(
                f"Cannot inspect this source: its discovered representation inventory exceeds the "
                f"{_MAX_INVENTORY_BYTES}-byte result limit; inspect an exact member to narrow the scope"
            )

        return inventory

    def _register(self, context_ref: str, representation: DiscoveredRepresentation) -> str:
        identity_document = {
            "context_ref": context_ref,
            "locator": representation.locator,
            "kind": representation.kind,
            "components": [
                {
                    "role": component.role,
                    "source": source_document(component.source),
                    "digest": component.digest,
                }
                for component in representation.components
            ],
            "metadata": representation.metadata,
        }

        serialized_identity = json.dumps(
            identity_document,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )

        identity_bytes = serialized_identity.encode("utf-8")

        signature = hmac.digest(self._token_key, identity_bytes, "sha256")

        encoded_signature = (
            urlsafe_b64encode(signature)
            .decode("ascii")
            .rstrip("=")
        )

        representation_id = _TOKEN_PREFIX + encoded_signature

        self._claims[representation_id] = representation

        return representation_id

    def resolve(self, access: SourceAccess, context_ref: str, identity: str) -> ResolvedRepresentation:
        """Resolve only a choice issued here, rechecking every contributing source."""

        if (context_ref != self._context_ref) or (identity not in self._claims):
            raise InputReadError(
                "Cannot resolve this representation: the selection was not issued for this inspection context"
            )

        representation = self._claims[identity]
        verified_reads = []

        for component in representation.components:
            try:
                source_read = access.read(component.source)
            except InputReadError as error:
                raise InputReadError(
                    "Cannot resolve this representation: a selected source could not be read"
                ) from error

            if source_read.digest != component.digest:
                raise InputReadError(
                    "Cannot resolve this representation: its source bytes changed after inspection"
                )

            verified_reads.append(source_read)

        return ResolvedRepresentation(representation, tuple(verified_reads))
