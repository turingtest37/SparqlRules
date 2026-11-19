# BE-2 Local backends: oxigraph and rdflib

## Purpose

The two in-process backends. `OxigraphBackend` (pyoxigraph, an in-memory Rust store) is the
default and the fast one. `RdflibBackend` (pure Python) is slow and is described in its module
docstring as "the reference the other backend is compared with"; it prepares each rule query once
and evaluates its basic graph patterns in the compiler's join order. Both implement BE-1. Versions
measured for this spec: pyoxigraph 0.5.12, rdflib 7.6.0, Python 3.12.

## Requirements

### Oxigraph (`backends/oxigraph.py`)

- **BE-2.1** [since v0.1.0] `OxigraphBackend(store=None, updates_in_store=None)`: `store` is an
  existing `pyoxigraph.Store`, or a new in-memory `ox.Store()`. `updates_in_store` overrides the
  class default `False` on this instance when not `None` (RUN-2.1). Module docstring: decimals
  keep 18 fraction digits; `ROUND` rounds halves toward positive infinity.
- **BE-2.2** [since v0.1.0] Term conversion. `to_ox`: `URIRef` → `NamedNode(str)`, `BNode` →
  `BlankNode(str(id))` (the same id, so a blank node read back names the same node), `Literal`
  with a language → `Literal(lex, language=…)`, with a datatype → `Literal(lex,
  datatype=NamedNode)`, else plain `Literal(lex)`; `lex` is rdflib's `str(term)`, i.e. after
  rdflib's lexical normalisation; anything else → `TypeError("not an RDF term: {t!r}")`.
  `from_ox`: `NamedNode` → `URIRef`, `BlankNode` → `BNode(value)`, a `Literal` with a language →
  `Literal(value, lang=…)`, with datatype `xsd:string` → plain `Literal(value)` (no datatype),
  other datatypes → `Literal(value, datatype=URIRef)`, `DefaultGraph` → `None`, else
  `TypeError`. The store keeps numeric/boolean/date-time literals by value and lower-cases
  language tags (BE-1.10).
- **BE-2.3** [since v0.1.0] `load(data)`: a `str` → `store.load(bytes, format=TRIG)` (pyoxigraph
  parses it; a syntax error raises pyoxigraph's own exception); a `Dataset` →
  `store.extend(quads)`, each quad's graph mapped to `DefaultGraph()` when its context is `None`
  or the dataset's default graph identifier (`default_graph`, falling back to
  `default_context`); a `Graph` → serialised to N-Triples and loaded into the default graph,
  skipped when empty; anything else → `TypeError("cannot load {type name}")`. The `Dataset`
  check comes before the `Graph` check.
- **BE-2.4** [since v0.1.0] `select(query, names, bindings, key=None)`: bindings become
  pyoxigraph `substitutions` (`{Variable(name without "?"): to_ox(term)}`); without bindings the
  query runs plain. Each solution becomes `{n: from_ox(value)}` for each `n` in `names` whose value
  is bound. `key` is ignored. Queries run on the default graph only (no union default graph).
- **BE-2.5** [since v0.1.0] `update(text)` → `store.update(text)` immediately.
  `count(ALL)` → `len(store)` (all quads); `count(None)` → `SELECT (COUNT(*) AS ?n) WHERE { ?s ?p
  ?o }`; `count(iri)` → the same with `GRAPH <iri> { ?s ?p ?o }`.
- **BE-2.6** [since v0.1.0] `contains`/`add`/`remove` build one `ox.Quad` per call (graph
  `DefaultGraph()` for `None`); `apply` is the base class's (BE-1.3). `clear`/`copy` are the base
  updates.
- **BE-2.7** [since v0.1.0] `default_graph()` dumps the default graph as N-Triples and parses it
  into a new rdflib `Graph`; `dataset()` dumps N-Quads and parses them into a new rdflib
  `Dataset`. Both are copies; both pass the data through rdflib's literal normalisation.

### rdflib (`backends/rdflib_.py`)

- **BE-2.8** [since v0.1.0] `RdflibBackend(store=None, uses_graphs=True)`: `self.uses_graphs =
  uses_graphs or isinstance(store, Dataset)`; the store is `store` if given, else a new `Dataset()`
  when `uses_graphs`, else a new plain `Graph()`. `make_backend` passes `rb.uses_graphs`, which
  is true when any match, negative or construct pattern has a `srul:inGraph`, the base has an
  archiving rule, or the forEach pattern has a `srul:inGraph`.
