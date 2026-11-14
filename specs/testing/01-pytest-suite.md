# 1. The pytest suite (TEST-1)

Retrofit spec of the current behaviour, written 2026-10-29 from `tests/` at the retrofit baseline (branch
`feature/agent-dev-rules`). It describes what the suite does today, oddities included; it does not
propose changes. The conformance suite that `tests/test_conformance.py` drives is specified in
[02-conformance-cases.md](02-conformance-cases.md) (CONF-2) and
[03-conformance-runner.md](03-conformance-runner.md) (CONF-3).

## Purpose

`python -m pytest` from the repository root is the single command that checks the compiler, the
runner, the backends, the examples and the conformance suite. It must run offline, without
touching tracked files, on the backends available on the machine, and on Fuseki only when the
developer names a dataset the tests may empty.

## Requirements

- **TEST-1.1** `[since v0.1.0]` The suite is collected by plain `pytest` discovery from the
  repository root: there is no `[tool.pytest.ini_options]`, `pytest.ini`, `setup.cfg` or
  `testpaths`. Collected files are `tests/conftest.py` and `tests/test_*.py`.
  `validation/verify.py` and `examples/lab-safety/run.py` are **not** collected (they are scripts,
  run by hand).
- **TEST-1.2** `[since v0.1.0]` The test dependency is `pytest` only (`pip install -e '.[test]'`);
  the tests also import `rdflib`, `pyshacl` and `pyoxigraph`, which are runtime dependencies.
- **TEST-1.3** `[since v0.1.0]` Backend parametrization: a test that runs rules is parametrized
  with `sparqlrules.backends.runnable()`, which returns `["oxigraph", "rdflib"]`, plus `"fuseki"`
  when the environment variable `SPARQLRULES_FUSEKI_TEST` is set and non-empty.
- **TEST-1.4** `[since v0.1.0]` `tests/conftest.py` defines one autouse fixture,
  `_fresh_fuseki(request, monkeypatch)`. When the test has a `callspec` whose params contain
  `backend == "fuseki"` **and no `case` param**, it sets `SPARQLRULES_FUSEKI` (the backend's
  `ENV`) to the value of `SPARQLRULES_FUSEKI_TEST` for that test (via `monkeypatch`, so it is
  restored) and calls `backends.fuseki.scratch()`, which sends `DROP ALL` to that dataset. For
  any other test it does nothing. Conformance tests (which have a `case` param) are excluded
  because `conformance.run_case` empties the dataset itself (CONF-3.4).
- **TEST-1.5** `[since v0.1.0]` Tests never use `$SPARQLRULES_FUSEKI` directly: `backend =
  "fuseki"` means the scratch dataset named by `$SPARQLRULES_FUSEKI_TEST` (TEST-1.4), and
  `tests/test_fuseki.py` reaches the server only through `scratch()` or an explicit unreachable URL.
- **TEST-1.6** `[since v0.1.0]` `tests/test_fuseki.py` carries a module-level
  `pytestmark = pytest.mark.skipif(not os.environ.get("SPARQLRULES_FUSEKI_TEST"),
  reason="$SPARQLRULES_FUSEKI_TEST is not set")`. Without the variable all 8 of its tests are
  SKIPPED with that reason, including the two that need no server (see TEST-1.B2).
- **TEST-1.7** `[since v0.1.0]` Files a test needs are written only under pytest's `tmp_path`
  (TEST-1.12). Rule text is embedded in the test module as a string, dedented, and written to
  `tmp_path / "rules.trig"` before `RuleBase([path], ...)` reads it.
- **TEST-1.8** `[since v0.1.0]` `tests/test_compile.py` checks, against expectations written in
  the test (no reference file):
  - a rewrite's DELETE holds L∖I in its `GRAPH` and its INSERT holds R∖I; the interface triple
    `a ex:Task` is in neither (`test_rewrite_keeps_the_interface_and_its_graph`);
  - the rewrite runs in its graph only, and `run(count=True)` reports 2 changes
    (`test_rewrite_runs_in_its_graph`, per backend);
  - `require_in_graph=True` refuses an R with no `srul:inGraph` ("no srul:inGraph");
  - the `franzOption_clauseReorderer` prologue appears only in the `allegrograph` dialect;
  - a misspelt variable is refused ("not a declared variable");
  - the `jena` dialect writes a plain `INSERT` (no `?__`, `NOT EXISTS`, `DISTINCT`) while its
    runner SELECT equals the generic one; an unknown dialect (`"Jena"`) is refused
    ("unknown dialect");
  - both dialects, run as updates in an `OxigraphBackend(updates_in_store=True)`, count only new
    triples (3, then 0; 4 triples in `ex:done`);
  - a mint slot is named by `spat:hasSlotValue`; `spat:slotValue` is refused
    ("spat:slotValue is not a property");
  - `RuleBase.dependency_edges()` follows graphs: 8 write/read scope pairs, 2 rewrite-deletion
    cases, 5 minted-graph cases;
  - `rulebase.Minted.could_be`, `.overlaps` and `graphs_meet` on literal templates;
  - a minted graph read by L compiles to the `FILTER(?m = IRI(CONCAT(...)))` check with no
    `BIND`, written by R as a mint (`Rule.minted` / `Rule.verified`);
  - `RuleBase.guarded()` for a Construct rule reading `v:m` (False) and `v:g` (True).
