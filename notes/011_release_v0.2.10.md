# nmr-input 0.2.10

ZIP preflight now asks the running standard library for the physical directory
position. Valid ZIP64 archives remain readable across the supported Python 3.14
patch releases, including archives with comments or prepended data. Member-count
and directory-byte limits still apply before index allocation.

Source-kind probing also translates native ZIP format refusals into input
rejections with the original cause. Provider adapters can handle malformed
archive metadata as unusable input while unrelated failures keep their meaning.
Corrupt standard-codec payloads, including Zstandard, retain the same input-error
classification and their original decoder cause.

On CPython before 3.14.8, reading BZip2, LZMA or Zstandard ZIP members warns
that the native decoder can allocate unbounded output before byte limits can
apply. These runtimes remain supported. Python 3.14.8 fixes this limitation.

Package qualification automatically runs the existing source-access regressions
on Python 3.14.0 as well as the current package runtime. Both checks must use
identical captured source bytes before artifacts can be sealed. Release evidence
retains the minimum-runtime lock and reports its observed image.
