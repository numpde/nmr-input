# Van Bramer–Bastin educational spectra

`vanillin.zip` contains experimental vanillin spectra from Scott E. Van Bramer
and Loyd D. Bastin's educational collection:

- [Mnova Spectroscopy Database by Compound, version 1](https://doi.org/10.6084/m9.figshare.23739492.v1), published 2023-07-26.
- [Spectroscopy Data for Undergraduate Teaching](https://doi.org/10.1021/acs.jchemed.3c00046), *Journal of Chemical Education* 100 (2023), 3897–3902.

## Provenance and licence

The upstream collection distributes Mnova workbooks, including `vanillin.mnova`,
in `Spectroscopy Database Spectra by Compound 2023_01_16.zip`
([Figshare file 41676981](https://ndownloader.figshare.com/files/41676981),
MD5 `cfbb6d4bd1dea31e55d7801a782e8b44`).

The retained fixture is a privacy-edited local re-export to Mnova JSON.
The export command and Mnova version are not recorded with this copy.
The JSON declares Mestrelab's `2023-07/01/nmr/dataset` schema.

Embedded `Data File Name` values retain only the experiment basenames;
personal directories and machine paths have been removed. ZIP timestamps
are fixed to 1980-01-01. Member names, spectra, raw arrays and all other
JSON values are unchanged. The source re-export before these privacy edits
had SHA-256 `fe2614df7c4a85919db5c09fb90bb741f6b30fb465395e49ec15b9064b1a886b`.

The [Figshare dataset record](https://api.figshare.com/v2/articles/23739492)
licenses the data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Credit Scott E. Van Bramer and Loyd D. Bastin, cite the dataset, retain the
licence link, and identify the conversion from Mnova workbook to JSON and the privacy edits when
redistributing this derivative.

## Retained spectra

Each JSON member contains one stored spectrum and complex raw-data arrays.
Experiment identities below come from the embedded source filenames; the
JSON nucleus fields themselves are `Unknown`.

| Experiment | ZIP member | Stored points | Frequency (MHz) | Raw complex points |
| --- | --- | ---: | ---: | ---: |
| Proton | `{09e0f3da-f0f3-4f20-8ead-d0e8bc8f1968}.json` | 16,384 | 300.149506 | 8,192 |
| Carbon | `{a9589947-b10d-4bf7-9c6b-1787030ba5dd}.json` | 65,536 | 75.480980 | 32,768 |
| DEPT 45 | `{a74a4917-153a-4d70-80a3-0dcf2a559774}.json` | 32,768 | 75.480980 | 16,384 |
| DEPT 90 | `{bdde7df0-7b6f-4482-9047-ece7436f2f56}.json` | 32,768 | 75.480980 | 16,384 |
| DEPT 135 | `{b36ca9db-3ecc-4b71-8e5b-e0102951fee0}.json` | 32,768 | 75.480980 | 16,384 |

The ZIP does not contain the original workbook's other experiments or formats.
The upstream compound listing marks additional spectra as available, but those
are not present in this re-export.

## Limits and verification

The JSON export contains no atom assignments, annotated peak lists or
multiplet annotations. Its solvent fields are blank. Do not infer the solvent
or treat this export as an assigned reference. The upstream compound listing
also has a formula typo for vanillin (`C8H8O2`); vanillin is `C8H8O3`.

`nmr-input` does not currently implement a reader for this Mnova JSON format.
This is a retained scientific source fixture, not evidence of package decoding
support. No parser support or metadata corrections are introduced by this import.

The import verifies ZIP CRCs, the five expected member names, stored and raw
array lengths, finite numerical values and preservation of all scientific data
after the documented privacy edits.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `vanillin.zip` | 2,086,953 | `b8984f89d8fcd0db9834dbecc5ba6cbe53ac647a7bb64e71461468d9cb6c850b` |
