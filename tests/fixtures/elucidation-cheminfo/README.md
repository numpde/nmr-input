# Fixtures from the elucidation frontend

This group contains the synthetic 4-chlorobenzylamine specimen, its reference
vector generated in SECS, and an experimental ethylvinylether proton spectrum
copied from the same frontend repository.

| File | Who supplied the content and what happened to it |
| --- | --- |
| [upstream-4-chlorobenzylamine.jdx](jcamp/4-chlorobenzylamine/upstream-4-chlorobenzylamine.jdx) | Copied byte-for-byte from the elucidation frontend fixture. |
| [upstream-4-chlorobenzylamine.jdx.reference.json](jcamp/4-chlorobenzylamine/upstream-4-chlorobenzylamine.jdx.reference.json) | Derived from that specimen by a Codex-authored SECS script calling the frontend decoder and normalization code. |
| [ethylvinylether/1h.jdx](jcamp/ethylvinylether/1h.jdx) | Experimental spectrum contributed to the frontend by Luc Patiny; copied unchanged through SECS. |

## Upstream attribution

The specimen comes from
[`src/spectrum/__tests__/data/4-chlorobenzylamine.jdx`](https://github.com/numpde/fork-of-elucidation.cheminfo.org/blob/5ab78f61e9fb679f3f0b9823be5217ae250e213f/src/spectrum/__tests__/data/4-chlorobenzylamine.jdx)
at frontend revision `5ab78f61e9fb679f3f0b9823be5217ae250e213f`.
Its title declares a synthetic proton NMR spectrum, and it contains
`##ORIGIN=elucidation.cheminfo.org test fixture` and `##OWNER=public domain`.

The [introducing commit](https://github.com/numpde/fork-of-elucidation.cheminfo.org/commit/f853b931d3f4ec24b6f7f0847749a929e4647e84)
records Luc Patiny as commit author and credits Claude Opus 4.8 assistance.
The specimen matches the pinned upstream file byte-for-byte.

## Ethylvinylether spectrum

[jcamp/ethylvinylether/1h.jdx](jcamp/ethylvinylether/1h.jdx) is copied unchanged
from `src/spectrum/__tests__/data/ethylvinylether/1h.jdx` at the same pinned
frontend revision. Its Bruker export records an acquisition from October 2003;
it is experimental data, not a synthetic fixture generated for the frontend.
Luc Patiny contributed the file in the introducing frontend commit linked above.

The pinned frontend [README](https://github.com/numpde/fork-of-elucidation.cheminfo.org/blob/5ab78f61e9fb679f3f0b9823be5217ae250e213f/README.md#licence)
declares MIT for the repository. This specimen has no separate embedded licence
declaration. The synthetic specimen's public-domain statement applies only to
that specimen.

## SECS derivation and import

The synthetic specimen and its reference vector were imported through
[secs-repro at d04f1b2](https://github.com/numpde/secs-repro/tree/d04f1b281758621e551fdba924aa7f13d98473f4),
from `tests/fixtures/input/`. The
[SECS generator](https://github.com/numpde/secs-repro/blob/d04f1b281758621e551fdba924aa7f13d98473f4/tools/generate_input_fixtures.mjs)
copies the specimen unchanged, then generates the reference by calling
[readSpectrum](https://github.com/numpde/fork-of-elucidation.cheminfo.org/blob/5ab78f61e9fb679f3f0b9823be5217ae250e213f/src/spectrum/readSpectrum.ts)
and [normalizeSpectrum](https://github.com/numpde/fork-of-elucidation.cheminfo.org/blob/5ab78f61e9fb679f3f0b9823be5217ae250e213f/src/spectrum/normalize.ts).
The result is a 10,000-point SECS preparation vector.
Its `input_sha256` identifies the neighbouring JCAMP file.

The donor [manifest](https://github.com/numpde/secs-repro/blob/d04f1b281758621e551fdba924aa7f13d98473f4/tests/fixtures/input/provenance.json)
preserves the specimen's public-domain declaration for both records and leaves
their individual author unset. For the derived vector, that licence field was
inherited from the input record by the generator.

The [software and processing record](../secs-repro/README.md#reference-processing-and-software)
identifies the pinned tool versions. Software licence declarations are separate
from the specimen's embedded public-domain statement.

## File inventory

This group contains 3 files. The original synthetic specimen and reference names
are relative to `tests/fixtures/input/` in the pinned SECS revision. The
ethylvinylether spectrum came from `tests/fixtures/jcamp/ethylvinylether/1h.jdx`
in SECS at `146ee09`. Each `.reference.json` derives
from the neighbouring file with that suffix removed.

<details>
<summary>File paths, original names and SHA-256 hashes</summary>

| File | Original name | SHA-256 |
| --- | --- | --- |
| [jcamp/4-chlorobenzylamine/upstream-4-chlorobenzylamine.jdx](jcamp/4-chlorobenzylamine/upstream-4-chlorobenzylamine.jdx) | `upstream-4-chlorobenzylamine.jdx` | `9852cd6b851f83ab0c7e372ec9d800b72b0cd5aa54bec32e4e91fc92efcd11ff` |
| [jcamp/4-chlorobenzylamine/upstream-4-chlorobenzylamine.jdx.reference.json](jcamp/4-chlorobenzylamine/upstream-4-chlorobenzylamine.jdx.reference.json) | `upstream-4-chlorobenzylamine.jdx.reference.json` | `228075eeb747cf6b5db2028253769312e304bae3e30e4aebf2f29368439c9da6` |
| [jcamp/ethylvinylether/1h.jdx](jcamp/ethylvinylether/1h.jdx) | `tests/fixtures/jcamp/ethylvinylether/1h.jdx` | `aad06d2c1826937449d24b761b1b8b511840e9956172c2290e5630e237291c8a` |

</details>

<details>
<summary>Generator and reference identities</summary>

Generator hashes are for the scripts at the imported SECS revision. The
reference lock identifies the pinned frontend inputs; the reference build
identifies the reference producer used for these vectors.

| Identity | SHA-256 |
| --- | --- |
| `tools/generate_input_fixtures.mjs` | `ef20777c309330b88d2dc805b4353078588ea523a2b95e88555a0f5d8824b71f` |
| Reference lock | `085b45042918fa94cd8ecba26688f5113e3f2f16a8338d5b2cf5be2867286b28` |
| Reference build | `883f3bb634d7e52cd0bfa8d853d08d103339eda022d0a26f9c06428e6c654999` |

</details>
