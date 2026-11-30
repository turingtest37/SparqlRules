# Laying out an app

An app is a repository of rules for one problem, together with the tests that show they are
right. One app might hold business rules extracted from legacy programs, tested against those
programs; another, a graph merge rewritten as rules, tested against the original SPARQL. The
app holds no compiler, no vocabulary files and no catalogs: those come from SparqlRules and
SparqlPatterns, checked out beside it. The one exception is a domain ontology the rules import
that neither repository has (gistPharma, say): it goes in the app's `ontologies/`.

```
~/dev/
    SparqlPatterns/                 the spat: pattern language
    SparqlRules/                    the srul: rule vocabulary, shapes, conformance suite, and
                                    the sparqlrules compiler
    <app>/
        README.md                   what the app is, its examples, how to run them
        sparqlrules.toml            its rulesets, and how to check them
        sparqlrules.lock            the vocabulary versions the checks last passed with (sparqlrules pin)
        requirements.txt            -e ../SparqlRules, and whatever the harnesses need
        tools/app_checks.py         checks sparqlrules check cannot express (optional)
        ontologies/                 domain ontologies the rules import (optional; *.ttl)
        examples/<name>/            one per rule base (or, for a single one, these at the root)
            README.md               the source, how it maps to rules, the results, the findings
            source/                 what the rules replace, unmodified, with its licence
            rules/                  the rules (.trig) and any reference data they read
                                    (Turtle or TriG; named graphs are kept)
            golden/                 generated files kept in step with the rules
            harness/                the differential test: source and rules on the same data
```

- **`source/`** holds the thing the rules stand in for: legacy programs, or a SPARQL script.
  It is never edited, because the differential test runs it as the oracle.
- **`golden/`** holds output the tools generate, such as the compiled SPARQL. It is checked in
  so that a change to the rules, or to the compiler, shows up as a diff.
  `sparqlrules check` fails when a file is stale, and `sparqlrules golden --write` regenerates it.
- **`harness/`** is where the proof is. Rules extracted from something are right when they do
  what it does: run both on the same generated data and compare every output field. The
  compiler's checks only show that the rules are well formed.

## sparqlrules.toml

```toml
[vocab]
gist_core = "14.1.0"        # the gist core version the rules are checked against

[defaults]
backend = "oxigraph"

[[ruleset]]
name = "billing"
rules = ["examples/billing/rules/billing-rules.trig"]
reference = ["examples/billing/rules/billing-reference.ttl"]   # data the rules read
output_prefixes = ["rdf", "xsd", "bill"]     # prefixes the compiled SPARQL may use
listing = "examples/billing/golden/billing-compiled.rq"

[[ruleset.negative]]        # broken on purpose; the compiler must refuse it
label = "a filter with a prefixed name"
replace = ['srul:filterText "isLiteral(?o)"', 'srul:filterText "?o != rdf:nil"']
expect = "prefixed name"

[[check]]                   # the app's own checks
label = "graph-edit negative cases"
run = "{python} tools/app_checks.py"
```

The module docstring of `src/sparqlrules/manifest.py` lists every setting. These are the ones
most often needed:

- `require_in_graph` and `dialect = "allegrograph"`: for rules that read and write named graphs
  and run on AllegroGraph.
- `dialect = "jena"` and `backend = "fuseki:<dataset URL>"`: for rules that run on Apache Jena
  Fuseki. The dialect writes each assert as a plain INSERT, which Jena runs several times
  faster; the backend runs the rules in the server.
- `target = "sparql12"` (unreleased): the compiled text announces SPARQL 1.2
  (`VERSION "1.2-basic"`) and is otherwise today's SPARQL 1.1 text. It runs on oxigraph and
  Fuseki; the rdflib backend reads SPARQL 1.1 only and is refused. The default is `"sparql11"`.
  Under `sparql12` the rules may hold RDF 1.2 triple terms, and the text then announces
  `VERSION "1.2"`: see [`triple-terms.md`](triple-terms.md).
- `target = "srl"` (unreleased): the `listing` file and `sparqlrules compile` hold one SPARQL 1.2 RL rule
  set, for a SPARQL-RL engine; nothing is run. A rule base SPARQL-RL cannot express (named graphs,
  Rewrite, Construct, archiving, forEach, …) is refused with every reason: see
  [`sparql-rl.md`](sparql-rl.md).
- `declared_order_is_derived`: the rule set's order must be the one derived from the
  dependencies.
- `[[ruleset.golden]]`: any other generated file, given as a command whose output is kept.
- `empty_interface_ok`: rules allowed an R that shares no variable with L, each with a comment
  saying why.

## Starting an app

1. Make the directory beside SparqlRules and SparqlPatterns, and copy this layout.
2. `python3.12 -m venv .venv && .venv/bin/pip install -e ../SparqlRules`
3. Write `sparqlrules.toml` with one ruleset, and its rules.
4. `.venv/bin/sparqlrules check` until it passes, then `.venv/bin/sparqlrules golden --write`
   and `.venv/bin/sparqlrules pin`.
5. Write the differential test. Without it the rules are only well formed.

## Checks sparqlrules check cannot express

Some cases break the rules by editing them as a graph rather than as text. Put those in
`tools/app_checks.py`, using `sparqlrules.testing.Checks`:

```python
from sparqlrules import SRUL
from sparqlrules.testing import Checks
t = Checks("billing")
t.compile_refuses("a cycle", lambda meta, ds: ..., "nothing binds before it")
t.shacl_refuses("a rule with no srul:rewriteMode", lambda g, _: g.remove((RULE, SRUL.rewriteMode, None)))
sys.exit(t.done())
```

and list the script under `[[check]]` so that `sparqlrules check` runs it.
