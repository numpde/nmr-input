# Fixtures from the elucidation frontend

This group contains the synthetic 4-chlorobenzylamine specimen and an
experimental ethylvinylether proton spectrum
copied from the same frontend repository.

| File | Who supplied the content and what happened to it |
| --- | --- |
| [upstream-4-chlorobenzylamine.jdx](jcamp/4-chlorobenzylamine/upstream-4-chlorobenzylamine.jdx) | Copied byte-for-byte from the elucidation frontend fixture. |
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

## Import through SECS

The synthetic specimen was imported unchanged through
[secs-repro at d04f1b2](https://github.com/numpde/secs-repro/tree/d04f1b281758621e551fdba924aa7f13d98473f4),
from `tests/fixtures/input/`. Its model-normalized reference vector belongs to
SECS and is retained there. The [generation software record](../secs-repro/README.md#generation-software)
identifies the pinned tools used to copy the specimen.

## File inventory

This group contains the two specimens listed below.

<details>
<summary>File paths, original names and SHA-256 hashes</summary>

| File | Original name | SHA-256 |
| --- | --- | --- |
| [jcamp/4-chlorobenzylamine/upstream-4-chlorobenzylamine.jdx](jcamp/4-chlorobenzylamine/upstream-4-chlorobenzylamine.jdx) | `upstream-4-chlorobenzylamine.jdx` | `9852cd6b851f83ab0c7e372ec9d800b72b0cd5aa54bec32e4e91fc92efcd11ff` |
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

## Generation ownership

The specimen generators now live in `infrastructure/fixtures/`. Run
`make fixtures/image FRONTEND_SOURCE=<checkout>` once, then `make fixtures/write`.
Both lanes require an explicit Docker context.
SECS owns the model-normalized reference vectors; they are retained and
regenerated in `secs-repro`, not in this specimen collection.
