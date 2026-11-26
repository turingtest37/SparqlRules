# RUN-2 Applying one rule: SELECT and apply, or update in the store

## Purpose

How the runner applies one pattern rule (`rulebase.Rule`) once: whether it runs as the rule's
compiled SPARQL update inside the store or as a `SELECT` whose solutions the runner turns into
quads to delete and insert; how a `srul:forEach` item reaches the query; how templates are
instantiated; and what count the application returns. The run loop around it is RUN-1;
Construct clearing, the run-time guard and archiving are RUN-3; backends are BE-1…BE-3.

## Requirements

### Choosing the path

- **RUN-2.1** [since v0.1.0] [changed vNEXT: while a history records, never in the store, RUN-4.11] A rule application runs **in the store** (as `rb.compile(...)`, an
  `INSERT … WHERE` or `DELETE … INSERT … WHERE`, sent with `backend.update`) exactly when all of
  these hold: the backend's `updates_in_store` is true; the rule is not a rewrite, or its count
  is not needed (`exact` false, RUN-2.2); the rule has no `typed_outputs` (a computed variable
  with `spat:requiresDatatype`); and `rb.guarded(r)` is false (RUN-3.4). Otherwise it runs as a
  **SELECT** (`rb.select(...)`) and the runner applies the solutions itself (RUN-2.5).
  `updates_in_store` is false for oxigraph (unless constructed with `updates_in_store=True`) and
  rdflib, true for fuseki (BE-1.2).
- **RUN-2.2** [since v0.1.0] [changed vNEXT: `exact` is also true while a history records, RUN-4.12] `exact` (the count is needed) is true when any of: the backend does
  not run updates in the store; the rule's strategy is not `srul:Once`; the set's strategy is not
  `srul:Once`; a `log` was given; `count=True`. The report shows the count when `exact`, else
  `None` — also when the rule actually ran as a SELECT (e.g. a typed-output rule on fuseki without
  a log), whose count is then exact but still reported as `None`.

### How an item reaches the query

- **RUN-2.3** [since v0.1.0] `inline` (the item is written into the query text as a `VALUES` row)
  is true when an item is present (non-empty dict) and any of: the rule has aggregations; the
  application runs in the store; the backend's `takes_bindings` is false (fuseki). When inline,
  the item is passed to `compile`/`select`, which writes
  `VALUES (<item vars the rule mentions, in rb.item_vars order>) { (<term.n3()> …) }` first in the
  WHERE, and no bindings are passed. Otherwise the bindings passed to `backend.select` are the
  item's entries restricted to variables the rule mentions (`rb.rule_vars(r)`), and the text is
  compiled with no item.
- **RUN-2.4** [since v0.1.0] `assume` (variables the compiler treats as already bound when
  planning) is: empty when inline or in a plain pass (`for_each=False`); otherwise every item
  variable (`rb.item_vars`) when the rule base has a `srul:forEach`; otherwise empty. A SELECT
  projects, besides its template variables, `assume ∩ rule_vars(r)` and every typed output, sorted;
  with nothing to project it selects `(1 AS ?__one)`.

### The SELECT path

- **RUN-2.5** [since v0.1.0] The runner calls
  `backend.select(query, names, bindings, key=None if inline else (r.iri, "select"))` and gets a
  list of rows `{"?var": term}` (an unbound variable is absent). If the rule is guarded, the rows
  are checked first (RUN-3.4). Templates: for a rewrite, `rb.rewrite_templates(r)` gives the
  delete groups (L∖I) and insert groups (R∖I), each a list of `(scope, triples)` where I (the
  interface) is the set of `(scope, triple)` pairs written identically in L and R; for any other
  mode there is no delete group and the insert groups are R's groups, `rb.construct_groups(r)`
  (EMIT-2.16) [changed vNEXT: was one group, `(r.construct.scope, r.construct.triples)`].
