# Developer requests, verbatim

The developer's requests, word for word, with the rules and specs that implement them. Newest last.

## Q-1. 2026-10-25, branches and SparqlPatterns

> Create new branches for this work, and don't forget to validate that the SparqlPatterns project may be
> implicated

(Recorded from an earlier session's notes.)

## Q-2. 2026-10-29, adopt the development rules

> Read the document AGENT_DEVELOPMENT_RULES.md and follow those rules for this project.

Answers to the agent's questions the same day:

| Question | Answer |
|---|---|
| How far to take the R-1 retrofit now | "Full retrofit now": tooling, then specs of current behaviour for every area and a ranked findings file. |
| Adopt the rules in SparqlPatterns too | "SparqlRules only for now". |
| CI to add (locally, nothing pushed) | "Tests + release workflow": pytest and verify.py on pull requests; tag and release from the changelog on `develop`. |
| Where the usage skills live | "In repo, symlinked": move `sparqlrules-add-rule` and `sparqlrules-update-deps` into `skills/`, symlink them from `~/.claude/skills/`. |

## Q-3. 2026-11-05, a history of every change

The developer, planning to move an application (a temporal knowledge graph whose transaction time
is a record of every rule application) onto SparqlRules, was told that SparqlRules records no
history, and asked where it should come from. Their answers, the same day:

| Question | Answer |
|---|---|
| Where the history should come from | "Add it to SparqlRules": an opt-in history recorder in the Runner, on a feature branch and specs first, writing each application's exact added and removed quads and an ordered record in gist. |
| Where the feature branch starts | "Stack on agent-dev-rules": `feature/history` from `feature/agent-dev-rules`, noted in `PROGRESS.md`; it merges after that branch. |
| What undoing a record does | "Erase, latest first": only the most recent records can be undone; each is checked against the store, reversed exactly, and its record and graphs dropped. |

The term names (VOC-6) are the agent's proposal, for the developer to confirm at review (R-19).

## Q-4. 2026-11-05, the backlog from the application's move

After the agent listed what the application had lost in moving onto SparqlRules (tabular ingest,
validity dates on a rule set, a preview of a rule's removals, and taking back an older change):

> Put the tabular ingest with SourceMaps onto the SparqlRules project backlog. I want support for
> modeling the SourceMaps to structured data so that either AI agents can use it or compilers can read
> it to build deterministic mapping scripts or other output. Make a plan to fix point 3. on validity
> dates. Put 4 on the backlog. Put 1 on the backlog. I'm still not sure what option is best for the
> recall scope. After that we'll discuss the speed issue.

"Point 3" is validity dates on a rule set, "4" a preview of what a rule would remove, "1" the scope of
undo ("recall"). Recorded as B-1 to B-4 in `specs/BACKLOG.md`.

## Q-5. 2026-11-05, decisions on the backlog

After the agent's analysis of how RML would fit B-1 and of B-4's options for the application:

> Go with your recommendations

That decided: B-1 reuses RML (sources in RML-IO's terms, `gistp:SourceMap` binding fields to pattern
variables, `gistp:` terms only for what RML leaves to engines, RML among the generated outputs and run
by an existing engine); B-2's four decisions as recommended (any gist start/end date property, at most
one of each; half-open `[start, end)`; an opt-in refusal at run time for a set not in force at
`valid_at`; no relation between versions yet); B-4 option 2 (revert by a new record), keeping undo as a
rollback, with option 3's limit stated.

## Q-6. 2026-11-05, build B-4 first, and call undo "rollback"

> Do B-4 first. I prefer the term "rollback". When those are done we'll tackle Fuseki.

B-4 is built as RUN-4.19 to RUN-4.22, VOC-6.8 to 6.10 and SHP-4.24, on `feature/revert`, stacked on
`feature/history`; `History.undo` becomes `History.rollback` (RUN-4.18). "Fuseki" is the cost of
recording on Fuseki, where every rule then runs as a SELECT (RUN-4.11), to be discussed next.

## Q-7. 2026-11-13, compile to SPARQL 1.2 and to SPARQL-RL

> I learned this week of the existence of a new W3C specification for Sparql-RL, a Sparql 1.2 variant
> with support for a rules language. Create a plan to support compiling Sparql Rules into Sparql-RL as
> well as into regular Sparql 1.2. Would any new features be required in the ontology to support these
> new Sparql versions?

The agent found the specification (SPARQL 1.2 RL, W3C Working Draft 12 November 2026, Data Shapes
Working Group, formerly "SHACL 1.2 Rules") and answered that no new vocabulary term is required: the
target is a deployment choice, not part of a rule's meaning. It also named some optional terms the
developer may decide on later. The developer's answers to its questions, the same day:

| Question | Answer |
|---|---|
| A rule set that uses what SPARQL-RL cannot express (named graphs, deletion, VALUES generators) | "Refuse whole set (Recommended)": the compiler names every rule and feature in the way and writes nothing. |
| How an application chooses the new targets | "New `target` setting (Recommended)": `target = sparql11 \| sparql12 \| srl` in `sparqlrules.toml` and `--target` on the command line, separate from `dialect`. |
| How SPARQL-RL output is tested, with no engine to run it | "Compile-only for now": the output is checked as text; nothing runs it until an engine appears. |
| What the SPARQL 1.2 target covers first | "Also triple terms": patterns may hold RDF 1.2 triple terms, which touches SparqlPatterns (R-20). |

Then:

> Start with Phase 0 and make sure to follow the written project change guidelines.

Phase 0 is the reference material (R-12) and the requirements (R-1, R-2): TGT-1, TT-1, SRL-1 and their
amendments, on `feature/sparql12-targets`.

On 2026-11-14, after the agent reported Phase 0 with the defaults its specs took:

> Accept the defaults and start Phase 1

That decided: SRL-1.16 (an iteration limit is compiled with a comment, not refused); TGT-1.6 (`VERSION
"1.2-basic"` without a triple term, `"1.2"` with one); TGT-1.2 (`srl` takes only the `generic` dialect);
and no `srul:Function` members for the SPARQL 1.2 built-ins for now. TT-1.9 stays open until the Phase 3
spike. Phase 1 is the target setting (TGT-1.1 to 1.5, APP-3.18, CLI-1.25, CLI-1.26, CONF-3.16).

## Q-8. 2026-11-14, publish under turingtest37, with namespaces of their own

> I want to publish SparqlPatterns and SparqlRules under my personal github account, turingtest3y.
> SparqlPatterns used to be called https://github.com/turingtest37/gistPatterns. Change the name to
> SparqlPatterns. Create a new Github project, if necessary, for SparqlRules. I also want to register the new
> namespaces "sparqlpatterns" and "sparqlrules" at https://w3id.org. I want to change @prefix gistp:
> <https://w3id.org/semanticarts/ns/patterns/gist/> . to @prefix sp: <https://w3id.org/sparqlpatterns/ns/patterns/>.
> Change the project to use sp: as prefix. Add a software license and make it the same as the one that applies to
> gist . Make a plan and ask me questions about scope, etc. Be critical. I want to leave
> github.com/semanticarts/SparqlPatterns and SparqlRules as they are. I just will point my local copy over to the
> public turingtest37 fork. Tell me if that works.

Answers to the agent's questions the same day:

| Question | Answer |
|---|---|
| Prefix and IRI (`sp:` clashes with SPIN) | `spat:` <https://w3id.org/sparqlpatterns/ns/> |
| How much to rename | Everything: `gistr:` too, the ontology IRIs, the file names and the Python names |
| Rule vocabulary prefix | `srul:` <https://w3id.org/sparqlrules/ns/> |
| License | CC BY 4.0 for SparqlPatterns and for SparqlRules' vocabulary and docs; Apache-2.0 for SparqlRules' code |
| Copyright | SparqlPatterns: Doug Beeson and Semantic Arts, Inc.; SparqlRules: Doug Beeson |
| The old gistPatterns repository | Archive it and create a new SparqlPatterns |
| What else moves | Rebase the feature branches, migrate the three apps, update skills and memory; publish `develop` only |
| Client names in SparqlPatterns' docs | Make them generic |

The account is turingtest37 (turingtest3y does not exist). The rename breaks rule files, so it is an A (R-6, R-7,
agreed here). Numbered Q-8 because `feature/sparql12-targets` already holds a Q-7 (2026-11-13).

Then, 2026-11-19:

> 1. Yes, publish only the clean history but keep the reposiotory private for now. Customer names must be kept
> out of the published repository. 2. [Where two applications' repositories live, and moving one of them to the
> new SparqlRules.] 3. Yes, install the fonts. 4. [Which applications to migrate now.] 5. No permission yet.
> Kepp everything private for now.

(Square brackets: application names left out, as the request itself asks.)

So the skills, specs and examples name no application or customer; the published
repositories start from a single commit of the cleaned tree; both stay private.

## Q-9. 2026-11-26, several construct patterns

> Is there a good reason why the Sparqlrules system cannot support multiple R-side graphs?

The agent's answer: nothing in SPARQL or in the compiler needs one R. One update can write several
graphs, L already spans graphs, and a rewrite already deletes from several. The only reason given
anywhere was the shape's comment, that with several construct patterns "which R would be a guess".
Then:

> yes, prototype it on a SparqlRules feature branch

That is, the design the agent proposed: lift the refusal and the shape, let a rule hold a list of
construct patterns, and fix the places that assume one graph. Choices the agent made as defaults,
for the developer to confirm (R-19):

1. Several `srul:hasConstructPattern` values are one R, their union: every solution of L
   instantiates every one of them (as several match patterns are one L, their conjunction). That
   removes the guess the shape's comment names.
2. The term is reused, not replaced by a new one: a rule base with two construct patterns was
   refused before, so no rule base that loads today changes meaning (R-7). A B bump.
3. `Rule.construct` keeps working for a rule with one construct pattern; the list is
   `Rule.construct_patterns`.
4. In the generic dialect, an R in several graphs compiles to one INSERT whose unpivot gives each
   graph its own columns (EMIT-2.17), so L is evaluated once and the update stays one operation.

## Q-10. 2026-11-26, a pattern's identifier

> Add support in the compiler for the gist::idText predicate applied between a SparqlPattern and
> some string value representing the identifier.

The application's rules give each pattern a `gist:idText`, and one
match pattern holds `<itself> gist:idText "?pattern_id"^^spat:var`, so that a minted IRI can
carry the pattern's identifier in a slot. These are the defaults the agent chose, for the
developer to confirm (R-19):

1. The identifier is `gist:idText` on the pattern node, in the default graph: at most one per
   pattern, and a plain string.
2. A match pattern reads it with `<P> gist:idText O`, where P is any pattern of the rule base,
   its own or another's. The triple is answered from the rule base when the rule is compiled
   (`VALUES ?x { "id" }`), not matched in the data.
3. The triple is refused in a negative condition or the `srul:forEach` pattern. In a construct
   pattern it is an ordinary write.
4. A pattern IRI read this way without an identifier is refused, where until now the triple was
   matched in the data and almost certainly found nothing. Any rule base with such a match
   changes from "matches nothing" to "refused".
5. A B bump (a new capability). Until now `gist:idText` on a pattern was refused (RB-6.19), so no
   rule base that loads today carries one.

## Q-11. 2026-11-28, SparqlRuleDefinitions

> Before we continue, I would like to rename SparqlRulesDefinitions to SparqlRuleDefinitions, just as I did
> with SparqlPatterns. Make that change on develop and going forward.

As with SparqlPatterns (`SparqlPatternsDefinitions` → `SparqlPatternDefinitions`): the definitions
ontology's IRI, version IRI, default prefix and `@base`, and its file, `ontologies/SparqlRuleDefinitions.ttl`.
The shapes (`SparqlRulesShapes`) and the label "SparqlRules Definitions" keep their names, as SparqlPatterns'
did. `tools/migrate_namespaces.py` maps the old `semanticarts` IRI to the new one; it does not rewrite the
interim `…/sparqlrules/ontology/SparqlRulesDefinitions` IRI, which an application changes by hand.

## Q-12. 2026-11-28, publish both repositories

> I have changed my mind again. I want to publish both SparqlPatterns and SparqlRules on my github
> turingtest37 and make them both public.

This replaces Q-8's "keep everything private for now". Answers to the agent's questions the same day:

| Question | Answer |
|---|---|
| Application names in SparqlRules' history (two applications, in `specs/PROGRESS.md` and this file) | "Rewrite history": every commit of `develop` (and of the local feature branches on it) says "the application" instead; all hashes change, so applications re-pin |
| The commits' author address | "Keep my email" |
| Which branches go public | "develop only" |
| The two arXiv papers in SparqlPatterns' `documentation/reference/` | "Replace with links": removed from every commit there, linked from `documentation/Notes.md` |

## Q-13. 2026-11-28, an unresolved import

> Definitely fix the owl:import crash. The sparqrules check should flag that.

The crash is F-20: `sparqlrules check` stopped with a `FileNotFoundError` traceback when a rule
file imported an ontology the vocabularies do not have (here, an application still importing
`SparqlRulesDefinitionsX.x.x` after Q-11). The other half of F-20, an unparsable rule file, is the
same failure and is fixed with it. Answer to the agent's question the same day:

| Question | Answer |
|---|---|
| Once its tests pass, fast-forward `develop` to `fix/unresolved-import` and re-pin the application? | "Yes, merge into develop" |

## Q-14. 2026-11-28, F-32

> Fix F-32 and merge the findings branch

F-32 (recorded at the developer's request earlier that day, "Don't fix the bug yet. Just report it in
detail on FINDINGS.md"): the compiled listing wrote a multi-graph Construct rule's "holds Construct
output only" lines in hash order. The fix lists a rule's own graphs in IRI order (EMIT-2.11 item 3).

## Q-15. 2026-11-29, Phase 3: how files with triple terms are read

> Rebase sparql12-targets onto develop and start Phase 3

The Phase 3 spike (TT-1.9) found that no rdflib release reads RDF 1.2. The developer's answers the same
day:

| Question | Answer |
|---|---|
| How should SparqlRules read rule files and data that contain triple terms? | "Own loader, everywhere (Recommended)" |
| Agree to the widened wording of `spat:SparqlPattern`'s scopeNote and `spat:LiteralVariable`'s definition (TT-1, section SparqlPatterns)? | "Agree as worded (Recommended)" |
| A full comparison then found that pyoxigraph reads an explicit `"x"^^xsd:string` as `"x"` and lowercases language tags, where rdflib keeps both. Which loader? | "rdflib first, pyoxigraph fallback (Recommended)" |

The third answer narrows the first: rdflib's parser stays for every file it reads, and pyoxigraph reads
only the files it cannot (TT-1.9, TT-1.12).

## Q-16. 2026-11-29, F-33, triple-term examples and documentation

> F-33: Announce VERSION 1.2. Create three examples using triple terms and ensure thsi capability is
> well-documented before we continue.

F-33: under `sparql11`, a `srul:forEach` item whose value is a triple term was written into text with no
`VERSION` line. Such a text now announces `VERSION "1.2"` (TGT-1.6). The examples are
`examples/triple-terms/`; the documentation is `documentation/triple-terms.md`, with the README, the
examples' index and the usage skills pointing to it.

## Q-18. 2026-11-30, Phase 4: the SPARQL-RL target

> Go for Phase 4

Phase 4 of Q-7: the `srl` target (SRL-1, TGT-1.10 to 1.12, CONF-2.14, CONF-3.18), compile-only. Two
points SRL-1 did not cover, because the features came after it was written, are proposed by the agent
for the developer to confirm (R-19): a pattern's identifier is a `SET` (SRL-1.6), and the order check
covers only the steps no other reason refuses (SRL-1.10). Q-17 is the number of a request recorded on
`feature/studio-api`, not on this branch.

## Q-19. 2026-11-30, the Phase 4 defaults, and Phase 5

> Ok for the defaults. Go for Phase 5.

Accepted: SRL-1.6 (a pattern's identifier is a `SET`) and SRL-1.10 (the order check covers the steps no
other reason refuses). Phase 5 of Q-7: the skills and documentation (R-11), the sparql-engines skill (R-12),
and the reviewer (R-10) over the whole branch.

## Q-20. 2026-11-30, the review's recommendations into the work plan

> Make sure these recommendations become part of the work plan for SparqlRules.

"These recommendations" are the nine of a review the developer commissioned on 2026-11-29, comparing
`srul:` rules with Datalog, SPARQL 1.2 RL, SHACL 1.2 Inference Rules, SPIN and SWRL against the W3C drafts
of November 2026. They became backlog items B-5 to B-12. The second, build the `srl` target, was done
that night as Phase 4 of Q-7 (Q-18), so B-5 keeps what remains of it. Q-15 to Q-19 are numbers of
requests recorded on `feature/sparql12-targets` and `feature/studio-api`, not on this branch.

Then, 2026-11-30:

> Merge the work plan into develop but continue the Sparql 1.2 work on the feature branch
> feature/sparql12-targets.

The work plan was first committed as Q-19, a number `feature/sparql12-targets` had already given to the
developer's Phase 5 request; it was renumbered Q-20 before the merge, and `develop` fast-forwarded to it.

## Q-21. 2026-11-30, a handoff for the command line

> Document this so that I can continue the session on the CLI with another Claude.

Asked in the claude.ai session that wrote the review and the work plan (Q-20, recorded on `develop`). The
answer is the "Handoff, 2026-11-30" section of `specs/PROGRESS.md`.

## Q-22. 2026-11-30, continuing the SPARQL 1.2 work on the command line

> Pick up the development work for Sparql 1.2 support

Following the handoff (Q-21), step 1 of B-5: the agent compared the SPARQL 1.2 RL Working Drafts of 12 and
26 November 2026 (`DATA` renamed `GROUND`; a new §4.2.3 on blank nodes in a rule body, a feature at risk,
issue 1445; well-formedness renumbered §4.2.4) and asked. The developer's answers:

> Follow every WD (Recommended)

> Yes, restore them (Recommended)

The first settles one of the questions the handoff left open (R-19): `srl` follows each Working Draft, not
only Candidate Recommendations. The second let the agent restore `specs/PROGRESS.md` and
`specs/rules/requests.md` in the checkout to the handoff commit, which git plumbing had left out of the
index and working copy.

## Q-23. 2026-11-30, run Eyeleng on the cases

> Yes, run Eyeleng on the 25 cases

Step 2 of the handoff: the spike on an independent SPARQL-RL engine. The cases whose `[srl]` table
compiles are 39 (14 with `expected.srl`, 25 `compiles = true`); all 39 were run. Results in SRL-1.14 and the
sparql-engines skill. Which engine, and whether as backend or test reference, is still open (R-19).

## Q-24. 2026-11-30, Eyeleng later; what is open

> Don't put Eyeleng in the test suite just yet, but make a note of it for later. Don't report to Eyeleng
> yet, either. What remains open or on the to-do list?

Eyeleng stays outside the conformance suite, noted for later in `specs/PROGRESS.md` (and in B-5 of
`specs/BACKLOG.md` once this branch is rebased onto `develop`). Its two arithmetic deviations (floating-point
`xsd:decimal`; whole results typed `xsd:integer`) are not reported upstream.

## Q-25. 2026-11-30, the rebase, and gh

> Yes, go ahead with the rebase. Before you do that what do I need to do with gh to enable permissions

Nothing: `gh` is logged in with an OAuth token whose `repo` scope reads pull requests, issues and Actions
runs of both repositories (checked); the fine-grained token in `specs/PROGRESS.md` is gone. The branch was
rebased onto `develop` `0a1b024`.

## Q-26. 2026-11-30, merge, the cosmetic items, and the review's shortcomings

> Go ahead and merge the feature branch. Put the two cosmetic items on the backlog with lower priority.
> Then we'll tackle the major shortcomings that emerged from the review. Do you need to make a plan for
> those?

The merge of `feature/sparql12-targets` into `develop`, in SparqlRules and SparqlPatterns, local only
(R-9: no push asked). The two cosmetic items are B-13. "The major shortcomings" are B-6, the High
findings, which the review put before any outreach.

## Q-27. 2026-11-30, B-6 on the agent's recommendations; the Fuseki test command

> Go with your recommendations. I ran this from CLAUDE.md and got a lot of errors:
> SPARQLRULES_FUSEKI_TEST=http://127.0.0.1:3331/ds .venv/bin/python -m pytest

The recommendations are those of the B-6 plan (`specs/PROGRESS.md`): one branch, `fix/high-findings`;
F-5 compares numbers by datatype and value (D1); F-4 refuses `--script` on a forEach set without
`--item`, exit 2 (D2); F-1 may change the derived order, and a declared order a real dependency
contradicts is then refused (D3); F-16 lets a `srul:ToFixpoint` set hold a later rule feeding an earlier
one (D4). The errors: no server was listening on port 3331; CLAUDE.md gave the test command without
saying a scratch server must run, and the Fuseki usage section started one on port 3030. With an in-memory
Fuseki 5.6.0 on 3331, `develop` gave 1538 passed.

## Q-28. 2026-11-30, merge B-6; the cycle refusal

> Do the merge and accept, for now, the cycle refusal. What's left after those?

`fix/high-findings` (B-6, reviewed: APPROVE) fast-forwarded into `develop`, locally (R-9: no push asked).
Accepted "for now": a rule base with no rule set whose rules feed each other through classes is refused as
cyclic (RB-6.95, RB-5.5) since F-1; its rules need a `srul:ToFixpoint` set. The alternative offered, a
warning while running as before, may be revisited.

## Q-29. 2026-11-30, B-7 and B-11

> Start with B-7 and B-11. You can shut down Fuseki for now

On `docs/datalog-and-closed-world` in both repositories (R-20). The wording of the page, the README and
the scope notes is the developer's (R-19), to read before the merge. Fuseki was stopped, so its column of
the numeric model holds only what was measured before.

## Q-31. 2026-12-08, say where a minted variable's slots come from

> I want better rule debugging output from the SparqlRules compiler. I am encountering an error with my
> vaccine_drug_list rules. I have right-side minted variables that need to bind with something on the left
> side, but sometimes it's hard to know where to find the match data. The compiler currently prints the
> variable names, but these are often shared across many patterns and rules. What can you propose?

The agent proposed four steps: (1) the refusal RB-6.70 explains itself (the rule's IRI, the match patterns
that read the minted variable, its template, each slot and what binds it, the rules that mint the variable
and where they find the missing slot, a hint); (2) a `sparqlrules explain` command; (3) structured errors;
(4) per-pattern row counts at run time. The developer chose the first:

> start on 1 in a SparqlRules feature branch

The agent's defaults (R-19, conventional): the refusal's first line stays word for word, so every
`expect_error`, negative and `pytest.raises(match=)` that quotes it still matches; the detail follows on
indented lines (RB-2.26). No source line numbers: the rule base is a parsed dataset and keeps none.

## Q-32. 2026-12-08, merge the minted-slot diagnostics

> merge feature/minted-slot-diagnostics into develop

`feature/minted-slot-diagnostics` (Q-31; reviewed: APPROVE on the second round) fast-forwarded into
`develop`, locally (R-9: no push asked). The reviewer's four non-blocking points stay open (`specs/PROGRESS.md`).

## Q-33. 2026-12-09, merge both branches back into develop

> There are two branches that I want merged to get back on develop. I started to resolve some merge conflicts
> but stopped. You'll need to pick up that work.

The two branches: `deps/jena-6.3` (which holds `docs/datalog-and-closed-world`, B-7 and B-11, Q-29, reviewed:
APPROVE; and the move of the Fuseki tests to 6.3.0) and `develop` (which holds `feature/minted-slot-diagnostics`).
Both had used Q-29 and F-36, each for its own work. The merge keeps the earlier numbers for B-7 and B-11 and
renumbers the minted-slot work: its request Q-29 is now Q-31, its merge Q-30 is Q-32, its finding F-36 (rdflib's
prefix bindings in `output_prefixes`) is F-38. Commit messages before the merge keep the old numbers.

Asked, the developer chose to untrack and ignore `run/` (Fuseki's own files, committed in `de52b40`), and to
move `develop` in place where it is checked out, prx's `.deps/SparqlRules`, which changes that app's working copy.

## Traceability

| Request | Rules | Specs and files |
|---|---|---|
| Q-1 | R-20 | `specs/rules/dev-rules.md` |
| Q-2 | R-1 … R-19 | `specs/rules/dev-rules.md`, `specs/README.md`, `specs/PROGRESS.md`, `specs/FINDINGS.md`, every spec under `specs/`, `CHANGELOG.md`, `.claude/settings.json`, `.claude/hooks/`, `.claude/agents/reviewer.md`, `.claude/skills/sparql-engines/`, `skills/`, `.github/workflows/`, `CLAUDE.md` |
| Q-3 | R-1, R-2, R-7 | `specs/runtime/history.md` (RUN-4), `specs/vocabulary/history-terms.md` (VOC-6), BE-1.16, BE-1.17, CONF-2.13, F-30, and the `[changed vNEXT]` tags on RUN-1.1, RUN-1.18, RUN-2.1, RUN-2.2, RUN-2.7, RUN-3.1, RUN-3.6, BE-1.1, BE-1.3, BE-3.5, BE-3.11, BE-3-E3, CONF-2.3, CONF-2.5, CONF-2.10, CONF-2.12, CONF-3.2 |
| Q-4 | R-1, R-19 | `specs/BACKLOG.md` (B-1 to B-4) |
| Q-5 | R-19 | `specs/BACKLOG.md` (B-1 approach, B-2 decisions, B-4 decision) |
| Q-6 | R-1, R-2, R-19 | RUN-4.18 (renamed), RUN-4.19 to 4.22, RUN-4-E7 to E10, VOC-6.3 (changed), VOC-6.8 to 6.12, SHP-4.24; `specs/BACKLOG.md` B-4 |
| Q-7 | R-1, R-2, R-3, R-7, R-12, R-19, R-20 | `specs/compiler/targets.md` (TGT-1), `specs/compiler/triple-terms.md` (TT-1), `specs/compiler/srl-generation.md` (SRL-1); RB-1.23, RB-1.10 (changed), RB-6.30 (changed), RB-6.120 to RB-6.135, EMIT-2.1 and 2.2 (changed), EMIT-2.18, APP-3.10 and 3.11 (changed), APP-3.18, CLI-1.25 to 1.27, BE-1.18, CONF-2.14, CONF-3.7 (changed), CONF-3.16 to 3.18, TEST-1.14, coverage matrix (Targets); `.claude/skills/sparql-engines/` (docs and measured facts); the decisions of 2026-11-14 in SRL-1.16, TGT-1.2, TGT-1.6 |

| Q-7 | R-1, R-2, R-3, R-7, R-12, R-19, R-20 | `specs/compiler/targets.md` (TGT-1), `specs/compiler/triple-terms.md` (TT-1), `specs/compiler/srl-generation.md` (SRL-1); RB-1.23, RB-1.10 (changed), RB-6.30 (changed), RB-6.120 to RB-6.135, EMIT-2.1 and 2.2 (changed), EMIT-2.18, APP-3.10 and 3.11 (changed), APP-3.18, CLI-1.25 to 1.27, BE-1.18, CONF-2.14, CONF-3.7 (changed), CONF-3.16 to 3.18, TEST-1.14, coverage matrix (Targets); `.claude/skills/sparql-engines/` (docs and measured facts) |
| Q-9 | R-1, R-2, R-7, R-19, R-20 | VOC-1.9, VOC-1.13, VOC-1.14 (changed), VOC-1.21; SHP-4.3, SHP-4.4 (changed); RB-1.17, RB-1.18 (changed), RB-1.21; RB-3.15, RB-4.1, RB-4.4, RB-4.5, RB-4.6, RB-4.13, RB-5.1, RB-6.56 (changed); EMIT-1.20, EMIT-1.21, EMIT-2.3 to 2.6, EMIT-2.14 (changed), EMIT-2.16, EMIT-2.17; RUN-2.5, RUN-2.8, RUN-3.1, RUN-3.4, RUN-3.5, RUN-4.13 (changed); CONF-2.5 (changed); VOC-5 (§3, §4 and the negative table) |
| Q-10 | R-1, R-2, R-7, R-19, R-20 | VOC-1.4 (changed), VOC-1.22; SHP-4.8 (changed), SHP-4.25; RB-1.15 (changed), RB-1.22; RB-3.3 (changed), RB-3.24; RB-6.110 to 6.119; EMIT-1.5 (changed), EMIT-1.22; CONF-2.5 (changed); VOC-5 (the example and the negative) |
| Q-8 | R-6, R-7, R-19, R-20 | `tools/migrate_namespaces.py`, `specs/tools/migrate-namespaces.md` (MIG-1), LOC-4.17, `LICENSE`, `LICENSE-CC-BY-4.0`, `NOTICE`, `CLAUDE.md` (Naming), every spec and file naming a namespace |
| Q-11 | R-6, R-7, R-20 | `ontologies/SparqlRuleDefinitions.ttl` (renamed), `ontologies/catalog-v001.xml`, `vocab.py` (`srul_definitions`), `validation/verify.py`, MIG-1.2, VOC-1.1 and VOC-1.6 (the IRIs, the catalog), LOC-4 (the file table), APP-3 (the lock example), `CLAUDE.md`, `README.md`, the implementation maps naming the file (its line numbers are unchanged) |
| Q-13 | R-1, R-2, R-3, R-6 | CLI-2.4, CLI-2.9, CLI-2.10, CLI-2.11, CLI-2.16 (changed), CLI-2.22, CLI-2.23; VAL-5.5, VAL-5.6 (changed); F-20; `tests/test_check.py` |
| Q-12 | R-8, R-9, R-20 | the history of both repositories (rewritten), `documentation/Notes.md` in SparqlPatterns |
| Q-14 | R-1, R-3, R-7, R-8 | EMIT-2.11 (changed, item 3); F-32; `tests/test_multi_construct.py` |
| Q-15 | R-7, R-19, R-20 | TT-1.9 (changed: decided), TT-1.12, TT-1.13; the SparqlPatterns definitions of `spat:SparqlPattern` and `spat:LiteralVariable` |
| Q-16 | R-1, R-3, R-7, R-11 | TGT-1.6 (changed); F-33; `examples/triple-terms/`; `documentation/triple-terms.md`; `tests/test_triple_terms.py`, `tests/test_examples.py` |
| Q-18 | R-1, R-3, R-7, R-19 | SRL-1.6, 1.7, 1.8, 1.9, 1.10 (amended before release); TGT-1.10 to 1.12; CONF-2.14; CONF-3.18; RB-6.122, RB-6.123, RB-6.125 to 6.135; `src/sparqlrules/srl.py`; `tests/test_srl.py` |
| Q-19 | R-10, R-11, R-12, R-19 | SRL-1.6, SRL-1.10 (decided); `documentation/sparql-rl.md`; `skills/`; the review of `feature/sparql12-targets` |
| Q-20 | R-1, R-19, R-20 | `specs/BACKLOG.md` (B-5 to B-12) |
| Q-21 | R-9, R-13 | `specs/PROGRESS.md` (Handoff, 2026-11-30) |
| Q-22 | R-1, R-2, R-12, R-19 | SRL-1.1, SRL-1.3 (changed); TGT-1 (draft date); `.claude/skills/sparql-engines/` (the 26 November draft) |
| Q-23 | R-3, R-12, R-19 | SRL-1.14 (measured); `specs/testing/coverage-matrix.md`; `.claude/skills/sparql-engines/` (Eyeleng, `spikes/eyeleng_conformance.py`) |
| Q-24 | R-9, R-19 | `specs/PROGRESS.md` (Eyeleng for later) |
| Q-25 | R-8, R-13 | `specs/PROGRESS.md` (rebase, gh); `specs/BACKLOG.md` (B-5 progress) |
| Q-26 | R-8, R-10, R-19 | `specs/BACKLOG.md` (B-5 merged, B-13); the merge of `feature/sparql12-targets` |
| Q-27 | R-3, R-7, R-19 | B-6 (F-1 to F-6, F-16, F-29) on `fix/high-findings`; `CLAUDE.md`, `specs/runtime/fuseki-backend.md` (starting the test server) |
| Q-28 | R-8, R-19 | RB-5.5 (the cycle refusal, accepted for now); the merge of `fix/high-findings` |
| Q-29 | R-1, R-11, R-12, R-19, R-20 | SRL-1.17; VOC-1.10, VOC-2.12 (changed); BE-1.19; F-36; `documentation/datalog-fragment.md`, `documentation/numeric-model.md`; README; SparqlPatterns README |
| Q-31 | R-1, R-2, R-3, R-7, R-11, R-19 | RB-2.26, RB-6.70 (changed); `tests/test_compile.py`; `skills/sparqlrules-add-rule` |
| Q-32 | R-8, R-9 | the merge of `feature/minted-slot-diagnostics` |
| Q-33 | R-8, R-9, R-20 | the merge of `develop` into `deps/jena-6.3`; Q-31, Q-32, F-38 renumbered; `develop` moved to it, in both repositories |
