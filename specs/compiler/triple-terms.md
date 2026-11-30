# TT-1. Triple terms in patterns (RDF 1.2)

ID prefix `TT-1.`. The developer's request is Q-7 (2026-11-13): the SPARQL 1.2 target covers triple terms
too. This file says where a pattern may hold an RDF 1.2 triple term, what its variables mean, and how it
is written and run. The targets are in [`targets.md`](targets.md) (TGT-1).

## Purpose

RDF 1.2 adds *triple terms*: a triple used as the object of another triple, written `<<( s p o )>>`. A
*reifier* names a statement about one: `<< s p o ~ r >> :source :x` is TriG shorthand for
`r rdf:reifies <<( s p o )>> . r :source :x`. With triple terms in patterns, a rule can match and write
statements about statements: provenance, confidence, validity, who said what. The rules stay what they
are: a pattern is still a named graph of triples (RB-1.5). A triple term is one more kind of term, which
may hold variables.

**How files are read (TT-1.9) was decided on 2026-11-29 (Q-15)**: rdflib's parser first, as today, and
pyoxigraph only for a file rdflib cannot parse, with triple terms held as `rdfio.TripleTerm` nodes.

## Requirements

### Where a triple term may appear

- **TT-1.1** [since vNEXT] **Positions.**
  - A triple of a match, negative, construct or `srul:forEach` pattern may have a triple term as its
    object. RDF 1.2 allows a triple term only in the object position (`w3c-rdf12-concepts.html`), so a
    triple term as a subject or predicate is a parse error.
  - Inside a triple term:
    - the subject is an IRI or a resource variable;
    - the predicate is an IRI or a resource variable;
    - the object is an IRI, a literal, a resource variable, a literal variable (`"?x"^^spat:var`) or
      another triple term, nested to any depth.
  - A blank node anywhere in a triple term is refused like any blank node in a pattern (RB-6.65). This
    covers a reifier left out (`<< s p o >>`) and an annotation block with no reifier, which TriG turns
    into blank nodes. A reifier the rule uses must therefore be written as a variable (`~ v:r`) or an IRI.
- **TT-1.2** [since vNEXT] **Targets.** Triple terms are accepted under `sparql12` and `srl`. Under
  `sparql11`, a pattern that holds one is refused (RB-6.124) when the rule's patterns are loaded.
- **TT-1.3** [since vNEXT] **Not as constants elsewhere.** A `spat:oneOf` member that is a triple term
  is refused by RB-6.30 (`is not a constant IRI or literal`). The `spat:` shapes already say a member is
  an IRI or a literal. A triple term is not accepted as a `srul:inGraph` value, nor as a binding or filter
  constant, because RB-1 to RB-3 accept only IRIs and literals there. That is unchanged.

### What its variables mean

- **TT-1.4** [since vNEXT] **Variables inside are variables of the triple.** A variable inside a triple
  term is a variable of that pattern triple and of its pattern, at any depth.
  - Wherever a rule's variables are collected (`part_vars` and the checks that use it, RB-2 and RB-3),
    the collection goes into triple terms.
  - So L binds the variables inside L's triple terms.
  - A negative condition reads or binds them like any of its variables.
  - R must have them bound or minted (RB-6 "unbound in construct"), and a variable with a template is
    minted where R or a negative condition uses it inside a triple term (`Rule.minted`).
  - Datatype checks and `spat:oneOf` apply as they do anywhere else. A variable in the predicate position
    of a triple term stands for a property, like one in a pattern triple's, so a `spat:oneOf` literal is
    refused for it as for that one.
  - Every check that walks a pattern triple's terms walks its atoms (`rdfio.atoms`, TT-1.13), at any depth:
    - a blank node inside a triple term is refused by RB-6.65;
    - a `"?x"^^spat:var` with no declaration by RB-6.66, and a literal variable's IRI by RB-6.67;
    - an IRI in the variables' namespace that is not a declared variable by the variable-namespace check
      (RB-2), inside a triple term too.
  - The empty-interface check (`validate.empty_interface`, `queries/empty_interface.rq`) counts a variable
    inside a triple term as one the pattern holds. The query cannot look inside a triple term, so it runs
    on a copy of the patterns in which each triple term's own triples, at any depth, are added to its
    pattern's graph.
  - `RuleBase.items(g)`, which reads the items of a `srul:forEach` pattern with rdflib's SPARQL engine,
    refuses a `srul:forEach` pattern holding a triple term:
    `{set}: the srul:forEach pattern holds a triple term, which rdflib cannot query; read the items with
    Runner.items`. `Runner` reads them through its backend (RB-4.20).