- **RUN-2.6** [since v0.1.0] For each row, the solution is `{**bindings, **row}` (row values win).
  Every typed output that is bound must satisfy `rb.has_datatype` (a literal whose datatype, or
  `rdf:langString`/`xsd:string` for untyped ones, is among the accepted datatypes of the required
  one; `rdfs:Literal` accepts any literal; a non-literal fails) or RUN-2-E1 is raised — before
  anything of this application is written. Then each group's scope is instantiated (a variable →
  its value, else the constant; `None` scope = default graph); a variable scope with no value
  skips the whole group for that row. Each template triple is instantiated term by term; the quad
  `(s, p, o, g)` is kept only if no term is unbound and it is well formed: `s` is a `URIRef` or
  `BNode`, `p` a `URIRef`, `g` `None` or a `URIRef` (the object is not checked). Ill-formed or
  partly unbound instantiations are skipped silently, as SPARQL's templates skip them. Deleted
  and added quads are collected into two sets (`gone`, `added`) over all rows.
- **RUN-2.7** [since v0.1.0] [changed vNEXT: `apply` is now `delta` then `write` (BE-1.3); while a history records, the runner calls them itself and writes the record with the change, RUN-4.5, RUN-4.6] The application ends with `backend.apply(gone, added)`, which behaves
  as one SPARQL `DELETE/INSERT`: only quads present are deleted, only quads absent (or also being
  deleted) are inserted, a quad both deleted and inserted stays, and the return value — the
  application's count — is `len(gone' ^ added')` over those filtered sets, i.e. triples removed
  plus triples newly added. All rows are evaluated before anything is written, so a rewrite never
  sees its own effect within one application.

### The in-store path

- **RUN-2.8** [since v0.1.0] In the store, the text is `rb.compile(r, item if inline else None,
  assume=assume, fanout=…)`. A rewrite (only reached when its count is not needed) is sent with
  `backend.update(text)` and returns 1. An assert or Construct rule: when `exact`, the runner counts
  the destination graphs before and after the update and returns the difference; otherwise it
  returns 1. Each group's destination (EMIT-2.16) is: the default graph when it has no
  `srul:inGraph`; the constant graph; the item's value when the graph variable is an item
  variable present in the item; otherwise `ALL` (every graph and the default graph). If any is
  `ALL`, `ALL` alone is counted; otherwise the distinct destinations are each counted and summed
  [changed vNEXT: several destinations, VOC-1.21]. In the
  generic dialect an assert is an `INSERT` guarded by `NOT EXISTS` from `DISTINCT` solutions; in
  the jena dialect a plain `INSERT { R } WHERE { … }` (the SELECT text is identical in both
  dialects).

### Caches

- **RUN-2.9** [since v0.1.0] Per run, the runner caches compiled text keyed by
  `(rule IRI, "update"|"select", None)` — only for applications compiled without an item (not
  inline). Inline applications are compiled afresh for every item. The per-rule variable set
  (`rb.rule_vars`) is cached per run. Both caches are emptied at the start of each `run()`. The
  rdflib backend additionally keeps prepared queries keyed by `(rule IRI, "select")` for the
  backend's lifetime (BE-2.10).

## Specifications

### Decision table (per application)

| Backend `updates_in_store` | rewrite? | `exact` | typed outputs | guarded | Path | Returns |
|---|---|---|---|---|---|---|
| false | any | true (always) | any | any | SELECT + apply | `apply()` count |
| true | no | false | no | no | update | 1 (report `None`) |
| true | no | true | no | no | update + count before/after | size difference of destination |
| true | yes | false | no | no | update | 1 (report `None`) |
| true | yes | true | any | any | SELECT + apply | `apply()` count |
| true | any | any | yes, or guarded | | SELECT + apply | `apply()` count (report `None` unless `exact`) |

### Inline / bindings / assume

| Situation | Item in text (`VALUES`) | `bindings` | `assume` |
|---|---|---|---|
| no forEach | no | `{}` | ∅ |
| forEach, plain pass (`for_each=False`) | no | `{}` | ∅ |
| forEach item, SELECT, backend takes bindings, no aggregation | no | item ∩ rule vars | all item vars |
| forEach item, aggregation, in-store, or fuseki | yes | `{}` | ∅ |

## Errors and warnings

