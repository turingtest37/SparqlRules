# Conformance suite

What the `srul:` terms mean, as cases an engine can run. Each case is a small rule base, the data
it runs on, and what the data must be afterwards — or the refusal it must give. The `sparqlrules`
compiler in this repository runs the suite on both of its backends (`sparqlrules conformance`),
and any other engine for the vocabulary can run it too. A new term is done when it has cases
here and the compiler passes them.

## A case

```
validation/conformance/<feature>/<case>/
    case.toml       description, features, and expect_error or [known_failures]
    rules.trig      the rules: patterns, variables, and any srul:RuleSet
    input.trig      the data, in the default graph and any named graphs
    expected.trig   the whole dataset after the rules have run (absent when a refusal is expected)
```

`case.toml`:

```toml
description = """What the case shows, in a sentence or two."""
features = ["rewrite", "forEach"]     # the features it needs (see below)
expect_error = "tie"                  # instead of expected.trig: the refusal must contain this
run_time = "2026-10-24T22:15:30Z"     # the run's time, for a case with an archiving rule

[history]                             # run with a history under this base (needs run_time)
base = "urn:example:history:"

[sparql11]                            # rules SPARQL 1.1 cannot express (a triple term):
expect_error = "SPARQL 1.1 cannot"    # under target sparql11, this refusal instead

[known_failures]                      # an engine known to get it wrong, and why
oxigraph = "pyoxigraph 0.5.11: 0.0 * 0.044 raises an error"

[srl]                                 # under target srl (SPARQL-RL, compiled, not run), one of:
expected = "expected.srl"             #   the document, written by hand, compared without comments
refuses = "a Rewrite deletes"         #   or: the rule base is refused with this reason
compiles = true                       #   or: it compiles (no text kept)
```

Every case that expects a result has an `[srl]` table, and so does a case whose `expect_error` is
raised only when the rules run, since the `srl` target runs nothing. Write `expected.srl` by hand
from the SPARQL-RL requirements (`specs/compiler/srl-generation.md`), as `expected.trig` is written
from what the rules mean. It is compared with the compiled text after comment lines are dropped and
whitespace is collapsed.

**Passing.** The result must equal `expected.trig` triple for triple, in every graph. Numbers
are compared by value, since stores may write `2.50` as `2.5`. Expected outputs hold no blank
nodes, so no graph matching is needed. A case expecting a refusal passes when the engine
refuses, at load or while running, with a message containing `expect_error` (the `sparqlrules` compiler's wording;
an engine that words its refusals differently checks only that it refuses).

**Known failures.** A case listed under `[known_failures]` for an engine is reported XFAIL, with
the reason. If it starts passing it is reported XPASS, which fails the run until the entry is
removed. The suite does not bend to an engine's bug; it records it.

**Writing a case.** Work out `expected.trig` by hand from what the rules say. Never copy it
from an engine's output: the suite is the engines' oracle, not their transcript. Keep the data
small enough to check by eye. Choose it so that a plausible wrong reading gives a different
answer. `forEach/order`, for example, gives each transaction the balance before it, which
differs if the items run in another order or all at once. Every case that expects a result must
also conform to `SparqlPatternsShapes.ttl` and `SparqlRulesShapes.ttl`, so the suite tests the
shapes too.

## Features

An engine declares the features it supports, and skips cases that need others. Skipping a case
is not passing it. A case naming a feature that is not in this table fails, so a misspelt name
cannot hide one.

| Feature | Terms |
|---|---|
| `assert`, `rewrite` | `srul:rewriteMode` |
| `construct` | `srul:_RewriteMode_construct`: R's own graph, cleared and refilled each run |
| `multiConstruct` | several `srul:hasConstructPattern`: one R, their union, each pattern written into its own `srul:inGraph` |
| `tripleTerms` | RDF 1.2 triple terms (`<<( s p o )>>`) in patterns, rules and data in TriG 1.2; run under `sparql12`, refused under `sparql11` |
| `patternId` | a pattern's `gist:idText`, read in a match pattern with `<pattern> gist:idText "?x"^^spat:var` and answered from the rule base |
| `bindText` | `srul:Binding` with `srul:bindText` |
| `bindExpression`, `fn/<name>` | `srul:bindExpression` trees; one `fn/` per `srul:Function` used |
| `filterText`, `filterExpression` | `srul:FilterCondition` |
| `aggregation`, `agg/<name>` | `srul:Aggregation`; one `agg/` per `srul:AggregateFunction` used |
| `mint/iriTemplate`, `mint/isMintedBy` | `spat:iriTemplate`, `spat:MintingFunction` |
| `mint/read` | a match pattern reading a variable with a template: matched, and checked against it |
| `mint/graph` | a graph minted from `srul:inGraph` alone, and read by a later rule |
| `nac` | `srul:hasNegativeCondition` |
| `inGraph` | `srul:inGraph` |
| `oneOf` | `spat:oneOf`, as a constraint, a generator, or inside a negative condition |
| `requiresDatatype` | `spat:requiresDatatype`, enforced: on matched values and on computed ones |
| `archive` | `srul:ArchivingRule`; the case's `run_time` names the copy |
| `history` | a run's history (RUN-4): the case's `[history] base` turns it on, and every record is stamped with its `run_time` |
| `forEach` | `srul:forEach`, `srul:orderBy` |
| `ToFixpoint` | `srul:strategy srul:ToFixpoint`, `srul:maxIterations` |
| `ruleSet/sequence` | a declared `gist:sequence` order |
| `refuse` | rule bases an engine must refuse rather than run |
| `order/derived` | with no rule set the vocabulary leaves the order open; an engine may derive it from what each rule reads and writes |
| `check/sequence-dependencies` | an engine may refuse a declared order that runs a rule before one whose output it reads |
| `check/variable-namespace` | an engine may refuse an undeclared IRI in the variables' namespace, as a misspelling |

The last three are an engine's choices, not what the vocabulary requires: the `sparqlrules`
compiler makes them, and an engine that does not declare them skips those cases.

## Running it

From the repository root:

```bash
.venv/bin/sparqlrules conformance                 # both backends, with a summary
.venv/bin/sparqlrules conformance --backend rdflib
.venv/bin/python -m pytest tests/test_conformance.py
```
