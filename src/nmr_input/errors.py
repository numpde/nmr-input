"""Reader-owned inability to decode a selected scientific representation."""

from nmr_diagnostics import DiagnosticError


class SpectrumReadError(DiagnosticError, ValueError):
    """An expected reading rejection, not a claim that the chemistry is invalid."""


class InputReadError(DiagnosticError, ValueError):
    """The requested source cannot be read; its retained evidence guides correction."""


class InputArgumentsError(DiagnosticError, ValueError):
    """A scientific operation has unusable arguments, retained for permitted views."""
