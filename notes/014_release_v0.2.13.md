# nmr-input 0.2.13

JSON decoder numeric and nesting limits now produce an attributed inspection
issue with the original cause. Other usable ZIP members remain available.
Ordinary malformed JSON still counts as unrecognized content. NMRium state and
version checks share one parser, and scope inventories share the retained
reader admission path.

Scientific source tests now use the existing package environment and
shared runner through `make test PROFILE=package TEST_SUITE=unit`. Installed-wheel
and source-rebuild qualification remain on `make package/build`.

The Python compatibility range, source budgets and scientific processing are
unchanged.
