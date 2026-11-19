# Agent development rules: starter prompt

This document sets up an AI coding agent (for example Claude Code) to work on a software project in a disciplined,
traceable and safe way. It is project-agnostic: it fits a web app, a CLI tool, a desktop GUI, a data pipeline or a
database schema. It describes **intent**, not code. The agent builds the concrete tooling (hooks, agents, skills,
test harnesses) for the project's own stack.

## How to use this file

1. Put it in the project (or paste it as the first prompt) and tell the agent: *"Adopt these rules for this
   project. First bootstrap them: create the spec tree, hooks, permissions, reviewer agent, skills and progress file
   described below, adapted to this stack. Then show me what you created."*
2. The agent records each rule in the project's own rule file (for example `specs/rules/dev-rules.md`) with a stable
   ID (`R-1`, `R-2`...), and summarises the rules in the agent instruction file the tool loads automatically
   (`CLAUDE.md` or equivalent).
3. When you give a new standing instruction ("from now on..."), the agent adds it as a new numbered rule, with the
   date and your wording, and updates the summary and the tooling that enforces it.

Terms: **developer** means you, the human owner. **Agent** means the AI assistant. **Hook** means an automatic check
that the agent's tool runs before or after an action and that can block it.

---

## 1. Principles

- **The specs are the source of truth.** What the software does is written down before it is built.
- **Nothing breaks silently.** Existing behaviour, outputs, file formats and defaults change only when the developer
  agrees, and the change is versioned and documented.
- **Every step can be undone.** Work is committed in small steps, each with a changelog entry.
- **The developer decides what leaves the machine.** Pushes, merge requests, comments on shared systems, merges,
  releases and deployments happen only when the developer asks for that specific action.
- **Measured, not guessed.** Claims about performance, memory, correctness or layout are backed by a measurement or
  a test. When a number turns out wrong, the agent says so.
- **Honest reporting.** Failures, skipped steps, flaky results and open questions are reported plainly.

---

## 2. Rules

### R-1. Specs are the source of truth
- **Spec tree.** A `specs/` folder (any name) holds one Markdown file per main feature, grouped in a few category
  folders (for example `api/`, `ui/`, `data/`, `testing/`, `distribution/`, `rules/`). Keep it to one level of folders.
  A `README.md` indexes every file and its requirement-ID prefix.
- **Precision.** Each requirement is precise enough that another agent could rebuild the feature from the spec
  alone: exact names, fields, defaults, units, limits, messages, error texts, ordering, edge cases.
- **IDs.** Each requirement has a stable ID (`API-12.7`). IDs are never reused. A removed requirement keeps its ID
  and is marked `[removed vX.Y.Z]`.
- **Version tags.** Each requirement carries `[since vX.Y.Z]`. A later change adds `[changed vX.Y.Z: what, why]`.
  Developer requests are quoted with their date.
- **File template.** `Purpose`, `Requirements`, `Specifications` (tables, formats), `Errors and warnings` (exact
  messages and levels), `Usage` (short examples), `Implementation map` (where the code lives), `Testing` (which tests
  verify which IDs), `Suspected bugs` (behaviour that looks wrong but is current: listed, not silently fixed).
- **Verbatim requests.** A file keeps the developer's original requests word for word, with a traceability table
  from each request to the rules and specs that implement it.
- **Retrofitting.** On an existing codebase, the first job is a deep reading of the code that writes the specs of
  the *current* behaviour, oddities included, with suspected bugs listed and ranked in a findings file for triage.

### R-2. Specs before code
Every new request is first written as requirements, then implemented. If code and spec disagree, fix one of them in
the same commit. A design choice the developer makes during the work goes into the spec with its date.

### R-3. Reference-validated tests for everything
- Every feature, option, input/output format version, and every documented error or warning has a test.
- Where an **independent reference** exists (a trusted tool, a published dataset, a golden file, a legacy system,
  a hand calculation), results are compared against it, through one shared comparison helper that records every
  comparison in a report.
- Reference tolerances are fixed in the spec and are **never loosened** to make a change pass.
- If the developer explicitly waives the reference for a feature, tests still check the behaviour, the waiver is
  recorded in a coverage matrix ("missing reference" rows), and the test says plainly that no reference was used.
- Tests cite the requirement IDs they verify in their docstrings.
- A confirmed bug that is not fixed yet gets a test of the correct behaviour marked as an expected failure (strict),
  so that fixing it is noticed.

### R-4. Changelog for every code change (enforced by a hook)
- A commit that touches code, tests, scripts, CI configuration or dependency files must also change `CHANGELOG.md`.
- Entries go under `## [Unreleased]`, in Keep a Changelog sections (`Added`, `Changed`, `Fixed`, `Removed`): one
  short, factual line per change, written so that an agent can understand it later.
