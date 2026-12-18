# nmr-input

Discover, inspect, decode and explicitly process scientific NMR inputs shared by
SECS and MolDeTr. Model preparation and API transport belong to the consumers.

This checkout targets Python 3.14 and uses the shared `nmr-diagnostics` package
for deferred error evidence. Install `nmr-input[scientific]` in a decoding worker.
Installing `nmr-input` alone
provides the lightweight source references, errors and interpreter tool contracts.
It does not install NumPy, nmrglue or RDKit.

## Development

`make help` lists commands. Container lanes require explicit
`DOCKER_CONTEXT=<local rootless context>` and `WHEELHOUSE=<directory>` selections;
omitting either opens a terminal menu or prompt. Unattended runs must supply them.
The wheel pool must contain the declared Tool and selected environment wheels.
`compose/images.yaml` references the scientific and lightweight contract
environments, each with one complete lock under `builds/package/`. Use the shared
`packages/lock` and `packages/acquire` lanes for each `PROFILE` after changing its
intent; ordinary package qualification stays offline.
The engine must already contain its pinned Python 3.14 image. Build and test lanes
operate offline with read-only inputs and disposable container storage.

```sh
make test/package DOCKER_CONTEXT=science WHEELHOUSE=/path/to/wheelhouse
make test/operator
make package/build DOCKER_CONTEXT=science WHEELHOUSE=/path/to/wheelhouse
```

The operator suite runs through the SDK host runner with Git. It exercises
publication and retry with a temporary local remote and a simulated GitHub CLI.
It needs neither a GitHub login nor the scientific wheel pool.

Build outputs contain the wheel, source archive, metadata, qualification lock,
source revision, checksums and qualification log. The exact wheel and its source
rebuild run the scientific suite in the pinned Python 3.14 environment.
A separate environment containing only mandatory dependencies checks
that interpreter contracts import without the scientific dependencies.
The issued shared operation owns container retirement, private logs and terminal
publication. Source captures and qualification artifacts remain in its dated run.
Candidate output is retained, including the log when qualification fails.
Development candidates record the base Git revision and whether the checkout
was dirty; the source archive and artifact hashes identify the qualified bytes.

## Release

Following `nmr-provider-tools`, preparation and publication are separate actions.
Commit an authored `notes/NNN_release_vX.Y.Z.md`, match `pyproject.toml`'s version,
and use a clean checkout with the intended GitHub `origin` configured.

```sh
make publish/prepare TAG=vX.Y.Z \
  DOCKER_CONTEXT=science WHEELHOUSE=/path/to/wheelhouse
# Review the candidate and its qualification log before explicitly publishing:
make publish/release TAG=vX.Y.Z ARTIFACTS=/path/to/reviewed-run/outputs
```

Preparation captures the committed checkout in a dated shared operation under
`tmp/`. Its `outputs/` directory holds the candidate and qualification log for
review. Use the completed record path printed by the command when publishing.
Publication checks its source revision,
notes, complete artifact inventory and qualification hashes, creates a draft,
downloads and compares every uploaded asset, then publishes. Existing releases
and tags are not replaced. A failed upload or comparison leaves the draft for
inspection. After publication, commit the generated `simple/nmr-input.html`;
consumers can pin that listing's Git revision with Wheelhouse.

Publication uses host tools and needs no Docker context. If updating the local
listing fails after publication, retry the same command with the original
prepared `ARTIFACTS` directory. It verifies the existing public release and its
downloaded assets before replacing the listing. It never rewrites remote assets.
Drafts, incomplete publication and changed public artifacts still require inspection.

## Layout

- `src/nmr_input/`: reusable scientific interpretation and lightweight contracts.
- `tests/` holds package tests. `operator_tests/` checks host workflow behavior.
- `tests/fixtures/<source>/README.md`: authorship, origin and licence for each source.
- `make/`: explicit command composition; `infrastructure/`: host workflow owners.
- `containers/package/`: offline artifact build and installed-package tests.
- `builds/package/`: pinned environment and Wheelhouse lock.
- `tmp/<lane>-run-*`: invocation-owned scratch, removed on completion.

