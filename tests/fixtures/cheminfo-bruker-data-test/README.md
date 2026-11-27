# Cheminfo Bruker test data

Selected from [cheminfo/bruker-data-test](https://github.com/cheminfo/bruker-data-test/tree/89a722d085f87e4bc56f7bee9f74b007181d4bdc)
at revision `89a722d085f87e4bc56f7bee9f74b007181d4bdc`, through SECS.
The collection was supplied by Cheminfo. These are experimental upstream data.

## Licence

The upstream collection is distributed under MIT, copyright 2022 Cheminfo.
The unchanged notice is retained in [LICENSE](LICENSE).

## Retained test subset

The ten ZIP archives and one MOL file are copied byte-for-byte from the
[reviewed SECS corpus](https://github.com/numpde/secs-repro/tree/146ee09c46c1925019190d079022889d4854e247/tests/fixtures/bruker/cheminfo).
Paths under `data/` preserve the upstream layout, and the retained files preserve
their upstream bytes. Together they occupy 5.24 MiB.

The tests use these files for real 1D processed representations and metadata,
exact companion selection, unsupported raw digital-filter profiles, damaged or
split processed pairs, and structure title and record boundaries. The unused
coffee groups, 2D, relaxation and other archives are not retained.

## File inventory

| File | SHA-256 |
| --- | --- |
| `data/zipped/aspirin-1h-processed.zip` | `6faa3019eb5c165b7f53ac89ea4fc7268c822b69f5bf62ce610f5931b7de88f5` |
| `data/zipped/cyclosporin/cyclosporin_1h.zip` | `5fcccabddec68c560513269c9c8e0d35fce6cd22102e0c26f6e46b8a5b043ff5` |
| `data/zipped/ibuprofen/fid/carbon.zip` | `c358d3efd78e80028d0cce3ff85beaebe8f5c9e048c19ca7f289781cd4e8dce8` |
| `data/zipped/ibuprofen/fid/proton.zip` | `940185201be78b72e7bd97c72833c4d01b8cf954794e79317461130b461a7eba` |
| `data/zipped/ibuprofen/ibuprofen.mol` | `5cdbd0d58944d44619fd547896b47b5b6839a5d9b4a798f8a9694784be9879cf` |
| `data/zipped/ibuprofen/processed/carbon.zip` | `1c5499b050d913c8a0eac5d48fc385f08d85675401e1a1c878280fa1cc0172b1` |
| `data/zipped/ibuprofen/processed/proton.zip` | `5e2266e2b6e1e734c91c119cfea4d483097987c19056d1a7c0d1fa0cf06d0658` |
| `data/zipped/rb87.zip` | `67a7dc98cb1db221d56a9ea0cb33509bab4f66a1781eff7f0bfed9beb63bc5c6` |
| `data/zipped/strychnine-1h.zip` | `30f8e57e0403efbf985f944dbb8d52f59cab58ccf56a0eeea11f701b3bb6483b` |
| `data/zipped/topspin365.zip` | `9971cb63927c3380e1f829088056725ea5be822c0ebe9fa71c91dd38dcd974d4` |
| `data/zipped/topspin450.zip` | `d57e6db20ee154ffcbabdb432f1a2c4acfd3385ac15cb91c5b357f1ea8c6e07b` |
