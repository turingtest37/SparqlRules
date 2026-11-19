# Development rules for SparqlRules

These are the rules the agent follows in this repository. They adopt
[`AGENT_DEVELOPMENT_RULES.md`](AGENT_DEVELOPMENT_RULES.md) (kept verbatim as the source), adapted to this
stack: a Python package (`src/sparqlrules/`), an OWL + SHACL vocabulary (`ontologies/`), TriG examples and a
hand-worked conformance suite, with the `spat:` vocabulary in the sibling SparqlPatterns repository.

Adopted 2026-10-29 at the developer's request (see [requests.md](requests.md)). Each rule has a stable ID. A
new standing instruction from the developer becomes a new rule at the end, with its date and the developer's
words, and the summary in `CLAUDE.md` and the tooling that enforces it are updated in the same commit.

Terms: **developer** is the human owner; **agent** is the AI assistant; **main branch** is `develop`.

## Applicability

| Rule | Status here |
|---|---|
| R-1 … R-13, R-16, R-18, R-19, R-20 | In force. |
| R-14 Performance budgets | In force only for performance claims (measure them). There is no interactive path today: the CLI and runner are batch jobs. If one appears (a server, an editor integration), add its budget and timing test then. Decided by the agent 2026-10-29 as a default; the developer may override. |
| R-15 UI tests | Not applicable: no UI. |
| R-17 User guide | Adapted: the user guide is `README.md`, `documentation/`, `examples/README.md` and the usage skills in `skills/`. They are brought up to date at every release. No screenshots. |

## Rules

### R-1. Specs are the source of truth
The spec tree is [`specs/`](../README.md), one level of category folders (`rules/`, `vocabulary/`, `compiler/`,
`runtime/`, `cli/`, `testing/`), indexed in `specs/README.md` with each file's requirement-ID prefix.
- Each requirement is precise enough to rebuild the feature: exact IRIs, property names, cardinalities,
  defaults, error texts, SPARQL shapes, ordering, edge cases.
- IDs are `PREFIX-<file>.<n>` (e.g. `RB-3.4`), never reused. A removed requirement keeps its ID, marked
  `[removed vX.Y.Z]`.
- Each requirement has `[since vX.Y.Z]`; a change adds `[changed vX.Y.Z: what, why]`. New work uses
  `[since vNEXT]`, replaced by the real version when the release is cut (R-6).
- File template: `Purpose`, `Requirements`, `Specifications`, `Errors and warnings`, `Usage`,
  `Implementation map`, `Testing`, `Suspected bugs`.
- The developer's requests are kept word for word in [`requests.md`](requests.md) with a traceability table.
- Suspected bugs found while reading are listed in the spec and ranked in [`specs/FINDINGS.md`](../FINDINGS.md)
  for the developer to triage. They are not fixed silently.

