# Coverage matrix

What each area is tested by, and against which reference (R-3). Written 2026-10-29 from the
retrofit baseline (2026-10-28) (pytest: 294 passed, 8 skipped; `sparqlrules conformance`: 95 cases PASS on
oxigraph and rdflib). Specs: [01-pytest-suite.md](01-pytest-suite.md) (TEST-1),
[02-conformance-cases.md](02-conformance-cases.md) (CONF-2),
[03-conformance-runner.md](03-conformance-runner.md) (CONF-3),
[04-app-check-helpers.md](04-app-check-helpers.md) (TEST-4).

## Reference kinds

| Code | Reference | Independent? |
|---|---|---|
| **H** | hand-worked `expected.trig`, or `expect_error`, compared by `conformance.run_case` | yes (by policy, CONF-2.7); numbers compared by datatype and value, any lexical form (CONF-3.3); every comparison recorded in `build/reports/` since vNEXT (CONF-3.13 to 3.15) |
| **A** | expected values written by hand inside a test (`assert x == {...}`, substrings) | partial: a hand calculation of selected facts, not the whole output, not through a shared helper, no report |
| **X** | cross-check between two implementations (SparqlPatterns shapes vs the compiler) plus a hand table | yes |
| **S** | smoke only: it parses, compiles or runs without error | no |
| — | no test | no |

There are **no golden files** in this repository (golden files are an application feature,
`sparqlrules golden`). Since vNEXT every conformance comparison is recorded and pytest writes the report (CONF-3.13 to 3.15).

## Rule semantics (conformance suite, run on oxigraph and rdflib by default)

