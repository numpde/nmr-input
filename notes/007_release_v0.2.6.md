# nmr-input 0.2.6

Allow compatible nmr-diagnostics 0.1 patch releases instead of requiring exactly
0.1.1. This lets consumers combine nmr-input with SDK releases that select the
corrected diagnostics capture in 0.1.2. Each deployment lock still selects one
exact version and verified artifact.

Qualification selects nmr-diagnostics 0.1.2. The minimum supported version remains
0.1.1; parser behavior, scientific dependencies and public input contracts are
unchanged.
