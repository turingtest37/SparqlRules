# Moving rules from gistr:/gistp: to srul:/spat: (MIG-1)

## Purpose

The vocabularies moved, on 2026-11-14 (request Q-8), from the semanticarts namespaces to their own:
`gistr:` <https://w3id.org/semanticarts/ns/rules/gist/> became `srul:` <https://w3id.org/sparqlrules/ns/>
and `gistp:` <https://w3id.org/semanticarts/ns/patterns/gist/> became `spat:`
<https://w3id.org/sparqlpatterns/ns/>. `tools/migrate_namespaces.py` rewrites a directory (an app, a
branch's tree, these repositories) from the old names to the new ones. It is a standalone script: standard
library only, not part of the `sparqlrules` package.

## Requirements

- **MIG-1.1** `[since vNEXT]` `python3 tools/migrate_namespaces.py DIR [DIR ...] [--exclude GLOB ...] [--dry-run]`
  rewrites every text file under each `DIR`. A file is text when it has no NUL byte and decodes as UTF-8;
  other files are left alone. Line endings are kept as they are (the file is written back as bytes).
- **MIG-1.2** `[since vNEXT]` Substring replacements, in this order: the two namespaces; the four ontology
  IRIs (`…/semanticarts/ontology/gistPatterningDefinitions` → `https://w3id.org/sparqlpatterns/ontology/SparqlPatternDefinitions`,
  `…/gistPatternShapes` → `…/SparqlPatternsShapes`, `…/semanticarts/ontology/SparqlRulesDefinitions` →
  `https://w3id.org/sparqlrules/ontology/SparqlRuleDefinitions`, `…/semanticarts/ontology/SparqlRulesShapes` →
  `https://w3id.org/sparqlrules/ontology/SparqlRulesShapes`); the repository URLs
  `github.com/semanticarts/Sparql{Patterns,Rules}` → `github.com/turingtest37/…`; the bare names
  `gistPatterningDefinitions` → `SparqlPatternDefinitions` and `gistPatternShapes` → `SparqlPatternsShapes`.
  A version suffix or a trailing `/` after an ontology IRI is kept.
- **MIG-1.3** `[since vNEXT]` Then the prefixed names, at a word boundary: `gistp:` → `spat:`, `gistr:` → `srul:`,
  `gistps:` → `spats:`, `gistrs:` → `sruls:`, which covers `@prefix`/`PREFIX` lines and `"?x"^^gistp:var`.
- **MIG-1.4** `[since vNEXT]` In `.toml` files, the quoted prefix names `"gistr"`, `"gistp"`, `"gistrs"`,
  `"gistps"` (single or double quotes) become `srul`, `spat`, `sruls`, `spats`, so an `output_prefixes` list
  keeps naming the prefixes the rule files declare.
- **MIG-1.5** `[since vNEXT]` In `.py` files, the names `GISTR`/`GISTP` (exported by `sparqlrules`) become
  `SRUL`/`SPAT` at word boundaries, and the attributes `.gistr_definitions`/`.gistp_definitions` become
  `.srul_definitions`/`.spat_definitions`. In `.md`, `.ipynb` and `.rst` files only code-like uses change: an
  attribute access (`GISTR.rewriteMode`) and a line that imports from `sparqlrules`. Prose that merely names
  `GISTR` is left alone.
- **MIG-1.6** `[since vNEXT]` A file named `gistPatterningDefinitions.ttl` or `gistPatternShapes.ttl` is
  renamed to `SparqlPatternDefinitions.ttl` / `SparqlPatternsShapes.ttl`, with `git mv` when git tracks it,
  else a plain rename. If the target exists, the file is not renamed and a `skip` line goes to stderr.
- **MIG-1.7** `[since vNEXT]` Not visited: the directories `.git`, `.venv`, `venv`, `node_modules`,
  `__pycache__` and `.pytest_cache` at any depth; `.deps` and `build` directly under `DIR` only; symbolic
  links; the script itself.
- **MIG-1.8** `[since vNEXT]` `--exclude GLOB` (repeatable) leaves alone every path, relative to `DIR` and
  written with `/`, that equals `GLOB`, matches it as an `fnmatch` pattern, or lies under it as a directory
  (`--exclude docs` and `--exclude docs/` both exclude everything in `DIR/docs`). It is not matched at other
  depths: `--exclude CHANGELOG.md` excludes `DIR/CHANGELOG.md` only.
- **MIG-1.9** `[since vNEXT]` `--dry-run` writes and renames nothing and prints the same lines.
- **MIG-1.10** `[since vNEXT]` Running it twice changes nothing the second time. gist itself (`gist:`,
  `gistCore…`, `gistPharma…`, `…/ns/data/gist/`, `github.com/semanticarts/gist`) is never changed.
- **MIG-1.11** `[since vNEXT]` Output: `rewrite <path>` per rewritten file, `rename  <path> -> <name>` per
  rename, then per `DIR` `<DIR>: <n> files rewritten, <m> renamed` (with ` (dry run)`). A `DIR` that is not a
  directory is a usage error (exit 2).

## Specifications

Not migrated, by design: strings that only some apps use as prefix names outside TOML (`bind("gistr", …)`,
JSON-LD contexts), test or function names that contain `gistr`/`gistp`, and the verbatim history in a
changelog or request log (exclude those files). Review what is left with
`grep -rIn -E "gistp|gistr|semanticarts/ns/(patterns|rules)|gistPattern" DIR`.

## Errors and warnings

| Message | When |
|---|---|
| `<DIR> is not a directory` (argparse usage error, exit 2) | MIG-1.11 |
| `skip    <path>: <name> already exists` (stderr) | MIG-1.6 |

## Usage

```bash
python3 tools/migrate_namespaces.py path/to/app --dry-run
python3 tools/migrate_namespaces.py path/to/app --exclude CHANGELOG.md
```

## Implementation map

| Req | Where |
|---|---|
| MIG-1.1 … MIG-1.11 | `tools/migrate_namespaces.py` |

## Testing

| Req | Test |
|---|---|
| MIG-1.1 … MIG-1.11 | `tests/test_migrate_namespaces.py` |

## Suspected bugs

None known.
