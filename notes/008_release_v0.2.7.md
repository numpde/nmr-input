# nmr-input 0.2.7

Source resource defaults now live together in packaged `nmr_input/defaults.toml`.
`SnapshotAccess` and `SourceAccess` accept explicit overrides for member bytes,
scope bytes, member count, listing bytes and raw ZIP directory bytes. Callers can
forward captured deployment settings or database values through the same
interface. Existing member and scope keywords remain supported.

ZIP admission counts actual central-directory records before allocating the
semantic index, including when an end record understates the count. A separate
directory-byte budget bounds names, extra fields and comments before decoding.
The default is 4 MiB. Python 3.14 remains the supported interpreter range and its
end-record reader owns ZIP64 and prepended-data interpretation.

Member listings enforce their UTF-8 JSON budget as entries are admitted without
constructing a second complete metadata list. Exact known-member reads remain
independent of the listing budget and still require bounded archive admission.
Callers retain any separate limit for the full encoded response they send.

Varian discovery reuses the existing parameter parser. Dense NMRium discovery
reuses validated lengths. The unused display truncation helper was removed and
the vendor readers were formatted with Ruffer. Scientific processing and source
identity contracts remain unchanged.

Package qualification invokes its declared backend from a normal source helper
and checks installed lightweight APIs directly in the separate contract
environment. Scientific corpus qualification does not qualify consumer model
execution or deploy providers.