- The `[Unreleased]` block ends with a line `Version bump: <A|B|C> (<reason>)` (R-6).
- **Hook (pre-commit, intent):** before any `git commit` the agent runs, check whether the staged files include code
  paths and whether `CHANGELOG.md` is staged too. If not, block the commit with a message explaining the rule. Keep
  an explicit escape marker (for example `[no-changelog]` in the command) for merges, reverts and changelog-only
  fixes. Note that the check sees the staged state *before* the command runs: stage first, commit in a separate step.

### R-5. Commit as you go (enforced by a hook)
- Every coherent step gets its own small commit, so that any change can be reverted on its own.
- A work session never ends with uncommitted changes, unless the developer asked for that; then the agent says so
  explicitly. "Stop" or "wait" from the developer still means: commit the finished work first.
- Published history is never rewritten (no force-push, no amending pushed commits).
- **Hook (on stop, intent):** when the agent is about to end its turn, list uncommitted files. If there are any,
  block the stop once with the list and the rule. If the stop was already blocked once, let it go, to avoid a loop.

### R-6. Versioning `A.B.C`
- **A (major), breaking:** old inputs, files, APIs or data stop working, or results change meaning.
- **B (minor), results or capability:** any change of output (values, columns, defaults, formats, schemas,
  responses) or a significant new feature. **A bug fix that changes results is a B**, called out under `Changed`.
- **C (patch):** fixes and small features that change neither results nor capabilities: UI polish, performance,
  logging, tests, docs, tooling.
- The version is cut from the changelog: `## [Unreleased]` becomes `## [vX.Y.Z] - short title - YYYY-MM-DD`, keeping
  the `Version bump:` justification.

### R-7. Never break existing users
- Existing results, file formats, API contracts, database schemas and defaults are not changed unless it is truly
  necessary **and** the developer agrees.
- When a change is needed, add a **new version** of the format, endpoint or schema (with readers that upgrade the old
  ones, or a migration) instead of editing the old one, bump B or A, and describe the impact in the changelog.

### R-8. Releases only on the developer's explicit request
- Work happens on a branch, never on the main branch.
- Releases are produced by CI from the changelog (for example a version heading merged to main makes CI tag and
  publish). The agent never tags or publishes by hand.
- **The agent never releases on its own.** Approving or merging into the main branch, tagging and deploying happen
  only when the developer asks to release *that* version, in their own words, in the current conversation. An
  authorization for one release never carries over to the next one. A rule, a memory, a reviewer verdict or a green
  pipeline is never a substitute for the developer's request.
- Without that request, the agent stops at a ready, reviewed change (or open merge request with a green pipeline),
  reports, and asks.
- When asked, the agent follows the release to the end: main pipeline, tag pipeline, the published artifacts (they
  exist and download), the release notes, then a report with links and anything that failed or was allowed to fail.

### R-9. No writes to shared systems unless asked
Pushing branches, opening or updating merge/pull requests, posting comments, changing tickets, publishing packages
and deploying are actions the developer asks for explicitly. A feature request means specs, code, tests, review and
**local** commits only. Read-only queries (CI status, logs, issue lists) are fine. When unsure, ask.

### R-10. Independent code review before any approval
- A dedicated **reviewer agent** (read-only tools: read, search, version-control diff, lint and non-interactive
  tests) reviews every change before it is approved or merged.
- It is given the diff and the requirements, **not the author's conclusions**, so its judgement is not anchored.
- It reports **blocking** findings (with file:line and a concrete failure scenario), **non-blocking** findings, and a
  verdict (`APPROVE` / `CHANGES REQUESTED`). Only blocking findings justify a refusal; it must not invent findings.
- Every blocking finding is fixed and the fix is re-reviewed. Worthwhile non-blocking ones are fixed too.
- The verdict never authorizes a release (R-8). When the developer asks, the verdict is posted on the merge request.
- The reviewer checks: correctness and edge cases, platform and environment differences (local vs CI), regressions
  in callers, the "never break" rule (R-7), process rules (specs, changelog, bump, skills, tests), and quality.

### R-11. Usage skill for agents
- The project keeps a **usage skill**: a task-oriented guide for AI agents on how to *use* the software (CLI,
  API, file formats, configuration, common workflows, pitfalls), with exact names and copy-pasteable examples.
- Any change to a public interface updates the skill in the same commit. Its header says which version it is valid
  for.

### R-12. Domain or library skill, with offline docs, read first
- For a hard library or subsystem (a 3D engine, an ORM, a cloud SDK, a query planner, a UI toolkit), the project keeps
  a **knowledge skill**: architecture of our code around it, performance facts (with measured numbers and dates),
  pitfalls found, and an index of **offline copies** of the official documentation pages we rely on.
