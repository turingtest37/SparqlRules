---
name: sparql-engines
description: What SparqlRules knows about SPARQL 1.1 semantics and the engines it targets (pyoxigraph, rdflib, Apache Jena Fuseki) and about SHACL/pyshacl, with offline copies of the specs. Read before changing src/sparqlrules/emit.py, run.py, backends/, expr.py or validate.py (rule R-12), and add what you learn afterwards.
---

> Facts here were measured or read in the docs, with the date; never assumed. Installed versions on
> 2026-10-29: pyoxigraph 0.5.12, rdflib 7.6.0, pyshacl 0.40.1, Python 3.12.10. Offline docs:
> [docs/INDEX.md](docs/INDEX.md). Exact behaviour of our code: `specs/compiler/` (EMIT-, RB-) and
> `specs/runtime/` (RUN-, BE-).

## Our architecture around the engines

- `rulebase.RuleBase` loads and checks rules; `emit.Emitter` plans the WHERE (join order, then each
  filter, binding, mint and negative condition as soon as what it reads is bound) and writes SPARQL text
  (EMIT-1, EMIT-2). Dialects: `generic`, `jena`, `allegrograph`.
- `run.Runner` runs each rule's WHERE as a **SELECT** and applies the instantiated templates in Python
  through `backends/base.Backend.apply` (oxigraph, rdflib). It runs the compiled **update** in the store
  only where the backend says so (`updates_in_store`: Fuseki), so the compiled update text of the
  generic dialect is executed by the test suite only on Fuseki (RUN-2, BE-1, CONF-3).
- Fuseki holds updates back and sends them as one request before the next read; an item binding goes in
  as a VALUES row (`takes_bindings = False`) (BE-3).
- The conformance suite compares the final dataset as quads with numbers compared by value and blank
  nodes by label (CONF-3); the report goes to `build/reports/`.

## Measured differences between engines

| Fact | oxigraph 0.5.12 | rdflib 7.6.0 | Measured |
|---|---|---|---|
| does a plain `"x"` in a query match stored `"x"^^xsd:string` | yes (RDF 1.1: same term) | **no** | 2026-10-29 |
| `BIND(1/3 AS ?x)` | `0.333333333333333333` (18 digits) | `0.3333333333333333333333333333` (28) | 2026-10-29 |
| storing `"a"@EN` | `"a"@en` (lowercased) | `"a"@EN` | 2026-10-29 |
| storing `"2.50"^^xsd:decimal` | `"2.5"` (canonical) | `"2.50"` (as written) | 2026-10-29 |
| `ROUND` of decimal halves: −2.5, 2.5, −0.5, 0.5 | −2, 3, 0, 1 (per spec: halves toward +∞) | −2, 3, 0, 1 (same) | 2026-10-29. `README.md` and the `check` warning say rdflib rounds away from zero: wrong for decimals (FINDINGS F-29) |
| zero × fractional decimal | unbound in 0.4.11 to 0.5.11; fixed in 0.5.12 (`bindExpression/multiply-zero` guards it) | correct | README, read |
| an `xsd:dateTime` written `"2026-11-05T12:00:00.25Z"` | kept as written (`.25Z`), and Fuseki 5.6.0 (mem) too, when the rdflib `Literal` is built with `normalize=False` | **rewritten** to `2026-11-05T12:00:00.250000+00:00` when a `Literal` is built or parsed (`NORMALIZE_LITERALS`), and again when any backend's result is turned back into rdflib terms | 2026-11-05. So a term written in another form than rdflib's does not equal itself read back: the history writes rdflib's form (RUN-4.9) |
| cost per `srul:forEach` item (`forEach/order` rules) | ~0.4 ms (200 and 1000 items) | ~1.0 ms (200 items) | 2026-10-29, retrofit (BE-2) |

On Fuseki/TDB2 (README, measured by the developer earlier): one request per rule for 200 forEach items took
30 s, batched 0.5 s; 100,000 drugs: 18.6 s generic dialect, 4.1 s jena plain INSERT, 65 s SELECT-and-apply.

## Pitfalls found

- **Text re-indentation changes literals.** The generic INSERT re-indents its WHERE body with
  `textwrap.indent`, which also indents lines inside a multi-line `"""…"""` literal: the update then
  matches or writes a different string than the SELECT path (EMIT-2.4; reproduced 2026-10-29: a match on
  `"""line one\nline two"""` adds the triple through the runner, nothing through the compiled update on oxigraph). Never re-indent SPARQL
  text that can contain literals.
- **Blank nodes cannot be written into query text.** A blank-node item in a VALUES row is a syntax error
  on both local engines (RUN-2.3); Fuseki writes every item that way.
- **The default graph.** An unscoped pattern matches the default graph only; on Fuseki that needs
  `tdb2:unionDefaultGraph false` (TDB docs: `jena-tdb-datasets.html`). With a union default graph,
  `count(ALL)` double-counts (BE-3.10).
- **rdflib Graph vs Dataset.** The rdflib backend refuses ("run it on a Dataset") when the data, not
  the rules, has named graphs (BE-1.13).
- **rdflib's prepared-query cache** is keyed by rule IRI for the backend's lifetime (BE-2.10); a changed
  rule with the same IRI on a reused backend runs the old query.
- **GRAPH inside a CONSTRUCT template is not SPARQL 1.1**; both local engines reject it (EMIT-1.20).
- **An unbound column in one INSERT that writes several graphs** (EMIT-2.17). `BIND(IF(?__t = 1, x,
  ?__unbound) AS ?c)` leaves `?c` unbound on other rows (the IF's error leaves the BIND unbound,
  SPARQL 1.1 §18.6), a template triple with an unbound variable is not inserted (Update §3.1.3), and
  `FILTER(!BOUND(?c) || NOT EXISTS { ... })` keeps those rows, which a bare `NOT EXISTS` over the
  unbound triple would drop. Measured 2026-11-26: the same dataset on pyoxigraph 0.5.12, rdflib 7.6.0
  and Fuseki 5.6.0 (mem), through the `multiConstruct/*` cases.
- **Comment headers:** a `skos:prefLabel` with a newline breaks the `#` comment we write before each
  update, and rdflib's `parseUpdate` then rejects the listing (EMIT-2.3).

## Before you change engine-facing code

1. Read the specs for the area and the doc page in `docs/` (SPARQL algebra: `w3c-sparql11-query.html`
   §18; updates: `w3c-sparql11-update.html` §3.1.3).
2. Run the conformance suite on every runnable backend; set `SPARQLRULES_FUSEKI_TEST` to a scratch
   Fuseki dataset if the change touches update text, since only Fuseki executes it.
3. Add measured facts here with the date and versions.
