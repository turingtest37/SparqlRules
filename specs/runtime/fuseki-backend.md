# BE-3 Fuseki backend: rules run in an Apache Jena Fuseki dataset over HTTP

## Purpose

`FusekiBackend` runs a rule base against an Apache Jena Fuseki 5.x dataset through the SPARQL
1.1 protocol and the graph store protocol, so the data stays on the server. Rules run there as
their compiled updates whenever the runner does not need to see the rows (RUN-2.1); updates are
held back and sent several to a request; a `srul:forEach` item is written into the query text,
because Fuseki takes no initial bindings. This file fixes the protocol, environment variables,
batching, error texts and the blank-node limitation. Nothing in this spec was measured against a
live server for the retrofit (no `$SPARQLRULES_FUSEKI_TEST` was used); it is read from the code
and from `tests/test_fuseki.py`.

## Requirements

### Configuration

- **BE-3.1** [since v0.1.0] `FusekiBackend(url=None, timeout=600.0, batch=500)`. The dataset URL
  is `url`, else the environment variable `SPARQLRULES_FUSEKI` (module constant `ENV`); with
  neither, `FusekiError` BE-3-E1. Trailing `/` characters are stripped (`self.url`). `timeout`
  (seconds, float) is passed to every `urlopen`; `batch` is the number of held updates that
  triggers a send (BE-3.6). `make_backend("fuseki")`, `"fuseki:<url>"` and the `store` argument
  map onto `url` (BE-1.6). The URL must be a dataset whose own URL accepts queries, updates and
  graph-store requests (e.g. `fuseki-server --update --mem /name`, or a configuration with unnamed
  `fuseki:endpoint`s).
- **BE-3.2** [since v0.1.0] `scratch()` returns a backend on the URL in
  `SPARQLRULES_FUSEKI_TEST` (module constant `TEST_ENV`) after `drop_all()`; without the variable,
  `FusekiError` BE-3-E2. Tests and the conformance suite use only this variable; nothing in the
  package empties the dataset named by `SPARQLRULES_FUSEKI`.
- **BE-3.3** [since v0.1.0] There is no authentication, no retry and no custom TLS setting:
  requests go through Python's default `urllib` opener (which honours the standard proxy
  environment variables such as `HTTP_PROXY`/`NO_PROXY`). Class attributes:
  `updates_in_store = True`, `takes_bindings = False` (BE-1.2).

### Protocol

- **BE-3.4** [since v0.1.0] Every request is sent to the dataset URL (graph-store requests add a
  query string) with these methods and headers:

  | Operation | Method | URL | `Content-Type` | `Accept` |
  |---|---|---|---|---|
  | query (`select`, `count`, `existing`) | POST | `{url}` | `application/sparql-query; charset=utf-8` | `application/sparql-results+json` |
  | update batch (`flush`) | POST | `{url}` | `application/sparql-update; charset=utf-8` | — |
  | load TriG text | POST | `{url}` | `application/trig; charset=utf-8` | — |
  | load Graph / Dataset | POST | `{url}` | `application/n-quads; charset=utf-8` | — |
  | `default_graph()` | GET | `{url}?default` | — | `application/n-triples` |
  | `dataset()` | GET | `{url}` | — | `application/n-quads` |

  Bodies are UTF-8. Every request except the update send itself first flushes held updates
  (BE-3.6), so it sees them.
- **BE-3.5** [since v0.1.0] [changed vNEXT: literals are read with `normalize=False`, the lexical form as the store holds it; F-30] [changed vNEXT: triple terms are written and read, TT-1.8] Terms are written in N-Triples syntax (`term_text`): `<iri>` (the IRI
  is not escaped); a literal's lexical form with `\` → `\\`, `"` → `\"`, newline → `\n`, CR →
  `\r`, tab → `\t`, then `@lang`, or `^^<datatype>` unless the datatype is `xsd:string` (written
  as a plain literal); a blank node as `_:{id}`; an `rdfio.TripleTerm` as `<<( s p o )>>`, each
  component as above; anything else → `TypeError("not an RDF term:
  …")`. Results are read from SPARQL JSON (`from_json`): `uri` → `URIRef`; `bnode` → `BNode(label)`
  (a result-local label); `literal`/`typed-literal` → `Literal` with `xml:lang`, or with the
  datatype unless it is absent or `xsd:string` (then plain); `triple` (SPARQL 1.2, BE-3.16: `{"type":
  "triple", "value": {"subject": …, "predicate": …, "object": …}}`) → `rdfio.TripleTerm` of its three
  components, each read the same way; any other type → BE-3-E5.

