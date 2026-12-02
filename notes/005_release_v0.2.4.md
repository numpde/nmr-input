# nmr-input 0.2.4

`SnapshotAccess` provides in-memory source and ZIP-member access without parser
scratch. Its `members(upload_ref)` method lists ZIP metadata without imposing
the expanded-byte scientific discovery budget. Member-count, listing-size,
exact-selection and read limits still apply. `SourceAccess` preserves its
existing constructor, explicit scratch directory and scientific scope budgets.

ZIP member names containing NUL are rejected before inventory or selection can
expose a truncated alias. Complete member reads must match the declared length;
scope accounting charges decoded bytes before reporting a mismatch. Partial
stream reads through `open()` remain supported.

The installed-wheel and source-rebuild lanes each passed 129 tests before
release preparation, including scientific corpus tests and archive-boundary
regressions. Release preparation repeats qualification from the committed
snapshot. This release does not change scientific decoding or processing policy.