| ID | Type | Exact message | When |
|---|---|---|---|
| RUN-2-E1 | `RuleError` | `{r.label}: computed {name} = {value.n3()}, but {name} requires {datatype}` (`datatype` as `rb._q_any(dt)`, e.g. `xsd:integer`) | a computed value with the wrong datatype, on the SELECT path; raised on the first offending row in backend row order |
| — | `StoreError` / `FusekiError` | see BE-3 | store failures |
| — | `pyoxigraph` `SyntaxError`, pyparsing `ParseException`, … | backend's own text | a query the backend cannot parse (e.g. RUN-2 bug 1) |

## Usage

The path is chosen automatically. To force the in-store path on oxigraph (as the jena-dialect
test does):

```python
from sparqlrules.backends.oxigraph import OxigraphBackend
run = Runner(rb, OxigraphBackend(updates_in_store=True))
run.run(count=True)       # asserts counted by graph size before/after
```

## Implementation map

| Requirement | File | Symbol | Lines |
|---|---|---|---|
| RUN-2.1–2.8 | `src/sparqlrules/run.py` | `Runner._apply` | 127–178 |
| RUN-2.2 | `src/sparqlrules/run.py` | `Runner._pass` (`exact`) | 107–109 |
| RUN-2.3 | `src/sparqlrules/emit.py` | `Emitter._values` | 149–157 |
| RUN-2.4 | `src/sparqlrules/emit.py` | `Emitter.select`, `_assume` | 326–348, 286–289 |
| RUN-2.5 | `src/sparqlrules/emit.py` | `Emitter.rewrite_templates` | 293–308 |
| RUN-2.6 | `src/sparqlrules/run.py`; `rulebase.py` | `well_formed`, `Runner._instantiate`; `RuleBase.has_datatype` | 242–247, 234–239; 504–511 |
| RUN-2.7 | `src/sparqlrules/backends/base.py` | `Backend.apply` (fuseki overrides, BE-3) | 39–48 |
| RUN-2.8 | `src/sparqlrules/run.py`; `emit.py` | `Runner._destination`; `Emitter.compile`, `_insert`, `_rewrite` | 223–232; 310–324, 369–405, 360–367 |
| RUN-2.9 | `src/sparqlrules/run.py` | `Runner._text`, `Runner.run` (reset) | 211–221, 64 |

## Testing

| ID | Verified by |
|---|---|
| RUN-2.1 (SELECT path) | every runner test on oxigraph/rdflib; conformance suite |
| RUN-2.1 / 2.8 (in-store) | `tests/test_compile.py::test_assert_in_store_counts_only_new_triples` (oxigraph, generic and jena); conformance on fuseki (only with `$SPARQLRULES_FUSEKI_TEST`) |
| RUN-2.2 (`None` in report) | **no test** |
| RUN-2.3, 2.4 | conformance `forEach/*`, `oneOf/forEach-items`, `requiresDatatype/forEach-items` (bindings path); inline path for aggregations in a forEach set: **no test** |
| RUN-2.5, 2.7 | `tests/test_compile.py::test_rewrite_runs_in_its_graph`; conformance `rewrite`, `forEach/order`, `order/derived-deletion` |
| RUN-2.6 typed outputs, E1 | conformance `requiresDatatype/computed-refused`, `requiresDatatype/computed-derived-ok` |
| RUN-2.6 well-formedness skip | **no test** |
| RUN-2.9 | **no test** |

## Suspected bugs

1. **RUN-2.3 — a blank-node item cannot be inlined** (`run.py:139`, `emit.py:156`). An inline
   item is written with `term.n3()`, and a blank node `_:x` is not allowed in a SPARQL `VALUES`
   block. Scenario (measured): a `srul:forEach` set whose item `?t` is a blank node and whose
   member aggregates fails with pyoxigraph `SyntaxError … expected UNDEF` on oxigraph and pyparsing
   `ParseException` on rdflib — not a `RuleError`. On fuseki every member is inlined, so any
   blank-node item fails there. Severity: medium.
2. **RUN-2.2 — exact counts reported as `None`** (`run.py:122`). On a store backend, a rule that is
   forced onto the SELECT path (typed outputs or guarded) has an exact `apply()` count, but the
   report shows `None` unless counting was requested. Scenario: on fuseki without a log, a
   `spat:requiresDatatype` assert reports `None`. Severity: low.

See also BE-3 suspected bug 5 (`count(ALL)` on a union-default-graph dataset), which affects
RUN-2.8's in-store counts.
