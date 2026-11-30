# 3. Conformance runner and comparison (CONF-3)

Retrofit spec of the current behaviour, written 2026-10-29 from `src/sparqlrules/conformance.py`,
`src/sparqlrules/cli.py` and `tests/test_conformance.py` at the retrofit baseline. The case format is in
[02-conformance-cases.md](02-conformance-cases.md) (CONF-2).

## Purpose

Run one conformance case on one backend and dialect, compare the result with the case's
reference, and give a status; run the whole suite from the command line with a summary, or from
pytest with one test per case and backend.

## Requirements

- **CONF-3.1** `[since v0.1.0]` `run_case(d: Path, backend: str, dialect: str = "generic",
  supported=SUPPORTED) -> (status, detail)` returns one of `PASS`, `FAIL`, `XFAIL`, `XPASS`,
  `SKIP` and a detail string (empty for `PASS`). It writes no file.
- **CONF-3.2** `[since v0.1.0]` [changed vNEXT: a `[history]` case runs with a `History`, CONF-2.13] Order of evaluation in `run_case`:
  1. Parse `case.toml`. If `features` is empty or absent → `FAIL "case.toml lists no
     features"`; if any feature is not in `FEATURES` → `FAIL "case.toml names unknown features
     [<sorted names>]"`. (Unknown names win over the empty message.)
  2. If any feature is not in `supported` → `SKIP "needs <names joined by ', '>"` (sorted).
  3. `known = case["known_failures"][backend]` if present, else `None`.
  4. Build `RuleBase([d/"rules.trig"], dialect=dialect)`; make the runner — for `backend ==
     "fuseki"`, `Runner(rb, backends.fuseki.scratch())` (the dataset at
     `$SPARQLRULES_FUSEKI_TEST`, emptied with `DROP ALL`); otherwise `Runner(rb, backend)`.
     Load `input.trig`'s text; run with `now` from `run_time` (CONF-2.3) or `None`; take
     `runner.backend.dataset()`.
  5. A `RuleError` anywhere in step 4 is recorded as the refusal text `err = str(e)`.
     A `StoreError` returns at once: `("XFAIL", known)` if `known`, else
     `("FAIL", "store error: <e>")` — even for a case with `expect_error`.
     Any other exception propagates out of `run_case` (CONF-3.B4).
  6. Verdict:
     - with `expect_error`: ok iff `err` is not `None` and `expect_error in err` (substring,
       case-sensitive). Detail when not ok: `ran, expected a refusal mentioning '<expect_error>'`
       (the value's `repr`) if nothing was refused, else `refused for another reason: <err>`;
     - without `expect_error`, refused: not ok, `refused: <err>`;
     - otherwise: compare (CONF-3.3).
  7. If `known`: `("XPASS", "passes, though listed as a known failure (<known>)")` when ok, else
     `("XFAIL", <known>)`. Without `known`: `("PASS", "")` or `("FAIL", <detail>)`.
- **CONF-3.3** `[since v0.1.0]` `[changed vNEXT: numbers compared by datatype and value, F-5, D1 of Q-27]` Comparison (`conformance.quads`): each dataset becomes a Python
  `set` of `(s, p, o, g)`:
  - `g` is the graph IRI, or `None` for the default graph (the default graph is identified by
    `rulebase.default_graph(ds).identifier`, which handles rdflib's `default_graph` /
    `default_context` naming);
  - an object literal whose datatype IRI string ends with one of `#decimal`, `#integer`,
    `#double`, `#float`, `#int`, `#long` becomes `("number", <datatype IRI>, o.toPython())`, so a
    number equals another of the **same datatype** and the same value, whatever its lexical form
    (`2.50` and `2.5` as `xsd:decimal`; `"9.0E0"` and `"9e0"` as `xsd:double`), and never one of
    another datatype (`9`, `9.0`, `"9.0E0"^^xsd:double` are three different results). Before vNEXT
    the datatype was not part of the comparison (CONF-3.B1); other numeric datatypes (`xsd:short`, `xsd:nonNegativeInteger`, …) compare as
    RDF terms;
  - every other term compares by rdflib term equality; **blank nodes compare by identifier**,
    so a blank node never matches across the two datasets (CONF-3.B3).
  The case passes iff `want == have`: set equality over all quads in all graphs. It is not graph
  isomorphism, and an empty named graph is invisible (it has no quads).
- **CONF-3.4** `[since v0.1.0]` On Fuseki every case starts from an empty dataset
  (`scratch()` per case, step 4). The dataset is `$SPARQLRULES_FUSEKI_TEST`, never
  `$SPARQLRULES_FUSEKI`.
- **CONF-3.5** `[since v0.1.0]` Mismatch detail: `missing = sorted(want - have, key=str)`,
  `extra = sorted(have - want, key=str)`; the detail is `"; "`-joined: at most the first 3
  `missing <quad>` then at most the first 3 `unexpected <quad>`, with no totals. A quad is shown
  as `<s.n3()> <p.n3()> <o>` plus ` in <g.n3()>` for a named graph, where `<o>` is the Python
  value for a normalised number (e.g. `9.0`, `-1.5`, `12`: no datatype) and `o.n3()` otherwise.
- **CONF-3.6** `[since v0.1.0]` Known failures are matched by **backend name only**: the entry
  for the backend applies whatever the dialect, and whatever the failure (wrong result, refusal,
  wrong refusal, store error). The entry's reason text is not compared with the actual failure;
  an XFAIL detail is the entry's text, not the real error.
- **CONF-3.7** `[since v0.1.0]` [changed vNEXT: runs per target too, CONF-3.17, CONF-3.18] pytest (`tests/test_conformance.py`): `CASES` is the sorted list
  of case directories (empty if the suite folder is missing, which skips the test with
  `no conformance suite at <path>`). `RUNS = [(b, "generic") for b in runnable()] + [("fuseki",
  "jena")]` if fuseki is runnable. The test is parametrized over `case` (outer id: the relative
  path) and `(backend, dialect)` (id: the backend, or `<backend>-<dialect>` for non-generic). The
  `allegrograph` dialect is never run. `oxigraph` and `rdflib` run only the generic dialect.
- **CONF-3.8** `[since v0.1.0]` pytest mapping: `XFAIL` → `pytest.xfail(detail)`; `SKIP` →
  `pytest.skip(detail)`; otherwise `assert status == "PASS", detail`, so `FAIL` and `XPASS` both
  fail the test with the detail as the assertion message (XPASS is therefore strict).
- **CONF-3.9** `[since v0.1.0]` CLI: `sparqlrules conformance [DIR] [--backend B]...
  [--dialect D]` calls `conformance.main(DIR, backends, dialect)`. `DIR` defaults to
  `<SparqlRules checkout>/validation/conformance` (`repo_dirs()["SparqlRules"][0]`, i.e.
  `$SPARQLRULES_DIR` or the package's checkout); it must contain `README.md` or the command exits
  with `SystemExit("no conformance suite at <path>: give its directory, or set
  SPARQLRULES_DIR")`. `--backend` is repeatable and unvalidated; the default is `runnable()`
  (fuseki included when `$SPARQLRULES_FUSEKI_TEST` is set, which every case then empties).
  `--dialect` (default `generic`) applies to **every** backend. `python -m
  sparqlrules.conformance [DIR]` runs `oxigraph` and `rdflib`, generic.
- **CONF-3.10** `[since v0.1.0]` After all backends, `main` runs `check_shapes(suite, cases)`:
  `vocab = locate(suite.parent, "14.1.0")` (gist core version hard-coded; downloads it into
  `~/.cache/sparqlrules` if `GIST_CORE` is unset and it is not cached), the shapes graph from
  `validate.shapes_graph(vocab)`, the vocabulary from every `vocab.definitions` file, then
  `validate.shacl(<default graph of rules.trig>, shapes, vocabulary)` for each case **without**
  `expect_error`. Only the default graph of `rules.trig` is validated.
- **CONF-3.11** `[since v0.1.0]` `main` returns 1 if any status is `FAIL` or `XPASS` or any case
  fails the shapes, else 0. `XFAIL` and `SKIP` do not fail the run. The CLI wraps it; a
  `ManifestError`, `VocabError`, `RuleError` or `StoreError` escaping it prints
  `sparqlrules: <e>` to stderr and exits 2. Other exceptions print a traceback.
- **CONF-3.12** `[since v0.1.0]` `[changed vNEXT: every comparison is now recorded and pytest writes
  a report, CONF-3.13 to CONF-3.15; requested 2026-10-29 through rule R-3]` `main` writes no report file: it prints to stdout. (Until vNEXT pytest kept only its
  own outcome; it now writes the report, CONF-3.15.) There is no shared comparison helper outside this module; `quads` and the
  comparison in `run_case` are used only by the conformance suite.
- **CONF-3.13** `[since vNEXT]` Every call of `run_case` that returns appends one row to the process-wide list
  `sparqlrules.conformance.REPORT`, whatever the status. A call that raises (a malformed
  `expected.trig` or `case.toml`, a bad `run_time`) records nothing. A row is a dict with exactly
  these keys: `case` (the case directory relative to the suite root, `/`-separated; the absolute path if
  it is not under a directory named `conformance`), `backend`, `dialect`, `reference` (`"expect_error"`
  when the case expects a refusal, else `"expected.trig"`; `null` when the case ended before its rules
  could be judged: bad `features`, SKIP, or a store error), `status` (the status
  returned), `detail` (the detail returned), `missing` and `unexpected` (the number of quads in the
  reference but not the result, and the reverse, as integers when the result was compared with
  `expected.trig`, else `null`, as for an unexpected refusal). `run_case`'s return value and the CLI output are unchanged.
- **CONF-3.14** `[since vNEXT]` `sparqlrules.conformance.write_report(rows, directory)` creates
  `directory` (and parents) and writes two files, both sorted by (`case`, `backend`, `dialect`):
  `reference-comparisons.json` (the rows as a JSON array, indented 1, keys sorted) and
  `reference-comparisons.md` (a heading `# Reference comparisons`, a line `N comparisons`, a table of
  counts per backend, dialect and status, then one table row per comparison: case, backend, dialect,
  reference, status, missing, unexpected, detail). It returns the path of the JSON file. Rows with a
  `reference` of `null` are listed and counted like the others.
- **CONF-3.15** `[since vNEXT]` At the end of a pytest session, `tests/conftest.py` writes the report
  for the rows recorded in that session to `build/reports/` under the repository root (ignored by git,
  rule R-16) when at least one row was recorded, and nothing otherwise. CI uploads that folder.

### Targets

- **CONF-3.16** `[since vNEXT]` `run_case(d, backend, dialect="generic", supported=SUPPORTED, target="sparql11")` builds the
  rule base with `target=` (CONF-3.2, step 4); the report rows (CONF-3.13) gain a key `target`, the
  files of CONF-3.14 a `target` column after `dialect`, and their sort key (`case`, `backend`,
  `dialect`, `target`). Under `sparql11` everything else is as before.
- **CONF-3.17** `[since vNEXT]` Under `sparql12`, a case is run and compared exactly as under
  `sparql11` (CONF-3.3), with the same `expected.trig` (TGT-1.8). On rdflib it is SKIP with the detail
  `the rdflib backend reads SPARQL 1.1 only` (TGT-1.9). pytest (CONF-3.7) adds the runs
  `("oxigraph", "generic", "sparql12")`, and `("fuseki", "generic", "sparql12")` when Fuseki is
  runnable; the test id adds `-sparql12`.
- **CONF-3.18** `[since vNEXT]` Under `srl` (compile-only, SRL-1.14) `backend` must be `"srl"`, and no
  store is used. Per case:
  - with `expect_error` and no `[srl]` table: building `RuleBase(..., target="srl")` must raise an error
    containing it: PASS, else FAIL;
  - else by the case's `[srl]` table (CONF-2.14), which wins over `expect_error`: `expected`: PASS if `listing()` equals the file
    after both are *normalized* (every line whose first non-blank character is `#` removed, every run of
    whitespace made one space, leading and trailing whitespace removed), else FAIL with the first
    differing token of each; `refuses`: PASS if building raises RB-6.122 containing the substring, else
    FAIL; `compiles`: PASS if it compiles, else FAIL; no `[srl]` table: FAIL `no [srl] expectation in
    case.toml`.
  - The report's `reference` is `"expect_error"`, `"expected.srl"`, `"srl refuses"` or `"compiles"`.
    `[known_failures]` matches the backend name `srl` (CONF-3.6). pytest adds one run
    `("srl", "generic", "srl")` per case. The comparison is of text, not of meaning; the coverage
    matrix records the missing reference for meaning.

## Specifications

### CLI output (exact format)

```
<N> cases in <suite path>
                                              (blank line)
== <backend>[, <dialect> dialect]             (dialect shown only when not generic)
  <STATUS padded to 5>  <case path relative to suite>[  <detail>]
                                              (blank line after each backend)
== shapes
  FAIL   <case path> does not conform\n<pyshacl results text>      (per non-conforming case)
  PASS   every case that expects a result conforms to both shape files   (when none fail)
                                              (blank line)
<backend>: <n> PASS, <n> FAIL, <n> XFAIL, <n> XPASS, <n> SKIP      (only non-zero counts, per backend)
```

Run of 2026-10-29 (no Fuseki): `95 cases in <checkout>/validation/conformance`,
`oxigraph: 95 PASS`, `rdflib: 95 PASS`, shapes PASS, exit status 0.

### Status table

| Status | Meaning | Fails `main`? | pytest |
|---|---|---|---|
| PASS | matched the reference | no | passed |
| FAIL | wrong result, wrong/no refusal, store error, bad `features` | yes | failed (assert) |
| XFAIL | not ok, and listed for this backend | no | xfailed |
| XPASS | ok, but listed for this backend | yes | failed (assert) |
| SKIP | needs a feature the engine does not declare | no | skipped |

## Errors and warnings

All detail strings, verbatim (`<…>` are substitutions):

| Status | Detail |
|---|---|
| FAIL | `case.toml lists no features` |
| FAIL | `case.toml names unknown features [<list repr>]` |
| SKIP | `needs <f1>, <f2>` |
| FAIL | `store error: <StoreError text>` |
| FAIL | `ran, expected a refusal mentioning '<expect_error>'` |
| FAIL | `refused for another reason: <RuleError text>` |
| FAIL | `refused: <RuleError text>` |
| FAIL | `missing <quad>; …; unexpected <quad>; …` (≤3 of each) |
| XFAIL | `<known_failures reason>` |
| XPASS | `passes, though listed as a known failure (<reason>)` |

## Usage

```bash
.venv/bin/sparqlrules conformance                        # every runnable backend, generic dialect
.venv/bin/sparqlrules conformance --backend rdflib
SPARQLRULES_FUSEKI_TEST=http://127.0.0.1:3331/ds .venv/bin/sparqlrules conformance --backend fuseki --dialect jena
.venv/bin/python -m pytest tests/test_conformance.py
```

```python
from sparqlrules.conformance import run_case
status, detail = run_case(Path("validation/conformance/forEach/order"), "oxigraph")
```

## Implementation map

| Piece | Where |
|---|---|
| Numeric datatypes | `src/sparqlrules/conformance.py` `NUMERIC` |
| Dataset → quad set | `src/sparqlrules/conformance.py` `quads` |
| Comparison rows | `src/sparqlrules/conformance.py` `REPORT` (CONF-3.13) |
| One case, recorded | `src/sparqlrules/conformance.py` `run_case` (records a row), `_case_name` |
| One case, judged | `src/sparqlrules/conformance.py` `_run_case` (the former body of `run_case`) |
| The report files | `src/sparqlrules/conformance.py` `write_report` (CONF-3.14) |
| Quad display | `src/sparqlrules/conformance.py` `_show` |
| Shapes check | `src/sparqlrules/conformance.py` `check_shapes` |
| Suite run, summary | `src/sparqlrules/conformance.py` `main` |
| CLI options | `src/sparqlrules/cli.py:46–61` |
| pytest | `tests/test_conformance.py`; the session report: `tests/conftest.py` `pytest_sessionfinish` (CONF-3.15) |

## Testing

`run_case` is exercised by the 190 conformance tests (all PASS today) and `tests/test_report.py`
(which also drives a `FAIL`); the `XFAIL`, `XPASS` and `SKIP` paths, `quads` normalisation, `_show`, `check_shapes` and `main` have no test
of their own. Behaviour stated above for those paths was confirmed on 2026-10-29 by running
`run_case` on modified copies of cases in a scratch directory (not in the repository).

- CONF-3.13, CONF-3.14, CONF-3.16 (the `target` key and column): `tests/test_report.py`. CONF-3.17: the
  `-sparql12` runs of `tests/test_conformance.py`, and `tests/test_targets.py::test_conformance_target_sparql12`
  (the rdflib SKIP and the heading, CLI-1.26). CONF-3.15: the pytest run itself (the report in
  `build/reports/`); no test asserts the file's presence.

## Suspected bugs

- **CONF-3.B1** (**fixed in vNEXT**, CONF-3.3, F-5; the two references it hid, `aggregation`'s means and
  `bindExpression/roundHalfAwayFromZero`, re-worked by hand as `xsd:decimal`) `src/sparqlrules/conformance.py:36, 55–56`: numbers are compared by Python value
  across datatypes. Confirmed: changing `bindExpression/arithmetic`'s expected `ex:calc 9.0`
  (decimal) to `"9"^^xsd:integer` or `"9.0E0"^^xsd:double` still PASSes on oxigraph and rdflib.
  So the case's own claim "Dividing integers gives a decimal" is not checked, nor is the result
  datatype of any computed value (`requiresDatatype/computed-*`, aggregations, `fn/*`). It also
  contradicts dev-rules R-3 ("exact dataset isomorphism (no tolerance)"). Severity: **high** for
  the reference's strength (wrong-datatype results go unnoticed).
- **CONF-3.B2** `tests/test_conformance.py` (whole file): pytest never calls `check_shapes`, so a
  case whose rules do not conform to the shapes passes `python -m pytest`, which CLAUDE.md calls
  "everything below except verify.py". Only `sparqlrules conformance` enforces CONF-2.8.
  Severity: medium.
- **CONF-3.B3** `src/sparqlrules/conformance.py:49–58, 137–138`: blank nodes compare by
  identifier, not by isomorphism, and nothing enforces "expected outputs hold no blank nodes".
  Confirmed: adding `d:z ex:note [ ex:v 1 ] .` to both `input.trig` and `expected.trig` of
  `assert/basic` FAILs on both backends with `missing _:n… / unexpected _:N…`, though the data
  is untouched. A rule that legitimately keeps or mints blank nodes can never have a passing
  case. Severity: medium (latent; no case has blank nodes today).
- **CONF-3.B4** `src/sparqlrules/conformance.py:111–137`: only `RuleError` and `StoreError` are
  caught. A missing `expected.trig` (confirmed: `FileNotFoundError`), a TriG or TOML syntax
  error, or `--backend foo` (`ValueError` from `make_backend`) escapes `run_case`; in
  `sparqlrules conformance` that aborts the whole run with a traceback and no summary. In pytest
  only that test errors. Severity: medium-low.
- **CONF-3.B5** `src/sparqlrules/conformance.py:110, 126–127, 143–144`: known failures are keyed
  by backend only (CONF-3.6). Consequences: a failure seen only with `--dialect jena` on Fuseki
  cannot be listed without also covering the generic run; a listed case that starts failing for
  a different reason stays XFAIL; on a `StoreError` the XFAIL detail hides the real error.
  Severity: low (no entries exist today).
- **CONF-3.B6** `src/sparqlrules/conformance.py:126–127`: a `StoreError` is never checked against
  `expect_error`, so a refusal an engine raises as a store error FAILs ("store error: …"). The
  README says a refusal "at load or while running" passes. Severity: low.
- **CONF-3.B7** `src/sparqlrules/conformance.py:184`: `check_shapes` hard-codes gist core
  `"14.1.0"` and may download it from the network into `~/.cache/sparqlrules`; offline without a
  cache or `GIST_CORE`, `sparqlrules conformance` ends with `sparqlrules: cannot download gist
  core …` after running every case. Severity: low.
- **CONF-3.B8** `src/sparqlrules/conformance.py:139–142, 178`: the mismatch detail lists at most
  3 missing and 3 unexpected quads with no totals, and prints normalised numbers without their
  datatype, so `missing … 9` cannot tell `xsd:integer` from `xsd:decimal`. Severity: low.
- **CONF-3.B9** `src/sparqlrules/cli.py:49–57`: `--dialect` applies to oxigraph and rdflib too,
  where it changes nothing the runner executes (they run the SELECT, which is the same in every
  dialect) but labels the output `, jena dialect`; the summary is keyed by backend, not dialect.
  pytest pairs `jena` with fuseki only. Severity: low (misleading output).
- **CONF-3.B10** `src/sparqlrules/conformance.py:49–58`: graph existence is not compared, so an
  archive's empty copy (`archive/empty-source`) or a Construct graph cleared to empty cannot be
  told from no graph at all. Severity: informational (a limit of quad sets).
