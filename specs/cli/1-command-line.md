# 1. The `sparqlrules` command (CLI-1)

## Purpose

`sparqlrules` is the one console command of the package. It finds an application's
`sparqlrules.toml` (APP-3), then checks, compiles or pins that application's rules, says where the
vocabularies were found, or runs the srul: conformance suite. This file specifies the package
metadata, the argument parser, every subcommand except the stages of `check` (CLI-2), and the exit
codes.

Retrofit of branch `feature/agent-dev-rules` (package version 0.1.0, nothing released). A
`compile --file RULES.trig` option (compile rule files with no `sparqlrules.toml`, repeatable, with
`--dialect`) is described in `CLAUDE.md` but exists only on branch `feature/compile-file`; it is
**not** part of this branch and is not specified here.

## Requirements

### Package

- **CLI-1.1** [since v0.1.0] The distribution is named `sparqlrules`, version `0.1.0`, built with
  setuptools (`setuptools>=64`, backend `setuptools.build_meta`) from packages found under `src/`.
  `sparqlrules.__version__` is `"0.1.0"`.
- **CLI-1.2** [since v0.1.0] It requires Python `>=3.11` (it uses `tomllib`) and the runtime
  dependencies `rdflib>=7.1` [changed vNEXT: `rdflib>=7.1,<8`, since `rdfio` uses two rdflib internals, TT-1.9], `pyshacl>=0.26`, `pyoxigraph>=0.5.12`. The optional extra `test`
  adds `pytest`.
- **CLI-1.3** [since v0.1.0] The console script `sparqlrules` calls `sparqlrules.cli:main`, which
  returns the exit code. `python -m sparqlrules.cli` does the same (`sys.exit(main())`).
- **CLI-1.4** [since v0.1.0] The package ships no vocabulary files. It must be installed editable
  (`pip install -e`) from a SparqlRules checkout, or `SPARQLRULES_DIR` must name one (LOC-4.1).

### Parser

- **CLI-1.5** [since v0.1.0] Program name `sparqlrules`; the description is the module docstring
  of `cli.py`, printed raw (`RawDescriptionHelpFormatter`); see Specifications for its text.
- **CLI-1.6** [since v0.1.0] Global option `-C MANIFEST` / `--manifest MANIFEST`, help
  `the sparqlrules.toml (default: found from the current directory)`. It must come **before** the
  subcommand. It is a file or a directory (APP-3.2). `conformance` ignores it.
- **CLI-1.7** [since v0.1.0] A subcommand is required, one of `check`, `golden`, `compile`, `pin`,
  `vocab`, `conformance`. Missing or unknown, argparse prints the usage and
  `sparqlrules: error: the following arguments are required: command` or
  `sparqlrules: error: argument command: invalid choice: '<x>' (choose from check, golden, compile, pin, vocab, conformance)`
  on stderr and exits 2.

### Dispatch and exit codes

- **CLI-1.8** [since v0.1.0] Order of work: parse arguments; if the command is `conformance`, run
  it (CLI-1.20) without reading any manifest; otherwise load the manifest (APP-3); then
  `check`/`golden`/`compile` run without locating the vocabularies; `vocab` and `pin` first locate
  them (`locate(m.root, m.gist_core)`, LOC-4), which can download gist core.
- **CLI-1.9** [since v0.1.0] Exit codes:

  | Code | When |
  |---|---|
  | 0 | the command succeeded (`check`/`golden`: every check passed) |
  | 1 | `check`/`golden`: at least one check failed; `conformance`: a FAIL, an XPASS or a shape failure; **also** any uncaught Python exception (traceback on stderr) and a `SystemExit` with a message (message on stderr) |
  | 2 | a `ManifestError`, `VocabError`, `RuleError` or `StoreError` escaped the command: printed as `sparqlrules: <message>` on stderr; also every argparse usage error |

- **CLI-1.10** [since v0.1.0] Only those four exception classes are caught. Everything else
  (malformed `--item`, unparsable `--now`, missing manifest file given with `-C`, invalid TOML,
  a parse error in a file a rule file imports, unknown conformance backend) ends with a Python
  traceback and exit 1. (See Suspected bugs.) [changed vNEXT: an unresolved import and a rule file
  that is not TriG no longer reach the CLI as exceptions; `check` reports them (CLI-2.22, CLI-2.23)]

### `check`