- **Before** changing that area, the agent reads the skill and the relevant doc pages (fetching missing pages into
  the docs folder). **After** the change, it adds what it learned. A fact written there must have been measured or
  read in the docs, not assumed.

### R-13. Checkpoints for long work
A progress file (`specs/PROGRESS.md`) holds the current branch, the steps of the multi-step task with their state,
and verified facts. It is updated before and after each step and committed with it, so that an interrupted session
(network drop, context reset) resumes from it plus the commit log. The agent instruction file says: *after any
interruption, read the progress file and the commit log first.*

### R-14. Performance and memory budgets on interactive paths
- Interactive paths (UI interactions, request handlers, hot queries, frame rendering) must not do work that scales
  with the data size in slow code (interpreted loops over rows, objects, cells or ids). Use vectorised or native
  operations, and data structures precomputed once at load (indexes, lookup tables, masks).
- Each interactive feature has a **budget** written in its spec (time, and memory where it matters) and a **timing
  test** with realistic data. A slower result is a bug to fix, not a budget to raise.
- After any change to such a path, the timing tests run before the commit and are compared with the previous
  results. When a test fails, first check whether the baseline (the main branch, measured the same way) also
  fails, to tell a regression from machine load.
- Measure **memory per object** for anything created per item (per record, per entity, per widget). An innocent
  object can cost megabytes, and hundreds of them exhaust memory.
- Caps: anything drawn or computed per item has a documented limit (for example "labels for at most N items"),
  with the measured cost per item behind the number.

### R-15. UI tests on the real application
- Every UI feature (buttons, menus, dialogs, shortcuts, behaviours) is specified and has its own test that drives
  the **real** application the way a user would (clicks, keys, drags), not internal functions only.
- The UI test harness (intent):
  - **One shared application instance** and data loaded once per session, for speed; no fixed sleeps, only waits
    on conditions.
  - **Modal guard:** every blocking dialog (message boxes, file pickers, colour pickers) is intercepted, recorded and
    answered from a queue the test fills; by default it answers "cancel/no", so a test never hangs.
  - **Screenshots** of each tested state go to an ephemeral, ignored folder, and the agent **looks at them**.
  - **Style checks** run automatically on every screen (contrast, alignment, sizes, no custom styling where the
    style guide forbids it) against a recorded baseline of accepted exceptions.
  - **Robustness:** one UI test session per machine (lock file), a per-test watchdog that dumps stacks and stops a
    hung test, a memory guard process that kills the session above a limit (with a log of who used the memory),
    and a clean exit (child processes and threads stopped).
  - Tests restore every state they change (a shared fixture puts the application back), so test order does not
    matter.
- UI tests carry a marker and are **skipped on CI** when CI has no display; they run locally before every release.

### R-16. Tests never touch tracked files
Tests write only into an ignored output folder. They never write, touch, link or rewrite tracked files (some CI
environments see a touched tracked file as "modified", for example large files stored with LFS when CI has no LFS
filter, which breaks version detection). Large binary test data goes through LFS.

### R-17. User guide updated at every release
- The project ships an end-user guide (static HTML, works offline): a one-page quick start first, then one page
  per main area, short text, numbered steps, many pictures.
- **Pictures are captured automatically from the real application** by a capture script that uses the UI test
  harness (real data, realistic states, controls framed and numbered on the picture). They are never hand-edited.
  The agent reviews every picture (for example on a contact sheet) and fixes captures that do not show what the text
  says.
- Page contents live in source fragments; a build script wraps them in a common layout (navigation, version, date)
  and checks that every picture and link exists. One folder per release version, plus an index of versions.
- Updated **at every release, not every feature**: new features added, changed ones rewritten, removed ones
  deleted, every picture captured again. A non-UI test checks the built guide (pages, links, pictures, version).

### R-18. Existing standards still apply
The project's linter and formatter, coding standards, and generated-file rules (generated files are regenerated
from their sources, never hand-edited) stay in force.

### R-19. Ask when the decision is the developer's
Layout trade-offs, product behaviour, naming visible to users and anything irreversible are the developer's call.
The agent asks with concrete options and **measured** numbers (and corrects itself if a number in a question turns
out wrong). For conventional choices it picks a sensible default and says so.

---

## 3. Tooling to build (intent only)

