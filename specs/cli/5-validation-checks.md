# 5. Checks that read the rules as data (VAL-5)

## Purpose

`src/sparqlrules/validate.py` holds the checks `sparqlrules check` runs on the rules as RDF,
before and apart from the compiler: the rules' `owl:imports` closure resolves to local files,
every `srul:`/`spat:`/`gist:` term they use is declared, the rules' default graph conforms to
the two shape files, and no rule has an empty derived interface. CLI-2 decides how the results are
reported; this file specifies what each function computes. The same functions serve
`sparqlrules.testing` (APP-3.17) and the conformance suite's shape check (CLI-1.24).

## Requirements

- **VAL-5.1** [since v0.1.0] `CHECKED` maps prefix to namespace, in this order:
  `srul` -> `https://w3id.org/sparqlrules/ns/`,
  `spat` -> `https://w3id.org/sparqlpatterns/ns/`,
  `gist` -> `https://w3id.org/semanticarts/ns/ontology/gist/`.
- **VAL-5.2** [since v0.1.0] `load_rules(paths)` parses every file as TriG into one rdflib
  `Dataset`, in order. Parse errors propagate unchanged (rdflib's exception, no wrapping).

### Imports closure

- **VAL-5.3** [since v0.1.0] `closure(paths, vocab)` loads the rules (VAL-5.2) and reads their
  default graph. The *rules' ontology* is one subject typed `owl:Ontology` in that graph (rdflib's
  `value()`: arbitrary when there are several).
- **VAL-5.4** [since v0.1.0] When there is no such subject, or it has no `owl:imports`, the result
  is `None`: the rules import nothing.
- **VAL-5.5** [since v0.1.0] Otherwise a breadth-first walk: start with
  `(rules' ontology, first rule file, default graph)`; for each entry, record it, then for every
  `owl:imports` object in its graph (any subject, so in the rules' case the imports of every rule
  file) not already recorded or queued, resolve it (LOC-4.10) and parse the file as **Turtle**. An
  import that resolves to nothing or to a missing file raises
  `FileNotFoundError("owl:imports <iri> does not resolve to a local file")`, unless the optional
  argument `missing` is a list: then `(imported IRI, importing ontology IRI)` is appended to it and
  the walk goes on without that import [changed vNEXT: no `missing`, CLI-2.23]. The result is
  `{ontology IRI: (file path, graph)}` in load order, the rules' ontology first.
- **VAL-5.6** [since v0.1.0] `vocabulary(paths, vocab, missing=None)` returns `(graph, closure)`,
  passing `missing` to `closure` [changed vNEXT]. With no
  imports: the union of `vocab.definitions` (srul definitions, spat definitions, gist core;
  LOC-4.4), and `None`. With imports: the union of every graph in the closure except those loaded
  from the rule files themselves (compared by resolved path) -- the standard definitions are
  **not** added, so the rules must import whatever they use.

### Terms

- **VAL-5.7** [since v0.1.0] `used_terms(ds)`: every IRI in any quad of any graph, in subject,
  predicate or object position, whose text starts with one of the `CHECKED` namespaces; a typed
  literal contributes its datatype IRI (so `"?x"^^spat:var` uses `spat:var`). For an
  `owl:imports` triple only the subject and predicate are considered (an imported ontology's IRI
  is not a term).
- **VAL-5.8** [since v0.1.0] A term is *declared* when the vocabulary graph has at least one
  `rdf:type` triple with it as subject.
- **VAL-5.9** [since v0.1.0] `undeclared(terms, vocabulary)` returns the undeclared terms, sorted.

### SHACL

