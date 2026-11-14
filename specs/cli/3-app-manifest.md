# 3. Applications: `sparqlrules.toml`, `sparqlrules.lock` and layout (APP-3)

## Purpose

An *application* (app) is a directory of rules for one problem, with a `sparqlrules.toml` that says
what its rulesets are and how to check them. It holds no compiler and no vocabulary files: those
come from the SparqlRules and SparqlPatterns checkouts (LOC-4). This file specifies how the
manifest is found and read (every key, type, default), the `RuleSet` and `Manifest` objects the
rest of the package uses, the lock file, the recommended layout, and the `sparqlrules.testing`
helpers an app's own checks use.

## Requirements

### Finding the manifest

- **APP-3.1** [since v0.1.0] With no `-C`, the manifest is the first file named
  `sparqlrules.toml` (a regular file) in the current directory (resolved) or any parent, nearest
  first. None: `ManifestError("no sparqlrules.toml in <resolved cwd> or any directory above it")`.
- **APP-3.2** [since v0.1.0] With `-C PATH` (or `load(PATH)`): `PATH` taken as given, relative to
  the working directory; if it is a directory, `PATH/sparqlrules.toml`. It is not checked to exist
  (a missing file raises `FileNotFoundError`).
- **APP-3.3** [since v0.1.0] The app root is the manifest's directory, resolved. Every relative
  path in the manifest is relative to it; generated-file and app-check commands run with it as
  working directory.

### The manifest

- **APP-3.4** [since v0.1.0] The file is TOML (`tomllib`, UTF-8). Recognised top-level keys:
  `vocab` (table), `defaults` (table), `ruleset` (array of tables), `check` (array of tables).
  Any other top-level key is ignored without a message.
- **APP-3.5** [since v0.1.0] `[vocab].gist_core`: string, the gist core version the rules are
  checked against (LOC-4.7); default `"14.1.0"`. Other keys of `[vocab]` are ignored.
