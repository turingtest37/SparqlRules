# sparqlrules reference

Valid for sparqlrules v0.1.0 (2026-10-29). Exact behaviour: `SparqlRules/specs/` (CLI in `specs/cli/`,
compiler in `specs/compiler/`, runner and backends in `specs/runtime/`, vocabulary in `specs/vocabulary/`).

## Install

```bash
# SparqlRules and SparqlPatterns checked out side by side
python3.12 -m venv .venv && .venv/bin/pip install -e ../SparqlRules      # in an app
python3.12 -m venv .venv && .venv/bin/pip install -e '.[test]'           # in SparqlRules itself
```

Python 3.11 or later; depends on rdflib ≥ 7.1, pyshacl ≥ 0.26, pyoxigraph ≥ 0.5.12 (0.4.11 to 0.5.11 left a
variable unbound for zero times a fractional decimal).

## Commands

`sparqlrules [-C MANIFEST] COMMAND`. Without `-C`, `sparqlrules.toml` is found in the current directory or
above. `check`, `golden`, `compile`, `pin` and `vocab` act on an app; `conformance` on the suite.

| Command | Options | Does |
|---|---|---|
| `check` | `--only STAGE,...` (`imports, terms, shacl, interface, compile, golden, negatives, extra`), `--write` | every check `sparqlrules.toml` asks for; `--write` regenerates out-of-date generated files. Prints `PASS`/`FAIL` lines and ends with `N checks: ALL PASS` or failures; exit 1 on failure. An `owl:imports` that does not resolve is a `FAIL` in `imports` (with `the vocabularies have <IRI>` when one is close), and `terms`/`shacl` fail as `not checked` until it does; a rule file that is not TriG fails its ruleset only |
| `golden` | `--write` | only the generated-files check; `--write` regenerates them |
| `compile` | `[RULESET] [--target T] [--item VAR=VALUE ...] [--script] [--unroll N] [--now TIME]`; `--target` overrides the ruleset's `target` (unreleased: `sparql11`, `sparql12` or `srl`; under `srl` it prints the SPARQL-RL document, and refuses `--script` and `--item`) | the compiled SPARQL: every rule's update; `--script` one SPARQL Update request with every rule in order, `--unroll N` repetitions of a `ToFixpoint` rule, `--now 2026-10-24T22:15:30Z` names an archive copy; `--item` binds a `srul:forEach` item (an IRI), repeatable; `--script` on a rule base with a `srul:forEach` set needs `--item` (unreleased; without one it is refused, exit 2, since the script would process every item at once), and is refused on a `srul:ToFixpoint` set holding a cascade, which only the runner computes (unreleased, exit 2) |
| `pin` | | writes `sparqlrules.lock`: each repo's commit, whether it was dirty, a hash of every file read |
| `vocab` | | prints where the vocabularies and gist core were found |
| `conformance` | `[DIR] [--backend B ...] [--dialect D] [--target T]`: `--backend` is repeatable (`oxigraph`, `rdflib`, `fuseki`); `--dialect` is one of `generic` (default), `allegrograph`, `jena`; `--target` is `sparql11` (default), `sparql12` (unreleased; rdflib is SKIP under it) or `srl` (unreleased: each case compiled once and compared as text with its `[srl]` table, reported as backend `srl`; `--backend` is refused) | runs the suite (default `validation/conformance` of the SparqlRules checkout) on each runnable backend; prints `PASS/FAIL/XFAIL/XPASS/SKIP` per case, then a shapes check; exit 1 on any FAIL or XPASS. `fuseki` uses `$SPARQLRULES_FUSEKI_TEST`, which each case empties |

## Python API

```python
import sparqlrules
from sparqlrules import RuleBase, RuleError, run_graph, run_dataset, Runner, History
from sparqlrules.manifest import load

rs = load().ruleset("billing")          # from sparqlrules.toml
rb = rs.rulebase()                      # loads and checks; raises sparqlrules.RuleError if refused
rb = RuleBase(["rules.trig"], dialect="generic")   # without an app
out = run_graph(rb, data, backend="oxigraph")       # the default graph (rdflib Graph) after the run;
                                                    # rb.reference is loaded before data
ds = run_dataset(rb, data, backend="rdflib")        # the whole Dataset, named graphs included
print(rb.compile(rb.rules[0]))          # one rule's SPARQL
# run_graph(..., now=datetime(..., tzinfo=timezone.utc)) fixes the time an archive copy is named from
```

