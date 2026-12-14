# nmr-input 0.2.14

Selected dense decoding now rejects nonfinite chemical shifts or intensities at
the shared result boundary. This includes overflow during calibration or stored
shift replay and nonfinite samples from binary sources. The input diagnostic
reports counts without disclosing values in public rendering.

Sampling-interval arithmetic underflow now retains its native cause as a
`SpectrumReadError`. JCAMP discovery attributes that refusal to its source and
continues with healthy siblings. Selected Bruker FID decoding uses the same
shared arithmetic owner.

Finite scientific values, processing choices, source budgets, dependencies and
the Python compatibility range are unchanged. Lower-level direct reader APIs
retain their existing contracts.