- **APP-3.6** [since v0.1.0] Each `[[ruleset]]` is merged over `[defaults]` (a key in the ruleset
  wins; `defaults` may hold any ruleset key, `name` and `rules` included). The merged table must
  have `name` and `rules`, else
  `ManifestError("<manifest path>: every [[ruleset]] needs a name and rules")`. Any key outside
  the table below gives
  `ManifestError("<manifest path>: ruleset <name>: unknown settings [<sorted list repr>]")`.
  Values are not type-checked.

  | Key | Type | Default | Meaning |
  |---|---|---|---|
  | `name` | string | required | the ruleset's name (`compile <name>`) |
  | `rules` | list of glob patterns | required | the rule files (TriG) |
  | `reference` | list of glob patterns | `[]` | data the rules read and never write (Turtle or TriG), given to the `RuleBase` |
  | `output_prefixes` | list of strings | none (the compiler's default set) | prefixes the compiled SPARQL may use |
  | `require_in_graph` | bool | `false` | refuse a pattern with no `srul:inGraph` |
  | `dialect` | string | `"generic"` | `generic`, `allegrograph` or `jena`; checked only when the rule base is built |
| `target` | string | `"sparql11"` | `sparql11`, `sparql12` or `srl`: the language the rules compile to (APP-3.18, TGT-1); checked only when the rule base is built |
  | `backend` | string | `"oxigraph"` | `oxigraph`, `rdflib`, `fuseki:<dataset URL>` or `fuseki` (URL from `$SPARQLRULES_FUSEKI`); not used by any subcommand, only by Python callers (`run_graph(..., backend=rs.backend)`) |
  | `listing` | path string | none | file kept equal to `sparqlrules compile <name>` output (CLI-2.14); not globbed |
  | `declared_order_is_derived` | bool | `false` | the rule set's order must equal the derived order (CLI-2.13) |
  | `empty_interface_ok` | list of strings | `[]` | rule IRIs or local names allowed an empty interface (CLI-2.12) |
  | `golden` | array of tables `{file, run}` | `[]` | other generated files: `file` (path) kept equal to the stdout of `run` (command, CLI-2.19) |
  | `negative` | array of tables `{label, replace, stage?, expect?, file?}` | `[]` | rule bases broken on purpose (CLI-2.16); `stage` is `compile` (default), `shacl` or `terms`; `replace` is `[old, new]` |

- **APP-3.7** [since v0.1.0] `rules` and `reference` patterns are expanded in order with
  `glob.glob(str(root / pattern))` (not recursive: `**` matches one directory level), each
  pattern's hits sorted; duplicates are kept. A pattern matching nothing:
  `ManifestError("<pattern>: matches no file")`. The keys of `golden`/`negative` entries are not
  validated when the manifest is read.
- **APP-3.8** [since v0.1.0] No `[[ruleset]]`: `ManifestError("<manifest path>: no [[ruleset]]")`.
- **APP-3.9** [since v0.1.0] `[[check]]` entries are kept as given: `run` (command, required when
  the extra stage runs), `label` (default: the `run` text), `show` (truthy: print the command's
  output when it passes). Other keys are ignored.

### Objects

- **APP-3.10** [since v0.1.0] [changed vNEXT: a `target` field, APP-3.18] `RuleSet` (dataclass): `root`, `name`, `rules` (list of `Path`),
  `reference`, `output_prefixes`, `require_in_graph`, `dialect`, `target`, `backend`, `listing`
  (`root / listing` or `None`), `declared_order_is_derived`, `empty_interface_ok`, `golden`,
  `negative`.
- **APP-3.11** [since v0.1.0] [changed vNEXT: passes `target` too, APP-3.18] `RuleSet.rulebase(paths=None, **overrides)` returns
  `RuleBase(paths or self.rules, self.reference, output_prefixes=..., require_in_graph=...,
  dialect=..., target=...)` with the ruleset's four settings, overridden by `overrides`.
- **APP-3.12** [since v0.1.0] `Manifest` (dataclass): `root`, `gist_core`, `rulesets`, `checks`.
  `Manifest.ruleset(name=None)`: with no name, the only ruleset, else
  `ManifestError("sparqlrules.toml has <n> rulesets; name one: <names joined by ', '>")`; with a
  name, the first ruleset of that name, else
  `ManifestError("no ruleset '<name>' in sparqlrules.toml; there are: <names joined by ', '>")`.
  Duplicate names are not refused; the first wins.
- **APP-3.13** [since v0.1.0] `Manifest.lock` is `root / "sparqlrules.lock"`.

### The lock file

- **APP-3.14** [since v0.1.0] `read_lock(path)`: `None` if the file does not exist, else the parsed
  TOML (a dict). It is not otherwise validated.
- **APP-3.15** [since v0.1.0] `write_lock(path, pins, note="")` writes, exactly:
  two comment lines (Specifications); `# <note>` if a note is given; then for each pinned item in
  the pins' order (`SparqlPatterns`, `SparqlRules`, `gistCore`): a blank line, `[<name>]`, one line
  `<key> = <value>` per key other than `sha256` in record order (strings double-quoted with `\` and
  `"` escaped, booleans `true`/`false`, numbers bare); then, if the record has hashes, a blank line,
  `[<name>.sha256]`, and `"<relative file>" = "<hex digest>"` per file sorted by file name. The file
  ends with one newline. It is overwritten whole. The CLI never passes a note.

### Layout

- **APP-3.16** [since v0.1.0] Recommended layout (`documentation/app-layout.md`; not enforced):
  `README.md`, `sparqlrules.toml`, `sparqlrules.lock`, `requirements.txt` (`-e ../SparqlRules`),
  optional `tools/app_checks.py`, optional `ontologies/*.ttl` (domain ontologies the rules import,
  LOC-4.5), and `examples/<name>/{README.md, source/, rules/, golden/, harness/}`. The app sits in
  the same parent directory as `SparqlRules/` and `SparqlPatterns/`.

### Targets

- **APP-3.18** [since vNEXT] **`target`.** A ruleset key (APP-3.6) and a `RuleSet` field, default
  `"sparql11"`, passed to `RuleBase(target=)` by `RuleSet.rulebase()` and overridden by a `target=`
  argument to it. Not type-checked here; an unknown value is refused when the rule base is built
  (RB-6.120). Its meaning: TGT-1. An existing manifest without the key compiles exactly as before
  (TGT-1.5).

### Helpers for an app's own checks

- **APP-3.17** [since v0.1.0] `sparqlrules.testing.Checks(ruleset, manifest=None)` loads the
  manifest (APP-3.1/3.2), takes the named ruleset, locates the vocabularies, and computes the
  ruleset's vocabulary graph and shapes graph. It is a `check.Report` writing to stdout (CLI-2.7).
  - `dataset(edit=None)`: the rules as an rdflib `Dataset`, after `edit(default graph, dataset)`.
  - `build(edit=None, **overrides)`: serialises the edited dataset as TriG to a temporary
    `rules.trig` and returns `(RuleBase, None)` or `(None, refusal message)`.
  - `compile_refuses(label, edit, expect)`: check `compiler refuses <label>`, passing when refused
    with a message containing `expect`; detail the message, or `compiled`.
  - `shacl_refuses(label, edit)`: `edit(copy of the default graph, None)`, then check
    `SHACL refuses <label>`, passing when it does not conform.
  - `empty_interface(edit=None)`: VAL-5.12 on the edited dataset.
  - `done()`: prints a blank line and `<n> checks: ALL PASS|FAILURES` and returns 0 or 1.

## Specifications

### Complete `sparqlrules.toml` (every key)

```toml
[vocab]
gist_core = "14.1.0"

[defaults]                         # any ruleset key, for every ruleset
backend = "oxigraph"

[[ruleset]]
name = "billing"
rules = ["examples/billing/rules/*.trig"]
reference = ["examples/billing/rules/billing-reference.ttl"]
output_prefixes = ["rdf", "xsd", "bill"]
require_in_graph = false
dialect = "generic"                # generic | allegrograph | jena
target = "sparql11"                # sparql11 | sparql12 | srl
backend = "rdflib"                 # oxigraph | rdflib | fuseki | fuseki:<dataset URL>
listing = "examples/billing/golden/billing-compiled.rq"
declared_order_is_derived = true
empty_interface_ok = ["MarkCrowds"]

[[ruleset.golden]]
file = "golden/merge_compiled.rq"
run = "{python} tools/merge.py compile --parsed"

[[ruleset.negative]]
label = "a filter with a prefixed name"
stage = "compile"                  # compile | shacl | terms
replace = ['srul:filterText "isLiteral(?object)"', 'srul:filterText "?object != rdf:nil"']
expect = "prefixed name"
file = "billing-rules.trig"        # optional: edit only the rule file with this base name

[[check]]
label = "graph-edit negative cases"
run = "{python} tools/app_checks.py"
show = false
```

### `sparqlrules.lock` (as written)

```toml
# Written by `sparqlrules pin`: the vocabulary versions this app's checks last passed with.
# `sparqlrules check` warns when the working copies have moved on. Do not edit; re-pin.

[SparqlPatterns]
commit = "ca3754f"
dirty = false

[SparqlPatterns.sha256]
"ontologies/SparqlPatternsShapes.ttl" = "b2bf0832..."
"ontologies/SparqlPatternDefinitions.ttl" = "c3530fea..."

[SparqlRules]
commit = "ade8489"
dirty = false

[SparqlRules.sha256]
"ontologies/SparqlRuleDefinitions.ttl" = "f2b6e3fb..."
"ontologies/SparqlRulesShapes.ttl" = "2fd72f3b..."
"queries/empty_interface.rq" = "1d6888de..."

[gistCore]
version = "14.1.0"

[gistCore.sha256]
"gistCore14.1.0.ttl" = "7476f1d2..."
```

(Hashes are full 64-digit hex in the real file.)

## Errors and warnings

All are `ManifestError` (CLI prints `sparqlrules: <message>`, exit 2) unless noted.

| Message | Cause |
|---|---|
| `no sparqlrules.toml in <dir> or any directory above it` | APP-3.1 |
| `<path>: every [[ruleset]] needs a name and rules` | APP-3.6 |
| `<path>: ruleset <name>: unknown settings [<keys>]` | APP-3.6 |
| `<pattern>: matches no file` | APP-3.7 |
| `<path>: no [[ruleset]]` | APP-3.8 |
| `sparqlrules.toml has <n> rulesets; name one: <names>` | APP-3.12 |
| `no ruleset '<name>' in sparqlrules.toml; there are: <names>` | APP-3.12 |
| `tomllib.TOMLDecodeError` (traceback, exit 1) | invalid TOML in `sparqlrules.toml` or `sparqlrules.lock` |
| `FileNotFoundError` (traceback, exit 1) | `-C` names a missing file, or a directory without `sparqlrules.toml` |

## Usage

```python
from sparqlrules.manifest import load
m = load()                       # or load("../app") / load("../app/sparqlrules.toml")
rs = m.ruleset("billing")
rb = rs.rulebase()               # RuleError if refused
rb2 = rs.rulebase(dialect="jena")
rb3 = rs.rulebase(target="srl")   # RuleError listing every reason it cannot be SPARQL-RL
```

```python
# tools/app_checks.py
import sys
from sparqlrules.testing import Checks
t = Checks("billing")
t.compile_refuses("a cycle", lambda meta, ds: ..., "nothing binds before it")
sys.exit(t.done())
```

## Implementation map

| What | Where |
|---|---|
| Names, settings | `src/sparqlrules/manifest.py` `NAME`, `LOCK`, `SETTINGS` lines 47-49 |
| `ManifestError` | `manifest.py` line 52 |
| `RuleSet`, `rulebase` | `manifest.py` lines 56-75 |
| `Manifest`, `ruleset`, `lock` | `manifest.py` lines 78-98 |
| `find` | `manifest.py` lines 101-106 |
| `_expand` | `manifest.py` lines 109-116 |
| `load` | `manifest.py` lines 119-150 |
| `read_lock` | `manifest.py` lines 153-156 |
| `write_lock`, `_toml` | `src/sparqlrules/vocab.py` lines 205-228 |
| Testing helpers | `src/sparqlrules/testing.py` `Checks` lines 36-76 |
| Layout | `documentation/app-layout.md` |

## Testing

Only `tests/test_targets.py` loads a `sparqlrules.toml` (APP-3.18). No test reads or writes a lock, or uses `sparqlrules.testing`.
**No test** for APP-3.1 to APP-3.17. APP-3.18: `tests/test_targets.py` (`test_a_manifest_*`, `test_an_override_wins_over_the_manifest`), which load a `sparqlrules.toml` written under `tmp_path`. (`tests/test_compile.py::test_unknown_dialect_is_refused`
and `::test_require_in_graph` test the `RuleBase` arguments the `dialect` and `require_in_graph`
settings feed, not the manifest.)

## Suspected bugs

1. **A string where a list is expected is iterated character by character** (APP-3.6/3.7;
   `manifest.py:111`). Scenario: `rules = "rules/x.trig"` gives `r: matches no file` (the first
   character as a glob), a confusing message; `empty_interface_ok = "MarkCrowds"` becomes a set of
   letters and fails the interface stage with `empty_interface_ok names M, which has an interface`.
   No value is type-checked.
2. **Typos in top-level tables are silently ignored** (APP-3.4). Scenario: `[[checks]]` instead of
   `[[check]]` -- the app's own checks never run and `check` reports ALL PASS. `[vocab]
   gist-core = "13.0.0"` silently checks against 14.1.0.
3. **Duplicate ruleset names are accepted** (APP-3.12; `manifest.py:91-93`). Scenario: two
   `[[ruleset]] name = "billing"`; `compile billing` silently uses the first while `check` checks
   both.
4. **`backend` is accepted but used by no subcommand** (APP-3.6). An invalid value such as
   `backend = "oxygraph"` passes `check`; it fails only when a Python caller runs the rules.
5. **The lock pins only the vocabulary files, not the compiler** (APP-3.15, LOC-4.14). `dirty`
   looks only at `ontologies/` and `queries/`; uncommitted changes to `src/sparqlrules/` (which
   change the compiled listing) are not reported, while any unrelated commit to SparqlRules (docs,
   specs) produces a "commit moved" warning.
