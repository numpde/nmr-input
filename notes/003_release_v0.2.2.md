# nmr-input 0.2.2

`InputSession.resolve()` returns a detached representation. Editing its scalar
or nested metadata no longer changes private session claims or later selections.

Processed Bruker reading opens the selected `procs` and `1r` directly. If a parser
scratch file disappears, the original filesystem error propagates instead of
becoming a scientific input issue. A missing `procs` cannot redirect reading to
the working directory. Malformed spectra still raise `SpectrumReadError`;
consumers can handle that domain failure while keeping operational `OSError`
failures separate.

This release requires Python >=3.14,<3.15 and `nmr-diagnostics==0.1.0`.

Qualification runs 123 scientific tests against the installed wheel and its
source-archive rebuild, checks lightweight imports without scientific
dependencies, and verifies installed dependency consistency. Reader tests cover
both byte orders, int32 and float64 data, intensity scaling, the experimental
Bruker corpus, and lost parser files during discovery and decoding. Consumers
qualify their own model execution and diagnostic delivery.