Fixture licences are recorded under their source directories. They do not imply
a licence grant for this package's code.

## Consumer installation

The package requires Python 3.14 and `nmr-diagnostics>=0.1.1,<0.2`. Consumers
select one exact diagnostics version and artifact in their deployment lock;
this package does not force compatible patch upgrades to happen together. Declare the
released wheels and their SHA-256 hashes in the consumer's existing Wheelhouse
project. Release assets include the exact wheel metadata, a simple package
listing, checksums and qualification records. The package's own dependency
declarations and lock are in `builds/package/`.

Run the consumer's existing acquisition lane to populate its selected wheel
pool, then build offline. Production activation requires published artifacts
whose downloaded bytes match the selected hashes. Consumers own their model
runtime qualification; this package's corpus tests do not qualify model execution.

## Scientific API

Use `SourceAccess` for already acquired, immutable bytes and `InputSession` for
one inspection context. `SourceRef` names an upload and, optionally, an exact
ZIP member. Acquisition, credentials and upload ownership stay with the caller.

For byte access without scientific parsing, use `SnapshotAccess(snapshots)`
from `nmr_input.access`; it needs no scratch directory. Its `members(upload_ref)`
lists ZIP metadata under the member-count and listing-size limits, without
applying the expanded-byte discovery budget. Exact `read` calls still enforce
member limits and declared length. `SourceAccess` retains its required explicit
scratch directory and budgeted scientific discovery behavior.
Each access instance captures its own upload mapping while sharing the immutable
source bytes. Changing the supplied dictionary does not change that instance.
Construct a new access instance to inspect an updated set of uploads.

Scoped reads retain the same source meaning as direct reads. A reference without
a member reads the raw upload bytes, including ZIP container bytes. The scope
budget counts raw bytes for whole-upload reads and expanded bytes for member
reads. Scope creation still applies the inspection limits to its selected
inventory. Resolving a selection rechecks its components against the current
access limits. The selected components share one fresh scope budget, and exact
ZIP selections do not require a listing of unrelated members.

Resource defaults live in `nmr_input/defaults.toml` and are read together once.
Both access classes accept `max_member_bytes`, `max_scope_bytes`, `max_members`,
`max_listing_bytes` and `max_directory_bytes` as explicit overrides. Callers can
pass values from captured TOML settings or a database without changing the
library interface.
Limits must be nonnegative integers. Invalid values are rejected at construction,
before source inspection. Zero remains available for a deliberately empty budget.
The entry-count limit includes directory entries and applies before ZIP index
allocation as well as after indexing, including when an end record understates
the count. The directory-byte limit bounds raw index metadata, including names,
extra fields and comments, before decoding. The listing limit measures UTF-8 JSON
member metadata and does not block an exact known-member read. Consumers retain
their own limits for the complete encoded response they send over the wire.

On CPython before 3.14.8, BZip2, LZMA and Zstandard ZIP decoders can allocate
unbounded output before a chunked read returns. Reading these formats emits a
runtime warning and remains supported. Source byte limits cannot bound that
native allocation. Updating Python fixes this standard-library limitation.

The `minimum` profile checks archive access on Python 3.14.0 using the same
source-access regressions as the current package runtime. Package builds and
release preparation run this check automatically and require its captured source
to match the package run. For a focused check, after acquiring the
declared images and locked dependencies, run it offline with:

```bash
make test PROFILE=minimum TEST_SUITE=source-access TEST_WORKERS=1 \
  DOCKER_CONTEXT=<context> WHEELHOUSE=<cache-dir>
```

For focused scientific source tests, use the same locked dependencies as package
qualification without building artifacts:

```bash
make test PROFILE=package TEST_SUITE=unit TEST_PATTERN=test_nmrium_resources.py \
  TEST_WORKERS=1 DOCKER_CONTEXT=<context> WHEELHOUSE=<cache-dir>
```

Omit `TEST_PATTERN` to run all source tests. `make package/build` separately
qualifies the installed wheel and its source rebuild.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from nmr_input.access import SourceAccess
from nmr_input.refs import SourceRef
from nmr_input.session import InputSession

