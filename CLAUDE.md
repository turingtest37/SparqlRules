# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

**After any interruption, read `specs/PROGRESS.md` and `git log --oneline -20` first.**

## Development rules (summary of `specs/rules/dev-rules.md`)

The full rules, with IDs, are in [`specs/rules/dev-rules.md`](specs/rules/dev-rules.md); the developer's
requests, verbatim, in `specs/rules/requests.md`. In short:

- **Specs first (R-1, R-2).** `specs/` (indexed in `specs/README.md`) describes what the software does, with
  stable requirement IDs (`RB-3.4`) and `[since vX.Y.Z]` tags (`[since vNEXT]` for unreleased work). Write
  the requirements, commit, then implement. Code and spec never disagree after a commit. Suspected bugs are
  listed in the spec and ranked in `specs/FINDINGS.md`, never fixed silently.
- **Tests against a reference (R-3).** Everything has a test citing its requirement IDs. Rule semantics are
  checked against the hand-worked conformance suite through the shared comparison in
  `sparqlrules.conformance`, which records every comparison under `build/reports/`. Never loosen a
  comparison to make a change pass. A known, unfixed bug gets a strict xfail (or a `[known_failures]` entry).
  Tests write only to `tmp_path` or `build/`, never to tracked files (R-16).
- **Changelog and commits (R-4, R-5).** Every commit touching `src/ tests/ validation/ ontologies/ examples/
  queries/ .github/ .claude/hooks/ pyproject.toml` stages a `CHANGELOG.md` line under `[Unreleased]`, which
  ends with `Version bump: A|B|C (reason)`. Stage in one command, commit in the next (a hook checks).
  Commit each finished step; never end a session with uncommitted work unless asked (a hook checks).
- **Versions (R-6, R-7).** A breaking, B changes results or adds a capability (a results-changing fix is a B),
  C neither. Don't change rule semantics, compiled SPARQL, the CLI or `sparqlrules.toml` without the
  developer's agreement; add a new term or option instead.
- **Nothing leaves the machine unasked (R-8, R-9).** Work on a feature branch. No push, pull request,
  comment, merge into `develop`, tag or release unless the developer asks for that specific action in the
  current conversation. CI (`.github/workflows/release.yml`) tags releases from the changelog.
- **Review (R-10).** Before proposing a merge, run the `reviewer` agent with the diff and requirement IDs (not
  your conclusions); fix and re-review blocking findings.
- **Skills (R-11, R-12).** Interface changes update the usage skills in `skills/` in the same commit. Before
  touching `emit.py`, `run.py`, `backends/`, `expr.py` or `validate.py`, read
  `.claude/skills/sparql-engines/` and its offline docs; add what you learn, measured or read, never assumed.
- **Both repos (R-20).** Branch in SparqlPatterns too when it is touched, and always check whether a change
  implicates it.
- **Ask (R-19)** about vocabulary design, naming, behaviour visible to applications and anything irreversible.

## What this is

A project with three parts: the `srul:` rule vocabulary (OWL plus SHACL, in
`ontologies/`), the `sparqlrules` Python compiler that turns those rules into SPARQL 1.1 and
runs them (`src/sparqlrules/`), and worked examples (`examples/`). It depends on the `spat:`
pattern vocabulary in the **SparqlPatterns** repository, which must be checked out beside this
one (`../SparqlPatterns`) or pointed to with `SPARQLPATTERNS_DIR`. The compiler, `verify.py`
and `catalog-v001.xml` all read `../SparqlPatterns/ontologies/SparqlPatternDefinitions.ttl`
and `SparqlPatternsShapes.ttl`.

## Commands

```bash
python3.12 -m venv .venv && .venv/bin/pip install -e '.[test]'
.venv/bin/python -m pytest                                  # everything below except verify.py
.venv/bin/python -m pytest tests/test_compile.py -k rewrite  # one test
.venv/bin/python -m pytest 'tests/test_conformance.py::test_case[nac-rdflib]'   # one conformance case
.venv/bin/sparqlrules conformance [--backend oxigraph|rdflib|fuseki] [--dialect generic|jena]
# Fuseki too: first start a scratch server (DROP ALL is run on it), e.g. Fuseki 5.6.0 in memory:
#   java -jar ~/dev/apache-jena-fuseki-5.6.0/fuseki-server.jar --update --mem --port 3331 /ds &
SPARQLRULES_FUSEKI_TEST=http://127.0.0.1:3331/ds .venv/bin/python -m pytest
.venv/bin/python validation/verify.py                       # vocabulary, shapes, examples
.venv/bin/python examples/lab-safety/run.py                 # the worked job, end to end
```

`sparqlrules check|golden|compile|pin|vocab` act on an *application* (a directory with a
`sparqlrules.toml`), not on this repo; see `documentation/app-layout.md`. They download gist
core into `~/.cache/sparqlrules` on first use unless `GIST_CORE` points to a local file.

## How the pieces fit

- **Rules are TriG.** Each pattern (L, R, negative condition) is a named graph whose IRI is the
  pattern; the rule, variable declarations, bindings and rule sets are in the default graph.
  Variables are IRIs typed `spat:SparqlVariable` (resource position) or `"?x"^^spat:var`
  literals (literal position, which must also be declared as `spat:LiteralVariable`).