- **TEST-1.9** `[since v0.1.0]` `tests/test_examples.py` checks the `examples/` folder:
  - `test_every_example_is_listed`: the set of `examples/*.trig` equals `COMPILES ∪ REFUSED`
    (12 compiling examples, 1 refused: `example_rule_invalid.trig`);
  - each listed example builds a `RuleBase` with at least one rule and every rule compiles to
    non-empty text;
  - for each example and each dialect `generic`, `jena`, `allegrograph`, `rb.listing()` is one
    SPARQL Update request: every `PREFIX` line comes before the first operation, no `PREFIX` line
    repeats, and `rdflib.plugins.sparql.parser.parseUpdate` accepts it. For examples with no
    `srul:forEach`, `rb.script({}, unroll=2, now=2026-10-24T22:15:30Z)` is checked the same way;
  - the archiving example's listing contains `(archive)` and no empty operation (`; ;`);
  - `example_rule_invalid.trig` raises `RuleError` (with `match=""`, see TEST-1.B1);
  - `examples/lab-safety/`: rules `01-flag-elevated-alt.trig`, `02-open-safety-review.trig`,
    `lab-safety.trig` give rules `[FlagElevatedALT, OpenSafetyReview]`; on `data.trig` the first
    run's per-rule counts are `[3, 9]`, the derived graph
    `urn:sparqlrules:example:labsafety:derived` flags subjects ending `1001`, `1003`, `1004` and
    holds reviews `S001`, `S003`; a second run counts `[0, 0]`; rule 02 alone counts `[0]`.
    Per backend.
