# 4. Locating the vocabularies and gist core, and pinning them (LOC-4)

## Purpose

An app's rules are checked against the `srul:` vocabulary and shapes of a SparqlRules checkout,
the `spat:` vocabulary and shapes of a SparqlPatterns checkout, and a gist core release. Apps hold
no copies and no catalogs. This file specifies where each is found, the environment variables that
override that, how gist core is downloaded and cached, how an imported ontology IRI resolves to a
local file, and how the versions used are recorded (`pins`) and compared with
`sparqlrules.lock`.

## Requirements

### Repositories

- **LOC-4.1** [since v0.1.0] The SparqlRules checkout is `$SPARQLRULES_DIR` if set, else
  `PACKAGE_ROOT`: the directory three levels above `src/sparqlrules/vocab.py` (resolved), i.e. the
  checkout an editable install points to.
- **LOC-4.2** [since v0.1.0] The SparqlPatterns checkout is `$SPARQLPATTERNS_DIR` if set, else the
  sibling `SparqlPatterns` of the SparqlRules checkout (`<rules>.parent / "SparqlPatterns"`, so it
  follows `SPARQLRULES_DIR`). Environment paths are used as given (relative to the working
  directory) and resolved when recorded.
- **LOC-4.3** [since v0.1.0] `repo_dirs()` returns, in this order,
  `{"SparqlPatterns": (dir, "SPARQLPATTERNS_DIR"), "SparqlRules": (dir, "SPARQLRULES_DIR")}`.
  `locate` requires `<dir>/ontologies` to be a directory for each, in that order, else
  `VocabError("no <name> checkout at <dir> (set <ENV> to one)")`.
- **LOC-4.4** [since v0.1.0] Fixed files within the checkouts:

  | Property | File |
  |---|---|
  | `srul_definitions` | `<SparqlRules>/ontologies/SparqlRulesDefinitions.ttl` |
  | `spat_definitions` | `<SparqlPatterns>/ontologies/SparqlPatternsDefinitions.ttl` |
  | `shapes` (in order) | `<SparqlPatterns>/ontologies/SparqlPatternsShapes.ttl`, `<SparqlRules>/ontologies/SparqlRulesShapes.ttl` |
  | `definitions` (in order) | srul definitions, spat definitions, the gist core file |
  | `query(name)` | `<SparqlRules>/queries/<name>` |

### Ontology index

- **LOC-4.17** [since vNEXT] A SparqlPatterns checkout with `ontologies/gistPatterningDefinitions.ttl` and
  no `ontologies/SparqlPatternsDefinitions.ttl` predates the move to `spat:` (MIG-1): `locate` raises
  `VocabError("<dir> is a SparqlPatterns checkout from before the move to spat: (it has
  gistPatterningDefinitions.ttl); check out a newer one, and move the app's rules with SparqlRules'
  tools/migrate_namespaces.py")`, right after the LOC-4.3 check for that checkout.
- **LOC-4.5** [since v0.1.0] `locate(root, gist_version)` indexes, in this order: every `*.ttl` in
  `<SparqlPatterns>/ontologies`, then `<SparqlRules>/ontologies`, then the app's
  `<root>/ontologies` (if it exists), each directory's files sorted by name. Each file is parsed as
  Turtle; for each `owl:Ontology` subject, the file (resolved) is recorded under the ontology IRI and
  under each of its `owl:versionIRI`s. The **first** file recorded for an IRI wins, so a
  repository's file beats an app's copy of it. A file that does not parse:
  `VocabError("<file>: not valid Turtle: <rdflib message>")`.
- **LOC-4.6** [since v0.1.0] Only `.ttl` files are indexed; files with no `owl:Ontology` are read but
  not recorded.

### gist core

- **LOC-4.7** [since v0.1.0] The gist core file is `$GIST_CORE` (resolved) when that variable is set
  -- not checked to exist or to be that version -- else `fetch_gist_core(gist_version)`, where
  `gist_version` comes from `[vocab].gist_core` (APP-3.5).
- **LOC-4.8** [since v0.1.0] `fetch_gist_core(version)`: the cache directory is
  `$SPARQLRULES_CACHE` if set, else `~/.cache/sparqlrules`. If `<cache>/gistCore<version>.ttl` is a
  file it is returned as is (not re-validated). Otherwise GET
  `https://w3id.org/semanticarts/ontology/gistCore<version>` with `Accept: text/turtle`, timeout 60
  s, following redirects. An `OSError` (network, HTTP error) raises
  `VocabError("cannot download gist core <version> from <url>: <error>; set GIST_CORE to a local copy")`.
  The body is decoded as UTF-8 and parsed as Turtle; it must contain a triple
  `?x owl:versionIRI <https://w3id.org/semanticarts/ontology/gistCore<version>>`, else
  `VocabError("<url> did not return gist core <version> (no owl:versionIRI <<iri>>)")`. The cache
  directory is created if needed; the bytes are written to `gistCore<version>.part` and renamed to
  `gistCore<version>.ttl` (atomic replace).
