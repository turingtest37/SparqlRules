# Validation Directory

- [`verify.py`](verify.py): checks the `srul:` vocabulary, its SHACL shapes and every example.
  Run `python3 validation/verify.py` (needs rdflib and pyshacl, and a SparqlPatterns checkout
  beside this repo for the `spat:` shapes).
- [`conformance/`](conformance/README.md): what each `srul:` term means, as runnable cases. The
  compiler runs them with `sparqlrules conformance` or `python -m pytest`.
