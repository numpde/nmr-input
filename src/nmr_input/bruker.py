"""Read the selected processed Bruker real spectrum without dataset discovery."""

from pathlib import Path
import warnings

import nmrglue as ng
import numpy as np
from nmr_diagnostics import Sensitivity, sensitivity

from nmr_input.source import SourceSpectrum
from nmr_input.errors import SpectrumReadError


@sensitivity(Sensitivity.INPUT, independent=True)
def read_bruker_pdata(
    processed_directory: str | Path,
    *,
    required_nucleus: str | None = None,
    required_dimension: int | None = 1,
) -> SourceSpectrum:
    """Decode a selected 1r/procs pair and its endpoint-inclusive ppm axis."""

    # Open the selected pair directly: read_pdata silently drops a missing 1r
    # and can look outside this directory for procs. Lost parser files are I/O
    # failures, not evidence that the immutable source bytes are malformed.
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")

            directory = Path(processed_directory)
            procs = ng.bruker.read_jcamp(directory / "procs")
            parameters = {"procs": procs}
            shape, submatrix_shape = ng.bruker.guess_shape_and_submatrix_shape(parameters)

            (_, intensities) = ng.bruker.read_pdata_binary(
                directory / "1r",
                shape=shape,
                submatrix_shape=submatrix_shape,
                big=procs.get("BYTORDP") == 1,
                isfloat=procs.get("DTYPP") == 2,
            )
            intensities = ng.bruker.scale_pdata(parameters, intensities)
    except (KeyError, IndexError, TypeError, ValueError) as cause:
        raise SpectrumReadError("Cannot read the selected Bruker spectrum: its 1r/procs pair could not be decoded") from cause

    nucleus = procs.get("AXNUC")
    dimension = procs.get("PPARMOD") + 1 if type(procs.get("PPARMOD")) is int else None

    if (required_nucleus is not None) and (nucleus != required_nucleus):
        raise SpectrumReadError(t"{nucleus=} does not match {required_nucleus=}.")

    if (required_dimension is not None) and (dimension != required_dimension):
        raise SpectrumReadError(t"{dimension=} does not match {required_dimension=}.")

    # A library warning (for example, missing optional intensity scaling) is
    # not a scientific verdict. Establish the facts used by this reader below.
    if intensities.ndim != 1:
        intensity_dimensions = intensities.ndim

        raise SpectrumReadError(t"Cannot read 1r: {intensity_dimensions=}; one dimension is required.")

    got_points = int(intensities.size)
    expected_points = procs.get("SI")

    if got_points < 2:
        raise SpectrumReadError(t"Cannot read 1r: {got_points=}; at least two points are required.")

    if got_points != expected_points:
        raise SpectrumReadError(t"{expected_points=} but {got_points=}.")

    nonfinite_intensity_count = int(np.count_nonzero(~np.isfinite(intensities)))

    if nonfinite_intensity_count:
        raise SpectrumReadError(t"{nonfinite_intensity_count=}.")

    try:
        offset = float(procs["OFFSET"])
        frequency = float(procs["SF"])
        spectral_width = float(procs["SW_p"])
    except (KeyError, TypeError, ValueError) as cause:
        raise SpectrumReadError("Cannot read the selected Bruker spectrum: OFFSET, SF and SW_p must define its ppm axis") from cause

    if not np.all(np.isfinite([offset, frequency, spectral_width])) or (frequency <= 0) or (spectral_width <= 0):
        raise SpectrumReadError("Cannot read the selected Bruker spectrum: OFFSET must be finite; SF and SW_p must be finite and positive")

    width = spectral_width / frequency
    ppm = np.linspace(offset, offset - width, intensities.size, dtype=np.float64)

    return SourceSpectrum(
        ppm=ppm,
        intensities=np.asarray(intensities, dtype=np.float64),
    )
