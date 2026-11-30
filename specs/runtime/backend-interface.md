# BE-1 Backend interface, selection and cross-backend differences

## Purpose

A backend is the store a `Runner` runs against. Every backend takes and returns rdflib terms and
offers the same small interface, so the runner (RUN-1…RUN-3) is store-agnostic. This file fixes
that interface, the class attributes that change how the runner drives a backend, how a backend
is chosen by name, which backends the tests run, and the measured differences between backends
that can change results. The individual backends are BE-2 (oxigraph, rdflib) and BE-3 (fuseki).

## Requirements

### Interface

- **BE-1.1** [since v0.1.0] [changed vNEXT: two more methods, `delta` and `write` (BE-1.16, BE-1.17)] A backend implements:

  | Method | Contract |
  |---|---|
  | `load(data)` | add an rdflib `Graph` (to the default graph), an rdflib `Dataset` (its default graph to the default graph, named graphs as named graphs) or TriG text; anything else → `TypeError("cannot load <type name>")` (oxigraph, fuseki; rdflib iterates any other object as triples) |
  | `select(query, names, bindings, key=None) -> list[dict]` | run a SELECT; return one dict per solution, keys from `names` (`"?var"`), only bound variables present; `bindings` (`{"?var": term}`) bind variables before evaluation; `key` lets a backend cache preparation |
  | `update(text)` | run a SPARQL Update in the store (a batching backend may defer it) |
  | `count(graph) -> int` | triples in the graph IRI (a `str`), `None` = default graph, `ALL` = every graph including the default |
  | `apply(gone, added) -> int` | quads `(s, p, o, g or None)`: delete then insert as one `DELETE/INSERT` (RUN-2.7); return the number changed |
  | `contains(quad)`, `add(quad)`, `remove(quad)` | per-quad primitives used by the default `apply` |
  | `clear(graph)` | default: `update("CLEAR SILENT GRAPH <graph>")` |
  | `copy(source, target)` | default: `update("ADD SILENT GRAPH <source> TO GRAPH <target>")` |
  | `flush()` | default: no-op; send held-back updates |
  | `fanouts() -> dict` | default `{}`; per-property fan-out for the planner |
  | `default_graph() -> Graph`, `dataset() -> Dataset` | the store's content as rdflib |

- **BE-1.2** [since v0.1.0] Class attributes with their base defaults:
  `updates_in_store = False` (does the runner run rules as updates in the store, RUN-2.1),
  `takes_bindings = True` (can `select` take bindings, or must the item be written into the text,
  RUN-2.3), `wants_fanout = False` (does the runner pass the planner fan-outs from `fanouts()`,
  RUN-1.3). Per backend:

  | Backend | `updates_in_store` | `takes_bindings` | `wants_fanout` |
  |---|---|---|---|
  | `OxigraphBackend` | `False` (constructor option `updates_in_store=True`) | `True` | `False` |
  | `RdflibBackend` | `False` | `True` | `True` |
  | `FusekiBackend` | `True` | `False` | `False` |

- **BE-1.3** [since v0.1.0] [changed vNEXT: the default `apply` is `removed, inserted = delta(gone, added)`, then `write(removed, inserted)`, returning `len(removed) + len(inserted)`; same result] The default `Backend.apply(gone, added)`: `gone := {q ∈ gone |
  contains(q)}`; `added := {q ∈ added | q ∈ gone or not contains(q)}`; remove every `gone` quad,
  then add every `added` quad, one call each; return `len(gone ^ added)`.
- **BE-1.4** [since v0.1.0] `ALL` is a module-level sentinel (`object()`) in `backends/base.py`,
  re-exported from `sparqlrules.backends`.
- **BE-1.5** [since v0.1.0] `StoreError(RuntimeError)` means the store failed (unreachable, or
  refused a request) as opposed to a refusal of the rules (`RuleError`). Only the fuseki backend
  raises it (as `FusekiError`); the local backends let their libraries' exceptions through.

### Selection

