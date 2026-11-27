# nmr-input

Discover, inspect, decode and explicitly process scientific NMR inputs shared by
SECS and MolDeTr. Model preparation and API transport belong to the consumers.

Install `nmr-input[scientific]` in a decoding worker. Installing `nmr-input` alone
provides the lightweight source references, errors and interpreter tool contracts.
It does not install NumPy, nmrglue or RDKit.

## Development

`make help` lists commands. Container lanes require explicit
`DOCKER_CONTEXT=<local rootless context>` and `WHEELHOUSE=<directory>` selections;
omitting either opens a terminal menu or prompt. Unattended runs must supply them.
The wheel pool must contain the tool and wheels pinned in `builds/package/` and
`builds/package-py313/`. The engine must already contain both pinned Python images. Build and test lanes
operate offline with read-only inputs and disposable container storage.

```sh
make test DOCKER_CONTEXT=science WHEELHOUSE=/path/to/wheelhouse
mkdir -m 700 /path/to/new-candidate
make package/build DOCKER_CONTEXT=science WHEELHOUSE=/path/to/wheelhouse \
  OUTPUT=/path/to/new-candidate
```

Build outputs contain the wheel, source archive, metadata, qualification lock,
source revision, checksums and qualification log. The exact wheel and its source
rebuild run the scientific suite in both the SECS Python 3.12 environment and the
MolDeTr Python 3.13 environment. A separate empty environment checks
that interpreter contracts import without the scientific dependencies.
Temporary containers and scratch directories are retired by the owning command.
Candidate output is retained, including the log when qualification fails.

## Release

Following `nmr-provider-tools`, preparation and publication are separate actions.
Commit an authored `notes/NNN_release_vX.Y.Z.md`, match `pyproject.toml`'s version,
and use a clean checkout with the intended GitHub `origin` configured.

```sh
make publish/prepare TAG=vX.Y.Z \
  DOCKER_CONTEXT=science WHEELHOUSE=/path/to/wheelhouse
# Review the candidate and its qualification log before explicitly publishing:
make publish/release TAG=vX.Y.Z ARTIFACTS=tmp/release/vX.Y.Z
```

Preparation creates `tmp/release/<tag>/` automatically and builds a Git snapshot.
The candidate and qualification log remain there for review. An existing nonempty
directory is preserved; `OUTPUT=/path/to/empty-directory` selects another destination.
Publication checks its source revision,
notes, complete artifact inventory and qualification hashes, creates a draft,
downloads and compares every uploaded asset, then publishes. Existing releases
and tags are not replaced. A failed upload or comparison leaves the draft for
inspection. After publication, commit the generated `simple/nmr-input.html`;
consumers can pin that listing's Git revision with Wheelhouse.

## Layout

- `src/nmr_input/`: reusable scientific interpretation and lightweight contracts.
- `tests/`: package tests; `tests/operator/` checks host workflow behavior.
- `tests/fixtures/<source>/README.md`: authorship, origin and licence for each source.
- `make/`: explicit command composition; `infrastructure/`: host workflow owners.
- `containers/package/`: offline artifact build and installed-package tests.
- `builds/package/`: pinned environment and Wheelhouse lock.
- `tmp/<lane>/run-*`: invocation-owned scratch, removed on completion.

Fixture licences are recorded under their source directories. They do not imply
a licence grant for this package's code.

## Consumer installation

Consumers declare the released wheel and its SHA-256 in their own Wheelhouse
project, following the SDK and ANTLR dependencies in ChefNMR2:

```toml
[project]
dependencies = ["nmr-input[scientific]==0.1.0"]

[tool.wheelhouse.sources]
nmr-input = {wheel = "https://github.com/numpde/nmr-input/releases/download/v0.1.0/nmr_input-0.1.0-py3-none-any.whl", sha256 = "<qualified wheel SHA-256>"}
```

Run the consumer's existing acquisition lane to populate its selected wheel
pool, then build offline. The pool is a cache: the declaration and lock contain
the remote artifact identity. Consumers do not need this repository, its test
fixtures, a source build or a manually copied wheel. The generated simple
listing is also available for consumers that select through a commit-pinned
package page.

Private candidate wheels are for pre-release qualification. Activate consumer
release pins only after the release has been published and downloaded bytes
have been verified.

## Scientific API

Use `SourceAccess` for already acquired, immutable bytes and `InputSession` for
one inspection context. `SourceRef` names an upload and, optionally, an exact
ZIP member. Acquisition, credentials and upload ownership stay with the caller.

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
    # Present representations, metadata, related_ids, complete and issues.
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
A partial result has `complete=False` and attributed `issues`; the consumer can
narrow the source scope or request missing companions. Resolution returns the
selected `representation` and verified `reads`, including source digests.
Processing choices are `as_stored` and `auto`. FIDs require explicit processing;
stored NMRium shifts are replayed once. The decoded result retains source-domain
ppm and intensities, plus `from_fid` and `magnitude`. Preserve the inventory
metadata, selected sources, requested processing and these resulting facts in
the consumer's preparation record.

The lightweight `nmr_input.operations` module provides `INSPECT_SOURCE`,
`SELECTION_PROPERTIES`, `PROCESSING_MODES` and `decode_source`; use these shared
contracts when constructing interpreter tools. `InputArgumentsError` reports
invalid operation arguments, `InputReadError` reports source/discovery/selection
failures, and `SpectrumReadError` reports decoding failures. Their messages
explain the rejected input. Transport-level error envelopes belong to consumers.

The suite covers processed JCAMP encodings, supported 1D FIDs, Bruker processed
pairs and vendor companions, synthetic JEOL data, NMRium v21 resources and stored
shifts, and structure/NMReDATA relationships. Experimental Bruker specimens and
an experimental JCAMP spectrum complement the synthetic cases; source READMEs
identify which is which. This is not qualification of every instrument variant.

SECS owns formula policy, its 10,000-point grid, normalization and retrieval.
MolDeTr owns region selection, the 1200 Hz window, 6144-point sampling and model
normalization. Neither model's preparation belongs in `nmr_input`.
