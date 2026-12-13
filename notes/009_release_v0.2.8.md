# nmr-input 0.2.8

Source access admits its resource policy when the access object is created.
Every member, scope, entry-count, listing and directory budget must be a
nonnegative integer. Negative values, booleans, floats and strings are rejected
before source inspection. In particular, infinity cannot silently disable an
archive or decoded-byte bound.

Both access classes use the same resolver for packaged TOML defaults and explicit
overrides. Zero budgets remain supported. Configuration errors identify the
setting and its constraint without exposing an invalid caller-provided value.
Scientific processing and valid source access behavior remain unchanged.