- **The compiler refuses rather than guesses.** `rulebase.py` refuses anything that would
  silently match nothing or mean something else:
  - any `srul:`/`spat:`/`gist:` property it does not implement, per kind of node
    (`ns.TERMS`); `srul:sourceReference` is the one annotation allowed anywhere;
  - two values for a single-valued property;
  - any IRI in a variable's namespace that is not a declared variable, treated as a
    misspelling, so variables need their own namespace (the examples use `<rules ns>var/` as `v:`).

  An unscoped pattern matches only the default graph.
- **Modes and steps.**
  - Assert adds R.
  - Rewrite deletes L∖I and adds R∖I. Its deletions count as writes when ordering rules.
  - Construct writes a constant graph that holds only its output. `run.Runner` clears that graph
    once per run, just before its first writer.
  - A `srul:ArchivingRule` (`rulebase.Archive`) is a rule-set step that copies a graph into one
    named from the run's time (`Runner.run(now=)`). `RuleBase.rules` holds only the pattern rules;
    `RuleBase.steps` is what runs, in order.
- **Minting and chains.** A variable with a template (`spat:iriTemplate`, or `spat:isMintedBy`
  a `spat:MintingFunction`) is minted where R or a negative condition uses it, in a triple or
  as `srul:inGraph` (`Rule.minted`, a BIND). Where L reads it, it is matched and checked
  (`Rule.verified`: `FILTER(?v = IRI(CONCAT(...)))`, so L must bind its slots). `rulebase.Minted`
  is such a variable's graph for the dependencies and for `RuleBase.guarded`: it can only be an
  IRI the template could mint.
- **`spat:oneOf` and `spat:requiresDatatype`.** `oneOf` compiles to VALUES: a constraint, a
  generator, or inside a negative condition, depending on what binds the variable.
  `requiresDatatype` compiles to a DATATYPE filter where the variable is bound. A computed value
  of the wrong type is a run-time error. Both have a cross-check with SparqlPatterns' shapes in
  `tests/test_reference_and_vocab.py`.
- **Pipeline:** `rulebase.RuleBase` loads and checks the rules → `emit.Emitter` (its base class)
  plans and writes SPARQL → `run.Runner` executes each rule's WHERE as a SELECT and applies the
  instantiated templates through a backend (`backends/oxigraph.py`, `backends/rdflib_.py`).
  `backends/fuseki.py` is a server instead: it runs each rule there as its compiled update
  (`updates_in_store`), holds updates back to send as one request, and takes the item as a
  VALUES row (`takes_bindings = False`). Tests reach it only through `$SPARQLRULES_FUSEKI_TEST`,
  a dataset they empty, never `$SPARQLRULES_FUSEKI`.
  `vocab.py` finds both vocabularies (this checkout via the package's own path, SparqlPatterns
  beside it), `validate.py` does SHACL, term and interface checks, and `check.py` drives
  `sparqlrules check`.
- **Triple terms (RDF 1.2)** compile under `target="sparql12"` and `"srl"` (TT-1, `documentation/triple-terms.md`).
  `rdfio.parse` reads every TriG/Turtle/N-Triples/N-Quads file: rdflib's parser first, pyoxigraph only
  when rdflib fails, a triple term then being an `rdfio.TripleTerm` node. Code that walks a triple's
  terms walks `rdfio.atoms(triple)`, which goes inside triple terms.
- **Targets** (TGT-1): `sparql11` (default), `sparql12`, `srl`. `emit.Emitter.elements` plans the WHERE
  as typed elements (`Values`, `Block`, `Assign`, `Test`, `Not`); `sparql_lines` writes them as SPARQL,
  `srl.py` as SPARQL 1.2 RL (SRL-1, compile-only, `documentation/sparql-rl.md`). Under `srl`,
  `srl.check` refuses the whole rule base with every reason, including its own dependency check against
  the run order; any change to the planner must leave every SPARQL text byte-identical.
- **Conformance suite** (`validation/conformance/<feature>/<case>/`): `rules.trig`,
  `input.trig`, `case.toml`, and `expected.trig` worked out by hand (never copied from compiler
  output), or `expect_error`; an `[srl]` table says what the `srl` target does with it (an
  `expected.srl` written by hand, `refuses`, or `compiles`). A `[known_failures]` entry is XFAIL; if it starts passing, the run
  fails as XPASS until the entry is removed.
- **Adding a vocabulary term** touches, in order: `SparqlRuleDefinitions.ttl` (with a
  `skos:scopeNote`), `SparqlRulesShapes.ttl`, a negative case in
  `examples/example_rule_invalid.trig` plus its check in `validation/verify.py`, an example,
  conformance cases, then compiler support.

## Naming

- Rule namespace `https://w3id.org/sparqlrules/ns/`, prefix `srul:`; shapes prefix
  `sruls:`; ontology IRI `https://w3id.org/sparqlrules/ontology/SparqlRuleDefinitions`.
- Don't reintroduce the superseded names: `jhp:`, and the `gistr:`/`gistp:` prefixes and
  `w3id.org/semanticarts/ns/{rules,patterns}/gist/` namespaces these vocabularies had before they moved
  (`tools/migrate_namespaces.py` maps old to new).
- The main branch is `develop`.
