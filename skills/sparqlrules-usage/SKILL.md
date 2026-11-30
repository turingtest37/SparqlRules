---
name: sparqlrules-usage
description: Use the sparqlrules compiler and the srul: rule vocabulary - run `sparqlrules` commands (check, golden, compile, pin, vocab, conformance), call it from Python (RuleBase, run_graph, Runner), pick a backend (oxigraph, rdflib, fuseki) and dialect (generic, jena, allegrograph), set up sparqlrules.toml, locate the vocabularies (SPARQLPATTERNS_DIR, GIST_CORE), or read a refusal. For writing a rule in an app use sparqlrules-add-rule; for moving an app to a newer compiler use sparqlrules-update-deps.
---

> Valid for sparqlrules after the move to `srul:`/`spat:` (unreleased, 2026-11-19), including the
> history (RUN-4) and the unreleased `target` setting (`feature/sparql12-targets`, TGT-1: `sparql11`,
> `sparql12`, with RDF 1.2 triple terms in patterns, TT-1, guide `SparqlRules/documentation/triple-terms.md`,
> examples `SparqlRules/examples/triple-terms/`; and `srl`, SPARQL 1.2 RL, compile-only, SRL-1, guide
> `SparqlRules/documentation/sparql-rl.md`). The source is
> `SparqlRules/skills/sparqlrules-usage/`; `~/.claude/skills/sparqlrules-usage` is a symlink to it. Update it
> in the same commit as any interface change it describes (rule R-11). The exact behaviour is specified in
> `SparqlRules/specs/` (index: `specs/README.md`).

`sparqlrules` compiles rules written in the `srul:` vocabulary (over `spat:` patterns) to SPARQL 1.1
and runs them. Rules are TriG: each pattern is a named graph whose IRI is the pattern; rules, variables,
bindings and rule sets are in the default graph. [reference.md](reference.md) has the commands, the
Python API, the file formats and the pitfalls in full.

## Which workflow

| You want to | Do |
|---|---|
| check an app's rules | `.venv/bin/sparqlrules check` from the app root (where `sparqlrules.toml` is, or below it) |
| see the SPARQL for a ruleset | `.venv/bin/sparqlrules compile RULESET`; one request for everything: add `--script` |
| regenerate the app's generated files after a rule change | `.venv/bin/sparqlrules golden --write`, then `check` again |
| record the vocabulary versions the checks passed with | `.venv/bin/sparqlrules pin` (rewrites `sparqlrules.lock`; commit it) |
| see where the vocabularies and gist core came from | `.venv/bin/sparqlrules vocab` |
| run the conformance suite | in the SparqlRules checkout: `.venv/bin/sparqlrules conformance [--backend oxigraph] [--backend rdflib] [--dialect jena]` |
| run rules from Python | `load().ruleset(name).rulebase()` then `sparqlrules.run_graph(rb, data, backend=...)` |
| keep a record of every change (transaction time, revert, rollback) | `Runner(rb, backend, history=sparqlrules.History(base))`; see reference.md, "A history" |
| write or fix a rule | the `sparqlrules-add-rule` skill |
| update the compiler an app uses | the `sparqlrules-update-deps` skill |

## Five things that catch everyone

1. **An unscoped pattern matches only the default graph.** Give each match pattern a `srul:inGraph`
   for data in named graphs. On Fuseki keep `tdb2:unionDefaultGraph false` (the default), or unscoped
   patterns match every graph.
2. **Variables need their own namespace.** Any IRI in it that is not a declared `spat:SparqlVariable`
   is refused as a misspelling. A literal variable is `"?x"^^spat:var` in a pattern and must also be
   declared `a spat:LiteralVariable`.
3. **The compiler refuses rather than guesses.** Unknown `srul:`/`spat:`/`gist:` properties, two values
   for a single-valued property, a reader ordered before its writer, a minted variable read without its
   slots bound: all are errors naming the rule. Read the message; the fix is usually in it.
4. **Construct mode owns its graph.** Its `srul:inGraph` must be a constant IRI; the runner clears that
   graph once per run before its first writer. To write one graph per item, use Assert with a minted graph.
5. **`check` passing proves the rules compile, not that they are right.** Look at the output, and keep a
   differential test (`harness/`) in the app.
