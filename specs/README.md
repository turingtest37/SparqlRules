# Specifications

What SparqlRules does, written so that it could be rebuilt from these files (rule R-1 in
[`rules/dev-rules.md`](rules/dev-rules.md)). The specs of the behaviour of `develop` as of 2026-10-28 (version
0.1.0, "the retrofit baseline") were written by reading the code on 2026-10-29 (the retrofit): they describe the
current behaviour, oddities included, and every file lists its suspected bugs, ranked across the project in
[`FINDINGS.md`](FINDINGS.md).

Commit hashes: the published history of SparqlRules starts at `ade8489` (2026-11-19), one commit that holds
all the work before it; SparqlPatterns' starts at `ca3754f`. The specs name a state from before those commits
by its date, not by a hash.

Requirement IDs are `PREFIX-<file>.<n>`, never reused. Tags: `[since vX.Y.Z]`, `[changed vX.Y.Z: …]`,
`[removed vX.Y.Z]`; `vNEXT` marks unreleased work. Every file has the sections Purpose, Requirements,
Specifications, Errors and warnings, Usage, Implementation map, Testing, Suspected bugs.

| Folder | File | Prefix | Covers | Reqs |
|---|---|---|---|---|
| `rules/` | [`dev-rules.md`](rules/dev-rules.md) | R- | how the agent works here (R-1 … R-20) | 20 |
| | [`requests.md`](rules/requests.md) | Q- | the developer's requests, verbatim, with traceability | 7 |
| | [`AGENT_DEVELOPMENT_RULES.md`](rules/AGENT_DEVELOPMENT_RULES.md) | | the source document the rules adopt, verbatim | |
| (`specs/`) | [`BACKLOG.md`](BACKLOG.md) | B- | work asked for and not started: source maps, rule-set validity (planned), preview, revert | 4 items |
| `vocabulary/` | [`rules-and-modes.md`](vocabulary/rules-and-modes.md) | VOC-1 | ontology header, term inventory, `spat:`/`gist:` dependencies, `Rule`, patterns, modes, strategies, `inGraph` | 22 |
| | [`computed-values.md`](vocabulary/computed-values.md) | VOC-2 | filters, bindings, expressions, functions, aggregations | 16 |
| | [`rule-sets-and-steps.md`](vocabulary/rule-sets-and-steps.md) | VOC-3 | `RuleSet`, membership and order, `forEach`/`orderBy`, `ArchivingRule` | 10 |
| | [`shapes.md`](vocabulary/shapes.md) | SHP-4 | every SHACL shape and message, derived-interface queries | 25 |
| | [`verify-and-examples.md`](vocabulary/verify-and-examples.md) | VOC-5 | `validation/verify.py`, the examples and the negative cases | 22 |
| | [`history-terms.md`](vocabulary/history-terms.md) | VOC-6 | the terms a run's history is written in | 12 |
| `compiler/` | [`rulebase-loading.md`](compiler/rulebase-loading.md) | RB-1 | `RuleBase` options (target included), check order, term checks, loading | 23 |
| | [`rulebase-variables-and-minting.md`](compiler/rulebase-variables-and-minting.md) | RB-2 | variables, datatypes, `oneOf`, templates, minted and verified variables | 25 |
| | [`rulebase-rule-checks.md`](compiler/rulebase-rule-checks.md) | RB-3 | per-rule checks, binding order, filter and expression checks (`expr.py`) | 24 |
| | [`rulebase-modes-and-steps.md`](compiler/rulebase-modes-and-steps.md) | RB-4 | modes, strategies, Construct outputs, rule sets, forEach, steps | 21 |
| | [`rulebase-ordering.md`](compiler/rulebase-ordering.md) | RB-5 | read/write keys, dependencies, derived and declared order | 10 |
| | [`rulebase-refusals.md`](compiler/rulebase-refusals.md) | RB-6 | every `RuleError`: exact message, trigger, test | 135 rows |
| | [`sparql-generation-1-where.md`](compiler/sparql-generation-1-where.md) | EMIT-1 | terms, GRAPH, the planned WHERE body, aggregation subqueries | 22 |
| | [`sparql-generation-2-updates.md`](compiler/sparql-generation-2-updates.md) | EMIT-2 | update forms per mode and dialect, PREFIXes and the `VERSION` line, listing, script | 18 |
| | [`targets.md`](compiler/targets.md) | TGT-1 | the `target` setting: `sparql11`, `sparql12`, `srl`; what each accepts and writes (planned, vNEXT) | 12 |
| | [`triple-terms.md`](compiler/triple-terms.md) | TT-1 | RDF 1.2 triple terms in patterns, and how files holding them are read (`rdfio`) (planned, vNEXT) | 13 |
| | [`srl-generation.md`](compiler/srl-generation.md) | SRL-1 | the SPARQL 1.2 RL document, its refusals, the order check (planned, vNEXT) | 16 |
| `runtime/` | [`runner.md`](runtime/runner.md) | RUN-1 | `Runner.run`, step order, strategies, forEach items, the report | 21 |
| | [`rule-application.md`](runtime/rule-application.md) | RUN-2 | SELECT-and-apply vs update in the store, templates, counting | 9 |
| | [`construct-and-archive.md`](runtime/construct-and-archive.md) | RUN-3 | Construct clearing, archive steps | 8 |
| | [`backend-interface.md`](runtime/backend-interface.md) | BE-1 | the backend interface, selection, target pairing, measured differences | 18 |
| | [`local-backends.md`](runtime/local-backends.md) | BE-2 | oxigraph and rdflib backends | 14 |
| | [`fuseki-backend.md`](runtime/fuseki-backend.md) | BE-3 | the Fuseki backend over HTTP | 16 |
| | [`history.md`](runtime/history.md) | RUN-4 | the opt-in record of every change a run makes, reading it, revert, rollback | 22 |
| `cli/` | [`1-command-line.md`](cli/1-command-line.md) | CLI-1 | the `sparqlrules` command, `compile`, `pin`, `vocab`, `conformance`, `--target` | 27 |
| | [`2-check.md`](cli/2-check.md) | CLI-2 | `check` and `golden` | 21 |
| | [`3-app-manifest.md`](cli/3-app-manifest.md) | APP-3 | `sparqlrules.toml` (with `target`), `sparqlrules.lock`, app layout, `testing.Checks` | 18 |
| | [`4-locating-vocabularies.md`](cli/4-locating-vocabularies.md) | LOC-4 | finding the checkouts and gist core, pinning | 17 |
| | [`5-validation-checks.md`](cli/5-validation-checks.md) | VAL-5 | imports closure, declared terms, SHACL, empty interface | 12 |
| `testing/` | [`01-pytest-suite.md`](testing/01-pytest-suite.md) | TEST-1 | the pytest suite, parametrization, what writes where | 14 |
| | [`02-conformance-cases.md`](testing/02-conformance-cases.md) | CONF-2 | case layout, `case.toml` (with `[srl]`), features, the case inventory | 14 |
| | [`03-conformance-runner.md`](testing/03-conformance-runner.md) | CONF-3 | `run_case`, the comparison and its tolerance, the report, runs per target | 18 |
| | [`04-app-check-helpers.md`](testing/04-app-check-helpers.md) | TEST-4 | `sparqlrules.testing` for applications | 9 |
| | [`coverage-matrix.md`](testing/coverage-matrix.md) | | area → tests → reference kind; missing-reference rows; terms with no case | |
| `tools/` | [`migrate-namespaces.md`](tools/migrate-namespaces.md) | MIG-1 | `tools/migrate_namespaces.py`: moving rules from `gistr:`/`gistp:` to `srul:`/`spat:` | 11 |

Not yet specified: `sparqlrules compile --file` (on the unmerged `feature/compile-file` branch). The hooks,
CI and release script are specified by the rules R-4, R-5, R-6, R-8 and their tests (`tests/test_hooks.py`,
`tests/test_release_info.py`).