### Batching

- **BE-3.6** [since v0.1.0] `update(text)` appends `text` to `self._pending` and sends the pending
  list when it reaches `max(batch, 1)` entries (so `batch=0` or `1` sends each update on its own).
  `flush()` sends all pending updates as one request, joined with `" ;\n"`; each compiled rule
  keeps its own `PREFIX` prologue, which SPARQL Update allows per operation. Operations in a
  request run in order, each seeing the previous ones; Fuseki applies a request as one
  transaction. The runner calls `flush()` at the end of every run (RUN-1.13); any query, count,
  load or export flushes first. Consequently a rule's time in the report is the time to queue it
  unless a count or log forces reads after every rule.
- **BE-3.7** [since v0.1.0] When a send of more than one operation fails, the error is re-raised
  as BE-3-E4, naming each operation by its first line if it starts with `#` (a compiled rule
  starts with `# {label}`), else by its first 60 characters after stripping. A failed
  single-operation send re-raises the original error. The pending list is emptied before the
  send, so failed updates are not retried.

### Backend operations

- **BE-3.8** [since v0.1.0] `load(data)`: TriG text is posted as is; a `Dataset` or `Graph` is
  converted to N-Quads lines (a dataset's default graph — `default_graph`, else `default_context`
  — as the default graph) and posted in **one** request, skipped when empty; any other type →
  `TypeError("cannot load {type name}")`. The runner never empties the dataset; loading adds.
- **BE-3.9** [since v0.1.0] `select(query, names, bindings, key=None)`: with bindings, the query
  gets a trailing `\nVALUES (?a ?b …) { (<t1> <t2> …) }\n` (one row, the bindings in dict order);
  `key` is ignored. Each JSON solution becomes `{n: term}` for names present. (The runner never
  passes bindings to this backend, RUN-2.3; `Runner.items()` passes `{}`.)
- **BE-3.10** [since v0.1.0] `count(graph)`: `SELECT (COUNT(*) AS ?n) WHERE { … }` with
  `{ ?s ?p ?o } UNION { GRAPH ?g { ?s ?p ?o } }` for `ALL`, `?s ?p ?o` for `None`, and
  `GRAPH <iri> { ?s ?p ?o }` otherwise; returns the integer value of `?n`.