- **TT-1.5** [since vNEXT] **Literal variables.** A literal variable may be the object of a triple term,
  as it may be the object of a pattern triple. The existing refusals of literal variables in other
  positions apply inside triple terms too.
- **TT-1.6** [since vNEXT] **Dependencies.** A triple term is a term, not a triple of the graph: a rule
  that matches or writes `s p <<( a b c )>>` reads or writes the key of `p` only (RB-5.2), never one for
  `b`. `rdf:reifies` is an ordinary predicate. SPARQL-RL's own dependency check matches triple terms
  component by component (SRL-1.10).
  - A predicate variable is narrowed from the reference data through the triples of its rule that
    mention it (RB-5). A triple holding a triple term is left out of that query, since rdflib cannot
    query one: if nothing else narrows the variable, it could be any property (RB-5's answer when
    nothing does). A predicate variable that occurs only inside a triple term is never narrowed.

### Text and run

- **TT-1.7** [since vNEXT] **Text.**
  - A triple term is written `<<( s p o )>>`, each component as EMIT-1.1 writes a term, `a` for
    `rdf:type` included. This holds in WHERE patterns, `NOT EXISTS`, INSERT and DELETE templates,
    CONSTRUCT templates, the forEach item query and the SPARQL-RL head and body.
  - A forEach item whose value is a triple term goes into its VALUES row written the same way (SPARQL 1.2
    allows triple terms in VALUES).
  - The `sparql12` prologue then announces `VERSION "1.2"` (TGT-1.6).
  - Where R is unpivoted into one row per triple (EMIT-2.5, the several-triple INSERT, and EMIT-2.17), a
    triple term is picked as an expression, written with SPARQL 1.2's `TRIPLE` function, nested as the
    term nests: `IF(?__t = 1, TRIPLE(?a, ex:p, TRIPLE(?b, ex:q, ?c)), …)`, the predicate `rdf:type` as an
    IRI. Not as `<<( ?a ex:p ?b )>>`, which SPARQL 1.2 also allows in an expression (`ExprTripleTerm`):
    Jena 5.6.0 evaluates that form as unbound inside a subquery that does not project its variables, as
    the unpivot's does not (measured 2026-11-29 on a Fuseki 5.6.0 server; `TRIPLE` gives the right value
    there, and both forms do on pyoxigraph 0.5.12).
- **TT-1.8** [since vNEXT] **Run.** `Runner` handles a row whose values include triple terms. It
  instantiates R's templates into triples whose object is a triple term, and passes them to the backend.
  - An instantiated triple that is not legal RDF is skipped, as SPARQL skips it in a template
    (`run.well_formed`). This now holds inside a triple term, at any depth: its subject must be an IRI or
    a blank node, and its predicate an IRI.
  - **oxigraph** stores them (measured 2026-11-13: `INSERT DATA` with a triple term). The backend turns a
    `TripleTerm` into an `ox.Triple` and back.
  - **rdflib** is refused for a `sparql12` rule base anyway (TGT-1-E2).
  - **fuseki:** a SPARQL 1.2 JSON result of type `triple` is read as a triple term, where BE-3.5 refused
    it (BE-3-E5): `[changed vNEXT]` of BE-3.5. A triple term in a request is written `<<( s p o )>>`, each
    component in N-Triples form (`term_text`). The
    format was measured on a Fuseki 5.6.0 server on 2026-11-14 (BE-3.16). The N-Quads `dataset()`
    downloads hold `<<( … )>>`, which rdflib cannot parse; `rdfio.parse` reads them (TT-1.9).
  - The history (RUN-4) records such quads like any other.

### How files are read

