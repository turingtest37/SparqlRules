# 2. `sparqlrules check` and `sparqlrules golden` (CLI-2)

## Purpose

`sparqlrules check` runs every check an application's `sparqlrules.toml` asks for, ruleset by
ruleset, in fixed stages, then the application's own commands, then compares the vocabulary
versions with `sparqlrules.lock`. It prints a PASS/FAIL report on stdout and passes or fails as a
whole. `sparqlrules golden` is the same run restricted to the compile and golden stages
(CLI-1.12). This file specifies the stages, their order, their exact output lines, and what
`--write` changes. The checks that read rules as data are VAL-5; the manifest is APP-3; the
vocabularies and pins are LOC-4.

## Requirements

### Stages and order

- **CLI-2.1** [since v0.1.0] The stages, in this order, are `imports`, `terms`, `shacl`,
  `interface`, `compile`, `golden`, `negatives`, `extra` (`check.STAGES`).
- **CLI-2.2** [since v0.1.0] `only` (from `--only`) selects stages; none means all. Any name not in
  `STAGES` (names are compared exactly, spaces included) stops the run before any output with
  `SystemExit("unknown stages [<sorted list repr>]: choose from imports, terms, shacl, interface, compile, golden, negatives, extra")`.
- **CLI-2.3** [since v0.1.0] The vocabularies are located once (`locate(m.root, m.gist_core)`,
  LOC-4) before the first ruleset; a `VocabError` ends the command with exit 2.
- **CLI-2.4** [since v0.1.0] Rulesets are checked in manifest order. For each, whatever the
  selected stages: print the header section; compute the vocabulary graph and import closure
  (VAL-5.4, VAL-5.6) -- this runs even when `imports` is not selected, collecting the imports that
  do not resolve instead of stopping (CLI-2.23); load the rules as a dataset; load the shapes graph.
  Then the selected stages run in the order of CLI-2.1. A rule file that is not valid TriG fails
  that ruleset only (CLI-2.22). [changed vNEXT: an unresolved import or an unparsable rule file
  aborted the whole command with a traceback (exit 1), F-20]
- **CLI-2.5** [since v0.1.0] After all rulesets: the `extra` stage (if selected and the manifest
  has `[[check]]` entries), then the vocabulary-versions section (always), then the summary line.
- **CLI-2.6** [since v0.1.0] The result is `True` (exit 0) when every `check` line passed, else
  `False` (exit 1). Notes never fail the run.

### Report format

- **CLI-2.7** [since v0.1.0] All report output goes to stdout. A section is a blank line then its
  title. A check line is two spaces, `PASS` or `FAIL`, two spaces, the label, and, when there is a
  detail, two spaces and the detail (details are shown on PASS lines too where the stage gives
  one). A note line is `  note  <text>`. The last line is preceded by a blank line and reads
  `<count> checks: ALL PASS` or `<count> checks: FAILURES`, where count is the number of check
  lines.
- **CLI-2.8** [since v0.1.0] Ruleset header: `== <name>: <rule files relative to the app root,
  joined by ", ">`.

### Stage `imports`