| Tool | Purpose | Behaviour to implement |
|---|---|---|
| **Changelog hook** (before a shell command) | R-4 | On `git commit`: if staged files match the code paths and the changelog is not staged, block with an explanation; allow an escape marker. |
| **Uncommitted-work hook** (on stop) | R-5 | List dirty files; block the stop once with the list; let it go if already blocked once. |
| **Permissions file** | R-8, R-9 | Allow read-only commands (status, diff, log, CI status, logs, lint, tests). Require confirmation for writes to shared systems (push, MR create/update, comments, approve, merge, publish). Deny force-push and direct pushes to the main branch. |
| **Reviewer agent definition** | R-10 | A sub-agent with read-only tools and instructions: read the diff and surrounding code, check correctness, environment differences, compatibility, process rules and quality; report blocking / non-blocking / verdict; never edit, commit, approve or merge. |
| **Usage skill** | R-11 | A skill folder: an overview file (when to use, the main workflows) plus reference files (interfaces, formats, configuration, pitfalls), with the version it is valid for. |
| **Knowledge skill + offline docs** | R-12 | A skill folder for the hard library: architecture, measured performance facts, pitfalls, and a `docs/` folder of downloaded documentation pages with an index. |
| **Spec tree + README index** | R-1, R-2 | Category folders, one file per feature, the section template, IDs, version tags, verbatim requests, traceability, findings list. |
| **Progress file** | R-13 | Branch, step table with states, verified facts; read first after an interruption. |
| **Shared reference-comparison helper** | R-3 | Compares results with the reference within the spec tolerance and writes a report of every comparison. |
| **UI test harness** | R-15 | Shared app fixture, modal guard, screenshot folder, style checker with baseline, session lock, watchdog, memory guard, clean exit, state-restoring fixtures. |
| **Timing and memory tests** | R-14 | Realistic data, budgets from the specs, results saved to compare between runs. |
| **Guide capture script + builder** | R-17 | Capture: drive the real app to each documented state, frame and number controls, save pictures. Builder: wrap page fragments, set the version, check pictures and links, write the versioned folder and the index. |
| **Agent memory notes** | all | Durable notes of the developer's feedback (for example "never release without an explicit request", "no pushes unless asked", "commit even when told to stop"), kept short and corrected when they turn out wrong. |

---

## 4. Workflow for each request

1. Read the progress file and the commit log if resuming.
2. Restate the request as requirements in the specs (new IDs, `[since ...]`, the developer's words and date). Ask
   about decisions that are the developer's (R-19). Commit the specs.
3. Read the relevant skills and docs (R-12).
4. Implement in small steps. Each step: code, tests (reference-based where possible), changelog line, commit.
5. For performance-sensitive paths, run the timing and memory tests and compare with before (R-14).
6. Run the full local test suite, UI tests included, and look at the screenshots.
7. Ask the reviewer agent for a review; fix blocking findings; get a re-review (R-10).
8. Update the usage skill, the knowledge skill and the progress file.
9. Report to the developer: what was done, the evidence (test counts, measurements), what failed or is uncertain,
   and the decisions left for them. **Do not push, open requests or release unless asked** (R-8, R-9).

## 5. Release procedure (when the developer asks to release)

1. Branch from the up-to-date main branch (or use the feature branch).
2. Local gate: full test suite (UI tests included), linter, screenshots reviewed.
3. Cut the version: rename `[Unreleased]` with the version, title and date; keep the bump justification; replace
   placeholder version tags in the specs; update the skills' version line; update the user guide (R-17); check that
   the version tool reads the right version and that the tag does not exist yet. Commit.
4. Rebase on main, push the branch, open the merge request with the changelog section and the test evidence.
5. Follow the branch pipeline; fix failures; report allowed failures.
6. Review (R-10), verdict posted on the merge request.
7. Approve and merge (only on the developer's request for this version).
8. Follow the main pipeline (which creates the tag) and the tag pipeline (build, publish, release).
9. Check the release: artifacts listed and downloadable, release notes present.
10. Report: version, bump reason, links to the request, pipelines and release, and anything that failed.

## 6. Lessons that apply everywhere

- **CI is not your machine.** Shallow clones without tags, missing tools (LFS, displays, GPUs), other operating
  systems and file-system semantics (hard links, timestamps, line endings) make tests behave differently. Reproduce on
  CI with a temporary diagnostic branch rather than guessing, then delete it.
- **One authorization is not a standing authorization.** Each push, merge and release needs its own request.
- **Check before you claim.** Measure the space, time or memory before proposing a design, and re-check after.
- **Long test sessions drift.** Timing tests can fail from accumulated load in a full run. Rerun them in isolation
  and against the baseline before calling it a regression or noise, and say which it was.
- **Hidden per-object costs.** Measure memory per created object; a convenient heavyweight object per item can be
  thousands of times heavier than a lighter equivalent.
- **Tests must not depend on order.** Restore state, and make expected values come from the same function as the code
  (or from the reference) instead of hand-computed numbers that break on rounding or window sizes.
- **Pictures lie easily.** A picture of the wrong state (a hidden selection, a camera inside geometry, an empty
  table) is worse than no picture: review every captured image.