- **BE-1.6** [since v0.1.0] `make_backend(name, store=None, uses_graphs=True)`:
  - `name == "fuseki"` or `name.startswith("fuseki:")` → `FusekiBackend(store or
    name.partition(":")[2] or None)`: the URL is `store` if given, else the text after the first
    `:`, else (empty) `None`, which makes the backend read `$SPARQLRULES_FUSEKI` (BE-3.1);
  - `"oxigraph"` → `OxigraphBackend(store)` (`uses_graphs` ignored);
  - `"rdflib"` → `RdflibBackend(store, uses_graphs=uses_graphs)`;
  - anything else → `ValueError` (BE-1-E1). Names are case-sensitive.
  Backend modules are imported lazily, inside the branch. There is no way to pass fuseki's
  `timeout` or `batch`, or oxigraph's `updates_in_store`, through `make_backend`: construct the
  class directly and pass the object to `Runner`.
- **BE-1.7** [since v0.1.0] `runnable()` returns `["oxigraph", "rdflib"]`, plus `"fuseki"` when
  the environment variable `SPARQLRULES_FUSEKI_TEST` is set and non-empty. Tests parametrized by
  backend and `sparqlrules conformance` without `--backend` use it.
- **BE-1.8** [since v0.1.0] Test isolation: `tests/conftest.py` has an autouse fixture that, for a
  test parametrized with `backend == "fuseki"` and no `case` parameter, sets
  `SPARQLRULES_FUSEKI` to the value of `SPARQLRULES_FUSEKI_TEST` for that test and empties that
  dataset (`scratch()`, i.e. `DROP ALL`). Conformance cases start from `scratch()` themselves.
  No test reads a user's `SPARQLRULES_FUSEKI`.
- **BE-1.9** [since v0.1.0] Dialect pairing. The dialect (`generic`, `allegrograph`, `jena`) is a
  `RuleBase` setting; it changes only the compiled update text (`compile`), never the SELECT the
  runner uses on the SELECT path. Nothing pairs or checks dialect against backend at run time.
  The tests run the conformance suite on fuseki in both `generic` and `jena`, and on the local
  backends in `generic` only; `tests/test_compile.py` runs the in-store path on oxigraph in
  `generic` and `jena`.

### Differences between backends that can change results

- **BE-1.10** [since v0.1.0] Literal identity (measured, oxigraph 0.5.12 vs rdflib 7.6.0).
  oxigraph stores numeric, boolean and date/time literals by value and lower-cases language tags,
  so `"2.50"^^xsd:decimal` and `"2.5"^^xsd:decimal` are one term and `"chat"@EN` becomes
  `"chat"@en`. rdflib keeps the lexical form after its own normalisation (`"01"` → `"1"` for
  integers, `"1"` → `"true"` for booleans, `"1.0E0"` → `"1.0"` for doubles, but `"2.50"` decimal
  and `@EN` unchanged), so the same data can hold two triples on rdflib and one on oxigraph, and
  a rule copying `"chat"@EN` writes `@en` on oxigraph and `@EN` on rdflib.
- **BE-1.11** [since v0.1.0] `xsd:string` (measured). rdflib treats `"x"^^xsd:string` and the plain
  `"x"` as different terms; oxigraph treats them as the same. A rule constant `"x"` matches both
  on oxigraph and only the plain one on rdflib (data loaded as TriG: oxigraph 2 matches, rdflib
  1; data loaded as an rdflib `Graph` holding only `"x"^^xsd:string`: oxigraph 1, rdflib 0).