- **BE-2.9** [since v0.1.0] `load(data)`: a `str` is parsed as TriG into a temporary `Dataset`
  first. A `Dataset` is added quad by quad through `self.add`, mapping its default graph to
  `None`; on a plain-`Graph` store a named-graph quad raises
  `ValueError("this rule base writes named graphs; run it on a Dataset")` (BE-1.13). Any other
  object is iterated as triples into the default graph.
- **BE-2.10** [since v0.1.0] Join order kept. `select` prepares the query with
  `prepare(text)`: rdflib's parse-time `reorderTriples` is replaced by `list` for the duration of
  `prepareQuery` (restored in `finally`), then every `BGP` node of the algebra is marked
  `sparqlrules_keep_order = True`. At import, the module registers
  `CUSTOM_EVALS["sparqlrules_keep_order"]`, which evaluates a marked BGP with `evalBGP` in the
  written order and raises `NotImplementedError` (rdflib's signal to fall back) for anything
  else, so unmarked queries anywhere in the process are untouched. With `key`, the prepared query
  is cached in `self._prepared[key]` for the backend's lifetime and reused whatever text is
  passed later with that key; without `key`, the text is prepared on every call.
- **BE-2.11** [since v0.1.0] `select` passes `bindings` as rdflib `initBindings`
  (`{Variable(name): term}`) and returns `{n: value}` for each `n` in `names` present in
  `row.asdict()`.
- **BE-2.12** [since v0.1.0] `fanouts()` (`wants_fanout = True`): over every triple of the
  default graph, per predicate `p`, `triples with p / distinct objects of p` (a float); named
  graphs are not counted. The runner recomputes it at the start of every `run()`.
- **BE-2.13** [since v0.1.0] `update(text)` → `self.g.update(text)` immediately. `count(ALL)` →
  `len(self.g)`; `count(None)` → `len(default graph)`; `count(iri)` →
  `len(self.g.graph(URIRef(iri)))` (on a `Dataset` this creates the named graph object if it did
  not exist). `contains`/`add`/`remove` act on the default graph for `None`, else on
  `self.g.graph(URIRef(g))`, raising the BE-1.13 `ValueError` on a plain `Graph`. `apply` is the
  base class's.
- **BE-2.14** [since v0.1.0] `default_graph()` returns the store's own default graph object (not
  a copy); `dataset()` returns the store itself when it is a `Dataset`, else a new `Dataset` whose
  default graph holds a copy of the triples.

## Specifications

### Measured cost (scratch script, this machine, `forEach/order` rules, one rewrite per item)

| Backend | Items | Total | Per item |
|---|---|---|---|
| oxigraph | 200 | 0.08 s | 0.42 ms |
| oxigraph | 1000 | 0.39 s | 0.39 ms |
| rdflib | 200 | 0.21 s | 1.03 ms |

Numbers are a single measurement, not a budget.

### Per-row work done in Python (R-14 facts)

- `OxigraphBackend.select`: a Python loop over every solution and every projected name, with a
  `from_ox` conversion per value (`oxigraph.py:74–80`).
- `Backend.apply` (both): per quad a `contains` call, then a `remove`/`add` call
  (`base.py:42–47`); on oxigraph each builds an `ox.Quad` with four `to_ox` conversions.
- `RdflibBackend`: query evaluation itself is interpreted Python; `fanouts()` walks the whole
  default graph in Python on every `run()` (`rdflib_.py:89–92`); `load` adds quad by quad
  (`rdflib_.py:77–79`); an un-keyed `select` re-parses the SPARQL text on every call
  (`rdflib_.py:99–100`), which happens for every item of every inlined rule and for every
  `items()` query.
- `OxigraphBackend.load(Dataset)`: a generator converting every quad in Python
  (`oxigraph.py:63–64`).

## Errors and warnings

| ID | Type | Exact message | When |
|---|---|---|---|
| BE-2-E1 | `TypeError` | `not an RDF term: {t!r}` | `to_ox`/`from_ox` given something else |
| BE-2-E2 | `TypeError` | `cannot load {type(data).__name__}` | oxigraph `load` of an unsupported object |
| BE-2-E3 | `ValueError` | `this rule base writes named graphs; run it on a Dataset` | rdflib on a plain `Graph` store given a named-graph quad (load, add, remove, contains) |
| — | pyoxigraph `SyntaxError`, `OSError`; rdflib parser exceptions | library text | malformed TriG or SPARQL |

## Usage

