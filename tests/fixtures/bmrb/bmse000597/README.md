# BMRB bmse000597: vanillin

Experimental data from the Madison Metabolomics Consortium, deposited by
Francisca Jofre, Mark E. Anderson and John L. Markley. Entry DOI:
[10.13018/BMSE000597](https://doi.org/10.13018/BMSE000597).

Downloaded on 2026-11-30 from the
[BMRB entry directory](https://bmrb.io/ftp/pub/bmrb/metabolomics/entry_directories/bmse000597/).

## Contents and provenance

`bmse000597-bruker.zip` contains every file in the upstream `nmr/set01/1H/`
and `nmr/set01/13C/` experiment folders, recursively, preserving their relative
paths and scientific data. It includes raw FIDs, acquisition parameters, auxiliary
files and complete processed `pdata/1/` folders. There are 40 files, totalling
2,883,804 bytes before compression. Other experiments in the entry are omitted.
The ZIP container was assembled locally; it is not an upstream ZIP download.

`bmse000597.str` and `bmse000597.mol` are unchanged upstream files containing
the entry metadata and assigned shifts, and the reference structure respectively.
These fixtures support inspection of a complete Bruker upload and decoding of
the stored proton (65,536 points) and carbon (131,072 points) spectra.

The entry describes vanillin (C8H8O3), a saturated solution in DMSO-d6 with
0.01% TMS, measured at 298 K on a Bruker DMX 500 MHz instrument. There is an
upstream metadata inconsistency: the acquisition `SOLVENT` fields say `D2O`
for 1H and `Aceton` for 13C. Both records are preserved unchanged. The fixture
does not resolve the actual solvent or establish independent agreement between
the assigned shifts and dense spectra. Raw FIDs are retained; the test exercises
the stored processed spectra rather than raw-data processing.

Local privacy edits replace machine paths, account and host identifiers,
Bruker OWNER fields, and audit WHO/WHERE fields with neutral placeholders.
All members remain present. Binary spectra and FIDs, scientific parameter
values and numerical peak tables are unchanged. The NMR-STAR and MOL
companions are unchanged upstream files.
The locally assembled ZIP before privacy edits had SHA-256
`24095b0a054cba08b745c352b0de5b4aeee6d4b74ff633a8b6b960f6596dfbf6`.

## Licence

BMRB's [distribution policy](https://bmrb.io/bmrb/) adopts the wwPDB data
usage policy. The [wwPDB usage policy](https://www.wwpdb.org/about/usage-policies)
dedicates archive data under
[CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).
The source authors and entry identifier are retained above for attribution.

## SHA-256

| File | SHA-256 |
| --- | --- |
| `bmse000597-bruker.zip` | `48026edb2267d9223d737400535dc1899b2f9ad9dafeacd43029a19778da0563` |
| `bmse000597.str` | `6d2a8e802b8f0ee5cfa24a52de74b23018a08817b8cd0eedbf483de0c7fc542d` |
| `bmse000597.mol` | `1771b8b937a577ca3f0c150d4460610de008550aa48cdf90afce30775883ffc7` |