- **BE-1.12** [since v0.1.0] Decimal arithmetic (measured). `1 / 3` is
  `0.333333333333333333` (18 fraction digits) on oxigraph and
  `0.3333333333333333333333333333` (28 significant digits) on rdflib; any rule computing and
  comparing or minting from such a value differs. `ROUND(-2.5)` is `-2` on both. [changed vNEXT: Fuseki measured, F-29] ROUND rounds halves toward
  positive infinity on all three backends (measured 2026-11-30, pyoxigraph 0.5.12, rdflib 7.6.0, Fuseki
  5.6.0: -2.5, 2.5, -0.5, 0.5 give -2, 3, 0, 1); only the sign of a double zero differs (`ROUND(-0.5e0)` is
  `-0` on oxigraph, `0` on rdflib and Fuseki). The type of `-ROUND(x)` differs: rdflib 7.6.0 gives
  `xsd:integer` for a decimal `x`, oxigraph and Fuseki `xsd:decimal`, as SPARQL does (measured 2026-11-30,
  F-5; `bindExpression/roundHalfAwayFromZero`'s `[known_failures]`).
- **BE-1.13** [since v0.1.0] Named graphs with a graph-less rule base. `RdflibBackend` uses a
  plain `Graph` when the rule base `uses_graphs` is false; loading data that holds a named graph
  then raises `ValueError("this rule base writes named graphs; run it on a Dataset")`, while
  oxigraph loads it and ignores the graph for default-graph rules (measured).
- **BE-1.14** [since v0.1.0] Blank nodes. oxigraph and rdflib return a blank node that names the
  stored node again (`BNode(id)` → `BlankNode(id)`), so a rewrite can delete a triple with a
  blank-node subject (measured on both). Fuseki returns result-local labels and refuses any
  `apply` touching a blank node (BE-3.11). Each `load` of TriG text is its own document, so the
  same `_:label` in two loads is two nodes on all backends; an rdflib `BNode` object loaded twice
  is one node on oxigraph and rdflib but two on fuseki (each N-Quads request scopes its labels).
- **BE-1.15** [since v0.1.0] Row order. `select` returns rows in the store's order, which differs
  between backends; the runner turns rows into sets, so only which row raises first (RUN-2-E1,
  RUN-3-E1/E2) can differ.
- **BE-1.16** [since vNEXT] `delta(gone, added) -> (removed, inserted)`: the net change one
  `DELETE/INSERT` of these quads would make, read from the store and written nowhere.
  `gone' := {q ∈ gone | contains(q)}`, `added' := {q ∈ added | q ∈ gone' or not contains(q)}`;
  `removed = gone' − added'`, `inserted = added' − gone'` (disjoint sets). Default: through
  `contains`; fuseki: one `existing` query per chunk (BE-3.11).
- **BE-1.17** [since vNEXT] `write(removed, inserted)`: remove every quad of `removed`, then add every
  quad of `inserted`, unconditionally (the caller has worked out the net change). Default: one
  `remove`/`add` call each; fuseki: `DELETE DATA` / `INSERT DATA` chunks queued as one update
  (BE-3.11). `apply` is `delta` then `write` (BE-1.3); the history calls them itself so that it can
  write its record with the change (RUN-4.6).
- **BE-1.18** [since vNEXT] **Target pairing.** Unlike the dialect (BE-1.9), the target is checked
  against the backend when `Runner` is constructed: an `srl` rule base is refused whatever the backend
  (TGT-1-E1), and a `sparql12` rule base is refused on rdflib, given by name or as an `RdflibBackend`
  instance (TGT-1-E2), because rdflib 7.6.0 parses no SPARQL 1.2 (measured 2026-11-13). oxigraph and
  fuseki run `sparql12` (TGT-1.9; the Fuseki 5.6.0 server measured 2026-11-14, BE-3.16).
- **BE-1.19** [since vNEXT] (B-11, Q-29) **The numeric model.** What each backend computes at the edges,
  measured 2026-11-30 on pyoxigraph 0.5.12 and rdflib 7.6.0; the Fuseki 5.6.0 column holds only what was
  measured before (the README's backends table, BE-1.12) and says "not measured" elsewhere.
  `tests/test_numeric_model.py` pins every cell measured on 2026-11-30, so an upgrade that changes one fails
  there; Fuseki's digits for `1 / 3` and `2 / 3` come from the README and are not pinned.

  | Expression | oxigraph | rdflib | Fuseki | SPARQL 1.1 |
  |---|---|---|---|---|
  | `1 / 3` (integers) | `0.333333333333333333` (18 fraction digits) | `0.3333333333333333333333333333` (28 significant) | 24 fraction digits | `xsd:decimal`, precision the store's |
  | `2 / 3` | `0.666666666666666666` (truncated) | `0.6666666666666666666666666667` (rounded) | rounded | |
  | `4 / 2`, `0.1 + 0.2` | `2`, `0.3` (`xsd:decimal`) | the same | not measured | exact decimals |
  | integer or decimal `/ 0` | error | error | not measured | error |
  | `1e0 / 0` | `INF` (`xsd:double`) | error (F-36) | not measured | `INF` |
  | an integer past 64 bits, a decimal with more than 18 fraction digits | error | exact | not measured | a store may limit precision; an overflow may be an error (XPath F&O 3.1 §4.2, `err:FOAR0002`); XSD requires at least 18 decimal digits |
  | `10000000000000000000 * 10` | error | `xsd:decimal` (F-36) | not measured | an error, or an `xsd:integer` |
  | `"1.5"^^xsd:float * 2` | `xsd:float` | `xsd:decimal` (F-36) | not measured | `xsd:float` |
  | `ROUND` of halves | toward positive infinity | the same | the same | toward positive infinity |
  | `ROUND(-0.5e0)` | `-0` | `0` | `0` | |
  | `-ROUND(x)`, `x` decimal | `xsd:decimal` | `xsd:integer` (F-5) | `xsd:decimal` | `xsd:decimal` |
  | `1 = 1.0`, `1 = 1e0`, `"01"^^xsd:integer = 1` | true | true | not measured | true |

  An error leaves the value unbound (SPARQL 1.1 §18.5, Extend): the rule still fires and writes R without
  the triples that hold the value, or anything computed from it (RUN-2.6). Measured on oxigraph and rdflib;
  Fuseki is expected to do the same (SPARQL 1.1 Update §3.1.3) but was not measured. So an overflow on
  oxigraph silently drops a triple that rdflib writes. Under the `srl` target this differs (F-37).
  `documentation/numeric-model.md` says this for rule authors.

## Specifications

Quad shape everywhere: `(s, p, o, g)` with rdflib terms and `g` either `None` (default graph) or
a `URIRef`. Row shape: `{"?name": term}`.

## Errors and warnings

| ID | Type | Exact message |
|---|---|---|
| BE-1-E1 | `ValueError` | `unknown backend {name!r}: use 'oxigraph', 'rdflib' or 'fuseki[:<url>]'` |
| BE-1-E2 | `NotImplementedError` | (no message) a `Backend` subclass without `contains`/`add`/`remove` using the default `apply` |

## Usage

```python
from sparqlrules.backends import make_backend, runnable, ALL
be = make_backend("rdflib", uses_graphs=True)
be = make_backend("fuseki:http://127.0.0.1:3330/ds")
be = make_backend("fuseki")                   # $SPARQLRULES_FUSEKI
Runner(rb, be)                                # or Runner(rb, "oxigraph")
```

## Implementation map

| Requirement | File | Symbol | Lines |
|---|---|---|---|
| BE-1.1–1.5 | `src/sparqlrules/backends/base.py` | `ALL`, `StoreError`, `Backend` | 1–48 |
| BE-1.1 (doc) | `src/sparqlrules/backends/__init__.py` | module docstring | 1–10 |
| BE-1.6 | `src/sparqlrules/backends/__init__.py` | `make_backend` | 17–28 |
| BE-1.7 | `src/sparqlrules/backends/__init__.py` | `runnable` | 31–34 |
| BE-1.8 | `tests/conftest.py` | `_fresh_fuseki` | 7–15 |
| BE-1.9 | `src/sparqlrules/emit.py`; `rulebase.py` | `Emitter._insert`, `prologue`; `DIALECTS` | 369–405, 41–51; 239 |
| BE-1.18 | `src/sparqlrules/run.py` | `Runner.__init__` (TGT-1-E2; E1 planned) | 46–48 |
| BE-1.10–1.15 | `backends/oxigraph.py`, `backends/rdflib_.py`, `backends/fuseki.py` | `to_ox`/`from_ox`, `RdflibBackend._target`, `from_json` | see BE-2, BE-3 |

## Testing

| ID | Verified by |
|---|---|
| BE-1.1, 1.3 | indirectly by every runner test; `tests/test_fuseki.py::test_apply_is_one_delete_insert` (fuseki, skipped without `$SPARQLRULES_FUSEKI_TEST`) |
| BE-1.2 | indirectly (conformance on each backend) |
| BE-1.5 | `tests/test_fuseki.py::test_make_backend_takes_the_url` (skipped without the variable) |
| BE-1.6 | fuseki branch: `tests/test_fuseki.py::test_make_backend_takes_the_url` (skipped without the variable); BE-1-E1: **no test** |
| BE-1.7, 1.8 | **no test** (used by the tests themselves) |
| BE-1.9 | `tests/test_compile.py::test_jena_dialect_writes_a_plain_insert`, `::test_assert_in_store_counts_only_new_triples`, `::test_unknown_dialect_is_refused`, `tests/test_conformance.py` (`RUNS`) |
| BE-1.18 | `tests/test_targets.py::test_the_runner_refuses_rdflib_under_sparql12` (E2); E1 planned |
| BE-1.10–1.15 | **no test**; the differences were measured for this spec with scratch scripts, and the conformance suite (hand-written `expected.trig`, compared quad by quad with numeric literals compared by value, `conformance.quads`) does not exercise them |

## Suspected bugs

1. **BE-1.13 — rdflib refuses data with named graphs for a graph-less rule base**
   (`backends/rdflib_.py:57–61`, `121–122`). The error blames the rule base ("writes named
   graphs") though only the data has one, and oxigraph runs the same job. Scenario (measured): a
   rule with no `srul:inGraph`, data `ex:a a ex:Task . ex:g { ex:b a ex:Task . }` → rdflib
   `ValueError` at `Runner.load`, oxigraph adds `ex:a ex:seen ex:Yes`. Severity: medium.
2. **BE-1.11 — rdflib separates `"x"` from `"x"^^xsd:string`** (rdflib behaviour, not
   normalised by `RdflibBackend.load`). RDF 1.1 says they are the same literal; a rule matching a
   string constant misses typed strings on rdflib only. Scenario (measured): data
   `ex:a ex:name "x"^^xsd:string`, rule L `?t ex:name "x"` → oxigraph fires, rdflib does not.
   Severity: medium (rdflib is described as "the reference the other backend is compared with").
3. **BE-1.10/1.12 — literal and decimal results differ by backend** with no normalisation or
   documented tolerance. Scenario (measured): `BIND(?a / ?b)` for 1 and 3 writes an 18-digit
   decimal on oxigraph and a 28-digit one on rdflib. Severity: low.
4. **BE-1.6 — fuseki tuning is unreachable by name**. `make_backend` cannot set `timeout`/`batch`,
   and a manifest's `backend = "fuseki:…"` therefore always gets 600 s and 500. Severity: low.
5. **F-35 — rdflib decodes `\u` escapes in a constant's literal.** A pattern constant whose value holds a
   backslash followed by `u0022` is written `"x\\u0022y"` (`Literal.n3()`); rdflib decodes the escape
   before parsing (SPARQL 1.1 §19.2) and reads `x"y`, oxigraph 0.5.12 reads it as written. So on rdflib
   such a constant matches or writes another string. No way out of the string was found (the decoded
   quote stays escaped). Measured 2026-11-30, found by the review of `fix/high-findings` (Q-27); not
   fixed. Severity: low.
6. **F-36 — rdflib's numeric datatypes.** Measured 2026-11-30 (BE-1.19): rdflib 7.6.0 gives an error for
   `1e0 / 0` (SPARQL: `INF`), `xsd:decimal` for `"1.5"^^xsd:float * 2` (SPARQL: `xsd:float`) and for an
   integer product past 64 bits (SPARQL: `xsd:integer`), besides `-ROUND(x)` as `xsd:integer` (F-5). A
   rule computing such a value writes another datatype on rdflib, or nothing. Engine behaviour, not
   fixed. Severity: low.