```python
import pyoxigraph as ox
from sparqlrules.backends.oxigraph import OxigraphBackend
from sparqlrules.backends.rdflib_ import RdflibBackend
Runner(rb, OxigraphBackend(ox.Store("/tmp/store")))       # an on-disk pyoxigraph store
Runner(rb, OxigraphBackend(updates_in_store=True))        # run rules as INSERTs
Runner(rb, RdflibBackend(my_dataset))                     # run on an existing rdflib Dataset
```

## Implementation map

| Requirement | File | Symbol | Lines |
|---|---|---|---|
| BE-2.1 | `src/sparqlrules/backends/oxigraph.py` | `OxigraphBackend.__init__` | 49–57 |
| BE-2.2 | `src/sparqlrules/backends/oxigraph.py` | `to_ox`, `from_ox`, `graph_of` | 16–46 |
| BE-2.3 | `src/sparqlrules/backends/oxigraph.py` | `load`, `_is_default` | 59–69, 116–119 |
| BE-2.4 | `src/sparqlrules/backends/oxigraph.py` | `select` | 71–81 |
| BE-2.5, 2.6 | `src/sparqlrules/backends/oxigraph.py` | `update`, `count`, `_quad`, `contains`, `add`, `remove` | 83–104 |
| BE-2.7 | `src/sparqlrules/backends/oxigraph.py` | `default_graph`, `dataset` | 106–113 |
| BE-2.8 | `src/sparqlrules/backends/rdflib_.py` | `RdflibBackend.__init__`; `rulebase.RuleBase.uses_graphs` | 56–62; `rulebase.py` 351–355 |
| BE-2.9 | `src/sparqlrules/backends/rdflib_.py` | `load` | 70–83 |
| BE-2.10 | `src/sparqlrules/backends/rdflib_.py` | `_eval_in_written_order`, `CUSTOM_EVALS` registration, `_keep_order`, `prepare`, `select` | 22–50, 94–100 |
| BE-2.11 | `src/sparqlrules/backends/rdflib_.py` | `select` | 101–106 |
| BE-2.12 | `src/sparqlrules/backends/rdflib_.py` | `fanouts` | 85–92 |
| BE-2.13 | `src/sparqlrules/backends/rdflib_.py` | `update`, `count`, `_target`, `contains`, `add`, `remove` | 108–132 |
| BE-2.14 | `src/sparqlrules/backends/rdflib_.py` | `_default`, `default_graph`, `dataset` | 64–68, 134–144 |

## Testing

| ID | Verified by |
|---|---|
| BE-2.1 | `tests/test_compile.py::test_assert_in_store_counts_only_new_triples` (`updates_in_store=True`) |
| BE-2.2–2.7, 2.9, 2.11, 2.13, 2.14 | indirectly: every test parametrized by `runnable()` and the conformance suite on `oxigraph` and `rdflib`; `tests/test_reference_and_vocab.py::test_reference_keeps_its_named_graphs` (Dataset load with named graphs, both backends) |
| BE-2.8 (plain `Graph` store) | **no test** |
| BE-2.10 (written join order) | **no test** that the order is kept (only that results are right) |
| BE-2.10 (prepared-query cache) | **no test** |
| BE-2.12 | **no test** |
| BE-2-E1, E2, E3 | **no test** |

## Suspected bugs

1. **BE-2.10 — the prepared-query cache ignores the query text** (`rdflib_.py:95–98`). A cached
   query is found by `(rule IRI, "select")` alone and kept for the backend's lifetime, so a
   backend reused with a different rule base, or with the same rule compiled differently (another
   `for_each` mode, fresh fan-outs), runs the old query. Scenario (measured): run rule `:A`
   (`?t a ex:Task` → `?t ex:seen ex:Yes`) on an `RdflibBackend`, then `Runner(rb2, same
   backend)` with `:A` changed to match `ex:Bug` → rdflib marks only `task`, oxigraph marks `task`
   and `bug`. Severity: medium (silent wrong result, but needs a reused backend).
2. **BE-2.10 — `prepare` patches a module global** (`rdflib_.py:43–48`). Replacing
   `rdflib.plugins.sparql.algebra.reorderTriples` while preparing is not thread-safe: another
   thread preparing a query at the same time gets the unordered algebra. Scenario: two runners on
   rdflib in parallel threads. Severity: low.
3. **BE-2.13 — `count(iri)` creates the graph object on rdflib** (`rdflib_.py:116`). Counting a
   graph that does not exist (as the archive check does) leaves an empty named graph in the
   `Dataset`'s context list. No quad changes, but `dataset().graphs()` lists it (measured:
   `Dataset.graph(URIRef('urn:x'))` adds `urn:x` to `graphs()`). Severity: low.
