# 4. Helpers for an application's own checks (TEST-4)

Retrofit spec of the current behaviour, written 2026-10-29 from `src/sparqlrules/testing.py` at
the retrofit baseline. The `Report` base class and `sparqlrules check` belong to the CLI specs.

## Purpose

`sparqlrules.testing` lets an application (a directory with `sparqlrules.toml`) write its own
negative checks, typically in `tools/app_checks.py`: take one ruleset's rules, apply an edit to
them as an RDF graph, and assert that the compiler or SHACL refuses the result. It is a library
for applications; this repository's own tests do not use it.

## Requirements

- **TEST-4.1** `[since v0.1.0]` `testing.rdf_list(g, items) -> BNode` writes an RDF list of
  `items` into `g` (via `rdflib.collection.Collection`) and returns its head blank node.
- **TEST-4.2** `[since v0.1.0]` `testing.Checks(ruleset: str, manifest=None)` subclasses
  `check.Report` writing to `sys.stdout`. On construction it loads the manifest
  (`manifest.load(manifest)`: `sparqlrules.toml` found from the current directory upward when
  `None`), takes `ruleset` from it, locates the vocabularies with
  `vocab.locate(manifest.root, manifest.gist_core)` (which may download gist core, CONF-3.10),
  and builds the vocabulary graph (`validate.vocabulary(rs.rules, vocab)`) and the shapes graph
  (`validate.shapes_graph(vocab)`).
- **TEST-4.3** `[since v0.1.0]` An *edit* is a callable `edit(meta, ds)`: `meta` is the rules'
  default graph, `ds` the whole rules dataset; it mutates them in place and its return value is
  ignored.
- **TEST-4.4** `[since v0.1.0]` `Checks.dataset(edit=None) -> Dataset` loads every rule file of
  the ruleset into one dataset (`validate.load_rules(rs.rules)`) and applies `edit` to it.
- **TEST-4.5** `[since v0.1.0]` `Checks.build(edit=None, **overrides)` serializes the edited
  dataset as TriG into `rules.trig` in a fresh `tempfile.TemporaryDirectory()` and returns
  `(rs.rulebase([path], **overrides), None)`, or `(None, str(e))` on `RuleError`. The temporary
  directory is deleted on return. Other exceptions propagate.
- **TEST-4.6** `[since v0.1.0]` `Checks.compile_refuses(label, edit, expect)` records one check,
  labelled `compiler refuses <label>`, that passes iff `build(edit)` was refused with a message
  containing `expect` (substring). Its detail is the refusal text, or `compiled` when nothing was
  refused.
- **TEST-4.7** `[since v0.1.0]` `Checks.shacl_refuses(label, edit)` copies the **unedited**
  rules' default graph into a new `Graph`, calls `edit(g, None)` (so `ds` is `None` here), and
  records a check labelled `SHACL refuses <label>` that passes iff `validate.shacl(g, shapes,
  vocabulary)` does not conform. Named graphs (the patterns) are not validated.
- **TEST-4.8** `[since v0.1.0]` `Checks.empty_interface(edit=None) -> list` returns
  `validate.empty_interface(self.dataset(edit), self.vocab)`; it records no check.
- **TEST-4.9** `[since v0.1.0]` `Checks.done() -> int` prints `\n<count> checks: ALL PASS` or
  `\n<count> checks: FAILURES` and returns 0 or 1.

## Specifications

Each recorded check prints, via `Report.check`, `  PASS  <label>` or `  FAIL  <label>  <detail>`
(two spaces before the status and before the detail).

The only file written is `<tempdir>/rules.trig` (`src/sparqlrules/testing.py:53–55`), inside a
`TemporaryDirectory`, so R-16 holds for this helper.

## Errors and warnings

- `ManifestError` from `manifest.load` when no `sparqlrules.toml` is found or the ruleset is
  unknown (wording in the CLI specs).
- `VocabError` from `vocab.locate` when gist core cannot be found or downloaded.
- An edit that reads `ds` raises (typically `AttributeError` on `None`) inside `shacl_refuses`.

## Usage

```python
import sys
from sparqlrules import testing
from rdflib import URIRef

SRUL = "https://w3id.org/sparqlrules/ns/"

def drop_mode(meta, ds):
    meta.remove((None, URIRef(SRUL + "rewriteMode"), None))

t = testing.Checks("billing")
t.shacl_refuses("a rule with no srul:rewriteMode", drop_mode)
t.compile_refuses("a rule with no srul:rewriteMode", drop_mode, "needs exactly one srul:rewriteMode")
sys.exit(t.done())
```

## Implementation map

| Piece | Where |
|---|---|
| Whole module | `src/sparqlrules/testing.py:1–76` |
| `Report` base | `src/sparqlrules/check.py:39–52` |

## Testing

None in this repository: no test imports `sparqlrules.testing`. Applications exercise it through
their own `[[check]]` commands (see `documentation/app-layout.md`). This is a "missing reference"
and missing-test row in the coverage matrix.

## Suspected bugs

- **TEST-4.B1** `src/sparqlrules/testing.py:65–69`: `shacl_refuses` calls `edit(g, None)`, while
  `compile_refuses` calls the same edit as `edit(meta, ds)`. An edit that needs the dataset (to
  change a pattern graph) works for one check and crashes the other, and SHACL never sees the
  edited patterns. Severity: low (documented only by the code).
- **TEST-4.B2** `src/sparqlrules/testing.py:61–63`: `compile_refuses` passes `**overrides` nowhere
  (it calls `build(edit)`), so a refusal that depends on a ruleset option (e.g.
  `require_in_graph`) cannot be checked through it. Severity: low.
