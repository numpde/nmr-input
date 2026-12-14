# nmr-input 0.2.12

Scoped whole-upload reads now use the raw snapshot size, matching direct reads.
Empty ZIP containers can be read as raw uploads, and a known oversized upload is
rejected against the remaining scope budget before reading.

Raw ZIP reads no longer apply member inventory limits to the container bytes.
Creating a discovery scope still admits its inventory under the existing
inspection limits. Exact-member reads retain their indexed selection and decoded
byte limits.
