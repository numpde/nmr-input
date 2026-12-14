# nmr-input 0.2.15

Dense NMRium decoding now passes its already selected spectrum to the stored
shift reader. It no longer parses the complete state a second time to recover
that same spectrum. Resource-backed spectra keep one guarded state lookup.

Processing, error classification and causes, scientific values, dependencies,
source budgets and the Python compatibility range are unchanged.