- **TT-1.9** [since vNEXT] [changed vNEXT: decided 2026-11-29 (Q-15); it was an open question] **Loading.**
  Every TriG, Turtle, N-Triples and N-Quads parse sparqlrules makes goes through `rdfio.parse` (TT-1.12):
  - rule files (RB-1.3) and reference data (RB-1.6);
  - the TriG check of `sparqlrules check` (CLI-2.22);
  - the import closure and vocabulary of the checks (VAL-5);
  - the ontology index and the gist core download (LOC-4);
  - conformance inputs and expected results (CONF-3.3);
  - the data a backend is given as text, and the oxigraph and Fuseki dumps (`dataset()`,
    `default_graph()`, BE-1, BE-3.14);
  - `validation/verify.py`.

  Other formats (RDF/XML, JSON-LD) are read by rdflib as before. SHACL validation is unchanged: pyshacl
  is only given the default graph of a rule file (VAL-5), and triple terms sit in pattern graphs.
- **TT-1.12** [since vNEXT] **`rdfio.parse(graph, source=None, *, data=None, format, base=None)`.**
  - It reads a path (`source`) or a text (`data`) into `graph`, a `Graph` or a `Dataset`, and returns
    `graph`. `format` is `trig`, `turtle`, `nt` or `nquads`.
  - **rdflib first.** It parses with rdflib's own parser into a new graph of the same class. If that
    succeeds, it adds the triples (with their graphs, for a Dataset) to `graph` and binds the file's
    prefixes there, as rdflib's parser would. So every file rdflib reads today reads exactly as
    before: the same terms, blank nodes, prefixes and messages.
  - **pyoxigraph only when rdflib fails.** If rdflib raises, the source is read with `pyoxigraph.parse`
    (base IRI: `base`, else the file's `file:` URI as rdflib uses it).
    - Each term is converted to rdflib's.
    - A literal whose datatype is `xsd:string` becomes a plain literal. pyoxigraph does not tell an
      explicit `"x"^^xsd:string` from `"x"` (the same term in RDF 1.1), so both read as `"x"`.
    - Language tags come as pyoxigraph gives them, lowercased (`"x"@EN` reads as `"x"@en`, which
      RDF 1.2 allows).
    - Blank nodes get fresh labels per parse.
    - A triple term becomes a `TripleTerm` (TT-1.13).
    - The prefixes are bound after the quads, in file order.
    - A literal with a base direction (`"x"@en--ltr`) raises `ValueError("a directional language tag
      is not supported: …")`, since rdflib has no term for it.
  - If pyoxigraph fails too, **rdflib's exception is raised**, so the message for a file that is not
    valid TriG is the one it is today.
  - These two normalizations therefore apply only to a file that uses RDF 1.2 syntax (or that rdflib
    cannot read for another reason). In such a file, write a string constant as a plain `"x"` and a
    language tag in lowercase.
- **TT-1.13** [since vNEXT] **`rdfio.TripleTerm(s, p, o)`.**
  - It is an `rdflib.term.Node` and a tuple of its three components, also read as `.s`, `.p` and `.o`.
  - It is equal only to a `TripleTerm` whose components are equal, and it hashes as its tuple.
  - `n3(namespace_manager=None)` writes `<<( s p o )>>`, each component by its own `n3`, so rdflib's
    TriG, N-Quads and N-Triples serializers write it in RDF 1.2 syntax.
  - Among other kinds of node it sorts after blank nodes and IRIs and before literals, which rdflib
    always sorts last; among triple terms, by its components.
  - `rdfio.atoms(triple)` yields the components of a triple, depth first, with every `TripleTerm`
    replaced by its own atoms. Each check that walks a triple's terms walks its atoms (TT-1.4).

  **The spike that decided it (2026-11-29; rdflib 7.6.0, pyshacl 0.40.1, pyoxigraph 0.5.12, oxrdflib 0.5.0, in a
  scratch virtualenv; nothing in `src/` changed).**
  - (a) **No released rdflib reads RDF 1.2.** 7.6.0 is the newest release on PyPI, pre-releases included;
    its TriG parser still fails with `BadSyntax` on `<<(`. RDF 1.2 is on the plan for an rdflib 8.0.0,
    announced on the rdflib-dev list in September 2024, with no release or date. No rdflib plugin on PyPI
    adds it, except oxrdflib (below).
  - **oxrdflib 0.5.0** (rdflib parsers backed by pyoxigraph) parses TriG 1.2. It puts a triple term into
    the rdflib graph as a plain Python tuple, not an rdflib node. Run with every parse of the test suite
    routed through it, 18 tests fail:
    - it does not bind the file's prefixes, so the compiled text writes full IRIs and its PREFIX lines change;
    - it gives a plain string an explicit `xsd:string`, which rdflib's query engine then does not match
      against plain strings (the rdflib row of the sparql-engines skill), so 10 conformance cases fail
      on the rdflib backend.
  - (b) **A loader of our own on pyoxigraph** (about 80 lines, prototyped):
    - it reads with `pyoxigraph.parse` and converts each term to rdflib's;
    - it binds the file's prefixes after the parse, in file order, as rdflib's TriG parser does;
    - it writes a plain string as a plain literal, and gives each parse fresh blank-node labels;
    - it represents a triple term as `TripleTerm`, a subclass of `rdflib.term.Node` and `tuple`, whose
      `n3()` writes `<<( s p o )>>`.

    Measured with every TriG, Turtle, N-Triples and N-Quads parse of the suite routed through it
    (1,612 parses):
    - pytest gives 808 passed, 9 skipped, the same as rdflib;
    - the listing and every rule's `compile` and `select` text are byte-identical to rdflib loading, for
      every example and conformance rule set under the three dialects and both `sparql11` and
      `sparql12` (570 rule bases, 324 refusals with the same message);
    - the 356 example and conformance files load in 0.17 s, against 0.26 s for rdflib's parser.

    With triple terms, on a reifier rule and data written in TriG 1.2:
    - rdflib's TriG, N-Quads and N-Triples serializers write `TripleTerm`s as `<<( … )>>`, and the output
      reads back with pyoxigraph to the same quads;
    - rdflib's SPARQL engine matches and returns them;
    - pyshacl 0.40.1 validates a graph holding one and reports it conforms. Rule validation only ever
      gives pyshacl the default graph, where the rule descriptions are (VAL-5), and triple terms sit in
      pattern graphs.
    - `RuleBase` refuses the rule: the variables inside the triple term are not collected
      ("the construct pattern reads ?org, which nothing binds"). This is TT-1.4, to implement.
    - `queries/empty_interface.rq` flags the rule as sharing nothing between L and R. It is a SPARQL
      query, which cannot see inside a triple term, so it needs the same change (TT-1.4).
    - The oxigraph backend's `to_ox` and `from_ox` need a case for `ox.Triple` (TT-1.8).
  - **The options** put to the developer (R-19), as measured:
    1. the loader of our own, for every parse: rule files, data, conformance files, test helpers, and
       the Fuseki and oxigraph result dumps. It adds no new dependency (pyoxigraph is already one), and
       rdflib stays the graph model.
    2. the same loader, only where a triple term can appear. This means two parsers, which could give
       different results for the same file.
    3. oxrdflib. This is a new dependency, and it would still need wrapping to restore prefixes,
       plain strings and a node type.
    4. wait for an rdflib release that reads RDF 1.2. Phase 3 stops here, and RB-6.3 keeps refusing
       triple terms.
- **TT-1.10** [since vNEXT] **Comparison.** The conformance comparison (CONF-3.3) compares a triple term
  structurally. Two triple terms are equal when their subjects, predicates and objects are equal under
  CONF-3.3's rules, applied recursively, with one exception: **no** numeric tolerance inside a triple
  term. The comparison inside a triple term is by RDF term, since a new comparison need not inherit
  CONF-3.B1's tolerance. Blank nodes are compared by label, as CONF-3.3 does.

### Vocabulary

- **TT-1.11** [since vNEXT] **No new term.** No `srul:` or `spat:` term is added for triple terms. Two
  `spat:` definitions that name triple positions are widened in SparqlPatterns (see below).

## Specifications

### Examples (TriG 1.2)

```trig
PREFIX ex: <https://example.org/>
PREFIX v:  <https://example.org/rules/var/>

# L: a claim recorded with its source
ex:ClaimL { v:r rdf:reifies <<( v:who ex:worksFor v:org )>> . v:r ex:source v:src . }
# R: the claim, asserted when its source is trusted (a filter or a pattern on v:src elsewhere)
ex:ClaimR { v:who ex:worksFor v:org . }
```

The same match written with TriG's reifier shorthand: `ex:ClaimL { << v:who ex:worksFor v:org ~ v:r >>
ex:source v:src . }`. Compiled under `sparql12`:

```sparql
VERSION "1.2"
...
    ?r rdf:reifies <<( ?who ex:worksFor ?org )>> .
    ?r ex:source ?src .