- **LOC-4.9** [since v0.1.0] The version string is not validated; it is pasted into the file name
  and the URL.

### Import resolution

- **LOC-4.10** [since v0.1.0] `Vocab.resolve(iri)`: an IRI matching
  `^https://w3id\.org/semanticarts/ontology/gistCore(\d+\.\d+\.\d+)?$` (any gist core version, or
  none) resolves to the app's gist core file. Otherwise the indexed file for that IRI, or `None`.
- **LOC-4.11** [since v0.1.0] When a gist core IRI is resolved and does not **end with** the app's
  `gist_version`, `(iri, gist core file)` is appended to `Vocab.substitutions` (reported by
  CLI-2.9). The list lives as long as the `Vocab` object.
- **LOC-4.12** [since v0.1.0] Whatever gist core version an ontology imports, the app's version
  stands in for it.

### Pins

- **LOC-4.13** [since v0.1.0] `Vocab.pins()` returns a dict, in the order `SparqlPatterns`,
  `SparqlRules`, `gistCore`.
- **LOC-4.14** [since v0.1.0] Per repository directory `d`:
  - `commit`: `git -C <d> rev-parse --short HEAD`, or `"unknown"` when git fails or is missing;
  - `dirty`: `true` when `git -C <d> status --porcelain -- ontologies queries` prints anything
    (untracked files there count), else `false` (also `false` when git fails);
  - `sha256`: `{path relative to d: sha256 hex}` for every indexed ontology file inside `d`, plus
    whichever of the shapes files and `<SparqlRules>/queries/empty_interface.rq` are inside `d`
    and exist; sorted.

  `gistCore`: `{"version": gist_version, "sha256": {<gist core file name>: sha256}}`.
- **LOC-4.15** [since v0.1.0] The app's own `ontologies/` files are not pinned.
- **LOC-4.16** [since v0.1.0] `compare_pins(old, new)` returns lines, for each name in the sorted
  union of both records' names:
  - only in `new`: `<name>: not pinned`; only in `old`: `<name>: not found now` (and nothing else
    for that name);
  - commits differ: `<name>: commit <old> -> <new>` (`None` printed for a missing key);
  - `new` dirty (whatever `old` said): `<name>: the working copy has uncommitted changes`;
  - versions differ: `<name>: version <old> -> <new>`;
  - for each file in the sorted union of both hash tables whose hash differs or is missing on
    one side: `<name>: <file> changed`.

## Specifications

### Environment variables

| Variable | Default | Effect |
|---|---|---|
| `SPARQLRULES_DIR` | the checkout the package is installed from | SparqlRules checkout (srul: vocabulary, shapes, queries, conformance suite) |
| `SPARQLPATTERNS_DIR` | `<SparqlRules>/../SparqlPatterns` | SparqlPatterns checkout |
| `GIST_CORE` | none (download) | a local gist core Turtle file, used for every version |
| `SPARQLRULES_CACHE` | `~/.cache/sparqlrules` | where downloaded gist core files are kept |

### Cache

| File | Content |
|---|---|
| `<cache>/gistCore<version>.ttl` | the downloaded Turtle, byte for byte |
| `<cache>/gistCore<version>.part` | transient, during a download |

## Errors and warnings

| Message | Class | When |
|---|---|---|
| `no <SparqlPatterns|SparqlRules> checkout at <dir> (set <ENV> to one)` | `VocabError` | LOC-4.3 |
| `<file>: not valid Turtle: <message>` | `VocabError` | LOC-4.5 |
| `<dir> is a SparqlPatterns checkout from before the move to spat: …` | `VocabError` | LOC-4.17 |
| `cannot download gist core <v> from <url>: <error>; set GIST_CORE to a local copy` | `VocabError` | LOC-4.8 |
| `<url> did not return gist core <v> (no owl:versionIRI <<iri>>)` | `VocabError` | LOC-4.8 |
| rdflib parse exception / `UnicodeDecodeError` (traceback) | uncaught | the downloaded body is not UTF-8 Turtle |
| `FileNotFoundError` (traceback) | uncaught | `$GIST_CORE` names a missing file, at the first use of it (`pin`, `check`) |

