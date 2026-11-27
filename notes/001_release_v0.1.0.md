# nmr-input 0.1.0

First standalone release of the scientific input package extracted from SECS.
SECS and MolDeTr consume the same package while retaining their model-specific
preparation.

The package discovers scientific representations in acquired immutable bytes,
binds exact selections to those bytes and decodes supported JCAMP-DX, Bruker,
Varian, JEOL and NMRium inputs. Structure and NMReDATA records retain their
relationships to spectra. FID processing is explicit; metadata, source identity
and processing facts remain available to the consumer.

Install `nmr-input[scientific]` for decoding. The base `nmr-input` installation
provides source references, errors and interpreter contracts without installing
the scientific libraries.

The release supplies a wheel, source archive, exact wheel metadata, a simple
package listing, source revision and qualification records. Both artifacts are
qualified in the pinned Python 3.12 and 3.13 environments. Consumers acquire the
versioned wheel with Wheelhouse, verify its checksum, then install it offline.

The 107 scientific tests pass against the installed wheel and rebuilt source
archive in both environments. Lightweight contract imports are checked
separately. SECS's numerical comparisons and real mock-index workflow pass;
MolDeTr's preparation tests preserve the existing experimental S10 input and
normalized output. Fixture authorship and licences remain documented per source
under `tests/fixtures/`.