| Feature / area | Tests / cases | Ref |
|---|---|---|
| `assert` | `assert/basic` and 70+ cases using it | H |
| `rewrite` (L∖I deleted, R∖I added) | `rewrite`, `order/derived-deletion`, `forEach/order` | H |
| `rewrite` in a named graph | `test_compile::test_rewrite_runs_in_its_graph` | A |
| `construct` (own graph, cleared once per run) | `construct/basic`, `reader-after`, `refresh`, `two-writers` + 8 refusals | H |
| `history` (RUN-4: records, net change, construct and archive under history, refusals) | `history/*` cases; `tests/test_history.py` (sequence numbers across runners, reading, revert, rollback, the shape) | H, A |
| `bindText` | `bindText/concat`, `order/derived`, `order/sequence` | H |
| `bindExpression`, `fn/*` (all 10 functions) | `bindExpression/*` (8, two of them the numeric edges every store agrees on, BE-1.19), `forEach/order`, `requiresDatatype/computed-*` | H, result datatypes checked (CONF-3.3) |
| `filterText` | `filterText`, `filterText/reads-minted` | H |
| `filterExpression` | `filterExpression` (only `fn/lessThan`) | H |
| `aggregation`, `agg/*` (all 5) | `aggregation`, `aggregation/ungrouped`, `ungrouped-empty`, `oneOf/*-aggregation`, `requiresDatatype/folded` | H — datatypes not checked |
| `mint/iriTemplate`, `mint/isMintedBy` | `mint/iriTemplate`, `mint/isMintedBy` + 4 refusals | H |
| `mint/read`, `mint/graph` | `mint/read`, `mint/graph`, `mint/refuse-read-unbound-slot` | H |
| `nac` | `nac`, `nac/minted`, `oneOf/nac-only`, `requiresDatatype/nac-only`, `order/sequence-graphs` | H |
| `inGraph` | `inGraph/constant`, `forEach/graphs`, `construct/*`, `archive/*`, `order/sequence-graphs` | H |
| `oneOf` | `oneOf/*` (7 result, 5 refusal) | H |
| `requiresDatatype` | `requiresDatatype/*` (7 result, 3 refusal) | H |
| `forEach`, `orderBy` | `forEach/order`, `forEach/graphs`, `forEach/tie`, `oneOf/forEach-items`, `requiresDatatype/forEach-items` | H |
| `ToFixpoint`, `maxIterations` | `ToFixpoint/converges`, `ToFixpoint/limit`, refusals | H |
| `ruleSet/sequence` | `order/sequence*`, many others | H |
| `order/derived`, `check/sequence-dependencies`, `check/variable-namespace` | `order/*`, `refuse/undeclared-variable` | H |
| `archive` | `archive/*` (4 result, 5 refusal) | H |
| `multiConstruct` (several `srul:hasConstructPattern`, VOC-1.21) | `multiConstruct/*` | H |
| `patternId` (a pattern's `gist:idText`, VOC-1.22) | `patternId/*`; `tests/test_pattern_id.py` | H |
| `refuse` (documented refusals) | 44 refusal cases + 5 pytest refusals (`require_in_graph`, misspelt variable, unknown dialect, `spat:slotValue`, `example_rule_invalid.trig`) | H / A; the compiler has ~118 `RuleError(` sites (`rulebase.py` 99, `expr.py` 11, `run.py` 7, `emit.py` 1), most without a test |
| Case rules conform to both shape files (CONF-2.8) | `sparqlrules conformance` only | H (CLI only; **not in pytest**, CONF-3.B2) |

## Compiler, runner, backends

| Area | Tests | Ref |
|---|---|---|
| Compiled SPARQL **text** (`compile`, `listing`, `script`), generic dialect | `test_compile` substrings; `test_examples::test_listing_and_script_are_each_one_request` (parses) | A / S |
| **missing reference:** compiled update text as executed | executed against `expected.trig` only on Fuseki (needs `$SPARQLRULES_FUSEKI_TEST`, skipped by default) and in one oxigraph in-store test (`test_assert_in_store_counts_only_new_triples`). By default the conformance suite runs the runner's SELECT + apply path, never the compiled UPDATEs that applications deploy | none by default |
| `jena` dialect | `test_compile::test_jena_dialect_writes_a_plain_insert`, `test_assert_in_store_counts_only_new_triples`; conformance `fuseki-jena` only with Fuseki | A; H only with Fuseki |
| **missing reference:** `allegrograph` dialect | `test_allegrograph_pragma_only_in_its_dialect`, listing parses | S (never executed) |
| Dependency edges across graphs and minted graphs | `test_compile::test_dependencies_follow_the_graphs` (8), `test_a_rewrite_deletes_only_in_its_graph` (2), `test_a_minted_graph_feeds_only_…` (5) | A (hand table of booleans) |
| `Minted.could_be` / `overlaps`, `graphs_meet` | `test_compile::test_what_a_template_could_mint` | A |
| Read-side mint check (`Rule.verified`) | `test_a_minted_graph_is_read_with_a_check_and_written_without_one`, `mint/read` | A / H |
| Construct-output guard (`RuleBase.guarded`) | `test_the_runner_guards_…` (2) | A |
| Runner change counts (`run(count=True)`) | `test_rewrite_runs_in_its_graph`, `test_assert_in_store_…`, lab-safety | A |
| **missing reference:** runner log output, `run_graph()` API | — | — |
| Reference data (`RuleBase(rules, reference)`) keeps named graphs | `test_reference_and_vocab` (6) | A |
| oxigraph backend | whole conformance suite | H |
| rdflib backend | whole conformance suite | H |
| fuseki backend | `test_fuseki.py` (8) + conformance `fuseki`, `fuseki-jena` | A / H, **only with `$SPARQLRULES_FUSEKI_TEST`**; skipped by default |

## Targets (planned, vNEXT; Q-7)

Rows for work specified and not yet implemented: each says what its reference will be.

| Area | Tests (planned) | Ref |
|---|---|---|
| target setting, refusals, CLI (TGT-1, RB-6.120 to 6.124, APP-3.18, CLI-1.25 to 1.27) | `tests/test_targets.py`: TGT-1.1 to 1.9, RB-6.120, 6.121, APP-3.18, CLI-1.25, 1.26, EMIT-2.18 done (Phases 1, 2); the rest planned | A |
| `sparql11` text unchanged by targets (TGT-1.5) | default vs explicit `sparql11` in `test_targets.py` (done); a before/after diff of every text at each phase | A (no golden files here) |
| `sparql12` results (TGT-1.8) | the whole conformance suite under `sparql12` on oxigraph, and Fuseki when set (done) | H |
| triple terms (TT-1) | `validation/conformance/tripleTerms/*`, `tests/test_rdfio.py`, `tests/test_triple_terms.py` | H |
| SPARQL-RL **text** (SRL-1.3 to 1.9) | 14 `[srl] expected` files written by hand, compared normalized (CONF-3.18); whole texts in `tests/test_srl.py` | H (text only) |
| SPARQL-RL refusals and the order check (SRL-1.10 to 1.12, RB-6.122 to 6.135) | `tests/test_srl.py`; `[srl] refuses` in the cases | A / H |
| **missing reference:** SPARQL-RL **meaning** (SRL-1.2): that an engine accepts the text and computes the default graph `sparqlrules` computes | none in the suite. Measured once outside it, 2026-11-30 (Q-23): Eyeleng 2.0.12 agrees on 36 of 39 cases, the rest being SRL-1.15, SRL-1.16 and Eyeleng's decimal arithmetic (SRL-1.14). Becomes H when an engine is a backend | — |
| **missing reference:** the three draft points listed in SRL-1's Suspected bugs (GROUP with no match, NOT position, `IN`) | read from the draft; Eyeleng's results are consistent with all three, without testing point 1 directly (a keyed GROUP after an outer match) (2026-11-30, Q-23) | — |

## Vocabulary, shapes, examples

| Area | Tests | Ref |
|---|---|---|
| IRI templates: shapes and compiler agree | `test_shapes_and_compiler_agree_on_templates` (7) | X |
| `oneOf` / `requiresDatatype` declarations: shapes and compiler agree | `test_shapes_and_compiler_agree_on_declarations` (5) | X |
| `vocab.locate` (app ontologies, stale copies) | `test_locate_finds_the_apps_own_ontologies` | A |
| Vocabulary parses, shapes accept good / reject bad examples, derived interface | `validation/verify.py` (run by hand, **not collected by pytest**) | A (verify.py's own hand expectations) |
| **missing reference:** examples compile | `test_example_compiles` (12), listing/script parse (36) | S |
| Invalid example is refused | `test_example_is_refused` (`match=""`) | S (any `RuleError` passes, TEST-1.B1) |
| lab-safety worked job | `test_lab_safety`, `test_lab_safety_review_alone_finds_nothing` | A (values from `examples/lab-safety/README.md`) |

## Tooling and CLI

| Area | Tests | Ref |
|---|---|---|
| **missing reference:** `sparqlrules check`, `golden`, `compile`, `pin`, `vocab` (`cli.py`, `check.py`) | — | — |
| **missing reference:** `sparqlrules.toml` parsing (`manifest.py`) | — | — |
| **missing reference:** imports closure, declared terms, empty interface (`validate.py`) | indirectly via `check_shapes` in the CLI only | — |
| **missing reference:** `vocab.pins`, `write_lock`, `fetch_gist_core` | — | — |
| **missing reference:** `sparqlrules.testing` helpers (TEST-4) | — | — |
| **missing reference:** conformance runner's own paths (`FAIL`/`XFAIL`/`XPASS`/`SKIP`, `quads`, `_show`, `check_shapes`, `main`) | only the PASS path, via the suite | — |
| Agent hooks (`.claude/hooks/`) | `tests/test_hooks.py` (19, added during this audit, not in the baseline) | A |

## Vocabulary terms with no conformance case

From `ontologies/SparqlRuleDefinitions.ttl` and the terms the compiler accepts (`ns.TERMS`),
checked against every `rules.trig` on 2026-10-29:

| Term | Status |
|---|---|
| `srul:sourceReference` (annotation, allowed on any node) | **no case** — nothing shows it is accepted and ignored |
| `gist:isFirstMemberOf` (accepted on a rule-set membership) | **no case** |
| `gist:conformsTo` (accepted on a `spat:MintingFunction`) | **no case** |
| `srul:hasMatchPattern` with **more than one** pattern (a conjunction, README) | **no case** (only `examples/example_multi_match_rule.trig`, compile-only) |
| `srul:hasNegativeCondition` with more than one condition | **no case** |
| `srul:filterExpression` with any function other than `fn/lessThan` | **no case** |
| `srul:_RewriteMode_rewrite` under `srul:ToFixpoint`, or with `srul:inGraph` | **no case** (inGraph only in `test_compile`, A) |
| `spat:isMintedBy` / `spat:namespace` / `spat:localTemplate` | one case (`mint/isMintedBy`) |
| Classes `srul:Expression`, `srul:Function`, `srul:AggregateFunction`, `srul:RewriteMode`, `srul:ApplicationStrategy` | used only through their individuals (no case types a node with them) |

Every other `srul:` class, property and individual appears in at least one case; every one of
the 39 feature names in `conformance.FEATURES` has at least one case.

## Process tooling (added with the development rules, vNEXT)

| Area | Tests | Ref |
|---|---|---|
| comparison report (CONF-3.13, 3.14) | `tests/test_report.py` | H (rows checked against the cases' own `case.toml`/`expected.trig`) and A |
| agent hooks (R-4, R-5, R-8) | `tests/test_hooks.py` | missing reference: the rules themselves are the expectation |
| release script, version equality (R-6, R-8) | `tests/test_release_info.py` | missing reference: the changelog format in R-6 is the expectation |