session = InputSession()
snapshots = {"upload:spectrum": Path("spectrum.jdx").read_bytes()}
context = "inspection:one"
with TemporaryDirectory() as temporary:
    access = SourceAccess(snapshots, Path(temporary))
    inventory = session.discover(access, context, SourceRef("upload:spectrum"))
    # Present inventory.representations and their metadata/related_ids.
    # inventory.complete and inventory.issues retain partial discovery.
    # The caller supplies an exact ID from this inventory after choosing it:
    selected_id = choose_representation(inventory)
    resolved = session.resolve(access, context, selected_id)
    decoded = resolved.decode(Path(temporary), processing="as_stored")
    ppm = decoded.spectrum.ppm
    intensities = decoded.spectrum.intensities
```

`choose_representation` above is the consumer's selection interface. The package
does not choose the first spectrum, infer a preferred upload, or substitute a
peak table for dense data. A context change invalidates earlier IDs; resolution
also checks that the selected source bytes have not changed. Keep the session
for the lifetime of the inspection, and use a new context for a new job.

Discovery describes source identities, scientific metadata and relationships.
A partial result has `complete=False` and attributed `InspectionIssue` values;
the consumer can
narrow the source scope or request missing companions. Resolution returns the
selected `representation` and verified `reads`, including source digests.
Processing choices are `as_stored` and `auto`. FIDs require explicit processing;
stored NMRium shifts are replayed once. The decoded result retains source-domain
ppm and intensities, plus `from_fid` and `magnitude`. Selected dense decoding
raises `InputReadError` if its resulting ppm or intensities are nonfinite.
Preserve the inventory metadata, selected sources, requested processing and
these resulting facts in the consumer's preparation record. `Inventory` and
`Representation` keep their identity fields in frozen dataclasses and tuples.
Their scientific metadata is a detached, caller-owned dictionary; editing it
cannot alter private selection claims. Consumers snapshot the whole result
before retention or transport.

Each issue retains its `SourceRef` and a frozen shared `DiagnosticSnapshot`.
Expected decoder failures keep their useful facts and causal chain; issue-only
observations do not invent exceptions. Partial companion failures retain earlier
successful reads. Normal speculative parser non-matches remain quiet.

Projection and output budgets belong to the actual consumer boundary. Provider
adapters bind every source against their admitted Upload set and use the SDK's
`UploadFeedback` encoder before `ToolReply` or model history. That encoder checks
permissions, projects diagnostic text and bounds the complete encoded response.
The coordinated SDK target for this boundary is `provider-core` 0.9.0.
The library does not serialize diagnostic snapshots into model-facing JSON or
apply a guessed model budget. Private transport uses the shared diagnostic codec.

The lightweight `nmr_input.operations` module provides `INSPECT_SOURCE`,
`SELECTION_PROPERTIES`, `PROCESSING_MODES` and `decode_source`; use these shared
contracts when constructing interpreter tools. `InputArgumentsError` reports
invalid operation arguments, `InputReadError` reports source/discovery/selection
failures, and `SpectrumReadError` reports decoding failures. They preserve
deferred diagnostic evidence and remain `ValueError` subclasses. Filesystem I/O
failures propagate as operational exceptions rather than scientific input issues.
Default string and repr rendering withholds dynamic values; consumers select an
authorized view at the output boundary. Transport-level error envelopes belong
to consumers.

The suite covers processed JCAMP encodings, supported 1D FIDs, Bruker processed
pairs and vendor companions, synthetic JEOL data, NMRium v21 resources and stored
shifts, and structure/NMReDATA relationships. Experimental Bruker specimens and
an experimental JCAMP spectrum complement the synthetic cases; source READMEs
identify which is which. This is not qualification of every instrument variant.

SECS owns formula policy, its 10,000-point grid, normalization and retrieval.
MolDeTr owns region selection, the 1200 Hz window, 6144-point sampling and model
normalization. Neither model's preparation belongs in `nmr_input`.
