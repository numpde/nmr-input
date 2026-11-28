"""Scientific inspection results retained before a consumer chooses disclosure."""

from dataclasses import dataclass
from string.templatelib import Template
from typing import LiteralString

from nmr_diagnostics import DiagnosticSnapshot, Sensitivity, sensitivity, snapshot

from nmr_input.refs import SourceRef


@dataclass(frozen=True, slots=True, init=False, repr=False)
class InspectionIssue:
    """Attribute frozen failure evidence or an observation to one source.

    Capturing here releases the result's dependence on native exceptions and
    traceback frames. Source identity is evidence, not permission to disclose it.
    """

    source: SourceRef
    diagnostic: DiagnosticSnapshot

    def __init__(
        self,
        source: SourceRef,
        diagnostic: DiagnosticSnapshot | BaseException | Template | LiteralString,
    ) -> None:
        if isinstance(diagnostic, BaseException):
            captured = snapshot(diagnostic)
        elif isinstance(diagnostic, DiagnosticSnapshot):
            captured = diagnostic
        else:
            with sensitivity(Sensitivity.INPUT, independent=True):
                captured = DiagnosticSnapshot.from_message(diagnostic)

        object.__setattr__(self, "source", source)
        object.__setattr__(self, "diagnostic", captured)


@dataclass(frozen=True, slots=True, repr=False)
class Representation:
    """An issued selection with detached scientific metadata.

    Metadata belongs to this result and may be edited by its caller; private
    selection claims retain their own values. Consumers freeze the whole result
    at their transport or output boundary before retaining or queueing it.
    """

    id: str
    kind: str
    sources: tuple[SourceRef, ...]
    metadata: dict
    related_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True, repr=False)
class Inventory:
    """Usable selections and attributed issues from an inspection scope.

    Completeness describes scientific discovery. Diagnostic withholding and
    transport omissions do not change that outcome.
    """

    representations: tuple[Representation, ...]
    complete: bool
    issues: tuple[InspectionIssue, ...]
