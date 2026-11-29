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

**One decision is open (TT-1.9), and it blocks the implementation.** rdflib 7.6.0, which loads rule
files, cannot parse TriG 1.2. Everything else in this file is decided.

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
  - Datatype checks and `spat:oneOf` apply as they do anywhere else.
- **TT-1.5** [since vNEXT] **Literal variables.** A literal variable may be the object of a triple term,
  as it may be the object of a pattern triple. The existing refusals of literal variables in other
  positions apply inside triple terms too.
- **TT-1.6** [since vNEXT] **Dependencies.** A triple term is a term, not a triple of the graph: a rule
  that matches or writes `s p <<( a b c )>>` reads or writes the key of `p` only (RB-5.2), never one for
  `b`. `rdf:reifies` is an ordinary predicate. SPARQL-RL's own dependency check matches triple terms
  component by component (SRL-1.10).

### Text and run

- **TT-1.7** [since vNEXT] **Text.**
  - A triple term is written `<<( s p o )>>`, each component as EMIT-1.1 writes a term, `a` for
    `rdf:type` included. This holds in WHERE patterns, `NOT EXISTS`, INSERT and DELETE templates,
    CONSTRUCT templates, the forEach item query and the SPARQL-RL head and body.
  - A forEach item whose value is a triple term goes into its VALUES row written the same way (SPARQL 1.2
    allows triple terms in VALUES).
  - The `sparql12` prologue then announces `VERSION "1.2"` (TGT-1.6).
- **TT-1.8** [since vNEXT] **Run.** `Runner` handles a row whose values include triple terms. It
  instantiates R's templates into triples whose object is a triple term, and passes them to the backend.
  - **oxigraph** stores them (measured 2026-11-13: `INSERT DATA` with a triple term).
  - **rdflib** is refused for a `sparql12` rule base anyway (TGT-1-E2).
  - **fuseki:** a SPARQL 1.2 JSON result of type `triple` is read as a triple term, where BE-3.5 refuses
    it today (BE-3-E5). This is a `[changed vNEXT]` of BE-3.5 in the commit that implements it. The
    format was measured on a Fuseki 5.6.0 server on 2026-11-14 (BE-3.16). The N-Quads `dataset()`
    downloads hold `<<( … )>>`, which rdflib cannot parse: TT-1.9 covers them.
  - The history (RUN-4) records such quads like any other.

### Open: how rule files with triple terms are read

- **TT-1.9** [since vNEXT] **Loading (decision open, R-19).** rdflib 7.6.0 cannot parse TriG 1.2
  (`BadSyntax`, measured 2026-11-13). Today these parse with rdflib:
  - rule files (RB-1.3);
  - reference data (RB-1.6);
  - conformance inputs and expected results (CONF-3.3);
  - SHACL validation, since pyshacl works on rdflib graphs (VAL-5);
  - `validation/verify.py`;
  - the Fuseki backend's `dataset()` and `default_graph()`, which parse the server's N-Quads (BE-3.14,
    BE-3.16).

  pyoxigraph 0.5.12 and Jena 5.6.0 parse it (measured). Before TT-1.1 to TT-1.8 are implemented, a
  spike answers two questions:
  - (a) Does a released rdflib parse and serialize TriG 1.2 triple terms, and does pyshacl run on it?
  - (b) If not, what does it cost to read files with pyoxigraph into the rule model, with a term type of
    our own for triple terms, and how is SHACL validation done for such files?

  The developer chooses from the measured answers. This requirement is then replaced by the chosen
  design, with a `[changed …]` tag. Until then, a rule file with a triple term is refused by RB-6.3
  (`not valid TriG`), as it is today.

  **Spike results (2026-11-29; rdflib 7.6.0, pyshacl 0.40.1, pyoxigraph 0.5.12, oxrdflib 0.5.0, in a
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
  - **The choice** (R-19), as measured:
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
| any triple term, until TT-1.9 is decided | RB-6.3 (rdflib cannot parse it) | RB-6.3 |

## SparqlPatterns (R-20)

SparqlPatterns is not touched by Phase 0. When TT-1 is implemented, a branch `feature/sparql12-targets`
is made there from `develop`, and this repository's tests are run against it. What it implicates (read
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
- SparqlPatterns' `validation/` and `queries/` read TriG with rdflib, so they are subject to TT-1.9 if its
  examples ever hold a triple term. No example is planned there.

## Errors and warnings

RB-6.124 (a triple term under `sparql11`), with RB-6.3, RB-6.30 and RB-6.65 as above. No warnings.

## Usage

See Specifications. A rule base with triple terms is built with `target="sparql12"` (or `target = "sparql12"`
in `sparqlrules.toml`) and run on oxigraph, or on Fuseki once TT-1.8 is measured there.

## Implementation map

Planned. Nothing is implemented yet (TT-1.9 is open).

| ID | File | Symbol |
|---|---|---|
| TT-1.1 to 1.6 | `src/sparqlrules/rulebase.py` | pattern loading, `part_vars`, `_keys`, the checks of RB-2 and RB-3 |
| TT-1.7 | `src/sparqlrules/emit.py`, `srl.py` | `term`, `triple_text` |
| TT-1.8 | `src/sparqlrules/run.py`, `backends/` | template instantiation, `from_json` (Fuseki) |
| TT-1.9 | to be decided | |
| TT-1.10 | `src/sparqlrules/conformance.py` | `quads` |

## Testing

Planned:
- conformance cases under `validation/conformance/triple-terms/`, with `expected.trig` worked out by hand
  in TriG 1.2:
  - match a reifier and its triple term;
  - write a triple term;
  - a negative condition on a reified statement;
  - a minted reifier;
  - a literal variable inside a triple term;
  - a nested triple term;
  - refusals RB-6.124 (under `sparql11`) and RB-6.65 (reifier left out);
- `tests/test_targets.py`: the `VERSION "1.2"` label (TGT-1.6), and the text of a triple term in each
  place TT-1.7 lists;
- the comparison of TT-1.10, in `tests/test_report.py` beside the other tests of `conformance`, with
  triple terms that differ only inside.

## Suspected bugs

None found while writing this.
