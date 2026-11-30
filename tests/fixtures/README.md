# Scientific input fixtures

Fixtures are grouped by the origin of their content. Each source README explains
who created the content, what was copied or derived, and how the files were made.

| Source | Content |
| --- | --- |
| [secs-repro](secs-repro/README.md) | Synthetic spectra, structures, annotations and test scenarios generated in SECS using Codex-authored scripts; their encodings, containers and reference vectors. |
| [elucidation-cheminfo](elucidation-cheminfo/README.md) | The upstream synthetic 4-chlorobenzylamine specimen and its SECS reference vector, plus an experimental ethylvinylether spectrum. |
| [cheminfo-bruker-data-test](cheminfo-bruker-data-test/README.md) | 11 upstream Bruker test-data files exercised by the tests, including experimental acquisitions, processed spectra and a structure. |
| BMRB: [bmse000343](bmrb/bmse000343/README.md), [bmse000597](bmrb/bmse000597/README.md) | Complete experimental vanillin 1H and 13C Bruker folders in ZIPs, with annotated peaks, metadata, reference structures and documented inconsistencies. |
| [van-bramer-bastin](van-bramer-bastin/README.md) | Experimental vanillin proton, carbon and DEPT spectra with raw arrays, retained as a Mnova JSON re-export under CC BY 4.0; no atom assignments. |

The corpus contains both synthetic and experimental specimens.
The reference vectors are SECS preparation outputs.

Provenance lives in the source READMEs. Original file bytes are preserved,
including the native NMRium archive and the NMReDATA companion resource.