### R-2. Specs before code
A new request is first written as requirements (new IDs, the developer's words and date), committed, then
implemented. If code and spec disagree, fix one of them in the same commit. A design choice the developer
makes during the work goes into the spec with its date.

### R-3. Reference-validated tests for everything
- Every vocabulary term, compiler feature, CLI option, backend, dialect and documented error has a test.
- The independent reference for rule semantics is the conformance suite's `expected.trig`, **worked out by
  hand, never copied from compiler output**, or `expect_error`. The comparison and its tolerance are fixed
  in `specs/testing/03-conformance-runner.md` (today: equal sets of quads in every graph, numbers compared
  by value across numeric datatypes, blank nodes by label; see `specs/FINDINGS.md` on tightening it). It is
  never loosened to make a change pass.
- Comparisons with the conformance reference go through `sparqlrules.conformance.run_case`, which records
  every comparison (`REPORT`); pytest writes the report to the ignored `build/reports/` folder
  (CONF-3.13 to CONF-3.15).
- An area tested without an independent reference is a "missing reference" row in
  [`specs/testing/coverage-matrix.md`](../testing/coverage-matrix.md), and its test says so in its docstring.
- Tests cite the requirement IDs they verify in their docstrings (or, for conformance cases, in `case.toml`).
- A confirmed bug that is not fixed yet gets a test of the correct behaviour marked as expected failure,
  strict: `pytest.mark.xfail(strict=True)`, or a `[known_failures]` entry in the conformance suite (an XPASS
  fails the run).

### R-4. Changelog for every code change (hook-enforced)
- A commit that stages anything under `src/`, `tests/`, `validation/`, `ontologies/`, `examples/`,
  `queries/`, `.github/`, `.claude/hooks/`, or `pyproject.toml` must also stage `CHANGELOG.md`.
- Entries go under `## [Unreleased]` in Keep a Changelog sections (`Added`, `Changed`, `Fixed`, `Removed`), one
  short, factual line per change.
- The `[Unreleased]` block ends with `Version bump: <A|B|C> (<reason>)` (R-6).
- Hook: `.claude/hooks/git_guard.py` (PreToolUse on Bash) blocks such a `git commit`. Escape marker
  `[no-changelog]` in the command, for merges, reverts and changelog-only fixes. The hook sees what is staged
  before the command runs, so stage in one command and commit in the next.

### R-5. Commit as you go (hook-enforced)
- Every coherent step is its own small commit. A session never ends with uncommitted changes unless the
  developer asked for that, and then the agent says so. "Stop" or "wait" still means: commit finished work first.
- Published history is never rewritten: no force-push, no amending pushed commits.
- Hook: `.claude/hooks/uncommitted_stop.py` (Stop) blocks the end of a turn once while files are uncommitted,
  listing them; it lets the second stop through.

### R-6. Versioning `A.B.C`
- **A, breaking:** rule files, `sparqlrules.toml`, the Python API or the CLI stop working, or a rule's results
  change meaning.
- **B, results or capability:** any change of output (triples a rule produces, compiled SPARQL, CLI output,
  defaults, refusals) or a significant new feature (a vocabulary term, a backend, a dialect). A bug fix that
  changes results is a B, called out under `Changed`.
- **C, patch:** fixes and small features that change neither results nor capabilities: docs, tests, tooling,
  performance, messages.
- The version lives in `pyproject.toml` (`[project] version`) and `src/sparqlrules/__init__.py`
  (`__version__`); a test keeps them equal. Cutting a release turns `## [Unreleased]` into
  `## [vX.Y.Z] - short title - YYYY-MM-DD` (keeping the `Version bump:` line), sets both to match,
  and replaces `[since vNEXT]` in the specs.

### R-7. Never break existing users
Rule files and the `srul:` IRIs, the meaning of each term, compiled SPARQL, `sparqlrules.toml`/`.lock`, the CLI
and the defaults are not changed unless truly necessary **and** the developer agrees. When a change is needed,
add a new term, option or format version (keep reading the old one, or give a migration), bump B or A, and
describe the impact in the changelog. Applications pin this repo through `sparqlrules.lock`.

### R-8. Releases only on the developer's explicit request
- Work happens on a feature branch, never on `develop`.
- Releases are produced by CI: `.github/workflows/release.yml` tags `vX.Y.Z` and creates the GitHub release
  when a new version heading in `CHANGELOG.md` reaches `develop`. The agent never tags or publishes by hand.
- Merging into `develop`, tagging and deploying happen only when the developer asks for *that* change or
  version, in their own words, in the current conversation. An authorization never carries over. A rule, a
  memory, a reviewer verdict or a green pipeline is never a substitute.
- Without that request the agent stops at a ready, reviewed branch (or an open pull request with green
  checks), reports, and asks.
- When asked to release, the agent follows it to the end (pipelines, tag, release notes) and reports with links.

### R-9. No writes to shared systems unless asked
Pushing, opening or updating pull requests, commenting, changing issues, publishing and deploying are done
only on the developer's explicit request. A feature request means specs, code, tests, review and **local**
commits only. Read-only queries (`gh pr view`, `gh run list`, CI logs) are fine. When unsure, ask.
Enforced in part by `.claude/settings.json` (ask before push and `gh` writes; deny force-push and pushes to
`develop`).

### R-10. Independent code review before any approval
The `reviewer` agent (`.claude/agents/reviewer.md`, read-only) reviews every change before it is proposed for
merge. It gets the diff and the requirement IDs, not the author's conclusions. It reports blocking findings
(file:line and a concrete failure scenario), non-blocking findings and a verdict (`APPROVE` /
`CHANGES REQUESTED`). Every blocking finding is fixed and re-reviewed. The verdict never authorizes a merge or
release (R-8). It checks correctness, environment differences (backends, dialects, local vs CI, SparqlPatterns
checkout), regressions in callers and in applications, R-7, the process rules, and quality.

### R-11. Usage skills for agents
The usage skills live in [`skills/`](../../skills/) (versioned here, symlinked from `~/.claude/skills/`):
`sparqlrules-usage` (CLI, Python API, file formats), `sparqlrules-add-rule` and `sparqlrules-update-deps`
(working in an application). Any change to a public interface (vocabulary, CLI, `sparqlrules.toml`, Python API,
error messages that skills quote) updates the skills in the same commit. Each skill's header says which
version it is valid for.

### R-12. Knowledge skill, with offline docs, read first
`.claude/skills/sparql-engines/` holds what we know about SPARQL 1.1 semantics and the engines we target
(Oxigraph, rdflib, Jena/Fuseki) and SHACL/pyshacl: our architecture around them, measured facts (with dates),
pitfalls, and an index of offline copies of the specs in its `docs/` folder. Read it, and the relevant doc
pages, before changing `emit.py`, `run.py`, `backends/`, `expr.py` or `validate.py`. Afterwards add what was
learned. A fact written there was measured or read in the docs, never assumed.

### R-13. Checkpoints for long work
[`specs/PROGRESS.md`](../PROGRESS.md) holds the current branch, the steps of the current multi-step task with
their state, and verified facts. It is updated before and after each step and committed with it. After any
interruption, read it and `git log` first.

### R-14. Performance and memory budgets
See Applicability. Any claim about speed or memory is measured, and wrong numbers are corrected openly.

### R-15. UI tests on the real application
Not applicable (no UI).

### R-16. Tests never touch tracked files
Tests write only to pytest's `tmp_path`, a temporary directory, or the ignored `build/` folder. They never
write, touch or rewrite tracked files (examples, conformance cases, ontologies, golden files). Tests that use
Fuseki use only `$SPARQLRULES_FUSEKI_TEST`, which they empty, never `$SPARQLRULES_FUSEKI`.

### R-17. User guide updated at every release
See Applicability: `README.md`, `documentation/`, `examples/README.md` and the skills are reviewed and updated
when a release is cut, not at every feature (though a feature that changes an interface updates the skills at
once, R-11).

### R-18. Existing standards still apply
The conventions in `CLAUDE.md` stay in force: the compiler refuses rather than guesses; the order of work for a
new vocabulary term; conformance `expected.trig` worked out by hand; the `srul:`/`spat:` naming, no superseded names
(CLAUDE.md, Naming). No linter or formatter is configured; follow the surrounding code's style.

### R-19. Ask when the decision is the developer's
Vocabulary design and naming, what a term means, behaviour visible to applications, release timing and
anything irreversible are the developer's call. Ask with concrete options and measured facts; for
conventional choices pick a sensible default and say so.

### R-20. Branches in both repositories; SparqlPatterns impact always checked
Developer, 2026-10-25: *"Create new branches for this work, and don't forget to validate that the
SparqlPatterns project may be implicated."* Substantial work goes on a new feature branch from `develop`, in
SparqlRules and in SparqlPatterns when it is touched. For every change, check whether SparqlPatterns is
implicated (its `spat:` definitions, shapes, docs and `validation/verify.py`), and run this repo's tests
against the SparqlPatterns checkout. A plan names the branch in both repos and gives SparqlPatterns its own
section.