- **CLI-1.11** [since v0.1.0] `sparqlrules check [--only ONLY] [--write]`. `--only`: help
  `comma-separated stages: imports, terms, shacl, interface, compile, golden, negatives, extra`; the
  value is split on `,` with no trimming. Empty or absent means every stage. `--write`
  (flag), help `regenerate out-of-date generated files`. Runs CLI-2 and exits 0 if every check
  passed, else 1.

### `golden`

- **CLI-1.12** [since v0.1.0] `sparqlrules golden [--write]` (`--write` has no help text) is
  exactly `check --only compile,golden [--write]`: same output, same exit codes.

### `compile`

- **CLI-1.13** [since v0.1.0] `sparqlrules compile [ruleset] [--item VAR=VALUE]... [--script]
  [--unroll UNROLL] [--now NOW]`. Option help texts:
  `--item`: `a srul:forEach item's value (an IRI), repeatable` (append, default `[]`);
  `--script`: `one SPARQL Update request, every rule in order`;
  `--unroll`: `with --script: repetitions of a ToFixpoint rule` (int, default `20`);
  `--now`: `the run's time, ISO 8601 with a zone (e.g. 2026-10-24T22:15:30Z), which names an archiving rule's copy in a --script`.
  The positional `ruleset` has no help text.
- **CLI-1.14** [since v0.1.0] The ruleset is chosen by `Manifest.ruleset(name)` (APP-3.12): with no
  name the manifest must have exactly one ruleset. The rule base is built with the ruleset's
  `output_prefixes`, `require_in_graph` and `dialect` (APP-3.6). No SHACL, term or import check is
  run, and the vocabularies are not located.
- **CLI-1.15** [since v0.1.0] Each `--item` is split at the **first** `=` into a variable name and a
  value. The name may be given with or without `?`. The value is always made an IRI
  (`URIRef(value)`); a literal item value cannot be given. When items are given, every item
  variable of the rule set's `srul:forEach` pattern must be among them, or the rule base refuses:
  `the item does not bind ['?a', '?b']`; an item variable with a required datatype refuses an IRI:
  `the item binds ?v to <iri>, but ?v requires xsd:integer` (exit 2). Names that are not item
  variables are accepted and ignored.