The CLI prints a `VocabError` as `sparqlrules: <message>` with exit 2.

## Usage

```bash
SPARQLPATTERNS_DIR=~/src/SparqlPatterns sparqlrules vocab
GIST_CORE=~/ontologies/gistCore14.1.0.ttl sparqlrules check     # offline
SPARQLRULES_CACHE=/tmp/cache sparqlrules pin
```

```python
from sparqlrules.vocab import locate, compare_pins
v = locate(app_root, "14.1.0")
v.resolve("https://w3id.org/semanticarts/ontology/gistCore13.0.0")   # -> the 14.1.0 file
compare_pins(read_lock(lock), v.pins())
```

## Implementation map

| What | Where |
|---|---|
| Module docstring (summary of the rules above) | `src/sparqlrules/vocab.py` lines 1-22 |
| `GIST_CORE_IRI`, `PACKAGE_ROOT` | `vocab.py` lines 37-39 |
| `repo_dirs` | `vocab.py` lines 42-46 |
| `VocabError` | `vocab.py` line 49 |
| `cache_dir`, `fetch_gist_core` | `vocab.py` lines 53-78 |
| `sha256`, `_git` | `vocab.py` lines 81-90 |
| `Vocab` (properties, `resolve`, `pins`) | `vocab.py` lines 93-144 |
| `_within`, `_index` | `vocab.py` lines 147-165 |
| `locate` | `vocab.py` lines 168-182 |
| `compare_pins` | `vocab.py` lines 185-202 |

## Testing

| ID | Test |
|---|---|
| LOC-4.1, 4.2 (overrides), 4.5 (app ontologies indexed by IRI and versionIRI; repository wins over an app copy), 4.7 (`GIST_CORE`) | `tests/test_reference_and_vocab.py::test_locate_finds_the_apps_own_ontologies` |
| LOC-4.17 (a SparqlPatterns checkout from before the move) | `tests/test_reference_and_vocab.py::test_locate_names_a_sparqlpatterns_checkout_from_before_the_move` |
| LOC-4.3 (`repo_dirs()["SparqlPatterns"]` used to find the shapes) | `tests/test_reference_and_vocab.py::test_shapes_and_compiler_agree_on_templates`, `::test_shapes_and_compiler_agree_on_declarations` (indirect) |

**No test** for LOC-4.3 (the missing-checkout error), 4.4, 4.6, 4.8, 4.9, 4.10, 4.11, 4.12, 4.13,
4.14, 4.15, 4.16. Nothing tests the download, the cache, the version check, `pins()` or
`compare_pins()`.

## Suspected bugs

1. **A non-editable install cannot find SparqlRules** (LOC-4.1; `vocab.py:39`). `PACKAGE_ROOT` is
   three levels above `vocab.py`; installed into site-packages that is `.../lib/python3.12`.
   Scenario: `pip install ../SparqlRules` (no `-e`) then `sparqlrules vocab` fails with
   `no SparqlRules checkout at .../lib/python3.12 (set SPARQLRULES_DIR to one)`. Nothing in the
   package metadata says the install must be editable.
2. **`GIST_CORE` is trusted blindly** (LOC-4.7; `vocab.py:180`). Scenario: `GIST_CORE=/tmp/nope.ttl
   sparqlrules vocab` prints the path and exits 0; `sparqlrules pin` then crashes with
   `FileNotFoundError` (exit 1). A file of gist core 13 with `gist_core = "14.1.0"` is pinned as
   version 14.1.0.
3. **The version comparison uses `endswith`** (LOC-4.11; `vocab.py:130`). Scenario: an app with
   `gist_core = "4.1.0"` whose rules import `gistCore14.1.0` gets no substitution note, though a
   different version stands in for the import.
4. **A cached gist core file is never re-validated** (LOC-4.8; `vocab.py:60`). A truncated or
   hand-edited `~/.cache/sparqlrules/gistCore14.1.0.ttl` is used as is; its hash goes into the
   lock.
5. **A download that is not Turtle crashes instead of raising `VocabError`** (LOC-4.8;
   `vocab.py:70`). Scenario: a captive portal returns HTML with status 200; rdflib's parse error
   escapes with a traceback (exit 1) rather than the "set GIST_CORE" hint.
6. **`dirty` is reported on every comparison even when the lock was pinned dirty** (LOC-4.16;
   `vocab.py:195`), and a repository whose commit is `unknown` on both sides compares equal, so a
   non-git checkout never reports a commit change (only file hashes).