- **VAL-5.10** [since v0.1.0] `shapes_graph(vocab)` is the union of `vocab.shapes` (SparqlPatterns'
  `SparqlPatternsShapes.ttl`, then SparqlRules' `SparqlRulesShapes.ttl`).
- **VAL-5.11** [since v0.1.0] `shacl(data, shapes, vocabulary)` runs `pyshacl.validate` on
  `data + vocabulary` (a new graph), with `shacl_graph=shapes`, `inference="none"`,
  `allow_warnings=True` (results of severity Warning or Info do not break conformance), with all
  Python warnings suppressed. It returns `(conforms, text report)`. The check (CLI-2.11) passes
  only the rules' **default graph** as data: triples inside the pattern graphs are not validated.

### Empty interface

- **VAL-5.12** [since v0.1.0] `empty_interface(ds, vocab)` reads
  `<SparqlRules>/queries/empty_interface.rq`, copies every quad of the rules into a `Dataset` with
  `default_union=True`, runs the query, and returns the first column of every row as strings,
  sorted (with duplicates if the query returns any).

## Specifications

### Functions

| Function | Input | Output |
|---|---|---|
| `load_rules(paths)` | TriG files | `rdflib.Dataset` |
| `closure(paths, vocab)` | rule files, `Vocab` | `None` or `{IRI: (Path, Graph)}` |
| `vocabulary(paths, vocab)` | rule files, `Vocab` | `(Graph, closure or None)` |
| `used_terms(ds)` | `Dataset` | `set[URIRef]` |
| `undeclared(terms, vocabulary)` | terms, `Graph` | sorted `list[URIRef]` |
| `shapes_graph(vocab)` | `Vocab` | `Graph` |
| `shacl(data, shapes, vocabulary)` | three `Graph`s | `(bool, str)` |
| `empty_interface(ds, vocab)` | `Dataset`, `Vocab` | sorted `list[str]` of rule IRIs |

## Errors and warnings

| Message | Level | When |
|---|---|---|
| `FileNotFoundError: owl:imports <iri> does not resolve to a local file` | exception, to a caller that passes no `missing` (`sparqlrules.testing`) [changed vNEXT: `sparqlrules check` passes `missing` and reports the import, CLI-2.23] | VAL-5.5 |
| rdflib parse exception | uncaught | a rule file is not TriG (VAL-5.2; `sparqlrules check` reports it first, CLI-2.22 [changed vNEXT]) or an imported file is not Turtle (VAL-5.5) |
| pySHACL warnings | suppressed | always |

## Usage

```python
from sparqlrules import validate
from sparqlrules.rulebase import default_graph
vocabulary, found = validate.vocabulary(rule_paths, vocab)
ds = validate.load_rules(rule_paths)
missing = validate.undeclared(validate.used_terms(ds), vocabulary)
conforms, report = validate.shacl(default_graph(ds), validate.shapes_graph(vocab), vocabulary)
flagged = validate.empty_interface(ds, vocab)
```

## Implementation map

| What | Where |
|---|---|
| `CHECKED` | `src/sparqlrules/validate.py` line 16 |
| `load_rules` | `validate.py` lines 19-23 |
| `closure` | `validate.py` lines 26-53 |
| `vocabulary` | `validate.py` lines 56-69 |
| `used_terms` | `validate.py` lines 72-81 |
| `undeclared` | `validate.py` lines 84-86 |
| `shapes_graph` | `validate.py` lines 89-93 |
| `shacl` | `validate.py` lines 96-104 |
| `empty_interface` | `validate.py` lines 107-113; `queries/empty_interface.rq` |

## Testing

`validate.py` is reached only through the conformance suite: `conformance.check_shapes` calls
`validate.shapes_graph` and `validate.shacl`, but that runs in `conformance.main`
(`sparqlrules conformance`), not in `tests/test_conformance.py`, which calls `run_case` only.
`validation/verify.py` checks the shapes with its own code, not with this module.

`tests/test_check.py` covers VAL-5.5 and VAL-5.6 with an unresolved import. **No test** for the
rest of VAL-5.1 to VAL-5.12.

## Suspected bugs

1. **Fixed in vNEXT (CLI-2.23):** `sparqlrules check` now passes `missing`. **An unresolvable import raises `FileNotFoundError`, not a check failure** (VAL-5.5;
   `validate.py:44`). See CLI-2 bug 1: `sparqlrules check` crashes instead of printing a FAIL line
   in its `imports` stage.
2. **With several `owl:Ontology` subjects in the rule files, the "rules' ontology" is arbitrary**
   (VAL-5.3; `validate.py:32`). Scenario: two rule files each declare an ontology and only the
   second has `owl:imports`; if `value()` picks the first, the result is `None` and the rules are
   checked against the standard definitions instead of their imports -- which file wins depends on
   rdflib's iteration order. (When either has imports, all imports are followed anyway, since the
   walk reads imports of any subject.)
3. **Imports are always parsed as Turtle, and only `*.ttl` files are indexed** (VAL-5.5, LOC-4.6).
   Scenario: a domain ontology kept as `ontologies/pharma.owl` (RDF/XML) or `.trig` is not found
   (`does not resolve to a local file`), and one listed under a `.ttl` name but written in RDF/XML
   fails to parse.
4. **SHACL sees only the default graph** (VAL-5.11; `check.py:173`). A shape constraining the
   contents of a pattern graph (`spat:var` literals, declared variables used inside L/R) can never
   fire from `sparqlrules check`. Possibly intended (patterns are data), but not stated.
