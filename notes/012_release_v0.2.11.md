# nmr-input 0.2.11

Each source-access instance now captures the supplied upload mapping before
validating it. Replacement, deletion or addition in the caller dictionary cannot
change bytes within that instance. Immutable byte payloads are shared. Construct
a new access instance to inspect updated uploads.

Publication can verify an already-public release and repair its local package
listing without repeating remote writes. Source tag, release metadata and exact
downloaded assets must match the reviewed candidate before atomic replacement.
A failed local update reports the original-artifact retry command. Drafts and
changed public artifacts still require inspection. Publication uses host tools
and needs no Docker context. Qualification remains container based.
