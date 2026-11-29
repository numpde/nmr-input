# nmr-input 0.2.1

This release requires Python >=3.14,<3.15 and `nmr-diagnostics==0.1.0`.
Consumers on earlier Python versions must migrate their runtime before adopting
this release. The earlier Python 3.13 qualification lane is retired.

`InputSession.discover()` now returns a typed `Inventory`. Read
`inventory.representations`, `inventory.complete` and `inventory.issues` instead
of dictionary keys. Representations preserve their issued IDs, exact source
references, metadata and related IDs. Returned metadata is detached from private
selection claims.

Each `InspectionIssue` retains its source and a bounded, immutable diagnostic
snapshot. Expected reader failures preserve deferred facts and causal evidence;
observations without an exception do not invent a cause. The domain errors
remain `ValueError` subclasses, but default string and repr output withhold
dynamic values. Consumers choose an authorized rendering at their output
boundary instead of flattening failures with `str(error)`.

Expected companion failures retain earlier successful reads and selections.
Missing required companions remain visible, while unused vendor alternatives
stay quiet. Invalid NMRium dimensionality and nonfinite NMReDATA assignments
become attributed issues without discarding independent usable spectra.
Independent source-read origins prevent one failure from disclosing another
read's context.

Consumers own source authorization, private transport and model-output budgets.
The coordinated SDK target is `provider-core` 0.8.0 and its `UploadFeedback`
boundary. The scientific library no longer applies a model-specific inventory
JSON limit.

Release qualification runs the 120 scientific tests against the installed wheel
and its source-archive rebuild, checks lightweight imports without scientific
dependencies, and verifies installed dependency consistency. This package's
qualification does not establish provider model execution or terminal API
delivery; consumers qualify those separately.