- **CLI-1.16** [since v0.1.0] [changed vNEXT: `--script` on a forEach set needs `--item`, F-4, D2 of Q-27] Output, written to stdout with no trailing extra newline beyond the
  text's own, exit 0:
  - with `--script`: `RuleBase.script(item, unroll=UNROLL, now=NOW)` -- every step of the rule
    base (archiving steps included) as one SPARQL Update request, each operation headed
    `#@op NN`, a `ToFixpoint` rule repeated UNROLL times (`#@op NN (repeat k of n)`), a Construct
    output graph cleared before its first writer (`#@op NN (clear the Construct output)` then
    `CLEAR SILENT GRAPH <g>`), PREFIX declarations once at the top, operations joined by ` ;`
    and a blank line. `--item` is optional with `--script`, except on a rule base with a
    `srul:forEach` set: there, without `--item`, the command is refused (exit 2) with
    `sparqlrules: --script on a srul:forEach rule set needs --item: without one, the script would
    process every item at once, not one at a time in order`, checked after the rule base is built
    and before anything is written. (`RuleBase.script({})` keeps EMIT-2.12's behaviour: the
    item variables stay unbound.) [changed vNEXT: F-16] A rule base whose `srul:ToFixpoint` set holds
    a cascade (RB-5.8) is refused too (exit 2), with EMIT-2.12's message: only the runner's repeated
    pass computes it.
  - else, with at least one `--item`: one SPARQL Update request of every **pattern rule**
    (`rb.rules`, so archiving steps are left out and no Construct graph is cleared) compiled
    for that item, with no execution-order header.
  - else: `RuleBase.listing()` -- the execution-order header, then every step's update as one
    request (the same text `check` keeps current in a ruleset's `listing` file, CLI-2.14).
- **CLI-1.17** [since v0.1.0] `--now` is parsed with `datetime.fromisoformat` after replacing `Z`
  by `+00:00`. A time without a zone is refused (exit 2):
  `the run's time must say its time zone (a naive datetime is ambiguous)`. `--script` over a rule
  base with an archiving rule and no `--now` is refused (exit 2):
  `<archive label>: an archiving rule names its copy from the run's time; pass script(..., now=)`.
  `--now` and `--unroll` are ignored without `--script`.

### `pin`

- **CLI-1.18** [since v0.1.0] `sparqlrules pin` (no options) computes the pins (LOC-4.14), writes
  them to `<app root>/sparqlrules.lock` (APP-3.15), then prints one line per pinned item --
  the name left-justified in 30 columns, a space, then the commit (repositories) or version
  (`gistCore`), followed by `  (uncommitted changes)` when the record is dirty -- and finally
  `wrote <absolute path of sparqlrules.lock>`. Exit 0. It does not run the checks first.

### `vocab`

- **CLI-1.19** [since v0.1.0] `sparqlrules vocab` (no options) prints, per repository in the order
  `SparqlPatterns`, `SparqlRules`, the name left-justified in 30 columns, a space, and the resolved
  checkout directory; then `gist core <version>` left-justified in 30 columns, a space, and the gist
  core file (resolved). Exit 0. It does not check that the gist core file exists when `GIST_CORE`
  names it.

### `conformance`

- **CLI-1.20** [since v0.1.0] `sparqlrules conformance [dir] [--backend BACKEND]... [--dialect
  DIALECT]`. Help texts: `dir`: `the suite (default: validation/conformance in the SparqlRules
  checkout)`; `--backend` (append): `oxigraph, rdflib and/or fuseki (default: each one runnable
  here). fuseki runs on the dataset at $SPARQLRULES_FUSEKI_TEST, which each case empties`;
  `--dialect` (default `generic`): `generic, allegrograph or jena: the SPARQL the rules compile to,
  which a backend running rules in the store executes (default: generic)`.
- **CLI-1.21** [since v0.1.0] Default backends: `oxigraph`, `rdflib`, plus `fuseki` when
  `$SPARQLRULES_FUSEKI_TEST` is set and non-empty. Neither backend nor dialect is validated by the
  command line: an unknown dialect makes every case FAIL with
  `refused: unknown dialect '<d>': use one of generic, allegrograph, jena`; an unknown backend
  raises `ValueError: unknown backend '<b>': use 'oxigraph', 'rdflib' or 'fuseki[:<url>]'`
  (traceback, exit 1).
- **CLI-1.22** [since v0.1.0] Suite: `dir` as given (not checked to exist); with no `dir`,
  `<SparqlRules checkout>/validation/conformance` (LOC-4.1), which must contain `README.md`, else
  `SystemExit`: `no conformance suite at <path>: give its directory, or set SPARQLRULES_DIR`
  (stderr, exit 1). Cases are the parent directories of every `case.toml` below it, sorted.
- **CLI-1.23** [since v0.1.0] Output (stdout): `<n> cases in <suite>` and a blank line; per backend
  `== <backend>` (plus `, <dialect> dialect` unless generic), one line per case
  `  <STATUS padded to 5>  <case path relative to suite>[  <detail>]`, a blank line; then
  `== shapes` with either `  FAIL   <case> does not conform` followed by the SHACL report for each
  non-conforming case that expects a result, or
  `  PASS   every case that expects a result conforms to both shape files`; a blank line; then per
  backend `<backend>: ` and the non-zero counts as `<k> <STATUS>` joined by `, ` in the order PASS,
  FAIL, XFAIL, XPASS, SKIP. Exit 1 if any FAIL or XPASS or shape failure, else 0. The case
  semantics (statuses, comparison by value, `known_failures`, `features`) belong to the
  conformance suite's own spec.
- **CLI-1.24** [since v0.1.0] The shape check locates the vocabularies with gist core version
  `14.1.0` fixed (`locate(suite.parent, "14.1.0")`), whatever any app says; it can download it.


### Targets

- **CLI-1.25** [since vNEXT] **`compile --target T`.** Help text: `the language to compile to: sparql11,
  sparql12 or srl (default: the ruleset's target setting)`. Default `None`: the ruleset's `target`
  (APP-3.18). Given, it overrides the setting (`rs.rulebase(target=T)`). An unknown `T` is refused by the
  rule base: `sparqlrules: unknown target '<T>': use one of sparql11, sparql12, srl` (exit 2). Under
  `srl`, `compile` prints `listing()` (SRL-1.3), and refuses (exit 2) both
  `--script` (`sparqlrules: --script writes SPARQL Update, and the srl target has none`) and
  `--item` (`sparqlrules: --item binds a srul:forEach item, and the srl target has none`), before the
  rule base is built. A rule base the target refuses prints RB-6.122's message, its lines included
  (exit 2).
- **CLI-1.26** [since vNEXT] **`conformance --target T`.** Help text: `sparql11, sparql12 or srl: the
  language the rules compile to (default: sparql11). srl is compiled and compared as text, not run`.
  Default `sparql11`. An unknown `T` (RB-6.120), or `srl` with a `--dialect` other than `generic`
  (RB-6.121), is refused before any case runs (`sparqlrules: <message>`, exit 2, nothing on stdout).
  `T` is passed to `run_case` (CONF-3.16) for every case. Under `srl` the
  backends are not used: each case is checked once, reported under the backend name `srl` (CONF-3.18),
  and `--backend` is refused if given (`sparqlrules: --backend has no meaning for the srl target, which
  is not run`, exit 2). Under `sparql12`, rdflib is not run and is reported as SKIP for every case
  (`the rdflib backend reads SPARQL 1.1 only`, TGT-1.9). The output (CLI-1.23) adds `, <target>
  target` after the backend (and dialect) heading unless the target is `sparql11`.
- **CLI-1.27** [since vNEXT] **Help.** The module docstring's lines for `compile` and `conformance`
  become:
  ```
      sparqlrules compile [RULESET] [--target T] [--item VAR=VALUE ...] [--script --unroll N --now TIME]
                                               the compiled rules: every rule's update, one script, or SPARQL-RL
      sparqlrules conformance [DIR] [--backend B] [--dialect D] [--target T]   run the srul: conformance suite
  ```

## Specifications

### Help text (module docstring, printed by `sparqlrules --help`)

```
srul: the command line.

    sparqlrules check [--only STAGE,...] [--write]   every check sparqlrules.toml asks for (see check.py)
    sparqlrules golden [--write]                     only the generated-files check; --write regenerates them
    sparqlrules compile [RULESET] [--item VAR=VALUE ...] [--script --unroll N --now TIME]
                                             the compiled SPARQL: every rule's update, or one script
    sparqlrules pin                                  record the vocabulary versions in sparqlrules.lock
    sparqlrules vocab                                where the vocabularies were found
    sparqlrules conformance [DIR] [--backend B] [--dialect D]   run the srul: conformance suite

Run from the app's directory (or below it): sparqlrules.toml is found there or above.
```

The usage lines and option wrapping are argparse's and depend on the terminal width.

### What each subcommand reads and writes

| Subcommand | Reads manifest | Locates vocab (may download gist core) | Writes |
|---|---|---|---|
| `check` | yes | yes | with `--write`: stale generated files |
| `golden` | yes | yes | with `--write`: stale generated files |
| `compile` | yes | **no** | stdout only |
| `pin` | yes | yes | `sparqlrules.lock` |
| `vocab` | yes | yes | nothing |
| `conformance` | no | yes (gist core 14.1.0, for the shape check) | nothing (fuseki: empties `$SPARQLRULES_FUSEKI_TEST`) |

`CLAUDE.md` says `compile` downloads gist core on first use; on this branch it does not.

### `compile` output selection

| `--script` | `--item` given | Output |
|---|---|---|
| yes | yes, or the rule base has no forEach set | `rb.script(item, unroll, now)` |
| yes | no, and the rule base has a forEach set | refused, exit 2 (CLI-1.16) |
| yes | any, and the rule base's `srul:ToFixpoint` set holds a cascade (RB-5.8) | refused, exit 2 (CLI-1.16, EMIT-2.12) |
| no | yes | `rb.request([rb.compile(r, item, prologue=False) for r in rb.rules])` |
| no | no | `rb.listing()` |

## Errors and warnings

All `sparqlrules: ...` lines go to stderr; the exit code is 2.

| Message | Level / exit | Cause |
|---|---|---|
| `sparqlrules: no sparqlrules.toml in <dir> or any directory above it` | error, 2 | no manifest found (APP-3.1) |
| `sparqlrules: sparqlrules.toml has <n> rulesets; name one: <a>, <b>` | error, 2 | `compile` with no ruleset name and n != 1 |
| `sparqlrules: no ruleset '<x>' in sparqlrules.toml; there are: <a>, <b>` | error, 2 | unknown ruleset name |
| `sparqlrules: the item does not bind ['?v', ...]` | error, 2 | `--item` misses item variables |
| `sparqlrules: the item binds ?v to <iri>, but ?v requires <datatypes>` | error, 2 | item value has the wrong type (always, for a literal item variable) |
| `sparqlrules: the run's time must say its time zone (a naive datetime is ambiguous)` | error, 2 | `--now` without a zone |
| `sparqlrules: <label>: an archiving rule names its copy from the run's time; pass script(..., now=)` | error, 2 | `--script` with an archiving rule, no `--now` |
| `sparqlrules: <file>: not valid TriG: <rdflib message>` | error, 2 | `compile` of an unparsable rule file |
| `sparqlrules: unknown dialect '<d>': use one of generic, allegrograph, jena` | error, 2 | `compile` with a bad `dialect` setting |
| `sparqlrules: unknown target '<t>': use one of sparql11, sparql12, srl` | error, 2 | `compile` with a bad `target` setting or `--target` (CLI-1.25) |
| `sparqlrules: --script writes SPARQL Update, and the srl target has none` | error, 2 | CLI-1.25 |
| `sparqlrules: --script on a srul:forEach rule set needs --item: without one, the script would process every item at once, not one at a time in order` | error, 2 | CLI-1.16 (F-4) |
| `sparqlrules: <set>: holds a cascade (a later rule feeds an earlier one), which only repeating the whole pass until nothing changes computes; a script cannot, so run it with the runner` | error, 2 | `--script` on a set holding a cascade (CLI-1.16, EMIT-2.12, F-16) |
| `sparqlrules: --item binds a srul:forEach item, and the srl target has none` | error, 2 | CLI-1.25 |
| `sparqlrules: <set>: cannot be compiled to SPARQL-RL:` and its reasons | error, 2 | `compile` under `srl` (RB-6.122) |
| `sparqlrules: --backend has no meaning for the srl target, which is not run` | error, 2 | CLI-1.26 |
| `sparqlrules: no <SparqlPatterns|SparqlRules> checkout at <dir> (set <ENV> to one)` | error, 2 | LOC-4.3 |
| `sparqlrules: cannot download gist core <v> from <url>: <err>; set GIST_CORE to a local copy` | error, 2 | LOC-4.8 |
| `unknown stages [...]: choose from imports, terms, shacl, interface, compile, golden, negatives, extra` | error (SystemExit), 1 | CLI-2.2 |
| `no conformance suite at <path>: give its directory, or set SPARQLRULES_DIR` | error (SystemExit), 1 | CLI-1.22 |
| Python traceback (`ValueError: dictionary update sequence element #0 has length 1; 2 is required`, `ValueError: Invalid isoformat string: '...'`, `FileNotFoundError`, `tomllib.TOMLDecodeError`, ...) | crash, 1 | CLI-1.10 |

## Usage

```bash
cd ~/dev/myapp
.venv/bin/sparqlrules check                          # every stage
.venv/bin/sparqlrules check --only terms,shacl
.venv/bin/sparqlrules golden --write                 # regenerate the listing files
.venv/bin/sparqlrules compile billing > billing.rq   # the listing of one ruleset
.venv/bin/sparqlrules compile nightly --script --now 2026-10-24T22:15:30Z --unroll 5
.venv/bin/sparqlrules compile bookings --item _Req=http://example.org/req/7
.venv/bin/sparqlrules -C ../other-app vocab
.venv/bin/sparqlrules pin
.venv/bin/sparqlrules conformance --backend oxigraph --dialect jena
.venv/bin/sparqlrules compile billing --target srl > billing.srl
.venv/bin/sparqlrules conformance --target sparql12 --backend oxigraph
.venv/bin/sparqlrules conformance --target srl
```

## Implementation map

| What | Where |
|---|---|
| Package metadata, entry point | `pyproject.toml` lines 5-19; `src/sparqlrules/__init__.py` `__version__` (line 10) |
| Parser and dispatch | `src/sparqlrules/cli.py` `main` lines 26-94; docstring lines 1-12 |
| Caught exceptions, exit 2 | `cli.py` lines 91-93 |
| `compile` item / script / listing | `cli.py` lines 69-86 (the `srl` refusals of CLI-1.25 at 72-75); `emit.py` `Emitter.compile` 310, `script` 424, `request` 447, `listing` 473; `rulebase.py` `normalize_item` 1116, `archive_stamp` 204, `DIALECTS` 239 |
| `pin`, `vocab` | `cli.py` lines 78-90; `vocab.py` `locate` 168, `Vocab.pins` 135, `write_lock` 205 |
| `conformance` | `cli.py` lines 46-61; `conformance.py` `main` 208, `find_suite` 68, `run_case` 81, `check_shapes` 189; `backends/__init__.py` `runnable` 31, `make_backend` 17 |

## Testing

No test runs the `sparqlrules` command. Only `tests/test_targets.py` calls `cli.main` (CLI-1.25, 1.26). Otherwise indirect coverage only:

| ID | Test | Note |
|---|---|---|
| CLI-1.16 | `tests/test_examples.py::test_listing_and_script_are_each_one_request`, `::test_a_comment_only_step_goes_with_the_next_update` | test `listing()` and `script()` themselves, not the CLI's choice between them; the `--item` path (`request` of `rb.rules`) is untested |
| CLI-1.21 | `tests/test_conformance.py::test_case` | uses `runnable()` and `run_case`, not `conformance.main` |
| CLI-1.13/1.14 dialect | `tests/test_compile.py::test_unknown_dialect_is_refused` | the RuleBase refusal only |
| CLI-1.25, 1.26 | `tests/test_targets.py` (`test_compile_*`, `test_conformance_refuses_an_unknown_target_before_any_case`, `test_conformance_target_sparql12`), calling `cli.main` | the `srl` paths of `compile` and `conformance` beyond their refusals are planned with that target; CLI-1.27 (help text) has no test |

**No test** for: CLI-1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 1.10, 1.11, 1.12, 1.13, 1.14,
1.15, 1.17, 1.18, 1.19, 1.20, 1.22, 1.23, 1.24.

## Suspected bugs

1. **`--item` cannot bind a literal item variable** (CLI-1.15; `cli.py:68`, `rulebase.py:1124`).
   Every value becomes an IRI, and every item variable must be given, including the
   `srul:orderBy` key, which is usually a literal. Scenario: `examples/example_for_each_rule_set.trig`
   in a ruleset `foreach`; `sparqlrules compile foreach --item _Req=urn:r1 --item arrival=1` fails
   with `the item binds ?arrival to <1>, but ?arrival requires xsd:integer`, so no item of that
   rule set can ever be compiled from the command line.
2. **Fixed in vNEXT (CLI-1.16, F-4): refused.** **`--script` on a `srul:forEach` rule set without `--item` silently drops the per-item
   semantics** (CLI-1.16; `cli.py:69-72`, `emit.py:424`). The script compiles each member rule
   with the item variables unbound; run as one request it processes every item at once instead of
   one at a time, in order. Scenario: `compile foreach --script` exits 0 with a script whose
   first-come-first-served allocation gives seats to every pending request that fits the initial
   count. The compiler elsewhere "refuses rather than guesses".
3. **`--item` output leaves out archiving steps and Construct clearing, without saying so**
   (CLI-1.16; `cli.py:74`). It iterates `rb.rules`, not `rb.steps`, and writes no header.
   Scenario: `compile archive --item x=urn:a` on `example_archiving_rule.trig` prints only the
   PublishPrices update; the archive copy that should precede it is missing. Also an `--item` name
   that is not an item variable is ignored with no warning.
4. **`conformance` on a missing or empty directory passes** (CLI-1.22; `conformance.py:68,148`).
   Scenario: `sparqlrules conformance /nonexistent` prints `0 cases in /nonexistent`, empty
   backend sections and `PASS every case ... conforms`, and exits 0 -- a typo in a CI path is a
   green run.
5. **Malformed input crashes with a traceback and exit 1 instead of `sparqlrules: ...` and exit 2**
   (CLI-1.10; `cli.py:68,71,91`). Scenarios: `--item foo` (`ValueError: dictionary update
   sequence element #0 ...`), `--now yesterday` (`Invalid isoformat string`), `-C /nonexistent`
   (`FileNotFoundError`), invalid TOML in `sparqlrules.toml`, `conformance --backend bogus`. Exit 1
   is also the code for "checks failed", so a script cannot tell a crash from a failed check.
6. **`--unroll 0` or a negative value drops every `ToFixpoint` rule from the script** (CLI-1.13;
   `emit.py:438-439`). `range(n)` is empty, so the rule disappears with no message.
7. **The archiving refusal names the Python API, not the option** (CLI-1.17; `emit.py:432-433`):
   the user is told `pass script(..., now=)` instead of `--now`.
8. **`--now` / `--unroll` are silently ignored without `--script`** (CLI-1.17). Scenario:
   `compile nightly --now 2026-10-24T00:00:00Z` prints the listing with `{timestamp}` placeholders
   and no hint that `--script` is needed.
9. **`conformance` always checks shapes against gist core 14.1.0 and may download it**
   (CLI-1.24; `conformance.py:129`), even offline with a suite that needs no gist terms; with no
   cache and no network it fails with the download error (exit 2).