- **TEST-1.10** `[since v0.1.0]` `tests/test_reference_and_vocab.py` checks:
  - reference data (`RuleBase(rules, [reference])`) loaded from `.ttl` or `.trig` keeps its named
    graphs when loaded into a runner (per backend), the dependency check's `rb.reference` sees
    every graph, and a plain Turtle reference still loads;
  - `vocab.locate(app, "14.1.0")` resolves an app's own `ontologies/*.ttl` by ontology IRI and
    version IRI, and a stale copy of a vocabulary in the app loses to the repository's file
    (with `SPARQLPATTERNS_DIR`, `SPARQLRULES_DIR` and `GIST_CORE` pointed into `tmp_path`);
  - **cross-check with SparqlPatterns' shapes:** for 7 IRI templates and 5 variable declarations
    (the same cases as SparqlPatterns' `validation/verify.py` sections 4 and 5),
    `pyshacl.validate` against `../SparqlPatterns/ontologies/SparqlPatternsShapes.ttl` and the
    compiler (`RuleBase.check_template`, `RuleBase([...])`) give the same verdict, which equals
    the expected one written in the test.
- **TEST-1.11** `[since v0.1.0]` `tests/test_fuseki.py` checks the Fuseki backend's own
  behaviour (only with TEST-1.6's variable): term round trip (escapes, language tags, `xsd:date`,
  a literal that looks like an IRI) in the default and a named graph; `existing()` finds a
  decimal stored as `2.50` that TDB2 keeps as `2.5`; `apply()` is one DELETE/INSERT (returns 1
  for `{a,b,c} → {b}`); updates are held until the next read; a failing batch raises
  `StoreError` matching `"none of which was applied: # Rule one; # Rule two"` and applies
  nothing; `select()` binds with a VALUES clause; `make_backend("fuseki:http://127.0.0.1:1/x/")`
  strips the trailing slash and raises `StoreError` "not reachable" on use; `term_text` writes
  N-Triples (no `^^xsd:string`).
- **TEST-1.12** `[since v0.1.0]` `[changed vNEXT: pytest now writes build/reports/, CONF-3.15]` R-16 status (audited 2026-10-29): no test or test helper writes,
  touches or rewrites a tracked file. The complete list of writes is in *Specifications → Writes*.
- **TEST-1.13** `[since v0.1.0]` Expected failures: the suite has no `pytest.mark.xfail` marker.
  The only expected-failure mechanism is the conformance suite's `[known_failures]`, mapped to
  `pytest.xfail()` (CONF-3.8); an XPASS there fails the test.
- **TEST-1.14** `[since vNEXT]` Targets (Q-7) add two files, each test citing its IDs:
  `tests/test_targets.py` (TGT-1, the target rows of RB-6, APP-3.18, CLI-1.25 to 1.27, EMIT-2.18) and
  `tests/test_srl.py` (SRL-1, RB-6.122 to 6.135). They write only under `tmp_path` (R-16). The
  conformance runs per target are CONF-3.17 and CONF-3.18.

## Specifications

### Test files and counts (run of 2026-10-29, no `SPARQLRULES_FUSEKI_TEST`)

| File | Tests collected | Parametrized by | Outcome |
|---|---|---|---|
| `tests/test_compile.py` | 30 | `backend` (2 tests), `dialect`, scope tables | 30 passed |
| `tests/test_conformance.py` | 190 | 95 cases × (`oxigraph`, `rdflib`) | 190 passed |
| `tests/test_examples.py` | 55 | example name × dialect, `backend` | 55 passed |
| `tests/test_fuseki.py` | 8 | — | 8 skipped |
| `tests/test_reference_and_vocab.py` | 19 | `backend`, reference file name, template, declaration | 19 passed |
| **Total** | 302 | | **294 passed, 8 skipped**, 1511 warnings, ~7 s |

With `SPARQLRULES_FUSEKI_TEST` set, every `runnable()`-parametrized test gains a `fuseki` variant,
`test_conformance.py` gains `fuseki` and `fuseki-jena` per case (CONF-3.7), and `test_fuseki.py`
runs.

(`tests/test_hooks.py`, 19 tests of the agent hooks, was staged by the rules-adoption work while
this audit ran; it is not part of the retrofit baseline above. At a glance it writes only to
throwaway git repositories under `tmp_path`.)

### Test ids

`test_case[<case path relative to validation/conformance>-<backend>[-jena]]`, e.g.
`test_case[nac-rdflib]`, `test_case[forEach/order-oxigraph]`, `test_case[nac-fuseki-jena]`.

### Writes (R-16 audit)

| Where | Line | What is written | Destination |
|---|---|---|---|
| `tests/test_compile.py` | 37–38 | rule text | `tmp_path/rules.trig` |
| `tests/test_reference_and_vocab.py` | 31, 32 | rules and reference data | `tmp_path/rules.trig`, `tmp_path/reference.{ttl,trig}` |
| `tests/test_reference_and_vocab.py` | 70–71 (called from 78, 84, 86) | `mkdir` + small ontology files | `tmp_path/{SparqlPatterns,SparqlRules,app}/ontologies/*.ttl` |
| `tests/test_reference_and_vocab.py` | 81 | empty gist core stand-in | `tmp_path/gistCore.ttl` |
| `tests/test_reference_and_vocab.py` | 164 | a declaration | `tmp_path/rules.trig` |
| `tests/conftest.py` | 15 | `DROP ALL` | the Fuseki dataset at `$SPARQLRULES_FUSEKI_TEST` (only when set) |
| `tests/conftest.py` | `pytest_sessionfinish` | `reference-comparisons.json`, `.md` (CONF-3.15) | `build/reports/` under the repository root (ignored by `.gitignore`) `[since vNEXT]` |
| `tests/test_hooks.py`, `tests/test_report.py`, `tests/test_release_info.py` | — | throwaway git repositories, case copies, report files | `tmp_path` `[since vNEXT]` |
| `tests/test_fuseki.py` | 21 and every test | `DROP ALL`, inserts | the same Fuseki dataset (only when set) |
| `src/sparqlrules/conformance.py` | 89–91 | `DROP ALL` via `scratch()` | the same Fuseki dataset (fuseki runs only) |
| Python import system | — | `__pycache__/*.pyc` | `tests/__pycache__`, `src/sparqlrules/**/__pycache__` (ignored by `.gitignore`) |
| pytest cache provider | — | `.pytest_cache/` | repo root (ignored by `.gitignore`); absent with `-p no:cacheprovider` |

Not reached by any test, listed for completeness (they are CLI/app paths):
`src/sparqlrules/vocab.py:74–77` writes `~/.cache/sparqlrules/gistCore<version>.ttl` (or
`$SPARQLRULES_CACHE`) when `GIST_CORE` is unset and the file is not cached — reached by
`sparqlrules conformance` through `conformance.check_shapes` (CONF-3.10), never by pytest;
`src/sparqlrules/vocab.py:220` (`write_lock`, `sparqlrules pin`); `src/sparqlrules/check.py:75–76`
(`sparqlrules golden --write`, an app's generated files); `src/sparqlrules/check.py:92` and
`src/sparqlrules/testing.py:55` (temporary directories).

Verification on 2026-10-29: `git status --short` before the run showed only `?? specs/`; after
`.venv/bin/python -m pytest -q -p no:cacheprovider` it showed nothing modified (the `specs/` entry
had meanwhile been committed by the parallel adoption step).

## Errors and warnings

- Skip reason for `tests/test_fuseki.py`: `$SPARQLRULES_FUSEKI_TEST is not set`.
- Skip reason for the conformance test when the suite directory is missing:
  `no conformance suite at <path>`.
- Warnings in a normal run (1511): rdflib `DeprecationWarning: Dataset.default_context is
  deprecated` (from rdflib's own SPARQL evaluator and from `default_context` fallbacks), and one
  `PytestWarning: matching against an empty string will *always* pass` from
  `test_example_is_refused` (TEST-1.B1). Warnings are not errors (no `-W error`).
- `scratch()` without the variable raises `FusekiError` (a `StoreError`): `set
  $SPARQLRULES_FUSEKI_TEST to a Fuseki dataset the tests may empty (e.g.
  bin/fuseki-test-server.sh in an app)`.

## Usage

```bash
.venv/bin/python -m pytest                                    # everything (Fuseki skipped)
.venv/bin/python -m pytest -q -p no:cacheprovider              # same, no .pytest_cache
.venv/bin/python -m pytest tests/test_compile.py -k rewrite
.venv/bin/python -m pytest 'tests/test_conformance.py::test_case[nac-rdflib]'
SPARQLRULES_FUSEKI_TEST=http://127.0.0.1:3331/ds .venv/bin/python -m pytest   # empties that dataset
```

## Implementation map

| Piece | Where |
|---|---|
| Backend list | `src/sparqlrules/backends/__init__.py:31` `runnable()` |
| Fuseki scratch dataset | `src/sparqlrules/backends/fuseki.py:47–64` (`ENV`, `TEST_ENV`, `scratch()`) |
| Autouse Fuseki fixture | `tests/conftest.py:7–15` |
| Conformance parametrization | `tests/test_conformance.py:16–29` |
| Example lists | `tests/test_examples.py:17–24` |
| Shapes/compiler cross-check tables | `tests/test_reference_and_vocab.py:98–170` |

## Testing

This file specifies the tests themselves; nothing tests the test harness (the conftest fixture,
`runnable()` and the parametrization are exercised only by running the suite). No test docstring
cites a requirement ID yet (R-3 asks for it).

## Suspected bugs

- **TEST-1.B1** `tests/test_examples.py:22–24, 65–68`: `REFUSED = {"example_rule_invalid.trig":
  ""}` and `pytest.raises(RuleError, match="")` accept any `RuleError`, whatever its reason
  (pytest itself warns that an empty match always passes). If the invalid example started being
  refused for an unrelated reason (e.g. a parse problem introduced by an edit), the test would
  still pass. Severity: low–medium (weak assertion, R-3).
- **TEST-1.B2** `tests/test_fuseki.py:13, 71–81`: `test_make_backend_takes_the_url` and
  `test_term_text_is_ntriples` need no server but are under the module-level `skipif`, so they
  never run in a default `pytest`. Severity: low.
- **TEST-1.B3** `tests/test_examples.py:53–55`: `item = {} if rb.for_each is None else None`
  checks `rb.script()` only for rule bases **without** `srul:forEach`, so the one example whose
  script is a per-item program (`example_for_each_rule_set.trig`) never has its script parsed.
  Possibly intentional (a forEach script needs an item); unexplained in the test. Severity: low.
- **TEST-1.B4** `tests/conftest.py:11`: the fixture recognises conformance tests by the parameter
  name `case`. Any future backend-parametrized test that also has a parameter called `case` would
  silently skip the Fuseki reset and run on a dirty dataset. Severity: low (latent).
