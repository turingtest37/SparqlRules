# SparqlRules

Rules for knowledge graphs, written as RDF: *when a graph pattern fires, and what happens to the
graph when it does*. This repository holds everything needed to write and run them:

1. **The rule vocabulary** (`srul:`, in [`ontologies/`](ontologies/)): `srul:Rule`,
   `srul:RuleSet`, the three rewrite modes, application strategies, filter and negative
   conditions, bindings, aggregations and graph scoping, plus SHACL shapes for all of them.
2. **The `sparqlrules` compiler** (a Python package, in [`src/sparqlrules/`](src/sparqlrules/)):
   it compiles rules to SPARQL 1.1, or to SPARQL 1.2 with RDF 1.2 triple terms, or to SPARQL 1.2 RL
   (both unreleased), runs them on pyoxigraph, rdflib or Fuseki, and checks an application's rules.
3. **Examples** (in [`examples/`](examples/)): one per feature, plus a realistic worked job.

It sits on top of [SparqlPatterns](https://github.com/turingtest37/SparqlPatterns), which defines
the pattern language itself: `spat:SparqlPattern`, `spat:SparqlVariable`, IRI minting, and
source maps. A pattern is a graph; a rule is what turns two patterns into a function from
graphs to graphs.

| Lives in | Prefix | Answers | Terms |
|---|---|---|---|
| SparqlPatterns | `spat:` | *What does this graph look like?* | `SparqlPattern`, `SparqlVariable`, `LiteralVariable`, `iriTemplate`, `TemplateSlot`, `oneOf`, `SourceMap`, `TabularDataSource`, … |
| **this repo** | `srul:` | *When does it fire, and what does it do?* | `Rule`, `RuleSet`, `rewriteMode`, `strategy`, `hasNegativeCondition`, `hasFilterCondition`, `hasBinding`, `hasAggregation`, `Expression`, `forEach`, `inGraph`, … |

## Getting started

SparqlRules reads the SparqlPatterns ontology from a checkout beside it, so clone both into the
same directory:

```bash
git clone https://github.com/turingtest37/SparqlPatterns.git
git clone https://github.com/turingtest37/SparqlRules.git
cd SparqlRules
python3.12 -m venv .venv && .venv/bin/pip install -e '.[test]'

.venv/bin/python -m pytest                     # unit tests, examples, conformance suite
.venv/bin/python validation/verify.py          # the vocabulary, its shapes and its examples
.venv/bin/python examples/lab-safety/run.py    # a worked job, end to end
```

To keep SparqlPatterns somewhere else, set `SPARQLPATTERNS_DIR` to its checkout.

## A rule, and what it becomes

A rule names two patterns and a mode. The patterns are named graphs, and each pattern's IRI
is also the name of the graph that holds its triples:

```turtle
# from examples/example_rewrite_rule.trig; variable declarations omitted
:FlattenIdentifier a srul:Rule ;
    srul:hasMatchPattern     :FlattenIdentifier_L ;
    srul:hasConstructPattern :FlattenIdentifier_R ;
    srul:rewriteMode         srul:_RewriteMode_rewrite .

:FlattenIdentifier_L {
    v:_P a gist:Person ; gist:isIdentifiedBy v:_I .
    v:_I a gist:ID ; gist:containedText "?idText"^^spat:var .
}
:FlattenIdentifier_R {
    v:_P a gist:Person ; ex:employeeNumber "?idText"^^spat:var .
}
```

Each term has a fixed meaning. The last column says what the `sparqlrules` compiler does with it.

| Term | Meaning | `sparqlrules` compiles it to |
|---|---|---|
| `srul:hasMatchPattern` | L: one or more patterns matched against the source, joined as a conjunction, each in its own `srul:inGraph` | the `WHERE` body, one `GRAPH` group per scoped pattern |
| `srul:hasConstructPattern` | R, the pattern instantiated into the result | the `INSERT` template |
| `srul:rewriteMode srul:_RewriteMode_construct` | pure function: the result is f(G), in a graph of its own that holds nothing else | `INSERT { GRAPH <g> { R } } WHERE { L }`; R must name a constant `<g>`, which the runner clears once per run, just before the first rule that writes it |
| `srul:rewriteMode srul:_RewriteMode_assert` | inference: G ∪ f(G) | `INSERT { R } WHERE { L }`, adding only what is not there yet |
| `srul:rewriteMode srul:_RewriteMode_rewrite` | in-place edit: L∖I removed, R∖I added | `DELETE { L∖I } INSERT { R∖I } WHERE { L }` |
| `srul:hasNegativeCondition` | a pattern that must *not* match | `FILTER NOT EXISTS { … }`, after any mint `BIND` |
| `srul:hasFilterCondition` → `srul:filterText` | a comparison no pattern can express | `FILTER( <text> )` |
| `srul:hasFilterCondition` → `srul:filterExpression` | the same test as an expression tree (`srul:_Function_lessThan`, `_lessThanOrEqual`, `_and`, …). A condition has a `filterText` or a `filterExpression`, never both | the same `FILTER`, after the bindings |
| `srul:hasBinding` → `srul:bindText`, `srul:bindsVariable` | a value computed from the match (a slug, a normalised key, a hash) that R, a filter or a mint slot can use | `BIND((<text>) AS ?v)`, after L and `VALUES`, before any mint, in dependency order |
| `srul:hasBinding` → `srul:bindExpression` | the same computed value as an expression tree: a `srul:function` (`srul:_Function_add`, `_multiply`, `_if`, `_roundHalfAwayFromZero`, …) applied to `srul:args`, each a declared variable, a literal or another expression. A binding has a `bindText` or a `bindExpression`, never both | the same `BIND`, its text generated from the tree |
| `srul:hasAggregation` → `srul:aggregateFunction`, `srul:aggregatesVariable`, `srul:bindsVariable` | a value folded across all matches: `srul:_Aggregate_sum`, `_count`, `_min`, `_max`, `_avg`. Grouped by every variable the rest of the rule reads; applied `Once` | `{ SELECT ?g… (SUM(?x) AS ?t) WHERE { L } GROUP BY ?g… }` |
| `spat:oneOf` on a variable | a closed list of values | `VALUES ?v { … }`, members sorted: a constraint where L binds the variable, a generator where only R, a slot, a binding or a filter reads it, and inside a negative condition that alone reads it |
| `spat:requiresDatatype` on a literal variable | the datatype its value has, or one derived from it | `FILTER(DATATYPE(?v) IN (…))` where the variable is bound; a computed value of another type is a run-time error naming the rule |
| `srul:ArchivingRule` → `srul:archivesGraph`, `srul:archiveIriTemplate` | a rule-set step that copies a graph into a new graph named from the run's time (`{timestamp}`, UTC, `YYYYMMDDTHHMMSSZ`) | `ADD SILENT GRAPH <g> TO GRAPH <copy>`, then `prov:wasDerivedFrom` and `prov:generatedAtTime` for the copy; its place in the set says whether it keeps the output before or after a refresh |
| `srul:sourceReference` | where the rule came from: legacy source lines, a regulation's clause | an annotation; not compiled, allowed on any node |
| `srul:inGraph` on L or a condition | where the pattern is read | `GRAPH ?g` or `GRAPH <g>`; without it, the default graph |
| `srul:inGraph` on R | where the output is written | `INSERT { GRAPH <g> { … } }` |
| `srul:strategy` | `srul:Once` (the default) or `srul:ToFixpoint` | how many passes the runner makes |
| `srul:maxIterations` | the fixpoint budget, required with `ToFixpoint` | a hard stop; reaching it is an error |
| `srul:RuleSet` + `gist:OrderedMember` / `gist:sequence` | an ordered job: rule B reads what rule A writes | the declared order, checked against what each rule reads and writes. With no rule set, the order is derived from those dependencies |
| `srul:RuleSet` + `srul:forEach`, `srul:orderBy` | items processed one at a time, in order, each seeing what the ones before it changed: a running total, first come first served | the item pattern is matched once and sorted; then, per item, each member rule runs with a `VALUES` clause binding the item |

I, the interface, is never declared. It is derived: the variables shared by L and R.
[`queries/derived_interface.rq`](queries/derived_interface.rq) lists it, and
[`queries/empty_interface.rq`](queries/empty_interface.rq) finds rules where it is empty,
which is usually a modelling error.

## Examples

**Start with [`examples/lab-safety/`](examples/lab-safety/)**: a clinical-trial monitoring job,
meaning a rule set with a filter, a mint, a guard, and a destination graph. Its README shows
the SPARQL the compiler produces and the results of running the set twice.

**Rules about statements**, with RDF 1.2 triple terms: [`examples/triple-terms/`](examples/triple-terms/)
reads claims with their sources and confidence, accepts some, flags the rest, and records which claim
each derived fact came from. The guide is [`documentation/triple-terms.md`](documentation/triple-terms.md).

[`examples/README.md`](examples/README.md) lists the single-feature examples, what each teaches,
and which ones the compiler runs. It also lists the conventions rules must follow to compile:
variables in their own namespace, every literal variable declared, and patterns scoped to the
graph they read.

## The compiler

- **Compile.** Each rule becomes one SPARQL 1.1 update that stands alone. The WHERE clause is
  planned: triples in join order, each filter, binding, mint and negative condition written as
  soon as what it reads is bound. The AllegroGraph dialect adds the pragma that keeps that
  order; the Jena dialect writes an assert as a plain `INSERT { R } WHERE { ... }`.
- **Run**, on [pyoxigraph](https://pyoxigraph.readthedocs.io), rdflib, or an
  [Apache Jena Fuseki](https://jena.apache.org/documentation/fuseki2/) server. Bindings come from
  `srul:bindText` or `srul:bindExpression` trees, aggregations from `srul:hasAggregation`,
  and minting from `spat:iriTemplate` or `spat:isMintedBy`.
- **Statements about statements** (unreleased). Under `target = "sparql12"` a pattern may hold an
  RDF 1.2 triple term, `<<( ?who ex:worksFor ?org )>>` or TriG's `<< … ~ v:claim >>`, with variables
  inside, so a rule can read and write claims, their sources and their provenance. Files in RDF 1.2
  syntax are read with pyoxigraph, where rdflib cannot; everything else as before. See
  [`documentation/triple-terms.md`](documentation/triple-terms.md).
- **SPARQL-RL** (unreleased). Under `target = "srl"` a rule base that only adds to the default graph
  compiles to one SPARQL 1.2 RL rule set, for a rules engine; one SPARQL-RL cannot express is refused
  with every reason. Compile-only. See [`documentation/sparql-rl.md`](documentation/sparql-rl.md).
- **Chain.** A rule may write a graph minted from a template (`srul:inGraph` naming the
  variable is enough), and a later rule may read it through the same pattern: where a match
  pattern reads a variable with a template, the variable is matched, and each match is kept
  only if the IRI is the one the template mints from the slot values the match found. The
  dependency check and the runner know that such a variable names only graphs its template
  could mint, so a rule writing `…/clean/{id}` graphs does not feed one reading `…/master`.
- **Refuse.** A rule base that would quietly do the wrong thing is refused, naming the rule:
  - a `srul:`, `spat:` or `gist:` property the compiler does not implement, on a node that
    would otherwise ignore it (`spat:instructionText` among them);
  - two values for a property that takes one;
  - an undeclared or misspelt variable;
  - an IRI template that is relative, or whose slots could run together;
  - a binding or filter that reads what nothing binds;
  - filter text that could change the query around it;
  - a declared order that runs a rule before one it reads from;
  - two items that tie on `srul:orderBy`.
- **Check** an application's rules with `sparqlrules check`, driven by its `sparqlrules.toml`:
  - the imports resolve to local files;
  - every `srul:`, `spat:` and `gist:` term used is declared;
  - the rules conform to both shape files;
  - no rule has an empty derived interface;
  - the rules compile;
  - the generated files are current;
  - each rule base broken on purpose is refused;
  - the application's own checks pass.

  It also warns when the vocabularies have moved since `sparqlrules.lock`.

### Using it from an application

An application keeps its rules and its tests; everything else comes from here. See
[`documentation/app-layout.md`](documentation/app-layout.md) for the layout and the
`sparqlrules.toml` an application needs.

```bash
python3.12 -m venv .venv && .venv/bin/pip install -e ../SparqlRules
.venv/bin/sparqlrules check                # every check sparqlrules.toml asks for
.venv/bin/sparqlrules golden --write       # regenerate the generated files after changing the rules
.venv/bin/sparqlrules compile billing      # the compiled SPARQL for one ruleset
.venv/bin/sparqlrules pin                  # record the vocabulary versions the checks passed with
```

```python
import sparqlrules
from sparqlrules.manifest import load

rs = load().ruleset("billing")             # the application's sparqlrules.toml
rb = rs.rulebase()                         # loaded and checked; a sparqlrules.RuleError if refused
out = sparqlrules.run_graph(rb, data, backend=rs.backend)   # an rdflib Graph after the rules ran
print(rb.compile(rb.rules[0]))             # one rule's SPARQL
# run_graph(..., now=datetime(..., tzinfo=timezone.utc)) fixes the time an archiving rule's copy
# is named from; by default it is the time of the run
```

### Where the vocabularies come from

The `srul:` vocabulary comes from the SparqlRules checkout the package is installed from, and
the `spat:` vocabulary from the SparqlPatterns checkout beside it. Applications hold no copies
and no catalogs. gist core is downloaded once from its resolvable IRI,
`https://w3id.org/semanticarts/ontology/gistCore<version>`, into `~/.cache/sparqlrules`, and
stands in for whatever gist core version an ontology imports. Each application says in
`sparqlrules.toml` which version that is. `sparqlrules pin` records each repository's commit,
whether its working copy had uncommitted changes, and a hash of every file read;
`sparqlrules check` then lists what has moved since. Environment variables point elsewhere:
`SPARQLRULES_DIR`, `SPARQLPATTERNS_DIR`, `GIST_CORE` (a local gist core file), and
`SPARQLRULES_CACHE`.

### Backends

| | pyoxigraph | rdflib | Fuseki (Jena 5) |
|---|---|---|---|
| Speed | fast store; each query is parsed afresh | slow store; queries prepared once | a server; rules run in it as updates, sent in batches |
| Arithmetic | 18 fraction digits, division truncates, `ROUND` per the SPARQL spec; integers within 64 bits | Python `Decimal`, 28 significant digits; `ROUND` per the SPARQL spec; some result datatypes differ from SPARQL's | 24 fraction digits, division rounds, `ROUND` per the SPARQL spec |

A ruleset chooses its backend in `sparqlrules.toml`: `oxigraph`, `rdflib`, or
`fuseki:<dataset URL>` (`fuseki` alone reads the URL from `$SPARQLRULES_FUSEKI`).
`srul:_Function_roundHalfAwayFromZero` compiles to `IF(x < 0, -ROUND(-x), ROUND(x))`, whose value
every backend agrees on (rdflib types a negative result as an integer). Where the backends' arithmetic
differs, and what a rule does when a computation fails, is in
[`documentation/numeric-model.md`](documentation/numeric-model.md). pyoxigraph 0.4.11
to 0.5.11 had a bug where zero times a fractional decimal left the variable unbound; the package
requires 0.5.12 or later, and the conformance case `bindExpression/multiply-zero` guards it.

On Fuseki the data stays in the server. Each rule runs there as its compiled update, and the
updates are held back and sent as one request just before the next read: every request is a
write transaction, and a TDB2 commit costs more than a small rule (200 `srul:forEach` items:
30 s one by one, 0.5 s batched). A rewrite whose change must be counted (`ToFixpoint`, or with
a log) runs as a SELECT, its change sent back in one request. Use `dialect = "jena"` with it:
Jena keeps a set of quads, so the general INSERT's "only what is not there yet" guard costs and
buys nothing (100,000 drugs on TDB2: 18.6 s general, 4.1 s plain, 65 s as SELECT and apply).
Configure the dataset with `tdb2:unionDefaultGraph false`, as is the default: a union default
graph makes a pattern with no `srul:inGraph` match every graph. See `backends/fuseki.py`.

## What the rules mean

### Where the Datalog fragment ends

Part of what `srul:` rules can say is a logic program: assert rules over the default graph, with
negative conditions and aggregations, mean what the same rules mean in SPARQL 1.2 RL, the W3C's
Datalog-style rules language, with three stated exceptions, and the `srl` target writes them in it. Rewrite and Construct modes, named
graphs, `srul:forEach` and the rest are outside that line: there `srul:` is a graph-transformation
language with a meaning of its own. [`documentation/datalog-fragment.md`](documentation/datalog-fragment.md)
says where the line runs and why; `sparqlrules compile --target srl` tells you which side a rule base is on.

### Rules beside OWL reasoning

A negative condition is negation as failure: "no such triple" means "no such triple in the store when
the rule runs". That is a closed-world reading. OWL reads the world as open, so a reasoner may later
entail a triple that makes a condition match, and a conclusion a rule drew without it stays. Rules see
what is in the store, nothing more: if they should see entailments, materialise them (run the reasoner
and add its inferences) before the rules run. Running assert rules again after the data changes adds
what is newly true, but never withdraws a conclusion drawn from an absence that has since been filled;
only a Rewrite or a Construct rule removes what it wrote.

## Validation

| Command | Checks |
|---|---|
| `python -m pytest` | the compiler's unit tests, the examples, and the conformance suite on every backend; Fuseki too when `SPARQLRULES_FUSEKI_TEST` names a dataset the tests may empty |
| `sparqlrules conformance` | the conformance suite alone, with a summary |
| `python validation/verify.py` | the vocabulary, its shapes and its examples (needs rdflib and pyshacl) |

[`validation/conformance/`](validation/conformance/README.md) says what each `srul:` term
means as runnable cases: a rule base, its input, and the dataset expected afterwards.

`verify.py` parses everything and checks that:
- the vocabulary declares no instances of its own terms;
- every good example conforms to the shapes;
- the invalid example fails with every expected finding;
- the derived interface comes out right;
- the minting, rewrite, negative-condition, `oneOf`, aggregation and lab-safety examples do
  what their comments claim.

Rules also declare `spat:` variables and mints, whose shapes live in SparqlPatterns. Both
`verify.py` and the compiler load `SparqlPatternsShapes.ttl` from the SparqlPatterns checkout
alongside this repo's [`SparqlRulesShapes.ttl`](ontologies/SparqlRulesShapes.ttl).

The shapes check what SHACL can see from a rule's own triples. Some checks need a tokenizer or
both pattern graphs at once, and those are left to the compiler:
- balanced parentheses and bound variables in a `srul:filterText`;
- a graph variable in R that L never binds;
- a rule listed twice in one set;
- each function's arity, and every IRI argument of an expression being a declared variable;
- a variable that a rule both aggregates and reads after the fold.

Each shape's comments say which checks it leaves out.

## Namespace

| | IRI | Prefix |
|---|---|---|
| Rule vocabulary | `https://w3id.org/sparqlrules/ns/` | `srul:` |
| Ontology | `https://w3id.org/sparqlrules/ontology/SparqlRuleDefinitions` | |
| Shapes | `https://w3id.org/sparqlrules/ontology/SparqlRulesShapes/` | `sruls:` |
| Imports | `https://w3id.org/sparqlpatterns/ontology/SparqlPatternDefinitionsX.x.x` | `spat:` terms |

The `srul:` IRIs resolve once the `sparqlrules` redirect is registered at
[w3id.org](https://w3id.org). [`ontologies/catalog-v001.xml`](ontologies/catalog-v001.xml) resolves
every import locally for Protégé and the OWL API, assuming SparqlPatterns is checked out beside
this repo.

The rewrite-mode individuals are `srul:_RewriteMode_construct`, `_assert` and `_rewrite`;
their `skos:prefLabel`s are Construct, Assert and Rewrite. Strategies are the bare `srul:Once`
and `srul:ToFixpoint`.

## Adding a term

1. Define the term in `SparqlRuleDefinitions.ttl` with a `skos:scopeNote` that says what it
   deliberately cannot express.
2. Constrain it in `SparqlRulesShapes.ttl`.
3. Add a negative case to `examples/example_rule_invalid.trig` and its check to
   `validation/verify.py`.
4. Write a worked example.
5. Add conformance cases for it to [`validation/conformance/`](validation/conformance/README.md),
   with each `expected.trig` worked out by hand.
6. Support it in the compiler, until it passes the new cases.

Terms about the pattern language itself (variables, minting, sources) go in SparqlPatterns
instead.

## Layout

```
ontologies/           SparqlRuleDefinitions.ttl, SparqlRulesShapes.ttl, catalog-v001.xml
queries/              derived_interface.rq, empty_interface.rq
examples/             one example per feature; lab-safety/, a worked job; triple-terms/, rules about statements
validation/           verify.py, and conformance/, the suite of runnable cases
documentation/        app-layout.md: how an application that uses the compiler is laid out;
                      triple-terms.md: rules about statements (RDF 1.2)
tools/               migrate_namespaces.py: move an app from gistr:/gistp: to srul:/spat:
src/sparqlrules/
    rdfio.py          read RDF files: rdflib's parser, and pyoxigraph for RDF 1.2 (triple terms)
    rulebase.py       load and check rules: variables, minting, rule sets, items, dependencies
    expr.py           expression trees and text: checks and SPARQL
    emit.py           compile: plan the WHERE, write INSERT / DELETE-INSERT / SELECT / CONSTRUCT
    run.py            the Runner: rules, strategies, rule sets, items
    backends/         pyoxigraph, rdflib and Fuseki
    vocab.py          find and pin the vocabularies; download gist core
    validate.py       imports closure, declared terms, SHACL, empty interface
    manifest.py       sparqlrules.toml
    check.py          sparqlrules check
    conformance.py    sparqlrules conformance
    testing.py        helpers for an application's own checks (rules edited as a graph)
    cli.py            the sparqlrules command
tests/
```

## Moving from gistr:/gistp:

The vocabularies used to be `gistr:` <https://w3id.org/semanticarts/ns/rules/gist/> and `gistp:`
<https://w3id.org/semanticarts/ns/patterns/gist/>. To move an application's rules, tests and golden files:

```bash
python3 tools/migrate_namespaces.py path/to/app --dry-run    # list what would change
python3 tools/migrate_namespaces.py path/to/app
```

then point `.deps` at the new SparqlRules and SparqlPatterns and run `sparqlrules pin` and `sparqlrules check`.

## License

Copyright 2026 Doug Beeson.

- The software (`src/`, `tests/`, `tools/`, `validation/*.py`, `.github/`, `.claude/hooks/`) is licensed under the
  [Apache License, Version 2.0](LICENSE).
- The vocabulary, examples and documentation (`ontologies/`, `examples/`, `queries/`, `validation/conformance/`,
  `documentation/`, `specs/`, `skills/`) are licensed under
  [CC BY 4.0](LICENSE-CC-BY-4.0), the license of [gist](https://github.com/semanticarts/gist) and
  [SparqlPatterns](https://github.com/turingtest37/SparqlPatterns).
- `.claude/skills/sparql-engines/docs/` holds copies of third-party documentation, each under its own license.

See [`NOTICE`](NOTICE).
