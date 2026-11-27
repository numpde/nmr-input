# Fixtures created in SECS

Codex (`gpt-6-astra`) wrote the fixture recipes and generation scripts in
`secs-repro`. The generated content consists of mathematical signals, small
structure records, invented annotations and test scenarios.

The generators and source commits below record how these fixtures were made.
Libraries supplied encoding, loading and processing.
The copied 4-chlorobenzylamine specimen and its derived reference are documented
separately in [elucidation-cheminfo](../elucidation-cheminfo/README.md).

## Source and licence

Imported from [secs-repro at d04f1b2](https://github.com/numpde/secs-repro/tree/d04f1b281758621e551fdba924aa7f13d98473f4).
The original [manifest](https://github.com/numpde/secs-repro/blob/d04f1b281758621e551fdba924aa7f13d98473f4/tests/fixtures/input/provenance.json)
declares `secs-repro contributors` and `AGPL-3.0-only` for these files.
The donor licence text is retained in [LICENSE](LICENSE).

Two scripts account for the files:

| Generator at the imported revision | Responsibility |
| --- | --- |
| [generate_input_fixtures.mjs](https://github.com/numpde/secs-repro/blob/d04f1b281758621e551fdba924aa7f13d98473f4/tools/generate_input_fixtures.mjs) | Signals, structures, annotations, vendor files, mixed-nucleus NMRium state and JCAMP reference vectors. |
| [generate_nmrium_fixtures.mjs](https://github.com/numpde/secs-repro/blob/d04f1b281758621e551fdba924aa7f13d98473f4/tools/generate_nmrium_fixtures.mjs) | URL-backed and stored-shift NMRium states, embedded archive and their reference vectors. |

The initial recipes and mixed-nucleus state appear in [8b93e80](https://github.com/numpde/secs-repro/commit/8b93e80b3b887ad70077944675c4e8563b064304).
Later additions introduce the [alternate signal](https://github.com/numpde/secs-repro/commit/630dfdd),
[Bruker and Varian files](https://github.com/numpde/secs-repro/commit/b437a63),
[JEOL file](https://github.com/numpde/secs-repro/commit/9647f61),
[2D matrix](https://github.com/numpde/secs-repro/commit/541f1313db7e633e68aa64c94da7bac65cdc977c),
[magnitude FID](https://github.com/numpde/secs-repro/commit/4589cc8afbaadeafe585a3442cbe423eca03e8d1),
[NMRium resource scenarios](https://github.com/numpde/secs-repro/commit/5ececb8baf01d5e1c55cc92833495d5bdf7476cd),
and [NMReDATA and SMILES records](https://github.com/numpde/secs-repro/commit/18886882897e11e8e13f1ddc0f98e9c77fb09eca).

## JCAMP spectra and peak records

The [proton spectrum](jcamp/processed-proton/proton.jdx) has 257 points with
`x[i] = 10 - 12*i/256` ppm. Its intensities are rounded samples of
`10000*exp(-((x-2.03125)/0.12)^2) + 6000*exp(-((x-7)/0.18)^2)`.
These two Gaussian peaks are the content source for several fixtures:

| Case | Relationship to the content |
| --- | --- |
| [processed-proton](jcamp/processed-proton/) | The original two-peak mathematical signal, written as JCAMP text by the SECS generator. |
| [ascending-axis](jcamp/ascending-axis/) | The same samples and axis in reverse order. |
| [processed-carbon](jcamp/processed-carbon/) | The same proton-fixture samples relabelled `13C`. |
| [alternate-proton](jcamp/alternate-proton/) | A different two-peak signal: centres 4 and 8 ppm, amplitudes 10000 and 3000, widths 0.18 and 0.12. |
| [peak-table](jcamp/peak-table/) | Authored rows at 2.03125 and 7 ppm with heights 10000 and 6000 and widths 0.12 and 0.18. |
| [linked-spectrum-and-peaks](jcamp/linked-spectrum-and-peaks/) | A LINK container combining the proton signal and peak table, with block identifiers added. |
| [encoded-fix](jcamp/encoded-fix/), [encoded-sqz](jcamp/encoded-sqz/), [encoded-dif](jcamp/encoded-dif/), [encoded-difdup](jcamp/encoded-difdup/), [encoded-pac](jcamp/encoded-pac/) | `convert-to-jcamp` encodings of the same arrays, using a Hz axis. |
| [complex-spectrum](jcamp/complex-spectrum/) | The same real signal with a zero imaginary channel, exported as NTUPLES. |

[fid](jcamp/fid/) contains 512 samples of `exp(-30*t)*exp(i*2*pi*800*t)`,
where `t = sample_index/4800` seconds.
[magnitude-fid](jcamp/magnitude-fid/) sums twelve tones evenly spaced from
-1800 to 1800 Hz with the same sampling and decay. Their phases are
`[0, 2.6, -1.8, 0.8, -2.7, 1.6, -0.5, 2.9, -1.2, 0.2, 2, -2.3]` radians.
Both use `convert-to-jcamp`; the second exercises magnitude processing.

[two-dimensional](jcamp/two-dimensional/) contains the invented 4-by-8 matrix
`z[row][column] = 10*row + column + 1`. Its axes are `column` and `2*row`.
The generator exports this matrix, removes scalar `NUC1`/`NUC2` records that
confuse the pinned loader, and appends the NTUPLES/end terminators.

## NMRium scenarios

The NMRium fixture content comes from the SECS proton and carbon fixtures above.
The generator passes those inputs to NMRiumCore and sets the following scenarios.

| Case | Input and scenario created in SECS |
| --- | --- |
| [multiple-nuclei](nmrium/multiple-nuclei/) | Proton and carbon-labelled versions of the two-peak signal, loaded together and serialized as `mixed.nmrium`. |
| [url-resource](nmrium/url-resource/) | The proton signal represented by a URL-backed state without embedded arrays. Generation substitutes an in-memory response for `https://fixture.invalid/proton.jdx`. |
| [stored-shift](nmrium/stored-shift/) | The proton signal with an enabled `+1 ppm` shift, serialized with raw data so the stored processing is applied once when loaded. |
| [embedded-resource](nmrium/embedded-resource/) | The stored-shift scenario packaged by NMRiumCore with the actual proton JCAMP resource. The SECS wrapper canonicalizes source UUIDs and ZIP timestamps using `@zip.js/zip.js`. |

NMRiumCore and its plugins supply serialization and shift processing. The two
reference vectors are produced by loading the saved state or archive, replaying
stored processing with automatic processing disabled, then normalizing it.
The archive's embedded proton file is byte-identical to
[proton.jdx](jcamp/processed-proton/proton.jdx).

## Vendor-format specimens

These are small synthetic files constructed to exercise the reference readers.

| Case | Content and construction |
| --- | --- |
| [Bruker zero-group-delay](bruker/zero-group-delay/) | 64 complex samples `exp(-n/16)*exp(2*pi*i*n/8)` for sample index `n` and imaginary unit `i`, stored as interleaved little-endian Float64 values with authored acquisition parameters. |
| [Bruker processed](bruker/processed/) | 64 little-endian int32 samples `round(10000*exp(-((n-20)/3)^2))`, with authored processing parameters. This signal is independent of the Bruker FID. |
| [Varian centered-fid](varian/centered-fid/) | The same damped-tone recipe as the Bruker FID, stored as big-endian Float32 values with one block, one trace and authored `procpar`. |
| [JEOL processed](jeol/processed/) | 64 Float64 samples `exp(-((n-20)/3)^2)` and a zero imaginary channel in a minimal JDF with synthetic parameters. |

Creation logs show Codex inspecting upstream decoders and using `nmrglue`
writers in temporary Bruker and Varian probes. The retained JavaScript generator
writes the parameter records and binary data directly. For Varian, the inspected
helpers included `create_dic` and `create_pdic_param`; the probe used `varian.write`.
The Bruker probe used `bruker.create_dic` and `bruker.write`, followed by header
and digital-filter parameter adjustments. JEOL construction followed inspection
of the decoder bundled in `@zakodium/nmrium-core-plugins` and a temporary Python
layout probe.

## Structures and NMReDATA

[structures/ethanol](structures/ethanol/) contains a three-atom ethanol MOL
connection table written in the generator and its single-record SDF wrapper.
[structures/multiple-records](structures/multiple-records/) contains the literal
SMILES records `CCO` and `CC(=O)O` for ethanol and acetic acid. These small records
were authored in SECS.

[nmredata/assigned-spectrum](nmredata/assigned-spectrum/) extends the ethanol
connection table with invented assignments at 2.03125 and 7 ppm, declared atom
counts of 3 and 2, and a relative `file:proton.jdx` resource link. Its local proton
companion is a byte-identical copy of [the SECS proton fixture](jcamp/processed-proton/proton.jdx),
kept beside the SDF so that resource link remains usable.

## Reference processing and software

JCAMP `.reference.json` files were generated in SECS using the pinned frontend's
[readSpectrum](https://github.com/numpde/fork-of-elucidation.cheminfo.org/blob/5ab78f61e9fb679f3f0b9823be5217ae250e213f/src/spectrum/readSpectrum.ts)
and [normalizeSpectrum](https://github.com/numpde/fork-of-elucidation.cheminfo.org/blob/5ab78f61e9fb679f3f0b9823be5217ae250e213f/src/spectrum/normalize.ts).
The former decodes and processes FIDs where applicable; the latter produces the
10,000-point SECS vectors. NMRium references use `readNMRiumObject` or
`readNMRiumArchive` with `autoProcessing: false` before the same normalization.
These outputs inherit their input content's origin; processing is recorded as
a separate contribution.

The following versions and package licence declarations come from the pinned
[frontend dependency lock](https://github.com/numpde/fork-of-elucidation.cheminfo.org/blob/5ab78f61e9fb679f3f0b9823be5217ae250e213f/package-lock.json).
These are software licence declarations; fixture declarations are listed above.

| Software | Version | Use | Package licence declaration |
| --- | --- | --- | --- |
| `convert-to-jcamp` | 7.0.1 | Encode supplied arrays as JCAMP. | MIT |
| `@zakodium/nmrium-core` | 0.7.44 | Load and serialize states and native archives. | CC-BY-NC-SA-4.0 |
| `@zakodium/nmrium-core-plugins` | 0.7.60 | Format loaders and processing, including stored shifts. | CC-BY-NC-SA-4.0 |
| `file-collection` | 6.6.1 | Supply files and companion paths to loaders. | MIT |
| `@zip.js/zip.js` | 2.8.31 | Read and rewrite the archive with canonical identifiers and timestamps. | BSD-3-Clause |

## File inventory

This group contains 45 files. Original source names below are relative to
`tests/fixtures/input/` in the pinned SECS revision. Each `.reference.json` derives
from the neighbouring file with that suffix removed.

<details>
<summary>File paths, original names and SHA-256 hashes</summary>

| File | Original name | SHA-256 |
| --- | --- | --- |
| [bruker/processed/dataset/pdata/1/1r](bruker/processed/dataset/pdata/1/1r) | `bruker-1r.bin` | `d0a7b1b79ae2711d25f36bc8a352eb94b4a640a5dd5975a73ec7d655f66c490e` |
| [bruker/processed/dataset/pdata/1/procs](bruker/processed/dataset/pdata/1/procs) | `bruker-procs.txt` | `1614a2a6a51e083e2aa4fbac75e9a2d6eeb68f6605ba419490518fa807760b35` |
| [bruker/zero-group-delay/dataset/acqus](bruker/zero-group-delay/dataset/acqus) | `bruker-acqus.txt` | `5f3abe39e3ce0c453c05aa7f57442d34fca4354ad5975d01c6ac0dbf88db6958` |
| [bruker/zero-group-delay/dataset/fid](bruker/zero-group-delay/dataset/fid) | `bruker-fid.bin` | `6ef876051bfb6e99347f288621cf4c632a1dc8f9a9c6898758f26a6af3798729` |
| [jcamp/alternate-proton/alternate.jdx](jcamp/alternate-proton/alternate.jdx) | `alternate.jdx` | `9fa28624cdf929375782b586bb07ba37da0474fa023ec0f36a0c3c98240bc1aa` |
| [jcamp/alternate-proton/alternate.jdx.reference.json](jcamp/alternate-proton/alternate.jdx.reference.json) | `alternate.jdx.reference.json` | `6c2519a6e5e7fdb13c0b45be8b91231e784c6133b7d48c608cf5ab9436a8b9d3` |
| [jcamp/ascending-axis/ascending.jdx](jcamp/ascending-axis/ascending.jdx) | `ascending.jdx` | `4b40fdd62bb6ee13c2b528ac18d9354659bc95c7c31c7bdc34e50f009ad252c8` |
| [jcamp/ascending-axis/ascending.jdx.reference.json](jcamp/ascending-axis/ascending.jdx.reference.json) | `ascending.jdx.reference.json` | `dd22a0cfe2671c691dbdc516756156d282b4967743a9dd2f2c225e6267660b9e` |
| [jcamp/complex-spectrum/complex.jdx](jcamp/complex-spectrum/complex.jdx) | `complex.jdx` | `6762f492495546eca3c735f45f937d904e56d7a09392cdc9df5fa7d00e6ed0db` |
| [jcamp/complex-spectrum/complex.jdx.reference.json](jcamp/complex-spectrum/complex.jdx.reference.json) | `complex.jdx.reference.json` | `f9a5fb6e22235138f7343766580c7e838db8d091054aaf005cb464a00e3901a4` |
| [jcamp/encoded-dif/encoded-dif.jdx](jcamp/encoded-dif/encoded-dif.jdx) | `encoded-dif.jdx` | `ee6961847f13f999b8474cdc676c94b70daa6851f17364ebd76784ab0f982a92` |
| [jcamp/encoded-dif/encoded-dif.jdx.reference.json](jcamp/encoded-dif/encoded-dif.jdx.reference.json) | `encoded-dif.jdx.reference.json` | `9498f5e1aac01d67791bece6c33a1bfd8b328b8dad4c8776d42082e81a03c1b5` |
| [jcamp/encoded-difdup/encoded-difdup.jdx](jcamp/encoded-difdup/encoded-difdup.jdx) | `encoded-difdup.jdx` | `d1a47ae896e443235151415401fa8e81802dd50399d338812c6f75d3c550d059` |
| [jcamp/encoded-difdup/encoded-difdup.jdx.reference.json](jcamp/encoded-difdup/encoded-difdup.jdx.reference.json) | `encoded-difdup.jdx.reference.json` | `4345a329955c10e80136c68c030fd2ac3cf510229339dae0d73b4b72c6c2e706` |
| [jcamp/encoded-fix/encoded-fix.jdx](jcamp/encoded-fix/encoded-fix.jdx) | `encoded-fix.jdx` | `d6152afc8df5710f1c6a1c01b8bc42e824c2f33522ef156d0b6c2cf123b1fefe` |
| [jcamp/encoded-fix/encoded-fix.jdx.reference.json](jcamp/encoded-fix/encoded-fix.jdx.reference.json) | `encoded-fix.jdx.reference.json` | `1fe495dfac2f2bd1f9590ab41679f3a04515a73d61372755b6f39321fba70b94` |
| [jcamp/encoded-pac/encoded-pac.jdx](jcamp/encoded-pac/encoded-pac.jdx) | `encoded-pac.jdx` | `c0a59507d9046ac2377cfd840430d6681aad20fced13644597b026a8d6ac73ec` |
| [jcamp/encoded-pac/encoded-pac.jdx.reference.json](jcamp/encoded-pac/encoded-pac.jdx.reference.json) | `encoded-pac.jdx.reference.json` | `9809877e63977a4eef9af2914a0293b4764e46fa329dce6aa8cffd08d847ae0c` |
| [jcamp/encoded-sqz/encoded-sqz.jdx](jcamp/encoded-sqz/encoded-sqz.jdx) | `encoded-sqz.jdx` | `61b9553a59595d1b0cb22f8600efd8475f1bf5454cc9394a478ccd86fc4587cd` |
| [jcamp/encoded-sqz/encoded-sqz.jdx.reference.json](jcamp/encoded-sqz/encoded-sqz.jdx.reference.json) | `encoded-sqz.jdx.reference.json` | `b0dd1f60258a6c1997cd9acf8aaad452f8ffd7b3a217d6c9888f4a275130f31e` |
| [jcamp/fid/fid.jdx](jcamp/fid/fid.jdx) | `fid.jdx` | `6cb7f4ad267371d37fc91bd4672f3d0d4b96a81475ed134cc3672059c3a433ff` |
| [jcamp/fid/fid.jdx.reference.json](jcamp/fid/fid.jdx.reference.json) | `fid.jdx.reference.json` | `5d82f7043bf00605613c5e44a3211f5c2ee665410cc024eafd80b700a5b30c17` |
| [jcamp/linked-spectrum-and-peaks/linked.jdx](jcamp/linked-spectrum-and-peaks/linked.jdx) | `linked.jdx` | `3d3d280d8721bb32d9781f56bee828169fd68d884cae43a548d049cdecf5ae02` |
| [jcamp/linked-spectrum-and-peaks/linked.jdx.reference.json](jcamp/linked-spectrum-and-peaks/linked.jdx.reference.json) | `linked.jdx.reference.json` | `05fb874842b74313811f28d4025d02852744227ba7f37c99d892aa20f60dd399` |
| [jcamp/magnitude-fid/fid-magnitude.jdx](jcamp/magnitude-fid/fid-magnitude.jdx) | `fid-magnitude.jdx` | `9a116376dade0ac20f7ce0a095d78404d946b1b349f05aa6e45b3b8ed6c9f4ad` |
| [jcamp/magnitude-fid/fid-magnitude.jdx.reference.json](jcamp/magnitude-fid/fid-magnitude.jdx.reference.json) | `fid-magnitude.jdx.reference.json` | `4eb88519a352b1a04833b05356cb389fd3b9e312382425ac90b765c56ae51e32` |
| [jcamp/peak-table/peaks.jdx](jcamp/peak-table/peaks.jdx) | `peaks.jdx` | `f3ba8b26f10836b9a53f19338a08aa498a8bb83e7f98b8ff9fe02af27bce39b3` |
| [jcamp/processed-carbon/carbon.jdx](jcamp/processed-carbon/carbon.jdx) | `carbon.jdx` | `43f20115ff2f9a7718c339ce49078973c8487932d41abbae27b9bfa36a9113dc` |
| [jcamp/processed-proton/proton.jdx](jcamp/processed-proton/proton.jdx) | `proton.jdx` | `5ca3cf4be2aef92c1dbe0b4b259a740fc36bf29930581cd23439628b8cbb4e7d` |
| [jcamp/processed-proton/proton.jdx.reference.json](jcamp/processed-proton/proton.jdx.reference.json) | `proton.jdx.reference.json` | `69e97f5712e52659eeef5694f2b7818d02b499c8ff15f2ef8139626270b4bd2d` |
| [jcamp/two-dimensional/synthetic-2d.jdx](jcamp/two-dimensional/synthetic-2d.jdx) | `synthetic-2d.jdx` | `5e36484e753255065345919afd87cc956599ef37f7972be1ca70fc663279c8e5` |
| [jeol/processed/synthetic.jdf](jeol/processed/synthetic.jdf) | `synthetic.jdf` | `c6efc1ff2f45ade085011db7b8fd0f162e8608366d93a686129f678ac01e3e75` |
| [nmredata/assigned-spectrum/annotations.sdf](nmredata/assigned-spectrum/annotations.sdf) | `annotations.sdf` | `07dcbe58b0cf80fc822e3328fdcd88f8da881f1088dce26666246a4bcbebd1b9` |
| [nmredata/assigned-spectrum/proton.jdx](nmredata/assigned-spectrum/proton.jdx) | `proton.jdx` | `5ca3cf4be2aef92c1dbe0b4b259a740fc36bf29930581cd23439628b8cbb4e7d` |
| [nmrium/embedded-resource/resource-embedded.nmrium.zip](nmrium/embedded-resource/resource-embedded.nmrium.zip) | `resource-embedded.nmrium.zip` | `a70d10cb6507d24a5aea32b42285b9aab09904f3287e108ecd0270369e69982e` |
| [nmrium/embedded-resource/resource-embedded.nmrium.zip.reference.json](nmrium/embedded-resource/resource-embedded.nmrium.zip.reference.json) | `resource-embedded.nmrium.zip.reference.json` | `c73e9d83e5ba04e6f474c065b0cc8175342bb972872b117595955765e34765bd` |
| [nmrium/multiple-nuclei/mixed.nmrium](nmrium/multiple-nuclei/mixed.nmrium) | `mixed.nmrium` | `01304ee308bc98bee7c45d70a8b7e04240f22def480bba3ce772f55a7ebc7fef` |
| [nmrium/stored-shift/stored-shift.nmrium](nmrium/stored-shift/stored-shift.nmrium) | `stored-shift.nmrium` | `a6092f828124ba2c606144fe27e22245ba6056bbb8846bdbb0244fa6d8722f3f` |
| [nmrium/stored-shift/stored-shift.nmrium.reference.json](nmrium/stored-shift/stored-shift.nmrium.reference.json) | `stored-shift.nmrium.reference.json` | `feeef083caf86e9b41e98710dfbc00b6b6be20e2ae50fd4e6672289af32d5443` |
| [nmrium/url-resource/resource-wrapper.nmrium](nmrium/url-resource/resource-wrapper.nmrium) | `resource-wrapper.nmrium` | `c0c6a6c4356ddff08d4fb3b56ee0937dca838fef9096507b3613a2fd5e335376` |
| [structures/ethanol/ethanol.mol](structures/ethanol/ethanol.mol) | `ethanol.mol` | `8cda2db06b542750f1a616c6f23374ab9725b26ed40aec5637a05797308c1a50` |
| [structures/ethanol/ethanol.sdf](structures/ethanol/ethanol.sdf) | `ethanol.sdf` | `04aece165659045ee39f427af47b03a7273f3b69ee0ab961963911a24422e7a7` |
| [structures/multiple-records/structures.smi](structures/multiple-records/structures.smi) | `structures.smi` | `92fbb2fd3961101bc1e6bdfaa59d8dd971c66bccef3c626a398331724b8519a5` |
| [varian/centered-fid/dataset/fid](varian/centered-fid/dataset/fid) | `varian-fid.bin` | `4b78b4939f9a000a341206a3bf4c47ff75ae4173f4555f15deb06f22dd3fe934` |
| [varian/centered-fid/dataset/procpar](varian/centered-fid/dataset/procpar) | `varian-procpar.txt` | `74fff432ed253f9f880ffc9bbc2f5de8cc0997f9038c64f24eb12f8bac800d2e` |

</details>

<details>
<summary>Embedded NMRium archive members</summary>

Member paths are relative to [resource-embedded.nmrium.zip](nmrium/embedded-resource/resource-embedded.nmrium.zip).
The embedded JCAMP comes unchanged from [proton.jdx](jcamp/processed-proton/proton.jdx).
The other members were generated by NMRiumCore from the
[stored-shift state](nmrium/stored-shift/stored-shift.nmrium); the wrapper canonicalized
source identifiers and ZIP timestamps. The donor declares the same
`secs-repro contributors` attribution and `AGPL-3.0-only` licence for all seven members.

| Member | Content source | SHA-256 |
| --- | --- | --- |
| `.mimetype` | Generated archive metadata/state | `d14fba981974fd56e4011f25fdd4cdd0f4ba3e3872e6701ee6f82e94e17f63a0` |
| `data/authored-proton/proton.jdx` | Unchanged SECS proton JCAMP | `5ca3cf4be2aef92c1dbe0b4b259a740fc36bf29930581cd23439628b8cbb4e7d` |
| `META-INF/NMRIUM_ARCHIVE` | Generated archive metadata/state | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `META-INF/VERSION` | Generated archive metadata/state | `6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b` |
| `state.json` | Generated archive metadata/state | `4bf6567b9373b6360be5b60d78d22d7ab5493f0f372b29c2414a56d3f67a7ed7` |
| `index.txt` | Generated archive metadata/state | `eed19d9758e62859437af29e64d21ab0210314f33502ab8b41f65cae5a9e930a` |
| `index.json` | Generated archive metadata/state | `94bee6e1759283074184045d93d87328a3a96c745834fd6dc9655f12855b9f90` |

</details>

<details>
<summary>Generator and reference identities</summary>

Generator hashes are for the scripts at the imported SECS revision. The
reference lock identifies the pinned frontend inputs; the reference build
identifies the reference producer used for these vectors.

| Identity | SHA-256 |
| --- | --- |
| `tools/generate_input_fixtures.mjs` | `ef20777c309330b88d2dc805b4353078588ea523a2b95e88555a0f5d8824b71f` |
| `tools/generate_nmrium_fixtures.mjs` | `ac1205c6a338a60cd9ed58d86244a010ac85173769a4631a460648e48eb0b888` |
| Reference lock | `085b45042918fa94cd8ecba26688f5113e3f2f16a8338d5b2cf5be2867286b28` |
| Reference build | `883f3bb634d7e52cd0bfa8d853d08d103339eda022d0a26f9c06428e6c654999` |

</details>
