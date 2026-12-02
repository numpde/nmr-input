# nmr-input 0.2.5

This patch closes three ZIP-reader gaps identified while replacing NMRNet's
local archive implementation. Unsupported extraction versions now produce an
`InputReadError` with their original decoder cause. The parsed directory count
is checked before any index or selected-member access, so a forged low end-record
count cannot bypass the 4096-member limit. Bounded reads request at most one byte
beyond the remaining member or scope budget before refusing overflow.
Missing, repeated and oversized-member explanations remain understandable when
private member names and byte counts are withheld.

The existing scientific decoding and processing policy is unchanged. Both
installed-wheel and source-rebuild qualification lanes passed 132 tests before
release preparation. The committed release candidate is qualified again and
is held for the actual Net adapter check before publication.
