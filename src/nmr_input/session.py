"""Bind discovered choices to source bytes within one inspection context."""

from base64 import urlsafe_b64encode
from copy import deepcopy
from dataclasses import dataclass
import hmac
import json
from pathlib import Path
import secrets

from nmr_input.access import ReadSource, SourceAccess
from nmr_input.errors import InputReadError
from nmr_input.inspection import InspectionIssue, Inventory, Representation

from nmr_input.formats import (
    DiscoveredRepresentation,
    decode_representation,
    discover_representations,
    read_declared_companions,
)

from nmr_input.refs import SourceRef, source_document
from nmr_input.source import DecodedSpectrum


_TOKEN_PREFIX = "nmr-input-v1."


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

    def discover(self, access: SourceAccess, context_ref: str, scope: SourceRef) -> Inventory:
        """Return every recognized representation in the requested source scope."""

        if context_ref != self._context_ref:
            self._context_ref = context_ref

            self._claims.clear()

        with access.scope_reader(scope) as reader:
            read_sources: list[ReadSource] = []
            issues = []
            complete = True
            companion_issues = ()

            for entry in reader.entries:
                try:
                    read_sources.append(reader.read(entry.source))
                except InputReadError as error:
                    complete = False

                    issues.append(InspectionIssue(entry.source, error))

            if (scope.member is not None) and read_sources:
                companions = read_declared_companions(reader, read_sources[0])

                read_sources.extend(companions.reads)
                companion_issues = companions.issues

        (discovered_representations, discovery_issues) = discover_representations(
            access,
            read_sources,
            companion_issues,
        )

        for issue in companion_issues:
            if issue not in discovery_issues:
                discovery_issues.append(issue)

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
                Representation(
                    id=representation_ids[representation.key],
                    kind=representation.kind,
                    sources=tuple(
                        component.source
                        for component in representation.components
                    ),
                    metadata=deepcopy(representation.metadata),
                    related_ids=tuple(
                        representation_ids[related_key]
                        for related_key in representation.related_keys
                        if related_key in representation_ids
                    ),
                ),
            )

        return Inventory(tuple(representations), complete, tuple(issues))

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

        # Start at an exact component so unselected members need no listing.
        try:
            with access.scope_reader(representation.components[0].source) as reader:
                for component in representation.components:
                    source_read = reader.read(component.source)

                    if source_read.digest != component.digest:
                        break

                    verified_reads.append(source_read)
                else:
                    return ResolvedRepresentation(deepcopy(representation), tuple(verified_reads))
        except InputReadError as error:
            raise InputReadError(
                "Cannot resolve this representation: a selected source could not be read"
            ) from error

        raise InputReadError(
            "Cannot resolve this representation: its source bytes changed after inspection"
        )