- **CLI-2.9** [since v0.1.0] Section `imports`. When the rules import nothing (VAL-5.4): one note
  `the rules import nothing; checked against the srul:, spat: and gist core definitions`.
  Otherwise one check per ontology in the closure, in load order (the rules' own ontology first),
  label `<ontology IRI>`, passing when its graph is non-empty, detail
  `<triples> triples from <absolute file path>`; then one note per distinct
  (imported IRI, file) substitution, sorted:
  `<imported IRI> read as <file name>, the gist core version sparqlrules.toml names` (LOC-4.12).
  Then one failing check per import that does not resolve (CLI-2.23), in the order the walk met
  them, label `<imported IRI>`, detail
  `does not resolve to a local file (imported by <importing ontology IRI>)`, followed, when one of
  the IRIs the located vocabularies provide (`vocab.files`) is a close match
  (`difflib.get_close_matches`, cutoff 0.9), by `; the vocabularies have <that IRI>`.
  [changed vNEXT: a missing import was not a FAIL line but a crash, F-20]

### Stage `terms`

- **CLI-2.10** [since v0.1.0] Section `terms`. For each prefix in the order `srul`, `spat`,
  `gist` (VAL-5.1): one check, label `<prefix>: <n> terms used, all declared`, failing when any used
  term in that namespace is undeclared (VAL-5.8, VAL-5.9); detail
  `undeclared: <local names joined by ", ">`. With an import that does not resolve, each of the
  three checks fails instead with the detail of CLI-2.23 [changed vNEXT].

### Stage `shacl`

- **CLI-2.11** [since v0.1.0] Section `shacl`. One check, label
  `the rules conform to SparqlPatternsShapes and SparqlRulesShapes`, from VAL-5.11 on the rules'
  default graph; on failure the detail is a newline followed by pySHACL's text report. With an
  import that does not resolve, the check fails instead with the detail of CLI-2.23 [changed vNEXT].

### Stage `interface`

- **CLI-2.12** [since v0.1.0] Section `interface`. The rules flagged by `empty_interface.rq`
  (VAL-5.12) are split into *allowed* -- the IRI, or its last segment after `/` or `#`, is in the
  ruleset's `empty_interface_ok` -- and *flagged*. One check, label
  `empty_interface.rq finds no rule` (followed by ` sparqlrules.toml does not allow` when any are
  allowed), failing when any are flagged, detail the flagged IRIs joined by `, `. Then a note
  `empty interface allowed by sparqlrules.toml: <IRI>` per allowed rule. Then, for each name in
  `empty_interface_ok` (sorted) that matches no flagged rule by IRI or last segment, a failing check
  `empty_interface_ok names <name>, which has an interface`, detail
  `(take it out of sparqlrules.toml)`.

### Stage `compile`

- **CLI-2.13** [since v0.1.0] Runs when `compile` **or** `golden` is selected. Section `compile`.
  Builds the rule base (`RuleSet.rulebase()`, APP-3.11). On success one passing check
  `<n> rules compile, run <how>` (n is the number of pattern rules, archiving steps not counted;
  "rules" even for 1), where `<how>` is
  `once per srul:forEach item, in order of <orderBy variables joined by ", ">` with a forEach,
  else `in srul:RuleSet order` with a rule set, else `in dependency order`. Then one note per
  portability finding (CLI-2.17): `<rule label>: <ROUND|division> '<text>' <explanation>`.
  Then, if `declared_order_is_derived`, a check
  `the srul:RuleSet's order is the one derived from the dependencies`, comparing
  `rb.derived_order(rules sorted by IRI)` with `rb.rules`; detail on failure: the declared order's
  labels joined by ` -> `. A `RuleError` instead gives one failing check `the rules compile`,
  detail the error message, and skips `golden`.

### Stage `golden`

- **CLI-2.14** [since v0.1.0] Runs only when selected and the compile stage built a rule base.
  Section `golden` (printed even when the ruleset has no generated files). The wanted files are,
  in order: the ruleset's `listing` with content `rb.listing()` (CLI-1.16), then each
  `[[ruleset.golden]]` entry with content the stdout of its `run` command (CLI-2.19), run with the
  app root as working directory. A command that exits non-zero gives a failing check
  `<file>: <run> runs`, detail the last 400 characters of its stripped stderr, and its file is not
  compared.
- **CLI-2.15** [since v0.1.0] For each wanted file: equal means the file exists and its text
  (`read_text`) equals the wanted text exactly. With `--write` and not equal: create parent
  directories, write the text, note `wrote <path relative to the app root>`, and count it equal.
  Then a check `<path relative to the app root> is up to date`, detail on failure
  `regenerate: sparqlrules golden --write`.

### Stage `negatives`

- **CLI-2.16** [since v0.1.0] Runs when selected and the ruleset has `[[ruleset.negative]]`
  entries, independently of whether the compile stage passed. Section `negatives`. For each entry
  (keys: `label`, `replace` = [old, new], optional `stage` default `compile`, optional `expect`,
  optional `file`), in a fresh temporary directory: copy every rule file into it by **base name**,
  replacing the first occurrence of `old` by `new` in each file (or only in the files whose base
  name equals `file`'s base name). If no file changed: failing check `<stage> refuses <label>`,
  detail `(the rules no longer contain the text this case breaks)`. Otherwise, by stage:
  - `compile`: build the rule base from the copies (with the ruleset's reference data and
    settings). A `RuleError` whose message contains `expect` (or any `RuleError` when `expect` is
    absent) passes. Check `compiler refuses <label>`; detail on failure: `compiled`, or the
    refusal's message when it did not contain `expect`.
  - `shacl`: SHACL (VAL-5.11) of the copies' default graph against the original ruleset's
    vocabulary graph; passes when it does not conform. Check `SHACL refuses <label>`, no detail.
    `expect` is ignored.
  - `terms`: undeclared terms (VAL-5.9) of all terms used by the copies; passes when there is at
    least one and (no `expect`, or some undeclared IRI ends with `expect`). Check
    `term check refuses <label>`, detail the undeclared IRIs joined by `, ` (shown on PASS too).
  - With an import of the original rules that does not resolve, a `shacl` or `terms` case fails
    instead, with its usual label and the detail of CLI-2.23 [changed vNEXT].
  - anything else: failing check `<label>: unknown stage '<stage>'`.

### Portability notes

- **CLI-2.17** [since v0.1.0] [changed vNEXT: the ROUND note no longer says rdflib rounds halves away from zero, F-29] For each rule, every `srul:bindText` and `srul:filterText`, with
  string literals and `<...>` IRIs blanked (`expr.TEXT_SKIP`), is reported as `ROUND` when it
  matches `\bROUND\s*\(` (case-insensitive) and as `division` when it contains `/`. Both are notes,
  with the texts of Specifications.

### Stage `extra`

- **CLI-2.18** [since v0.1.0] Section `== app checks`. For each `[[check]]` in order: run its `run`
  command (CLI-2.19) with the app root as working directory, capturing output. One check, label
  the entry's `label` or else its `run` text, passing on exit 0; on failure the detail is a newline
  and the last 30 lines of stdout followed by stderr (concatenated, stripped). When it passes and
  `show` is truthy, every line of that output is printed after the check line, indented 8 spaces.
- **CLI-2.19** [since v0.1.0] A command (`[[check]].run`, `[[ruleset.golden]].run`) is split with
  `shlex.split` and run without a shell; a token that is exactly `{python}` is replaced by the
  running interpreter (`sys.executable`).

### Vocabulary versions

- **CLI-2.20** [since v0.1.0] Section `== vocabulary versions`, always printed. Pins are computed
  now (LOC-4.14) and compared with `sparqlrules.lock` (APP-3.15). No lock: note
  `no sparqlrules.lock yet: run \`sparqlrules pin\` once the checks pass`. Differences
  (LOC-4.16): one note per line `since sparqlrules.lock: <line>`, then the note
  `the checks above ran against these; \`sparqlrules pin\` records them`. None: note
  `the vocabularies are the ones in sparqlrules.lock`.

### `--write`

- **CLI-2.21** [since v0.1.0] `--write` affects only the golden stage (CLI-2.15); it is ignored when
  that stage is not selected.

### Rules that cannot be read

- **CLI-2.22** [since vNEXT] When a rule file of a ruleset is not valid TriG, right after the header:
  one failing check, label `the rule files are valid TriG`, detail `<path>: not valid TriG: <error>`
  (the text the compiler refuses with, RB-6.3); then the note
  `the other stages need the rules: not run`. No stage of that ruleset runs; the next ruleset is
  checked as usual. (F-20)
- **CLI-2.23** [since vNEXT] The import closure is computed with `validate.vocabulary(paths, vocab,
  missing=[])` (VAL-5.5, VAL-5.6), so an import that does not resolve is recorded and the walk goes
  on. When any is recorded, the vocabulary graph lacks what it would have brought in, so the stages
  that read that graph do not run on it: `terms` (CLI-2.10), `shacl` (CLI-2.11) and the `shacl` and
  `terms` negative cases (CLI-2.16) each fail with the detail
  `not checked: an owl:imports does not resolve (see imports)`. `interface`, `compile`, `golden`,
  the `compile` negative cases and `extra` do not read it and run as usual. The `imports` stage, when
  selected, names each import (CLI-2.9). The run therefore fails whenever a stage that needs the
  imports is selected, and never crashes. (F-20)

## Specifications

### Portability explanations (`check.PORTABILITY`)

| Kind | Text after the rule's text |
|---|---|
| `ROUND` | `uses ROUND, which rounds halves toward positive infinity per the SPARQL spec (ROUND(-2.5) is -2, ROUND(2.5) is 3); srul:_Function_roundHalfAwayFromZero rounds them away from zero` |
| `division` | `divides; stores keep different numbers of decimal digits (pyoxigraph 18, truncating; Jena 24, rounding), so a result rounded afterwards can differ between them` |

### Sample output (one ruleset, abridged)

```

== billing: rules/billing-rules.trig

imports
  note  the rules import nothing; checked against the srul:, spat: and gist core definitions

terms
  PASS  srul: 5 terms used, all declared
  PASS  spat: 6 terms used, all declared
  PASS  gist: 4 terms used, all declared

shacl
  PASS  the rules conform to SparqlPatternsShapes and SparqlRulesShapes

interface
  PASS  empty_interface.rq finds no rule

compile
  PASS  1 rules compile, run in dependency order

golden
  PASS  golden/billing-compiled.rq is up to date

== app checks
  PASS  graph-edit negative cases

== vocabulary versions
  note  since sparqlrules.lock: SparqlRules: commit ade8489 -> 47beb54
  note  the checks above ran against these; `sparqlrules pin` records them

9 checks: ALL PASS
```

### What each stage needs

| Stage | Needs | Fails the run when |
|---|---|---|
| imports | the import closure | an imported graph is empty, or an import does not resolve (CLI-2.23) |
| terms | vocabulary graph | a used term is undeclared |
| shacl | shapes + vocabulary | the default graph does not conform |
| interface | `queries/empty_interface.rq` | an empty interface not allowed, or a stale allowance |
| compile | RuleBase | refused; declared order differs from derived (when asked) |
| golden | compile succeeded | a file is stale and `--write` not given; a golden command fails |
| negatives | `[[ruleset.negative]]` | a broken copy is accepted; the text to break is gone; unknown stage |
| extra | `[[check]]` | a command exits non-zero |

## Errors and warnings

| Output | Level | Cause |
|---|---|---|
| `  FAIL  ...` lines | check failure (exit 1 at the end) | per stage, above |
| `  note  ...` lines | warning / information, never fails | no imports, substitutions, portability, allowed empty interfaces, golden `wrote`, vocabulary versions |
| `unknown stages [...]: choose from ...` | error, stderr, exit 1 | CLI-2.2 |
| `  FAIL  <iri>  does not resolve to a local file (imported by <iri>)` | check failure | CLI-2.9, CLI-2.23 [changed vNEXT: was a `FileNotFoundError` traceback] |
| `  FAIL  ...  not checked: an owl:imports does not resolve (see imports)` | check failure | CLI-2.23 |
| `  FAIL  the rule files are valid TriG  <path>: not valid TriG: ...` | check failure | CLI-2.22 [changed vNEXT: was a `BadSyntax` traceback] |
| `sparqlrules: <VocabError message>` | error, exit 2 | LOC-4 |

## Usage

```bash
sparqlrules check                       # all stages
sparqlrules check --only compile,golden --write   # what `sparqlrules golden --write` does
sparqlrules check --only negatives      # also prints every ruleset's header and versions
```

## Implementation map

| What | Where |
|---|---|
| Stage list, driver | `src/sparqlrules/check.py` `STAGES` line 37, `run` lines 243-276 |
| Report format | `check.py` `Report` lines 40-53 |
| Command splitting | `check.py` `command` lines 56-57 |
| Per-ruleset stages | `check.py` `check_ruleset` lines 161-240; `NOT_CHECKED` line 152, `close_match` lines 155-158 (CLI-2.9, CLI-2.22, CLI-2.23) |
| Golden | `check.py` `run_golden` lines 60-81 |
| Negatives | `check.py` `_copy_with` 84-95, `run_negatives` 98-125 |
| Portability | `check.py` `PORTABILITY` 128-133, `portability` 136-149; `expr.py` `TEXT_SKIP` line 17 |
| `golden` subcommand | `cli.py` lines 62-64 |

## Testing

`tests/test_check.py` covers CLI-2.4, CLI-2.9, CLI-2.10, CLI-2.11, CLI-2.16 (with an unresolved
import) and CLI-2.22, CLI-2.23. **No test** for the rest of CLI-2.1 to CLI-2.21. (The listing text the
golden stage compares is covered by `tests/test_examples.py::test_listing_and_script_are_each_one_request`,
which tests `RuleBase.listing()`, not the stage.)

## Suspected bugs

1. **Fixed in vNEXT (CLI-2.22, CLI-2.23).** **An unresolved import or an unparsable rule file crashed `check` instead of failing a
   stage** (CLI-2.4; at `7b932a6`, `check.py:151`, `validate.py:22,44`). The closure is computed for every
   ruleset before any stage, even with `--only compile`. Scenario: a rule file imports
   `<http://nowhere/x>`; `sparqlrules check` prints the ruleset header, then a traceback ending in
   `FileNotFoundError: owl:imports <http://nowhere/x> does not resolve to a local file`, exit 1;
   no other ruleset is checked. The module docstring promises a stage that checks the imports
   "resolve entirely to local files". Same with a TriG syntax error (raw `BadSyntax`), which
   `compile` would have reported cleanly as `not valid TriG`.
2. **Negative cases copy rule files into one flat directory by base name** (CLI-2.16;
   `check.py:92`). Scenario: `rules = ["a/rules.trig", "b/rules.trig"]`; the second copy overwrites
   the first, the rule base is built from the second file twice, and a negative case may pass or
   fail for the wrong reason. A `file = "a/rules.trig"` also edits `b/rules.trig`. Copying also
   changes the base IRI of any relative IRI in the rule files.
3. **`expect` is ignored for `stage = "shacl"`** (CLI-2.16; `check.py:116-119`). Scenario: a case
   meant to show one shape fires passes when any unrelated shape fails on the edited rules.
4. **Gist-core substitution notes leak between rulesets** (CLI-2.9; `vocab.py:131`,
   `check.py:179`). `Vocab.substitutions` is shared by every ruleset and never cleared. Scenario:
   ruleset A imports `gistCore13.0.0`, ruleset B imports nothing gist-related; B's imports section
   still notes `<...gistCore13.0.0> read as gistCore14.1.0.ttl ...`.
5. **`--only` does not trim spaces** (CLI-2.2). Scenario: `--only "terms, shacl"` stops with
   `unknown stages [' shacl']`.
6. **A rule file outside the app root crashes the header** (CLI-2.8; `check.py:162`). Scenario:
   `rules = ["/shared/rules/x.trig"]` (absolute) -> `ValueError: '/shared/rules/x.trig' is not in
   the subpath of '<root>'`, exit 1. (`../shared/x.trig` works, since `relative_to` is lexical.)
   The same holds for a `listing`/golden `file` outside the root (`check.py:78,80`).
7. **Missing keys in `[[check]]`, `[[ruleset.golden]]` or `[[ruleset.negative]]` crash with
   `KeyError`** (CLI-2.14/2.16/2.18), and a command whose program does not exist crashes with
   `FileNotFoundError` instead of a FAIL line (`check.py:67,255`).
8. **`golden` also runs the compile stage's other checks** (CLI-1.12, CLI-2.13): with
   `declared_order_is_derived = true` and an order mismatch, `sparqlrules golden --write` writes
   the files but exits 1. Probably intended, but it is not "only the generated-files check" as the
   help says.
