# BMRB bmse000343: vanillin

Experimental data from the Madison Metabolomics Consortium, deposited by
Qiu Cui, Ian Lewis, Francisca Jofre, Mark E. Anderson and John L. Markley.
Entry DOI: [10.13018/BMSE000343](https://doi.org/10.13018/BMSE000343).

Downloaded on 2026-11-30 from the
[BMRB entry directory](https://bmrb.io/ftp/pub/bmrb/metabolomics/entry_directories/bmse000343/).

## Contents and provenance

`bmse000343-bruker.zip` contains every file in the upstream `nmr/set01/1H/`
and `nmr/set01/13C/` experiment folders, recursively, preserving their relative
paths and scientific data. It includes raw FIDs, acquisition parameters, auxiliary
files and complete processed `pdata/1/` folders, including the original
`peak.txt` and `expnmr_00343_*.list` peak exports. There are 44 files, totalling
2,879,687 bytes before compression. Other experiments in the entry are omitted.
The ZIP container was assembled locally; it is not an upstream ZIP download.

`bmse000343.str` and `bmse000343.mol` are unchanged upstream files containing
the annotations and metadata, and the reference structure respectively. The
entry describes a saturated vanillin solution in D2O with 50 mM sodium phosphate,
500 uM sodium azide and 500 uM DSS, at pH 7.4 and 298 K, measured on a Bruker
DMX 500 MHz instrument. The acquisition `SOLVENT` fields say `D2O` for 1H and
`Aceton` for 13C; the latter conflicts with the entry metadata.

## Annotations and consistency check

The NMR-STAR file includes atom assignments for eight carbon atoms and seven
non-exchangeable hydrogen atoms, grouped into eight carbon and five proton
signals. The proton integrals are 1:1:1:1:3 and coupling labels are
`s`, `dd`, `d`, `dd`, `s` in descending chemical-shift order. There are also
ten individual proton transition positions and heights. No OH shift is assigned.

The upstream chemical-shift values disagree. These are preserved, with no
correction applied:

| Signal | Assigned-shift table (ppm) | Spectral peak list (ppm) | Bruker peak export (ppm) |
| --- | ---: | ---: | ---: |
| Aldehyde 1H, H18 | 9.461 | 9.341 | 9.4659 |
| Methoxy 1H, H12/H13/H14 | 3.826 | 3.706 | 3.8312 |
| Aldehyde 13C, C5 | 193.578 | 193.096 | 196.3585 |
| Methoxy 13C, C1 | 55.449 | 54.967 | 58.2295 |

For every assigned atom, the assigned-shift table is above the spectral peak
list by exactly 0.120 ppm (1H) or 0.482 ppm (13C). Comparing the ten dominant
stored proton maxima to the ten NMR-STAR transitions gives differences of
+0.1243 to +0.1259 ppm. The eight dominant stored carbon maxima are +3.2496
to +3.2567 ppm above their NMR-STAR transitions. The original Bruker peak
exports agree with those stored maxima within two sampling intervals.

The tests decode 65,536 proton and 131,072 carbon points and check the stored
maxima against the Bruker peak exports. Raw FIDs are retained but are not
processed by these tests. Successful decoding and agreement with the vendor
peak export do not reconcile the NMR-STAR references or validate the atom
assignments. Use this as a source-preserving input fixture; the unresolved
referencing prevents using it directly as manuscript ground truth.

Local privacy edits replace machine paths, account and host identifiers,
Bruker OWNER fields, and audit WHO/WHERE fields with neutral placeholders.
All members remain present. Binary spectra and FIDs, scientific parameter
values and numerical peak tables are unchanged. The NMR-STAR and MOL
companions are unchanged upstream files.
The locally assembled ZIP before privacy edits had SHA-256
`63074b4da8a881651f7e9ef127a41353700761eac436d2be5e9d837bf99b1723`.

## Licence

BMRB's [distribution policy](https://bmrb.io/bmrb/) adopts the wwPDB data
usage policy. The [wwPDB usage policy](https://www.wwpdb.org/about/usage-policies)
dedicates archive data under
[CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).
The source authors and entry identifier are retained above for attribution.

## SHA-256

| File | SHA-256 |
| --- | --- |
| `bmse000343-bruker.zip` | `e89f8f0fa400f1f427e43907fc4af5f03337383183c8b5635c2bbb6826801be4` |
| `bmse000343.str` | `9f6388b4a2acb813a93f5361168f607d33c51835feea03662405a24a7b66351a` |
| `bmse000343.mol` | `1771b8b937a577ca3f0c150d4460610de008550aa48cdf90afce30775883ffc7` |