- **BE-3.11** [since v0.1.0] [changed vNEXT: split into `delta` (the existence query) and `write` (the DATA requests), BE-1.16, BE-1.17; same requests] `apply(gone, added)` (used when the runner applies rows itself: a
  counted rewrite, a rule with typed outputs, a guarded rule, an archive's provenance triples):
  1. both empty → return 0, no request;
  2. any term of any quad is a `BNode` → BE-3-E3, nothing sent;
  3. `there = existing(gone | added)`; `gone := gone ∩ there`;
     `added := {q ∈ added | q ∈ gone or q ∉ there}`;
  4. operations: `DELETE DATA { … }` for each chunk of 2000 quads (`CHUNK`) of `gone − added`, then
     `INSERT DATA { … }` for each chunk of `added − gone`; the body lists default-graph triples
     and `GRAPH <g> { … }` blocks, grouped by graph in first-seen order;
  5. all operations are joined with `" ;\n"` and queued as **one** `update` (sent at the next
     flush); returns `len(gone ^ added)`.
- **BE-3.12** [since v0.1.0] `existing(quads) -> set`: per chunk of 2000 quads, one query
  `SELECT DISTINCT ?k WHERE { { VALUES (?k ?s ?p ?o) { (0 <s> <p> <o>) … } ?s ?p ?o } UNION
  { VALUES (?k ?s ?p ?o ?g) { … } GRAPH ?g { ?s ?p ?o } } }` (a branch only when it has rows),
  where `?k` is the quad's index in the chunk; the answer is mapped back by index, so a store that
  rewrites a term (TDB2 keeps `2.50` as `2.5`) still reports the quad as asked.
  `contains(q)` = `q in existing([q])`; `add(q)` = `apply(set(), {q})`; `remove(q)` =
  `apply({q}, set())` — each a round trip.
- **BE-3.13** [since v0.1.0] `clear`/`copy` are the base updates (`CLEAR SILENT GRAPH`, `ADD SILENT
  GRAPH … TO GRAPH …`), queued. `drop_all()` queues `DROP ALL` and flushes at once; it is meant
  for tests (`scratch()`), never called by the runner.
- **BE-3.14** [since v0.1.0] `default_graph()` / `dataset()` download and parse into new rdflib
  objects (copies).

### Dialect

- **BE-3.15** [since v0.1.0] Any dialect's compiled text is sent as is. With the `jena` dialect,
  asserts are plain `INSERT { R } WHERE { … }` (Jena keeps a set of quads, so re-inserting
  changes nothing); the generic dialect's `NOT EXISTS`/unpivot form also works. The test suite
  runs fuseki in both (`tests/test_conformance.py`, `RUNS`).

### Targets

- **BE-3.16** [since vNEXT] **SPARQL 1.2 text.** Under the `sparql12` target (TGT-1) every compiled
  text starts with a `VERSION` line (EMIT-2.18), and the backend sends it as is. `flush` joins queued
  updates with `" ;\n"`, so a request holds one `VERSION` line per update, each after a `;`; SPARQL 1.2
  allows that, since every update in a request may start with its own prologue
  (`w3c-sparql12-update.html`). Measured on a Fuseki 5.6.0 server (`--mem --update`), 2026-11-14:
  - a query starting `VERSION "1.2-basic"`, sent by POST or GET, runs; so does one with `VERSION` after
    its `PREFIX` lines;
  - an update starting `VERSION "1.2-basic"` runs, and so do two updates joined by `;`, each with its
    own `VERSION` and `PREFIX` lines;
  - the label is not checked: `VERSION "9.9"` runs, in a query and in an update;
  - triple terms, for TT-1.8: `INSERT DATA` with `<<( … )>>` stores them; a query returns one in
    SPARQL JSON results as `{"type": "triple", "value": {"subject": …, "predicate": …, "object": …}}`,
    each component in the usual JSON term form (a language literal as `"xml:lang"`), and in XML results
    as `<triple><subject>…</subject><predicate>…</predicate><object>…</object></triple>`; the graph
    store protocol returns them in N-Quads as `<<( s p o )>>`, which rdflib 7.6.0 cannot parse, so
    `dataset()` and `default_graph()` (BE-3.14) need TT-1.9's decision too.

## Specifications

| Constant | Value |
|---|---|
| `ENV` | `"SPARQLRULES_FUSEKI"` — the dataset `backend = "fuseki"` means |
| `TEST_ENV` | `"SPARQLRULES_FUSEKI_TEST"` — a scratch dataset tests and the conformance suite may empty |
| `CHUNK` | 2000 quads per existence query / DATA operation |
| default `timeout` | 600.0 s |
| default `batch` | 500 updates per request |
| error detail cap | first 2000 characters of the HTTP error body |

Per-quad and per-item Python work (R-14 facts): `term_text` string building per term in `load`,
`existing` and `apply` (`fuseki.py:98–112`, `236–241`); `from_json` per value of every solution
(`fuseki.py:212–213`); each `srul:forEach` item recompiles each member's update text in Python
(inline items are never cached, RUN-2.9) and queues one update per member per item.

## Errors and warnings

`FusekiError` is a subclass of `StoreError` (BE-1.5).

| ID | Type | Exact message |
|---|---|---|
| BE-3-E1 | `FusekiError` | `the fuseki backend needs a dataset URL: backend = 'fuseki:<url>' or $SPARQLRULES_FUSEKI` |
| BE-3-E2 | `FusekiError` | `set $SPARQLRULES_FUSEKI_TEST to a Fuseki dataset the tests may empty (e.g. bin/fuseki-test-server.sh in an app)` |
| BE-3-E3 | `FusekiError` | [changed vNEXT: names the history] `a change the runner applies itself (a counted rewrite, or any change while a history is kept) involves a blank node, which a later request cannot name; run the rule once (srul:Once), without a history, so that it runs in the store` |
| BE-3-E4 | `FusekiError` | `{original message}\n(in one request of {n} updates, none of which was applied: {name1}; {name2}; …)` |
| BE-3-E5 | `FusekiError` | `Fuseki returned a {kind!r} term, which the rules cannot use` |
| BE-3-E6 | `FusekiError` | `Fuseki {method} {url}: HTTP {code}: {body, stripped, first 2000 chars}` |
| BE-3-E7 | `FusekiError` | `Fuseki at {self.url} is not reachable: {reason}` (any `URLError`, including a connect timeout) |
| — | `TypeError` | `not an RDF term: {t!r}` / `cannot load {type name}` |

## Usage

```bash
fuseki-server --update --mem /ds &                 # Fuseki 5.x, port 3030: for SPARQLRULES_FUSEKI
export SPARQLRULES_FUSEKI=http://127.0.0.1:3030/ds
fuseki-server --update --mem --port 3331 /ds &     # a second, scratch server: the tests DROP ALL on it
SPARQLRULES_FUSEKI_TEST=http://127.0.0.1:3331/ds .venv/bin/python -m pytest
SPARQLRULES_FUSEKI_TEST=http://127.0.0.1:3331/ds .venv/bin/sparqlrules conformance --backend fuseki --dialect jena
```

```python
from sparqlrules.backends.fuseki import FusekiBackend
run = Runner(RuleBase(["rules.trig"], dialect="jena"), FusekiBackend("http://host:3330/ds", batch=100))
run.load(trig_text)
run.run()            # updates queued, sent in requests of up to 100, flushed at the end
```

## Implementation map

| Requirement | File | Symbol | Lines |
|---|---|---|---|
| BE-3.1, 3.3 | `src/sparqlrules/backends/fuseki.py` | `FusekiBackend` attributes, `__init__` | 121–132 |
| BE-3.2 | `src/sparqlrules/backends/fuseki.py` | `ENV`, `TEST_ENV`, `scratch` | 47–64 |
| BE-3.4 | `src/sparqlrules/backends/fuseki.py` | `_request`, `_send`, `query_json`, `_gsp` | 136–161, 183–184 |
| BE-3.5 | `src/sparqlrules/backends/fuseki.py` | `term_text`, `from_json`, `quad_text` | 67–100 |
| BE-3.6, 3.7 | `src/sparqlrules/backends/fuseki.py` | `update`, `flush` | 163–181 |
| BE-3.8 | `src/sparqlrules/backends/fuseki.py` | `load` | 188–203 |
| BE-3.9 | `src/sparqlrules/backends/fuseki.py` | `select` | 205–214 |
| BE-3.10 | `src/sparqlrules/backends/fuseki.py` | `count` | 216–224 |
| BE-3.11 | `src/sparqlrules/backends/fuseki.py` | `apply`, `_data_block`, `_chunks` | 255–270, 103–118 |
| BE-3.12 | `src/sparqlrules/backends/fuseki.py` | `existing`, `contains`, `add`, `remove` | 226–253 |
| BE-3.13 | `src/sparqlrules/backends/fuseki.py`; `base.py` | `drop_all`; `Backend.clear`, `copy` | 272–276; 31–37 |
| BE-3.14 | `src/sparqlrules/backends/fuseki.py` | `default_graph`, `dataset` | 278–286 |
| BE-3.15 | `src/sparqlrules/emit.py`; `tests/test_conformance.py` | `Emitter._insert`; `RUNS` | 369–378; 16 |
| BE-3.16 | `src/sparqlrules/backends/fuseki.py` (unchanged: the text is sent as is) | `flush` | |

## Testing

All of `tests/test_fuseki.py` is skipped unless `SPARQLRULES_FUSEKI_TEST` is set; the
backend-parametrized tests and the conformance suite add a `fuseki` run (and a `fuseki-jena` run
of the suite) only then. In this retrofit's run (294 passed, 8 skipped) none ran.

| ID | Verified by |
|---|---|
| BE-3.1 | `tests/test_fuseki.py::test_make_backend_takes_the_url` (trailing `/` stripped); BE-3-E1: **no test** |
| BE-3.2 | `tests/conftest.py::_fresh_fuseki`, `tests/test_fuseki.py::be` fixture; BE-3-E2: **no test** |
| BE-3.3 | **no test** |
| BE-3.4 | indirectly by every fuseki run |
| BE-3.5 | `tests/test_fuseki.py::test_terms_survive_the_round_trip`, `::test_term_text_is_ntriples`; BE-3-E5: **no test** |
| BE-3.6 | `tests/test_fuseki.py::test_updates_wait_for_the_next_read` |
| BE-3.7, E4 | `tests/test_fuseki.py::test_a_failing_batch_names_its_updates` |
| BE-3.8 | conformance on fuseki (TriG text); Graph/Dataset load: `tests/test_reference_and_vocab.py::test_reference_keeps_its_named_graphs[fuseki-…]` |
| BE-3.9 | `tests/test_fuseki.py::test_select_binds_with_a_values_clause` |
| BE-3.10 | `tests/test_fuseki.py::test_updates_wait_for_the_next_read`, `::test_a_failing_batch_names_its_updates` |
| BE-3.11 | `tests/test_fuseki.py::test_apply_is_one_delete_insert`; BE-3-E3: **no test** |
| BE-3.12 | `tests/test_fuseki.py::test_existing_answers_for_the_quad_as_asked` |
| BE-3.13 | via `scratch()` in every fuseki test; clear/copy via conformance `construct/*`, `archive/*` |
| BE-3.14 | `tests/test_fuseki.py::test_terms_survive_the_round_trip` (`default_graph`), conformance (`dataset`) |
| BE-3.15 | `tests/test_conformance.py` (fuseki × generic, jena) |
| BE-3.16 | `tests/test_fuseki.py::test_sparql12_updates_go_in_one_request`; the suite under `sparql12` on fuseki (CONF-3.17). The triple-term facts: measured only (TT-1.8 will test them) |
| BE-3-E6 | **no test**; BE-3-E7: `tests/test_fuseki.py::test_make_backend_takes_the_url` |

## Suspected bugs

1. **BE-3.11 — the blank-node refusal hits more than counted rewrites, with advice that cannot
   help** (`fuseki.py:260–262`, reached from `run.py:178`). Any SELECT-path rule on fuseki — a
   rule with a typed computed output or a guarded rule, assert or not, `srul:Once` or not — is
   refused when a row binds a blank node, and the message tells the author to make it
   `srul:Once`, which does not move a typed-output rule into the store. Scenario (from the code,
   not run): an assert `Once` rule computing `?total` with `spat:requiresDatatype xsd:decimal`
   on an order that is a blank node → BE-3-E3 on fuseki; the same rule runs on oxigraph and
   rdflib. Severity: medium.
2. **BE-3.9 / RUN-2.3 — blank-node `srul:forEach` items break every member on fuseki**
   (`emit.py:156`). Items are always inlined here, as `_:label` in a `VALUES` row, which SPARQL does
   not allow (and the label is result-local anyway). Scenario: any forEach set whose items are
   blank nodes → HTTP 400 (BE-3-E6) on the first member. Severity: medium.
3. **BE-3.4 — a read timeout escapes as a non-store error** (`fuseki.py:149–156`). Only
   `HTTPError` and `URLError` are wrapped; a timeout while reading the response raises Python's
   `TimeoutError`, which `conformance.run_case` and the runner's callers do not treat as a
   `StoreError`. Scenario: a rule running longer than `timeout` seconds on the server → bare
   `TimeoutError`, the conformance run aborts instead of reporting FAIL. Severity: low.
4. **BE-3.5 — IRIs are not escaped** (`fuseki.py:70`, also `run.py` / `base.py` `<{graph}>`). An
   IRI holding `>`, a space or `"` produces a malformed request (HTTP 400) rather than an error
   naming the term. Scenario: data with an IRI containing a space, rewritten by a counted rule.
   Severity: low.
5. **BE-3.10 — `count(ALL)` double-counts on a union-default-graph dataset** (`fuseki.py:217–218`).
   With TDB2 `unionDefaultGraph`, `{ ?s ?p ?o }` already includes the named graphs, so in-store
   assert counts to a variable graph (RUN-2.8) come out doubled. Scenario: a counted run on such a
   dataset. Severity: low.
