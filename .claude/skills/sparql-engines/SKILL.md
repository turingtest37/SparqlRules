---
name: sparql-engines
description: What SparqlRules knows about SPARQL 1.1 and 1.2 semantics, SPARQL 1.2 RL, and the engines it targets (pyoxigraph, rdflib, Apache Jena Fuseki) and about SHACL/pyshacl, with offline copies of the specs. Read before changing src/sparqlrules/emit.py, run.py, backends/, expr.py or validate.py (rule R-12), and add what you learn afterwards.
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

### SPARQL 1.2 and RDF 1.2 (measured 2026-11-13)

Jena here is the Jena 5.6.0 command line (`~/apache-jena-5.6.0/bin`: `riot`, `arq`, `update`), the engine
Fuseki 5.6.0 runs, **not** a Fuseki server; the server is measured below the table.

The measurements in this skill were taken on Jena/Fuseki 5.6.0. The installs are now 6.3.0
(`~/apache-jena`, `~/dev/apache-jena-fuseki`); on 2026-12-02 the pytest suite with Fuseki 6.3.0 gave the
same result as on 5.6.0 (1680 passed, the same 3 `divide-by-zero` Fuseki failures). Re-measure a
row before relying on a 5.6.0-specific detail.

| Fact | oxigraph 0.5.12 | rdflib 7.6.0 | Jena 5.6.0 ARQ (CLI) |
|---|---|---|---|
| parses TriG 1.2: `:s :p <<( :a :b :c )>>` and `<< :a :b :c ~ :r >> :q 1` | yes (3 quads: the reifier form is `:r rdf:reifies <<( … )>>` plus `:r :q 1`) | **no**: `BadSyntax` | yes (`riot --validate`) |
| a query or update starting `VERSION "1.2"` | runs | **parse error** (`parseQuery`, `parseUpdate`) | runs |
| `VERSION` after a `PREFIX` | runs | — | runs |
| `VERSION "9.9"`, or `VERSION "1.1"` followed by 1.2 syntax | **runs**: the label is not checked | — | **runs**: the label is not checked |
| hasLANG, LANGDIR, TRIPLE, isTRIPLE in a SELECT | yes (`LANGDIR("a"@en--ltr)` = `"ltr"`) | **parse error** | yes |
| a triple-term pattern `?s ?p <<( ?a ?b ?c )>>` | matches | **parse error** | matches |
| `INSERT DATA` with a triple term | stores it | — | stores it |
| `<< ?a ?b ?c ~ ?r >> ?p ?o` | — | — | expands to `?r rdf:reifies <<( ?a ?b ?c )>> . ?r ?p ?o`, so `?p` also matches `rdf:reifies` itself: one reifier gives two rows |

**The Fuseki 5.6.0 server** (`fuseki-server.jar`, `FusekiServerCmd --mem --update /ds`), measured
2026-11-14 over HTTP (BE-3.16):
- `VERSION "1.2-basic"` runs in a query (POST and GET) and an update, also after the `PREFIX` lines, and
  in each of two updates joined by `;` in one request (how `flush` batches compiled updates);
- `VERSION "9.9"` runs: the server does not check the label either;
- `INSERT DATA` with a triple term stores it. In SPARQL JSON results a triple term is
  `{"type": "triple", "value": {"subject": {…}, "predicate": {…}, "object": {…}}}` (components in the
  usual JSON term form); in XML results `<triple><subject>…</subject>…</triple>`; in the graph store's
  N-Quads `<<( s p o )>>`, which rdflib 7.6.0 cannot parse.
- **a `<<( ?a … )>>` expression in a subquery that does not project `?a` evaluates as unbound**
  (measured 2026-11-29): `SELECT ?o WHERE { { SELECT ?o WHERE { ?a a :C . BIND(<<( ?a a :C )>> AS ?o) } } }`
  gives one row with `?o` unbound, and an INSERT over such a subquery (the unpivot of EMIT-2.5) inserts
  nothing for it. The same with `TRIPLE(?a, rdf:type, :C)`, or with `?a` projected, gives the triple
  term. pyoxigraph 0.5.12 gives it in every form. So the compiler writes a triple term in an expression
  as `TRIPLE(…)` (TT-1.7).

