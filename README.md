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
the engine must already contain the pinned Python image. Build and test lanes
operate offline with read-only inputs and disposable container storage.

```sh
make test DOCKER_CONTEXT=science WHEELHOUSE=/path/to/wheelhouse
mkdir -m 700 /path/to/new-candidate
make package/build DOCKER_CONTEXT=science WHEELHOUSE=/path/to/wheelhouse \
  OUTPUT=/path/to/new-candidate
```

Build outputs contain the wheel, source archive, metadata, qualification lock,
source revision, checksums and qualification log. Both the installed wheel and
its source rebuild run the scientific suite. A separate empty environment checks
that interpreter contracts import without the scientific dependencies.
Temporary containers and scratch directories are retired by the owning command.
Candidate output is retained, including the log when qualification fails.

## Release

Following `nmr-provider-tools`, preparation and publication are separate actions.
Commit an authored `notes/NNN_release_vX.Y.Z.md`, match `pyproject.toml`'s version,
and use a clean checkout with the intended GitHub `origin` configured.

```sh
make publish/prepare TAG=vX.Y.Z OUTPUT=/path/to/empty-release \
  DOCKER_CONTEXT=science WHEELHOUSE=/path/to/wheelhouse
# Review the candidate and its qualification log before explicitly publishing:
make publish/release TAG=vX.Y.Z ARTIFACTS=/path/to/empty-release
```

Preparation builds a Git snapshot. Publication checks its source revision,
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
