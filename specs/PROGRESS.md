# Progress

After any interruption, read this file and `git log --oneline -20` first (R-13).

## Current: merge both branches back into develop (Q-33)

- `develop` (with `feature/minted-slot-diagnostics`) merged into `deps/jena-6.3` (with
  `docs/datalog-and-closed-world` and Fuseki 6.3.0). Both lines had used Q-29 and F-36: the minted-slot
  work's became Q-31, Q-32 and F-38 (`specs/rules/requests.md`, Q-33).
- `run/`, the files a Fuseki server writes in the folder it starts from (committed in `de52b40`), is no
  longer tracked and is ignored, at the developer's word; the files stay on disk.
- Then `develop` moves to the merge, and SparqlPatterns' `develop` to `docs/datalog-and-closed-world`
  (`0dab1ae`). Nothing pushed (R-9).

## Earlier: B-7 and B-11 (docs/datalog-and-closed-world), Q-29

- **Branch:** `docs/datalog-and-closed-world` from `develop` `5b10ee2`, in SparqlRules and in SparqlPatterns
  (from `develop` `f32ba6e`: its README's "similar to Datalog" points to the new page). Fuseki stopped at
  the developer's word.
- **B-7:** `documentation/datalog-fragment.md` (SRL-1.17), checked against RB-6.125 to 6.135 by a test;
  a README section. Not done: a `check` line saying whether a ruleset is inside (a CLI change, R-19).
- **B-11:** scope notes on `srul:hasNegativeCondition` (closed world, VOC-1.10) and `srul:Function`
  (numeric model, VOC-2.12; `divide` no longer "exactly"); BE-1.19, the numeric model per backend,
  measured on oxigraph and rdflib, pinned by tests; `documentation/numeric-model.md`; conformance cases
  where every backend agrees; a README paragraph on running rules beside OWL reasoning. Found: F-36
  (rdflib's numeric datatypes). `spat:SparqlPattern` unchanged: SparqlPatterns' CLAUDE.md puts what a
  pattern does when it fires in SparqlRules.
- **Measured 2026-11-30:** a computed value that errors (division by zero, an oxigraph overflow) leaves the
  value unbound and the rule writes R without its triples (RUN-2.6), on oxigraph and rdflib alike.
- **Done (spec `e513509`, then the next commit):** both pages, the README sections, the scope notes, BE-1.19
  pinned by `tests/test_numeric_model.py` (32 cells measured; Fuseki's unmeasured ones skipped), the cases
  `bindExpression/decimal-exact` and `divide-by-zero` (147 PASS on oxigraph and `srl`, rdflib 146 PASS
  1 XFAIL), `tests/test_documentation.py`, the add-rule and engines skills. pytest 1191 passed (1195 after the
  review's fixes), 9 skipped, 1 xfailed; verify.py passes. SparqlPatterns' README pointer: `0dab1ae`.
- **Review 1 (R-10): CHANGES REQUESTED**, two blocking, both wrong claims: (1) F-37, SPARQL-RL's `SET` drops
  a solution whose computation fails where `sparqlrules` writes R in part, so `bindExpression/divide-by-zero`
  compiles under `srl` but means something else; (2) inside the line every term-making rule is run-once
  and evaluation always ends, so the page's "may run forever" belonged outside. Fixed spec-first
  (`866eb4e`, then the next commit), with most non-blocking ones: the numeric model's SPARQL column (XPath
  F&O 3.1 §4.2 and XSD Part 2 now offline: a store may limit precision), two more pinned cells, §18.5, the
  guard written as a tree, the README's rerun sentence, the changelog. Open for the developer (R-19): how
  to resolve F-37; `divide`'s definition deferring to the store; a `check` line (B-7).
- **Re-review: APPROVE** (`551c718`); its three nits fixed in the next commit (the sign of `ROUND(-0.5e0)`
  now pinned, the precision wording, these counts). Merged (Q-33), in both repositories, through `deps/jena-6.3`.

## Earlier: say where a minted variable's slots come from (feature/minted-slot-diagnostics), Q-31 (was Q-29)

- **Merged into `develop` (2026-12-08)**, by fast-forward, at the developer's request (Q-32, was Q-30). Not pushed.

- **Branch:** `feature/minted-slot-diagnostics` from `develop` `5b10ee2`, worked in an application's
  `.deps/SparqlRules`. SparqlPatterns not implicated: a message only, no `spat:` term or shape (R-20).
- **Task:** RB-6.70 explains itself (RB-2.26): first line unchanged, then the rule, the reading patterns, the
  template, each slot's sources, the minting rules and where they find the missing slot, a hint.

| # | Step | State |
|---|---|---|
| 1 | Specs: Q-31, RB-2.26, RB-6.70 (changed) | done |
| 2 | `rulebase.py`; tests; skill (R-11); changelog | done: pytest 1151 passed, 9 skipped, 1 xfailed; verify.py ALL CHECKS PASSED; on prx's Vaccines rules the refusal names `CDI:master`'s identifier as where the minting rules find `?pattern_id` |
| 3 | Reviewer (R-10), before any merge is proposed | review 1: CHANGES REQUESTED (blocking: `display` used rdflib's bindings, which add prefixes and rename a colliding one, against RB-2.26); fixed with the files' own declarations; also the oneOf source (RB-2.13's generator test), tests for every source, RB-2.26 moved after RB-2.25, F-38 (was F-36) recorded (the same rdflib exposure in `output_prefixes`, pre-existing). Re-review: APPROVE (2026-12-08); non-blocking, left open: one prefix bound to two namespaces in two files shows both under it, a second `@prefix` on one line is not read, a `prefix` line inside a long literal is read; RB-2.26's display sentence could be split |

## Earlier: B-6, the High findings (fix/high-findings), Q-26, Q-27

- **Branch:** `fix/high-findings` from `develop` `b07de9d` (`feature/sparql12-targets` merged, 2026-11-30,
  nothing pushed). SparqlPatterns: not touched so far, no branch (R-20); check at each fix.
- **Baseline:** pytest 1066 passed, 9 skipped; with Fuseki 5.6.0 in memory on port 3331
  (`java -jar ~/dev/apache-jena-fuseki-5.6.0/fuseki-server.jar --update --mem --port 3331 /ds`) 1538 passed.
- **Method:** per finding, the spec first, then a test of the correct behaviour seen failing, then the fix
  with a changelog line; one review (R-10) at the end.
- **Decided (Q-27), the agent's recommendations:** D1 F-5 compares numbers by datatype and value; D2 F-4
  refuses `--script` on a forEach set without `--item` (exit 2); D3 F-1 may change the derived order, and a
  declared order a real dependency contradicts is then refused; D4 F-16 lets a `ToFixpoint` set hold a
  later rule feeding an earlier one.

| # | Finding | Fix | State |
|---|---|---|---|
| 1 | F-29 | README and the `check` ROUND warning stop saying rdflib rounds halves away from zero | done (`9a5b3b4` spec, `38cb0a8`): ROUND measured on all three backends, all follow the spec |
| 2 | F-6 | `srul:inGraph` in the two examples; a test runs every example on its own data | done (`1831ff5`, `14efdb1`): VOC-5.23; six examples carry data, all now derive; worked results on every backend |
| 3 | F-2 | indent the generic INSERT only outside multi-line literals; every other text byte-identical | done (`5d9cf2c`, `411527e`): EMIT-2.19, `emit.indent_sparql`; failed before on in-store oxigraph and Fuseki; 3708 texts byte-identical |
| 4 | F-3 | `check_text` skips single-quoted and long strings, so `filterText` cannot close its FILTER | done (`623fd55`, `d2064f9`): RB-3.17, 3.18, RB-6.136 (an unclosed quote); 3708 texts and refusals unchanged |
| 5 | F-5 | numbers compared by datatype and value; `aggregation` and `bindExpression/roundHalfAwayFromZero` re-worked by hand (both engines give `xsd:decimal`, measured 2026-11-30) | done (`66d89af`, `d591fcf`): CONF-3.3; two references re-worked by hand; rdflib's `-ROUND(x)` as `xsd:integer` a `[known_failures]` entry |
| 6 | F-4 | refuse `--script` on a forEach set without `--item` | done (`e9edcbe`, `aadc0f0`): CLI-1.16; `RuleBase.script({})` unchanged |
| 7 | F-1 | a class read through a variable meets a class written as a constant, both ways; measure order changes first | done (`a15ee5a`, `cdea1f2`): RB-5.5; none of 163 rule bases (examples, suite, lab-safety) changed order, edges or acceptance; srl's F-1 test now compiles, RB-6.133 tested through reference data |
| 8 | F-16 | later-feeds-earlier edges allowed inside a `ToFixpoint` set; F-31 looked at, not fixed | done (`a6ccca1`, `42a1be0`): RB-5.8, a *cascade*: accepted when the earlier rule reads the later one's additions through match patterns only; through a negative condition or a rewrite's deletion still refused (the first pass's conclusion would stay); `srl` still refuses (SRL-1.10). No rule base of the repo changed. F-31 untouched: a rewrite's interface still counts as written, so in a ToFixpoint set its false edge is now accepted as a cascade when read only by match patterns |

**Review 1 (R-10), 2026-11-30: CHANGES REQUESTED.** Blocking: F-16 accepted a cascade feeding a closed read
downstream (B, C, A with C's negative condition on B's output; or B deleting what C reads), whose stale
first-pass conclusion `develop` refused. Fixed spec-first (`9447483`, then the next commit): RB-6.137
checks every rule the cascade feeds. Non-blocking, fixed: `script()` refuses a cascade (EMIT-2.12); F-1's
new cyclic refusal without a rule set written down (RB-5.5; for the developer to confirm, R-19); `\u`/`\U`
escapes refused (RB-6.138, measured: rdflib decodes them before parsing); a stale comment in `expr.py`;
EMIT-2.19's byte-identity claim corrected (U+2028 and kin); the four-quote case; the Fuseki conformance
command; the worked example's datatypes; the `srul:strategy` scope note; CONF-2.4's tag. The reviewer
compiled the three applications that pin this repository on both branches: none changed acceptance or
order. pytest with Fuseki 1628 passed, 1 xfailed; conformance 145 PASS (oxigraph, Fuseki generic and jena,
srl), rdflib 144 PASS 1 XFAIL; orders, edges, refusals and 3708 texts unchanged.

**Re-review (R-10), 2026-11-30:** findings 1 to 9 fixed; CHANGES REQUESTED for R-11 only: the two new
refusals (RB-6.137, `--script` on a cascade) were in neither usage skill nor the CLI spec. Fixed in the
next commit, with RB-5.8's refusal order across cascades and F-35 recorded (rdflib decodes `\u` inside a
constant's literal, measured; pre-existing, not fixed). Left as non-blocking: RB-6.138 also refuses an
escaped backslash before `u` (conservative).

**Third pass (R-10), 2026-11-30: APPROVE** (`18ad7a5`): every quoted message checked against the code;
its one nit, the CLI output table's row for a cascade set, fixed. Ready to merge on the developer's word
(R-8). F-1's new refusal of a rule base without a rule set as cyclic (RB-6.95, RB-5.5): accepted for now (Q-28).
**Merged into `develop` 2026-11-30 (Q-28)**, by fast-forward, locally: nothing pushed (R-9).

## Handoff, 2026-11-30: the SPARQL 1.2 work (done, merged)

Besides the Phase 4 and 5 work recorded below, a Claude session on claude.ai linked to this Mac (not
Claude Code) worked on 2026-11-29 and 2026-11-30. It wrote a review of `srul:` rules against the W3C drafts of
November 2026 (a doc the developer owns, "Function-Graph rules vs Datalog, SPIN, SHACL and SWRL", tab
"November 2026 update") and put its recommendations into `develop`'s `specs/BACKLOG.md` as B-5 to B-12
(request Q-20, on `develop`). It could not delete files on this Mac, so it committed with git plumbing,
without checking branches out: **the repository's hooks did not run on its commits** (`0a1b024` on
`develop`, and the commit that adds this section). Both are specs only.

### Where things stand

| Repository | Branch | Tip | State |
|---|---|---|---|
| SparqlRules | `develop` | `0a1b024` | One commit ahead of `origin/develop` (`eaa2124`), not pushed (R-9): B-5 to B-12 and Q-20 |
| SparqlRules | `feature/sparql12-targets` | this commit | Phases 0 to 5 of Q-7 done, reviewed (APPROVE). The developer, 2026-11-30: keep the SPARQL 1.2 work on this branch, do not merge yet |
| SparqlRules | `feature/work-plan-w3c-review` | `0a1b024` | Merged into `develop` by fast-forward; delete only if asked |
| SparqlRules | `backup/work-plan-before-renumber` | `ceed556` | The work plan when it was numbered Q-19, before the clash with this branch's Q-19 |
| SparqlPatterns | `feature/sparql12-targets` | `f32ba6e` | Merges together with this branch |
| SparqlPatterns | `develop` | `80609bb` | Unchanged |

The working copy had `develop` checked out at 12:47 (the developer's checkout). **Check out
`feature/sparql12-targets` before continuing.** `.claude/settings.local.json` is the developer's,
untracked; leave it.

### Next steps (B-5 in `develop`'s `specs/BACKLOG.md`; specs before code, R-2)

1. **Re-pin SRL-1 to the latest SPARQL 1.2 RL draft.** SRL-1 follows the Working Draft of 12 November
   2026; there have been drafts of 15 and 26 November since (latest: https://www.w3.org/TR/sparql12-rl/,
   history: https://www.w3.org/standards/history/sparql12-rl/). Copy the 26 November draft into
   `.claude/skills/sparql-engines/docs/` beside the 12 November copy (`w3c-sparql12-rl.html`), index it,
   and compare the two. Check first: issue 1445, blank nodes in rule bodies under the in-use conditions,
   marked a feature at risk; the grammar; the aggregate list (COUNT, MIN, MAX, SUM, no AVG, as read on
   2026-11-29); what makes a rule run-once. Each change that touches SRL-1 gets a `[changed vNEXT]` tag.
   Then update SRL-1.1, the listing header of SRL-1.3, the draft date in TGT-1, the 14 `expected.srl`
   files whose header names the draft, and `src/` (16 lines on this branch name "12 November 2026"), and
   run `sparqlrules conformance --target srl` and pytest.
   **Done (Q-22), Claude Code, 2026-11-30** (`36ce0c6` specs, `4916f64` code). Compared: `DATA` became
   `GROUND`; a new §4.2.3 on blank nodes in a body (issue 1445, at risk); well-formedness is §4.2.4. None
   changes a text `srl` writes: only the header date and the section numbers. The developer: follow every
   WD. The 12 November copy is kept as `docs/w3c-sparql12-rl-20261112.html`. Only 2 lines in `src/` named
   the draft, not 16. pytest 1066 passed, 9 skipped; conformance 145 PASS under `srl`, `sparql11`,
   `sparql12` (oxigraph; rdflib `sparql11`); verify.py passes.
2. **Check the `srl` output on an independent engine** (spike first, R-12). Reported implementations,
   neither installed nor measured here: Eyeleng, JavaScript, https://github.com/eyereasoner/eyeleng; and
   a Lean 4 one in factoidal-core, https://github.com/danbri/factoidal-core/pull/163, which reports 239 of
   239 W3C suite cases passing. The W3C suite: https://github.com/w3c/data-shapes/tree/gh-pages/shacl12-test-suite/tests/sparql-rl.
   Measure whether the engine reads our documents; then, for each conformance case whose `[srl]` table
   compiles (25 at Phase 4), evaluate it on the case's input, add the inference graph, and compare with
   `expected.trig` through the shared comparison (R-3). Correct the sparql-engines skill's "no SPARQL-RL
   engine is known" (2026-11-13) with what was measured.
   **Spike done (Q-23), 2026-11-30:** Eyeleng accepted all 39 `srl` texts; 36 agree with `expected.trig`
   (3 `history/*` on the default graph), 2 differ as SRL-1.15/1.16 say, 1 (`bindExpression/multiply-zero`)
   is Eyeleng's floating-point decimals. Recorded in SRL-1.14, the coverage matrix and the skill. Not in
   the suite: whether Eyeleng (or eyemind) becomes a backend or a test reference is the developer's (R-19).
   Before the spike, read on GitHub: Eyeleng 2.0.12 (`9f93a33`, MIT,
   Jos De Roo) is a standalone Node CLI (`node eyeleng.js --data input.ttl rules.srl`), tracking the WD of
   5 November; its README says new work moves to eyemind (`eyemind rules.srl data.ttl`). The factoidal-core
   PR 163 (Lean 4, merged 2026-10-28) follows the editor's draft. Cloned into the session's scratchpad
   only; running downloaded code needs the developer's word, and which engine is theirs to choose (R-19).
3. **Leftovers from the Phase 5 review:** the dialect message under `srl` for an unknown dialect;
   `srl.compile(assume=)`; F-34 (Low).
   Reproduced 2026-11-30: with `target="srl", dialect="foo"`, RB-6.4 runs before RB-6.121 and its message
   offers `jena` and `allegrograph`, which `srl` refuses. A message change is visible to applications
   (R-19). F-34 belongs to rule sets (RB-4), not to SPARQL 1.2, so it fits B-6's branch better.
4. **Rebase onto `develop` `0a1b024`**, keeping a backup branch first as before. One conflict is
   expected, checked with `git merge-tree` on 2026-11-30: `specs/rules/requests.md`, where both sides
   add requests. Keep every request in number order (this branch's Q-15 to Q-19 and Q-21, `develop`'s
   Q-20) and every traceability row. No other file conflicts.
   **Done 2026-11-30** (Q-25): backup `backup/sparql12-targets-before-work-plan-rebase` (`3e53e7a`); 36
   commits replayed, 5 stops, all in `requests.md`, each resolved as the replayed commit's file plus
   `develop`'s Q-20 section and row in number order. The tree differs from the backup by exactly
   `develop`'s change (B-5 to B-12, Q-20). pytest 1066 passed, 9 skipped; conformance `srl` 145 PASS.
   The Eyeleng note copied into B-5 of `specs/BACKLOG.md`.
5. **Merge only on the developer's word** (R-8), together with SparqlPatterns' `feature/sparql12-targets`.

In parallel, on its own branch from `develop`: B-6, the High findings (F-1 to F-6, then F-16 and F-29),
which the review put before any outreach.

### Open for the developer (R-19)

- Which SPARQL-RL engine, and whether it stays a test reference or becomes a backend users can run.
  **For later (Q-24):** not in the suite yet. When it is taken up: Eyeleng (or its successor eyemind) as
  a `--target srl` run on an engine, through `spikes/eyeleng_conformance.py` turned into a backend or
  reference (SRL-1.14's new requirement). Its decimal arithmetic would then need a `[known_failures]` entry for
  `bindExpression/multiply-zero`, and its `xsd:integer` typing now fails cases too, since F-5 is fixed. Not reported
  to Eyeleng yet (the developer, Q-24): floating-point `xsd:decimal`, whole results typed `xsd:integer`.
  After the rebase, copy this note into B-5 of `specs/BACKLOG.md`.
- ~~Whether `srl` follows every Working Draft or only Candidate Recommendations.~~ Every WD (Q-22).
- The order of the B-6 fixes, and the choices B-6 lists for F-5 and F-16.

### Facts from the review (read 2026-11-29 on w3.org)

- SPARQL 1.2 Query: Working Draft, 19 November 2026. New since 1.1: triple terms and reifiers, `VERSION`,
  base direction, TRIPLE and related functions, a formal definition of EXISTS, `sameValue`. No change to
  ROUND or decimal arithmetic.
- SPARQL 1.2 RL: Working Draft, 26 November 2026; "SHACL 1.2 Rules" until 12 November. Text only, no RDF
  form; no named graphs, no deletion. Translation to SPARQL is open issue 1303.
- SHACL 1.2 Inference Rules: Working Draft, 23 November 2026. The RDF form (`sh:SPARQLRule`,
  `sh:TripleRule` over node expressions), with `sh:layer`, `sh:order` and `sh:runOnce` set by hand;
  linking it with SPARQL-RL is open issue 1202.

## Current: compile to SPARQL 1.2 and SPARQL-RL (Q-7, 2026-11-13)

- **Branch:** `feature/sparql12-targets`, rebased on 2026-11-28 onto `develop` `8f13a90` (Q-9, Q-10 and the
  ontology rename; the branch's own copy of the rename dropped out), then onto `a511147`
  (SparqlRuleDefinitions, Q-11; the old tip is `backup/sparql12-targets-before-rule-rename`), then onto the
  history rewritten for publication (Q-12) and the hash cleanup (old tip `backup/sparql12-targets-before-hash-cleanup`;
  hashes here are those of the rewritten history), then onto `develop` `eaa2124` (F-32, Q-14; old tip
  `backup/sparql12-targets-before-f32-rebase`): pytest 808 passed, 9 skipped; conformance 137 PASS under
  `sparql11` and `sparql12` on oxigraph, rdflib 137 PASS (`sparql11`); verify.py passes. Before the rebase its requirements
  that clashed with develop's were renumbered in every commit: RB-1.21 → RB-1.23, EMIT-2.16 → EMIT-2.18,
  RB-6.110 to 6.125 → RB-6.120 to 6.135. The old branch is `backup/sparql12-targets-before-develop-rebase`.
  Checked after the rebase, with SparqlPatterns `develop` `2bb8722`: pytest 798 passed, 9 skipped; with
  Fuseki 5.6.0 (mem) 1245 passed; conformance 137 PASS under `sparql11` and `sparql12` on oxigraph and on
  Fuseki generic and jena, rdflib 137 PASS (`sparql11`) and 137 SKIP (`sparql12`); verify.py and lab-safety
  pass; every `sparql11` text identical to `develop`'s. SparqlPatterns: untouched so far; it is implicated
  by Phase 3 (TT-1, section "SparqlPatterns"), which branches it under the same name.
- **Plan** (agreed with the developer, Q-7): a `target` setting (`sparql11` | `sparql12` | `srl`) separate
  from `dialect`; `srl` refuses a whole rule base it cannot express; `srl` is compile-only; `sparql12`
  includes triple terms.

| # | Phase | State |
|---|---|---|
| 0 | Reference docs (R-12) and requirements (R-1, R-2): TGT-1, TT-1, SRL-1, amendments, Q-7 | done (this commit): no code changed |
| 1 | The target setting, `sparql11` byte-identical (TGT-1.1 to 1.5, APP-3.18, CLI-1.25/1.26, CONF-3.16) | done (this commit): pytest 495 passed, 8 skipped; conformance 109 PASS on oxigraph and rdflib; verify.py ALL CHECKS PASSED; every text of every example, conformance case and lab-safety, in all three dialects, identical to the previous commit's. `sparql12` and `srl` are refused as not implemented yet (TGT-1, Implementation map) |
| 2 | `sparql12` without triple terms: `VERSION`, runner pairing, suite under `sparql12` (TGT-1.6 to 1.9, CONF-3.17); measure the Fuseki 5.6.0 server first | done: the server measured (BE-3.16, an in-memory Fuseki 5.6.0 on port 3040); pytest 655 passed, 9 skipped, and with Fuseki 1018 passed; conformance under `sparql12` 109 PASS on oxigraph, on Fuseki generic and on Fuseki jena, rdflib SKIP; `sparql11` output identical to Phase 1's; verify.py ALL CHECKS PASSED. Found and specified: `RuleBase.items` ran the item query through rdflib (RB-4.20 changed) |
| 3 | Triple terms (TT-1): **spike, then the developer decides TT-1.9** (how TriG 1.2 is loaded); SparqlPatterns branch | done 2026-11-29. Spike: no rdflib reads RDF 1.2; decided (Q-15): rdflib's parser first, pyoxigraph only for what it cannot read (`rdfio`, TT-1.9, TT-1.12, TT-1.13), every compiled text unchanged. TT-1.1 to 1.8 and 1.10 implemented; six `tripleTerms/*` cases with the `[sparql11]` table (CONF-2.15). pytest 870 passed, 9 skipped; with Fuseki 5.6.0 (mem) 1333 passed; conformance 143 PASS on oxigraph, on Fuseki generic and jena, under `sparql11` and `sparql12`, rdflib 143 PASS (`sparql11`); verify.py passes. Found and measured: Jena 5.6.0 leaves `<<( ?a … )>>` unbound in a subquery not projecting `?a`, so the unpivot writes `TRIPLE(…)`. F-33 recorded (Low), not fixed. SparqlPatterns `feature/sparql12-targets` `6116017`: the two definitions widened (Q-15). Reviewer not run yet (Phase 5) |
| 4 | `srl`: `_plan` into typed elements (SPARQL unchanged), `srl.py`, the order check, refusals, `[srl]` in every case, hand-written `expected.srl` (SRL-1, CONF-2.14, CONF-3.18) | done 2026-11-30 (Q-18). Specs amended first (`4b50a1c`): a pattern's identifier is a `SET`, the order check covers the steps no other reason refuses (both for the developer to confirm, R-19), the planned order after a GROUP. The planner builds typed elements (`Emitter.elements`); all 4,782 SPARQL texts (every example and case, three dialects, `sparql11` and `sparql12`) identical before and after. `[srl]` tables in 90 cases: 13 `expected.srl` written by hand (all matched the compiler at the first run), 52 refusals, 25 compile; CONF-2.14 amended: 8 `expect_error` cases fail only at run time, so they have tables too. New case `nac/shared-local-name`. pytest 1056 passed, 9 skipped; with Fuseki 5.6.0 (mem) 1525 passed; conformance under `srl` 144 PASS; verify.py and lab-safety unchanged. Found: F-34 (Low, not fixed), which bad rule-set membership a refusal names varies between processes |
| 5 | Skills (R-11), the sparql-engines skill, reviewer (R-10) | in progress 2026-11-30 (Q-19): guide `documentation/sparql-rl.md`; usage and add-rule skills, CLAUDE.md, README, app-layout updated for `srl`; the sparql-engines skill has the SRL facts read for Phase 4. Review 1: CHANGES REQUESTED, one blocking (B-1: a folded variable unrenamed in an outer NOT after a GROUP, ill-formed SPARQL-RL) and ten non-blocking: B-1 fixed spec-first (`0d09df1`, SRL-1.8), with case `aggregation/outer-nac-folded`; non-blocking 1 to 5, 8 to 10 fixed or written down (TT-1 bugs 2 and 3, TGT-1-E3, `rdflib<8`, stale texts, SparqlPatterns `f32ba6e`); 6 (a parse copies through a temporary graph: performance only) and 7 (an old `[no-changelog]` commit) left as they are. pytest 1064 passed, 9 skipped; with Fuseki 1536 passed. Re-review: APPROVE, with one new non-blocking finding (N-1: `VERSION "1.2"` for an item's triple term the text does not write), fixed: pytest 1066 passed, 9 skipped; with Fuseki 1538 passed; every SPARQL text unchanged. Remaining, cosmetic: the dialect message under `srl` for an unknown dialect, and `srl.compile(assume=)`. Phase 5 done; the branch is ready to propose for merge (R-8: on the developer's word) |

Decided by the developer, 2026-11-14 ("Accept the defaults", Q-7): SRL-1.16 (an iteration limit is
compiled with a comment), TGT-1.6 (`"1.2-basic"` / `"1.2"`), TGT-1.2 (`srl` takes `generic` only), and no
`srul:Function` members for the SPARQL 1.2 built-ins for now.

Decided by the developer, 2026-11-29 (Q-15): TT-1.9 (rdflib first, pyoxigraph fallback) and the widened
`spat:` wording.

Done at the developer's request, 2026-11-29 (Q-16): F-33 fixed (a text writing a triple-term item
announces `VERSION "1.2"`, under `sparql11` too); predicate-variable narrowing no longer sends a triple
term to rdflib (TT-1.6); three worked examples, `examples/triple-terms/`, and a guide,
`documentation/triple-terms.md`. pytest 876 passed, 9 skipped; with Fuseki 5.6.0 (mem) 1342 passed;
conformance 143 PASS on oxigraph (both targets) and rdflib; verify.py passes; the examples give the
hand-worked results on oxigraph and Fuseki.

Next: see "Handoff, 2026-11-30" at the top of this file.
Decided by the developer, 2026-11-30 (Q-19): SRL-1.6's `SET` for a pattern's identifier and SRL-1.10's scope, as proposed.

Verified facts (2026-11-13; also in the sparql-engines skill):
- pyoxigraph 0.5.12 parses TriG 1.2 and runs `VERSION`, the 1.2 built-ins and triple-term patterns and
  updates; rdflib 7.6.0 parses none of them; Jena 5.6.0's `arq`/`riot`/`update` (CLI, not a Fuseki
  server) run them all.
- Neither oxigraph nor Jena checks a `VERSION` label (`"9.9"` runs).
- No SPARQL-RL engine is known: the WD of 12 November 2026 names none; Jena 5.6.0's `jena-shacl` has no
  rules package.

## Earlier: check reports an unresolved import (fix/unresolved-import), Q-13, F-20

- **Branch:** `fix/unresolved-import` from `develop` `7b932a6`, worked in an application's
  `.deps/SparqlRules`. SparqlPatterns not implicated (no `spat:` term or shape involved; R-20).
- **Task:** `sparqlrules check` reports an `owl:imports` that does not resolve, and a rule file that is
  not TriG, instead of crashing (F-20). The developer asked for it to be merged into `develop` once its
  tests pass (Q-13).

| # | Step | State |
|---|---|---|
| 1 | Specs: CLI-2.22, CLI-2.23; CLI-2.4, 2.9, 2.10, 2.11, 2.16, VAL-5.5, 5.6 (changed); F-20; Q-13 | done (`fcda7f3`) |
| 2 | `check.py`, `validate.py` (`missing`); `tests/test_check.py`; skills (R-11); changelog | done: pytest 549 passed, 8 skipped; verify.py ALL CHECKS PASSED; 7 of the tests fail on `develop` |
| 3 | Reviewer (R-10) | first review: CHANGES REQUESTED (output order against CLI-2.9; CLI-1.10 and VAL-5's error table still described the crash): fixed in `535f929`; re-review: APPROVE, cosmetic findings fixed |

The sparql-engines skill was read (R-12): nothing engine-specific in an import walk or a report line.

## Earlier: a pattern's identifier (feature/pattern-id-text), Q-10

- **Merged into `develop` (2026-11-28)**, by fast-forward, together with
  `feature/multiple-construct-patterns` and the ontology rename from `feature/sparql12-targets`
  (`SparqlPatternsDefinitions` → `SparqlPatternDefinitions`, cherry-picked from `feature/sparql12-targets` as `ad56e42`), at the
  developer's request. Checked on that state with SparqlPatterns `develop` `2bb8722`: pytest 540
  passed, 8 skipped; the application's `sparqlrules check` all pass. `feature/sparql12-targets` stays unmerged
  (phases 3 to 5 not started); it and `feature/multiple-construct-patterns` both claimed RB-1.21 (and
  EMIT-2.16, RB-6.110 to 6.119); that branch renumbered its own on 2026-11-28 (RB-1.23, EMIT-2.18,
  RB-6.120 to 6.135). The Q-9 defaults are still open (R-19).

- **Branch:** `feature/pattern-id-text`, **stacked on `feature/multiple-construct-patterns`** (at
  `da2c49e`, not merged): the application that asked needs both. Worked in the worktree at
  an application's `.deps/SparqlRules`. SparqlPatterns is not implicated: its shapes have no shape for
  `spat:SparqlPattern` and say nothing of `gist:` terms (checked 2026-11-26). It stays on
  `develop` `ca3754f`.
- **Task:** read a pattern's `gist:idText` in a match pattern (VOC-1.22).

| # | Step | State |
|---|---|---|
| 1 | Specs: VOC-1.22, SHP-4.25, RB-1.22, RB-3.24, RB-6.110 to 6.119, EMIT-1.22; changed tags; Q-10; CONF-2.5 | done |
| 2 | Vocabulary shape, definition; `verify.py`; example and negative | done: verify.py ALL CHECKS PASSED |
| 3 | Compiler: `_load_pattern_ids`, `_resolve_pattern_ids`, VALUES | done: every example and conformance rule compiles to the same text as at `da2c49e`, in all three dialects (compile, select, construct, listing) |
| 4 | Conformance feature `patternId` and cases; pytest | done: 17 cases (7 result, 10 refusal); conformance 137 PASS on oxigraph, rdflib, and Fuseki 5.6.0 (mem) generic and jena; pytest 540 passed, 8 skipped; with Fuseki (mem) 849 passed |
| 5 | Skills (R-11); changelog; reviewer (R-10) | skills and changelog done; sparql-engines skill read (R-12), nothing engine-specific learned (a one-value VALUES join measured the same on all three engines, as the standard says). Reviewer not run: not proposed for merge. Open for the developer (R-19): the five defaults in Q-10 |

## Earlier: several construct patterns (feature/multiple-construct-patterns), Q-9

- **Branch:** `feature/multiple-construct-patterns` from `develop` `ade8489`, worked in the worktree at
  an application's `.deps/SparqlRules`. SparqlPatterns: not implicated (no `spat:` term or shape counts construct
  patterns; checked 2026-11-26), on `develop` `ca3754f`.
- **Task:** let a rule have several `srul:hasConstructPattern`, one R written into several graphs (VOC-1.21).

| # | Step | State |
|---|---|---|
| 1 | Specs: VOC-1.21, EMIT-2.16, EMIT-2.17, RB-1.21; changed tags; Q-9; CONF-2.5 | done |
| 2 | Vocabulary shape, definition; `verify.py`; example and negative | done: verify.py ALL CHECKS PASSED |
| 3 | Compiler and runner: `construct_patterns`, groups, generic INSERT, Construct outputs, history | done: pytest 458 passed, 8 skipped (no Fuseki); every example and conformance rule compiles to the same text as on develop, in all three dialects (compile, select, construct, listing) |
| 4 | Conformance feature `multiConstruct` and cases; pytest | done: 11 cases (7 result, 4 refusal); conformance 120 PASS on oxigraph, rdflib, and Fuseki 5.6.0 (mem) generic and jena; pytest 494 passed, 8 skipped; with Fuseki (mem) 755 passed before the new test file |
| 5 | Skills (R-11), sparql-engines skill (R-12); changelog; reviewer (R-10) | skills and changelog done; reviewer not run: a prototype, not proposed for merge. Open for the developer (R-19): the four defaults in Q-9 |

Verified facts (2026-11-26):
- The EMIT-2.17 form (per-group unpivot columns, `?__unbound` in the last `IF`, `!BOUND(..) || NOT EXISTS`) gives
  the expected dataset on pyoxigraph 0.5.12 and rdflib 7.6.0: a default-graph group and a named one, a
  triple already there skipped.
- No application (three checked) reads `Rule.construct`.

## Earlier: B-4, revert and rollback (feature/revert, stacked on feature/history), Q-6

- **Branch:** `feature/history`, **stacked on `feature/agent-dev-rules`** (as of 2026-10-30, not yet merged into
  `develop`), at the developer's choice (Q-3): the specs and rules this work follows exist only there. It merges
  after that branch. Worked in a worktree at an application's `.deps/SparqlRules`. SparqlPatterns: untouched (no `spat:`
  term changes), on its `develop` of 2026-10-27.
- **Task:** an opt-in history of every change a run makes (request Q-3, 2026-11-05): RUN-4, VOC-6.


| # | Step | State |
|---|---|---|
| 1 | Specs: RUN-4.18 renamed, RUN-4.19 to 4.22, E7 to E10, VOC-6.8 to 6.10, SHP-4.24, Q-6 | done |
| 2 | Vocabulary and shape; `verify.py`; example and negative | done |
| 3 | `History.revert`, `rollback`; readers count reversions; tests | done: pytest 686 passed with Fuseki (mem); conformance 109 PASS on oxigraph, rdflib, fuseki; verify.py ALL PASS |
| 4 | Skills (R-11); reviewer (R-10) | review 1: CHANGES REQUESTED (a reversion inconsistent with the change graphs' domain) → `srul:HistoryRecord`, verify check, HermiT consistent on the example; re-review: APPROVE (692 passed with Fuseki; verify ALL PASS; conformance 109 PASS; fuzzing against an independent model, no violations). Stopped at a reviewed branch, not merged (R-8). Open for the developer: the name `srul:HistoryRecord` (R-19) |

## Steps (feature/history)

| # | Step | State |
|---|---|---|
| 1 | Specs: RUN-4, VOC-6, BE-1.16/1.17, CONF-2.13, changed tags, Q-3, index, coverage | done |
| 2 | Vocabulary terms and shape; `verify.py`; example and negative | done |
| 3 | `delta`/`write` split in the backends (no change in behaviour) | done: pytest 349 passed, 8 skipped; with Fuseki 5.6.0 (mem) 557 passed |
| 4 | `history.py` and the runner hooks; conformance feature `history`; first cases | done |
| 5 | Construct, archive, refusals; the remaining cases | done: 106 cases PASS on oxigraph, rdflib and Fuseki 5.6.0 (mem); pytest 373 passed, 8 skipped |
| 6 | Reading and undo; `tests/test_history.py`; the Fuseki test | done: pytest 414 passed, 8 skipped; with Fuseki (mem) 654 passed; conformance 106 PASS on oxigraph, rdflib, fuseki generic and jena; verify.py ALL CHECKS PASSED |
| 7 | Skills (R-11), the sparql-engines skill (R-12); reviewer (R-10) | review 1: CHANGES REQUESTED (B1 forEach scope not checked; B2 Fuseki non-canonical literals, F-30) → fixed with 9 of 10 non-blocking; re-review: APPROVE (674 passed with Fuseki, verify ALL PASS, conformance 109 PASS on oxigraph, rdflib, fuseki generic and jena). Stopped at a reviewed branch: not merged (R-8). Open for the developer (R-19): the VOC-6 term names; whether a graph variable restricted by `spat:oneOf` may be recorded (today refused, so the `forEach/graphs` pattern cannot be) |

Baseline on this branch, 2026-11-05: pytest 343 passed, 8 skipped.

Verified facts (2026-11-05):
- rdflib 7.6.0 rewrites an `xsd:dateTime` into `+00:00` form whenever it builds or parses a Literal; a term
  written in `Z` form is then not equal to itself read back (rdflib backend; Fuseki 5.6.0 mem `DELETE DATA`).
  The history writes rdflib's form (RUN-4.9). Recorded in the sparql-engines skill.

Backlog (Q-4, Q-5, 2026-11-05): `specs/BACKLOG.md`, B-1 to B-4, not started. Decided (Q-5): B-1's RML
approach, B-2's four decisions, B-4 option 2 (revert by a new record, undo kept as a rollback). B-2 would be
`feature/rule-set-validity` and B-4 `feature/revert`, each stacked on this branch.

## Earlier task: adopt the development rules (feature/agent-dev-rules)

### Steps

| # | Step | State |
|---|---|---|
| 1 | Rule file, request log, progress file | done |
| 2 | `CHANGELOG.md` with `[Unreleased]` and the bump line | done |
| 3 | Hooks (changelog guard, uncommitted-work stop) and `.claude/settings.json` permissions | done |
| 4 | Reviewer agent `.claude/agents/reviewer.md` | done |
| 5 | Usage skills moved into `skills/`, symlinked from `~/.claude/skills/`; new `sparqlrules-usage` | done; `sparqlrules-usage` to re-check against the CLI specs |
| 6 | Knowledge skill `.claude/skills/sparql-engines/` with offline docs | done |
| 7 | CI: `.github/workflows/ci.yml` and `release.yml` | done (not run on GitHub yet) |
| 8 | Retrofit specs: vocabulary, compiler (rulebase, SPARQL generation), runtime, CLI, testing (six parallel agents) | done: 32 files, ~560 requirements |
| 9 | `specs/README.md` index and `specs/FINDINGS.md` ranked | done: 6 high, 22 medium; top 4 high and F-6, F-13 reproduced by the lead |
| 10 | Shared reference-comparison helper with a report (R-3) | done: CONF-3.13 to 3.15 |
| 11 | `CLAUDE.md` summary of the rules | done |
| 12 | Review by the reviewer agent; fix blocking findings | done: CHANGES REQUESTED (3 doc fixes) → fixed → APPROVE; its non-blocking guard findings fixed too |
| 13 | Report to the developer | done |

### Verified facts

- Retrofit baseline (`develop`, 2026-10-28), measured 2026-10-29: `pytest` 294 passed, 8 skipped (Fuseki cases, no
  `$SPARQLRULES_FUSEKI_TEST`), 1511 warnings; `validation/verify.py` ALL CHECKS PASSED.
- `pyproject.toml` version is `0.1.0`; no tags, no CHANGELOG, no CI existed before this branch.
- `feature/compile-file` (unpublished; adds `sparqlrules compile --file`) is not merged into `develop`, so its
  feature is not in the retrofit specs of this branch.
- Local git is 2.15.0 (no `git init -b`, no `git branch --show-current`); hook tests avoid both.

- After the report change, 2026-10-29: pytest 327 passed, 8 skipped; 190 comparisons recorded, all PASS.

- End state, 2026-10-29: pytest 343 passed, 8 skipped; `verify.py` ALL CHECKS PASSED; 190 reference
  comparisons recorded, all PASS.

### Next steps (not started; each needs the developer)

1. Triage `specs/FINDINGS.md`. For each confirmed bug: a strict xfail test of the correct behaviour (R-3),
   then the fix on its own branch.
2. Make existing tests and conformance cases cite their requirement IDs (R-3); retrofit specs list them.
3. Merge this branch into `develop` when the developer asks (R-8); until then the `~/.claude/skills`
   symlinks dangle whenever another branch is checked out here.

### Open items for the developer

- ~~Add the repository secret `SPARQLPATTERNS_TOKEN`~~: not needed. Both repos are public since 2026-11-28
  (Q-12), and CI checks SparqlPatterns out without a token (branch `fix/ci-no-token`).
- `gh` 2.103.3 installed at `/usr/local/bin/gh` on 2026-10-30 (checksum verified against the release's
  `gh_2.103.3_checksums.txt`). ~~Fine-grained token without pull request, issue, Actions or status
  reads~~: resolved. Checked 2026-11-30: logged in as turingtest37 with an OAuth token (scopes `repo`,
  `read:org`, `gist`, `admin:public_key`); it reads pull requests, issues and Actions runs of
  turingtest37/SparqlRules and SparqlPatterns.

- Adopting these rules in SparqlPatterns (deferred by the developer, 2026-10-29).