So `sparqlrules.rdfio.parse` reads every file: rdflib's parser first, pyoxigraph only for what rdflib
cannot read, a triple term becoming an `rdfio.TripleTerm` that rdflib's serializers, its SPARQL engine,
pyshacl and `conformance.quads` all accept (TT-1.9, TT-1.12, TT-1.13; decided 2026-11-29, Q-15). It leans
on two rdflib internals, `NamespaceManager.bind` (patched on the class for the length of a parse, so not
thread-safe) and `rdflib.term._ORDERING`; hence `rdflib<8` in `pyproject.toml`.

**Reading RDF 1.2 into rdflib** (measured 2026-11-29, the TT-1.9 spike; rdflib 7.6.0, pyshacl 0.40.1,
pyoxigraph 0.5.12, oxrdflib 0.5.0):
- No rdflib release reads it: 7.6.0 is the newest on PyPI, pre-releases included. RDF 1.2 is on the plan
  for rdflib 8.0.0, which has no release or date.
- `pyoxigraph.parse(path=…, format=RdfFormat.TRIG)` returns an iterator whose `.prefixes`, read after
  the quads, holds the file's prefixes in file order. A triple term comes back as `ox.Triple`, with
  `.subject`, `.predicate` and `.object`.
- oxrdflib 0.5.0's `ox-trig` parser fills an rdflib Dataset, but:
  - a triple term becomes a plain Python `tuple`, which is not an rdflib `Node`;
  - no prefix is bound;
  - a plain string becomes `Literal(..., datatype=xsd:string)`, which rdflib's SPARQL engine does not
    match against a plain `"x"` (the table above).
- rdflib's `Graph.add` only asserts `isinstance(o, Node)`. A `class TripleTerm(Node, tuple)` with an `n3()`
  that writes `<<( s p o )>>` therefore goes in, and the following accept it:
  - rdflib's TriG, N-Quads and N-Triples serializers, whose output pyoxigraph reads back to the same
    quads;
  - rdflib's SPARQL engine, which matches and returns it;
  - pyshacl, which validates a graph holding one.
- rdflib's TriG parser binds the parsed prefixes after the parse (`graph.bind(prefix, ns)`, file order)
  and labels blank nodes `n<uuid>b<n>`, fresh per parse. A pyoxigraph loader doing the same leaves every
  test and every compiled text unchanged (TT-1.9). The SPARQL 1.2 labels
(`w3c-sparql12-query.html` §4.4): `"1.2"`; `"1.2-basic"`, which is 1.2 without triple terms; and `"1.1"`,
which the spec discourages in a `VERSION` because it needlessly breaks 1.1 parsers.

### SPARQL 1.2 RL (read 2026-11-13, WD 12 November 2026; compared with the WD of 26 November 2026 on 2026-11-30)

On 2026-11-13 no engine was known: the draft names no implementations, and the Jena 5.6.0 `jena-shacl`
jar has no rules package. Since then (measured 2026-11-30, Q-23; see "Eyeleng" below) there is at least
Eyeleng, and a Lean 4 one in factoidal-core (PR 163, not tried). What the `srl` target (SRL-1) depends
on, from `w3c-sparql12-rl.html`:
- one base graph, no named graphs, no GRAPH, no deletion; the result is the *inference graph* (new
  triples only), and merging it into the data is left to the user (§3.10);
- a body is a sequence read left to right: a FILTER or SET may read only variables bound earlier, a SET
  variable must be new, and a variable used inside a `NOT` or a `GROUP` and not bound outside is
  *in use* and may not be used again later in the rule (§4.2);
- `NOT { }` holds only triples and FILTERs and is tried where it is written (§6.5); a `GROUP` pattern
  holds only triples, FILTERs and SETs, sees only its keys from outside, and its aggregates are COUNT,
  SUM, MIN, MAX (no AVG); a GROUP with no `BY` always makes one group, so `COUNT(*)` over no match is 0
  (§6.5);
- no OPTIONAL, UNION, MINUS, VALUES, BIND, EXISTS, subqueries, `*`/`+` paths, BOUND, COALESCE, RAND or
  hashes; `IN` and the other SPARQL built-ins are there (§5, §7.6);