```

### What is refused where

| Input | `sparql11` | `sparql12`, `srl` |
|---|---|---|
| `?s ex:p <<( ?a ex:q ?b )>>` in a pattern | RB-6.124 | accepted |
| `<< ?a ex:q ?b >> ex:source ?s` (no reifier: a blank node) | RB-6.65 | RB-6.65 |
| a triple term as a `spat:oneOf` member | RB-6.30 | RB-6.30 |

## SparqlPatterns (R-20)

SparqlPatterns has a branch `feature/sparql12-targets`, from `develop` (`6116017`, 2026-11-29), with the two
widened definitions below, agreed by the developer (Q-15); this repository's tests pass against it. What it implicates (read
2026-11-13, SparqlPatterns `develop` as of that day):
- `spat:SparqlPattern`'s `skos:definition` says "each [triple] contains an instance of a SparqlVariable
  in at least one of the subject-predicate-object positions". Its scopeNote is to say that a variable
  inside a triple term in one of those positions counts.
- `spat:LiteralVariable`'s definition says it "sits in the object position of a pattern triple". This is
  to read "or of a triple term inside one".
- Both are a widened wording, not a new meaning for an existing rule file. Still, they are definitions,
  so the developer agrees the wording first (R-7, R-19).
- `SparqlPatternsShapes.ttl`: no shape constrains the triples inside a pattern graph today, so no shape
  changes. `spat:oneOf` members stay `sh:IRIOrLiteral`.
- SparqlPatterns' `validation/` and `queries/` read TriG with rdflib's parser alone, so they could not read
  an example holding a triple term. No example is planned there.

## Errors and warnings

RB-6.124 (a triple term under `sparql11`), with RB-6.3, RB-6.30 and RB-6.65 as above. No warnings.

## Usage

A rule base with triple terms is built with `target="sparql12"` (or `target = "sparql12"` in
`sparqlrules.toml`) and run on oxigraph or Fuseki (both measured, TT-1.8). The guide for rule writers is
`documentation/triple-terms.md`; `examples/triple-terms/` holds three worked rules (claims accepted by
source, accepted or flagged by confidence, a derivation recorded with a minted reifier), whose results
`tests/test_examples.py` checks against hand-worked values and whose files `validation/verify.py` checks
(section 10).

## Implementation map

| ID | File | Symbol |
|---|---|---|
| TT-1.1, TT-1.2 | `src/sparqlrules/rulebase.py` | `_check`, `_refuse_triple_terms` (RB-6.124, after RB-6.65), `_load_for_each` |
| TT-1.3 | `src/sparqlrules/rulebase.py` | `_load_enums` (RB-6.30) |
| TT-1.4, TT-1.5 | `src/sparqlrules/rulebase.py`; `src/sparqlrules/validate.py` | `part_vars`, `_check`, the variable-namespace check, `_roles`, `_mint_candidates`, `items`; `empty_interface` |
| TT-1.6 | `src/sparqlrules/rulebase.py` | `_keys` (unchanged: the outer predicate) |
| TT-1.7 | `src/sparqlrules/rulebase.py`, `emit.py` | `term`, `uses_triple_terms`, `prologue`, `expr_term` (the unpivot), `_join_order`, `_selectivity` |
| TT-1.8 | `src/sparqlrules/run.py`, `backends/oxigraph.py`, `backends/fuseki.py` | `_instantiate`, `well_formed`; `to_ox`, `from_ox`; `term_text`, `from_json` |
| TT-1.9, TT-1.12, TT-1.13 | `src/sparqlrules/rdfio.py` and every parse listed in TT-1.9 | `parse`, `TripleTerm`, `atoms`, `inner_triples` |
| TT-1.10 | `src/sparqlrules/conformance.py` | `quads` (unchanged: a triple term compares as a term) |
| CONF-2.15 | `src/sparqlrules/conformance.py` | `_run_case` |

## Testing

- conformance cases under `validation/conformance/tripleTerms/` (feature `tripleTerms`), with
  `expected.trig` worked out by hand in TriG 1.2, each refused under `sparql11` through its `[sparql11]`
  table (CONF-2.15):
  - match a reifier and its triple term;
  - write a triple term;
  - a negative condition on a reified statement;
  - a minted reifier;
  - a literal variable inside a triple term;
  - a nested triple term;
  - refusals RB-6.124 (under `sparql11`) and RB-6.65 (reifier left out);
- `tests/test_triple_terms.py`:
  - the `VERSION "1.2"` label (TGT-1.6), and the text of a triple term in each place TT-1.7 lists, the
    unpivot's `TRIPLE(…)` included;
  - the compiled updates of every `tripleTerms/*` result case run in the store (generic and jena);
  - a rewrite deleting a triple that holds a triple term;
  - the checks that walk inside triple terms (TT-1.4), the `spat:oneOf` refusals (TT-1.3), RB-6.124 in
    each kind of pattern, `items` refusing;
  - the empty-interface check, `well_formed`, dependencies (TT-1.6), Fuseki's `term_text` and
    `from_json`, the history;
  - the comparison of TT-1.10, with triple terms that differ only inside.
  - a `srul:forEach` item that is a triple term, read through the runner's backend and written into the
    VALUES row (TT-1.7).
- `tests/test_rdfio.py` (TT-1.12, TT-1.13):
  - a file rdflib reads gives the same terms, prefixes and blank-node structure as rdflib's own parser,
    an explicit `^^xsd:string` and an upper-case language tag included;
  - a TriG 1.2 file falls back to pyoxigraph and gives `TripleTerm`s, nested ones included;
  - the two normalizations of the fallback;
  - a directional language tag is refused;
  - a file neither parser reads raises rdflib's exception;
  - `TripleTerm` equality, hashing, `n3`, ordering and `atoms`;
  - rdflib's serializers write it, and the text reads back to the same quads.
- the suite and every compiled text unchanged (compared over every example and conformance rule set,
  three dialects and both SPARQL targets, before and after each commit).

## Suspected bugs

1. **Fixed in vNEXT** (Q-16: such a text now announces `VERSION "1.2"`, TGT-1.6). **TT-1.2 — under `sparql11`, an item that is a triple term is written into SPARQL 1.1 text.** RB-6.124
   refuses a triple term written in a pattern, but a variable may still bind one from the data: a
   `srul:forEach` pattern `v:r rdf:reifies v:t` gives items whose `?t` is a triple term. `compile(rule,
   item)` and the script then write that item's VALUES row with `<<( … )>>` and no `VERSION` line, which is
   not SPARQL 1.1. Measured 2026-11-29: under `sparql11` the runner still runs it on oxigraph and rdflib
   (oxigraph reads the 1.2 syntax; rdflib takes the row as bindings, not text), so results are right
   there; a SPARQL 1.1 store given the text would reject it. Refusing would change what runs today
   (R-7); the developer chose to announce `VERSION "1.2"` for such an item (Q-16). Low (F-33).
2. **Fixed in vNEXT** (review, 2026-11-30, Q-19). **RB-4.20 — a `srul:orderBy` key bound to a triple term
   crashed `sort_items`** with `AttributeError: 'TripleTerm' object has no attribute 'toPython'`, on oxigraph
   and rdflib. It now sorts as TT-1.13 orders triple terms. Low.
3. **Fixed in vNEXT** (review, 2026-11-30, Q-19). **TGT-1.6 — on rdflib, an aggregating rule given a
   triple-term item** raised pyparsing's `ParseException: … found 'VERSION'`, since the item is written into
   that rule's text (RUN-2) and rdflib reads no SPARQL 1.2. It is now refused with TGT-1-E3. Low. The
   re-review found the same error for an item whose triple term the rule does not use: the text announced
   `VERSION "1.2"` for every item holding one, against TGT-1.6, which says *writes*. Now only the item
   variables the text writes decide the label (`Emitter.written`), and rdflib runs such a rule.