### A history of every change (RUN-4, `[since vNEXT]`)

```python
from sparqlrules import History, Runner
h = History("urn:example:history:")            # base: an absolute IRI ending in ':', '/' or '#'
run = Runner(rb, "oxigraph", history=h)         # also run_graph(..., history=h), run_dataset(..., history=h)
run.load(data)                                  # NOT recorded: load into a staging graph and copy it in
run.run()                                       #   with a rule to give arrivals a transaction time
h.latest(run.backend)                           # highest gist:sequence, 0 if none
h.records(run.backend)                          # [Record(sequence, rule, rule_set, started, ended, actor,
                                                #         added={graph or None: {(s, p, o)}}, removed=...,
                                                #         reverts=None or the record a reversion reverts)]
h.revert(run.backend, 3)                        # take record 3 back by recording its inverse (a srul:Reversion);
                                                #   refused under a later standing change to the same triples
h.rollback(run.backend, count=1)                # erase the latest records, exactly: for mistakes and tests
```

Each application that changes the store writes one `srul:RuleApplication` into `<{base}log>`, with its
exact net change in `<{base}{n}/added/{k}>` and `<{base}{n}/removed/{k}>` (a rewrite's interface is in
neither), in the same request as the change. Numbers continue from the store's highest across runs and
Runners. While recording, every rule runs as a SELECT (on Fuseki too, so a blank node in a change is
refused), a Construct refresh is one net change instead of a CLEAR, and an archive is recorded. A rule
reading or writing a graph under the base, or a graph variable with no template, is refused.
Revert keeps the history (it only grows, so what was believed at any past moment stays answerable);
rollback rewrites it. Reverting does not reach what later rules derived from the reverted facts:
re-run the rules (Construct outputs refresh; an Assert's stale output stays). Times are
written as rdflib writes them (`+00:00`), and `History(clock=...)` fixes them for a test.

`rb.rules` holds the pattern rules; `rb.steps` is what runs, in order (rules and `srul:ArchivingRule`
steps). A rule's R is `r.construct_patterns` (one or more, in IRI order) and `rb.construct_groups(r)`
(R grouped by graph); `r.construct` still gives the one pattern of a rule that has one, and raises
for a rule with several (unreleased, `feature/multiple-construct-patterns`). `rb.pattern_ids` maps each
pattern to its `gist:idText`, and `r.pattern_ids` maps each variable that takes one to it. A match
pattern's identifier triples are not in `r.match` (unreleased, `feature/pattern-id-text`). `sparqlrules.testing.Checks` builds an app's own graph-edit negative checks
(`compile_refuses`, `shacl_refuses`), run from `[[check]]` in `sparqlrules.toml`.

## Backends and dialects

| `backend =` | Runs | Notes |
|---|---|---|
| `oxigraph` (default) | in-process pyoxigraph store | fast; decimals to 18 fraction digits, division truncates |
| `rdflib` | in-process rdflib Dataset | slow; more decimal digits than oxigraph (`1/3` has 28, against 18); a plain `"x"` does not match `"x"^^xsd:string`; under `target = "sparql12"` `Runner` refuses it (`the rdflib backend reads SPARQL 1.1 only; run target sparql12 on oxigraph or fuseki`) |
| `fuseki:<dataset URL>` or `fuseki` (URL from `$SPARQLRULES_FUSEKI`) | in the server, each rule as its compiled update, batched into one request before the next read | use `dialect = "jena"`; tests use only `$SPARQLRULES_FUSEKI_TEST`, which they empty |

`srul:_Function_roundHalfAwayFromZero` compiles to `IF(x < 0, -ROUND(-x), ROUND(x))`, the same on every
backend. Dialects: `generic` (default), `jena` (an assert is a plain `INSERT { R } WHERE { ... }`), and
`allegrograph` (adds the pragma that keeps the planned join order; often with `require_in_graph`).

## Where the vocabularies come from

`srul:` from the SparqlRules checkout the package is installed from; `spat:` from `../SparqlPatterns`
beside it. gist core is downloaded once from `https://w3id.org/semanticarts/ontology/gistCore<version>`
into `~/.cache/sparqlrules`. Override with `SPARQLRULES_DIR`, `SPARQLPATTERNS_DIR`, `GIST_CORE` (a local
file) and `SPARQLRULES_CACHE`.

## sparqlrules.toml

The full list of settings is the module docstring of `src/sparqlrules/manifest.py` and
`specs/cli/` (APP- requirements); the layout of an app is `documentation/app-layout.md`. Minimal:

```toml
[vocab]
gist_core = "14.1.0"

[defaults]
backend = "oxigraph"

[[ruleset]]
name = "billing"
rules = ["examples/billing/rules/billing-rules.trig"]
reference = ["examples/billing/rules/billing-reference.ttl"]
output_prefixes = ["rdf", "xsd", "bill"]
listing = "examples/billing/golden/billing-compiled.rq"
# target = "sparql12"   # unreleased (TGT-1): the language compiled to. sparql11 (default) is today's text;
#                       # sparql12 is the same text after VERSION "1.2-basic" ("1.2" when a pattern holds
#                       # an RDF 1.2 triple term, which only sparql12 accepts, TT-1), and runs on oxigraph
#                       # and fuseki, not rdflib; srl is one SPARQL 1.2 RL document (compile-only, see below)

[[ruleset.negative]]
label = "a filter with a prefixed name"
replace = ['srul:filterText "isLiteral(?o)"', 'srul:filterText "?o != rdf:nil"']
expect = "prefixed name"
```

## SPARQL-RL (`target = "srl"`, unreleased, SRL-1)

`listing()` (and `sparqlrules compile --target srl`) writes the rule base as one SPARQL 1.2 RL rule set
(W3C Working Draft 26 November 2026): `RULE <iri> { R } WHERE { body }` per rule, in run order. It is
compile-only: `Runner` refuses an `srl` rule base, and `select`, `construct`, `script`, `request`,
`item_query` and `archive_text` raise `<method>() writes SPARQL, and this rule base's target is srl`.
The result of a SPARQL-RL engine is the inference graph: add it to the data's default graph.

It compiles only a rule base whose steps all add to the default graph, and refuses the whole of any
other with one `RuleError`, `<set>: cannot be compiled to SPARQL-RL:` and a line per reason:

| Reason (start of the line after `<label>: `) | Fix |
|---|---|
| `a Rewrite deletes what it matched` / `a Construct rule writes a graph of its own` | assert mode only |
| `pattern <P> is in a named graph (...)` | no `srul:inGraph` |
| `an archiving rule copies a graph` / `a srul:forEach set runs its members once per item` | none in SPARQL-RL |
| `?v takes its values from spat:oneOf alone` | bind `?v` in L; a oneOf that constrains is a `FILTER IN` |
| `srul:bindText '...' is SPARQL text` / `srul:filterText ...` | write a `srul:bindExpression` / `srul:filterExpression` tree |
| `aggregates over a match with a negative condition` | move the condition out of the aggregation |
| `<A> reads what <B> writes but runs before it` | SPARQL-RL's dependencies disagree with the run order (e.g. `?x a ?c` read, `?x a ex:C` written, F-1): reorder in a `srul:RuleSet` |
| `reads its own output in a negative condition` / `in its aggregation` / `and is run-once ...` | no SPARQL-RL stratification exists: split the rule |
| `reads its own output but is applied once` | make it `srul:ToFixpoint` |

A pattern's identifier becomes `SET ( ?x := "id" )` and a negative condition's own variables are renamed
`?__n<k>_<name>`; the header comments say what SPARQL-RL does not check (a computed value's datatype,
`srul:maxIterations`).

## Pitfalls

- `replace` in `[[ruleset.negative]]` is a literal text swap: copy the `from` text exactly from the rule file.
- A prefix missing from `output_prefixes` is not an error; the SPARQL just writes the full IRI.
- `golden/` and `sparqlrules.lock` are generated: regenerate with `golden --write` and `pin`, never edit.
- A compile error shows up under `compile` and again under every negative case; fix the first.
- `check` warns when the vocabularies moved since `sparqlrules.lock`; `pin` after accepting the change.