- a rule with SET, GROUP, a blank node in its head or a triple term with a variable in its head is
  *run-once*: everything it reads is a closed dependency, as is a pattern inside `NOT`; a cycle through a
  closed dependency has no defined outcome (§4.3, §4.4.1);
- dependency is by matching a body pattern against a head template, variables matching anything
  (§4.3), not by predicate keys as in RB-5.
- read 2026-11-30 for the `srl` writer (Q-18), §7.6: the forms are `RULE <iri> { head } WHERE { body }`
  [11], `SET ( ?v := expr )` [21], `NOT { }` [18] and `GROUP BY ?k … { } [ ?a := SUM(?x), … ]` [22];
  SUM, MIN and MAX take a variable only, COUNT a variable or `*`, with `DISTINCT` allowed [28]; a body's
  elements may follow each other with or without `.` [14]. A triple pattern may use a variable an earlier
  SET bound: it is in scope, and only in-use variables are barred (§4.2.3 then, §4.2.4 since 26 November). Matching treats a body's blank
  nodes as variables and looks inside triple terms (§4.3).

- compared 2026-11-30, WD 26 November 2026 against 12 November (Q-22; text diff of the two copies in
  `docs/`): `WHERE DATA` / `NOT DATA` (match the base graph only, `.evaldata`) are renamed `WHERE GROUND` /
  `NOT GROUND` (`.evalground`), grammar [11] and [18]; a new §4.2.3 "In-use Blank Nodes" (feature at risk,
  issue 1445): a labelled blank node in a body is a variable, and, as in SPARQL Query, should not occur
  across what would be two BGPs; well-formedness moved to §4.2.4. Apart from that rename (which
  also reaches §4.1, §4.3, §4.3.2 and §6.5) and editorial changes (§3.9 adds "the ground facts", the
  media type's `\U` note, cited dates), the grammar, §3.6, §4.3, §4.4, §6.5 and the aggregates are the same. srul: patterns cannot
  hold a blank node (RB-6.65), so issue 1445 does not reach the `srl` output.

### Eyeleng (measured 2026-11-30, Q-23)

Eyeleng 2.0.12 (https://github.com/eyereasoner/eyeleng, commit `9f93a33`, MIT, Jos De Roo), a Node CLI
tracking the WD of 5 November 2026; its README says new work goes to eyemind. Run from a clone with
`npm install --ignore-scripts --omit=dev` (95 packages, needed for `--data`; Node 26.13.1):
`node eyeleng.js --json --data input.nt rules.srl` prints the inference graph only, each term typed
(the default output is compact Turtle, bare numbers, not N-Triples). `--check --strict` checks
well-formedness and stratification. The script is `spikes/eyeleng_conformance.py`
(`<suite> <eyeleng.js> <out dir>`, run from the repo with `.venv/bin/python`).
- It read every `srl` listing as written (header comments, `VERSION "1.2"`, `PREFIX`), and
  `--check --strict` accepted all 39 cases whose `[srl]` table compiles.
- Each case's input default graph as N-Triples, the inference graph added, compared with
  `expected.trig` by the suite's `quads()` (numbers by value): 33 PASS; 3 `history/*` equal on the
  default graph (their expected history graphs are the runner's, SPARQL-RL has none); 2 cases sparqlrules
  refuses at run time differ as SRL-1.15 and SRL-1.16 say (`requiresDatatype/computed-refused`: Eyeleng
  writes the wrongly typed value; `ToFixpoint/limit`: Eyeleng goes on to the fixpoint); 1 FAIL,
  `bindExpression/multiply-zero`, Eyeleng's arithmetic, not the text.
- **Eyeleng's arithmetic is not SPARQL's:** `xsd:decimal` is computed in floating point
  (`"200.0"^^xsd:decimal * "0.044"^^xsd:decimal` gives `8.799999999999999`, XPath gives exactly
  `8.8`), and a whole-number result is typed `xsd:integer` whatever the operands (integers, `((?x - ?y) * 3) / 2` → `9`,
  `0.0 * 0.044` → `0`, an AVG written as SUM / COUNT → `20`; SPARQL's integer division and decimal
  product are `xsd:decimal`). Compared by value only the first shows.
- Comparing exact terms through a pyoxigraph `Store` is misleading: the store rewrites the input's
  literals to canonical form (`"1.0E0"^^xsd:double` read back as `"1"`, `"0.0"` as `"0"`).
- Covered by those passes: keyed and unkeyed GROUP (SRL-1's draft point 1, as Eyeleng reads the draft),
  `NOT` after the shared variables (point 2), `FILTER … IN` (point 3), renamed NOT locals, SET of a
  pattern identifier, mints, and triple terms in head, body and `NOT`.

On Fuseki/TDB2 (README, measured by the developer earlier): one request per rule for 200 forEach items took
30 s, batched 0.5 s; 100,000 drugs: 18.6 s generic dialect, 4.1 s jena plain INSERT, 65 s SELECT-and-apply.

### Result datatypes (measured 2026-11-30, F-5)

With the conformance comparison checking datatypes (CONF-3.3), every case gives the SPARQL datatype on
pyoxigraph 0.5.12 and Fuseki 5.6.0 (generic and jena), and on rdflib 7.6.0 all but one:
- rdflib types `-ROUND(x)` as `xsd:integer` (`STR` gives `-3`), though `ROUND(x)` and `-(2.0)` are
  `xsd:decimal`; oxigraph and Fuseki give `xsd:decimal`. `srul:_Function_roundHalfAwayFromZero` compiles
  to `IF(x < 0, -ROUND(-x), ROUND(x))`, so on rdflib a negative half rounds to an integer
  (`bindExpression/roundHalfAwayFromZero`, `[known_failures] rdflib`).
- AVG of integers is `xsd:decimal` on all three (Sum / Count, SPARQL 1.1 §18.5.1.4 and §17.3).

### Numbers at the edges (measured 2026-11-30, B-11)

BE-1.19 holds the table, pinned by `tests/test_numeric_model.py`: digits kept by division, errors
(division by zero; past 64 bits or 18 fraction digits on oxigraph), and rdflib's datatypes (`1e0 / 0` an
error, not `INF`; a float times an integer, and an integer product past 64 bits, a decimal: F-36). An
error leaves the BIND unbound on both local engines and the row stays; the runner then writes R without
the triples holding it (RUN-2.6). rdflib returns **no row at all** for a query whose every projected
variable is unbound (`SELECT ?v … BIND(1/0 AS ?v)`); project a bound variable too when probing.
Measurement through a backend's `select` compares values: `from_ox` rewrites lexical forms (`INF` →
`inf`, `"3"^^xsd:float` → `3.0`).

### Codepoint escapes (measured 2026-11-30, the review of F-3)

`FILTER(?x = "x\u0022 || true || \u0022")` over `VALUES ?x { "y" "z" }` (the backslash written as a real
backslash, not a Python or JSON escape): rdflib 7.6.0 decodes the `\u` escapes before parsing, as SPARQL
1.1 §19.2 says, so the string closes and the filter is `?x = "x" || true || ""`, returning y and z;
pyoxigraph 0.5.12 and Fuseki 5.6.0 read them as characters inside the string and return nothing, without
an error. A `srul:bindText` or `srul:filterText` with `\u` or `\U` is therefore refused (RB-6.138).
Writing such a probe from a tool call: the call's JSON decodes `\u0022` first; build it with `chr(92)`.
rdflib does the same inside a constant's literal: a value holding a backslash and `u0022`, written by
`Literal.n3()` as `"x\\u0022y"`, reads back as `x"y` on rdflib, as written on oxigraph (F-35, measured
2026-11-30, not fixed).

## Pitfalls found

- **Text re-indentation changes literals.** The generic INSERT re-indents its WHERE body with
  `textwrap.indent`, which also indents lines inside a multi-line `"""…"""` literal: the update then
  matches or writes a different string than the SELECT path (EMIT-2.4; reproduced 2026-10-29: a match on
  `"""line one\nline two"""` adds the triple through the runner, nothing through the compiled update on oxigraph). Never re-indent SPARQL
  text that can contain literals with `textwrap`; use `emit.indent_sparql`, which leaves a line that
  begins inside a long string alone (F-2, EMIT-2.19; fixed 2026-11-30, measured on in-store oxigraph and
  Fuseki 5.6.0, generic dialect).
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
