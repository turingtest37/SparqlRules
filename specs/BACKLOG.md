# Backlog

Work the developer has asked for that is not started, with what is known about it. An item
becomes requirements (R-1, R-2), with IDs in the spec it belongs to, when work on it starts.
Decisions marked **(R-19)** are the developer's. Request Q-4 (`rules/requests.md`) put these
here, on 2026-11-05, while an application (a temporal knowledge graph) moved onto
SparqlRules and found what it could not yet do. Request Q-20 added B-5 to B-12 on 2026-11-30, from a review
of the W3C rules drafts of November 2026.

| ID | Item | State | Repositories |
|---|---|---|---|
| B-1 | Source maps as structured data, for agents and for compilers | backlog, **approach decided** | SparqlPatterns (vocabulary), SparqlRules (compiler) |
| B-2 | Validity dates on a rule set | **planned, decisions made**: ready to start | SparqlRules |
| B-3 | Preview what a rule would change, without running it | backlog | SparqlRules |
| B-4 | The scope of taking back a recorded change (rollback, revert) | **in progress** on `feature/revert` (Q-6): RUN-4.18 to 4.22 | SparqlRules |
| B-5 | SPARQL 1.2 RL: re-pin to the latest draft, finish the targets, check the `srl` output on an independent engine | **merged** into `develop` 2026-11-30 (Q-26), in both repositories; left for later: an engine in the suite (Q-24) | SparqlRules, SparqlPatterns |
| B-6 | Fix the High findings before the rules are offered to anyone outside | backlog, **priority** | SparqlRules |
| B-7 | Say where the Datalog fragment ends | backlog | SparqlRules, SparqlPatterns (README) |
| B-8 | Expression functions: align with SHACL 1.2 node expressions; named functions | backlog | SparqlRules |
| B-9 | Take part in the W3C Data Shapes WG's issues 1202 and 1303 | backlog; nothing is posted unless the developer asks (R-9) | none (W3C's GitHub) |
| B-10 | An output in SHACL 1.2 Inference Rules | backlog, a spike first | SparqlRules |
| B-11 | State the closed world and the numeric model in the vocabulary | backlog | SparqlRules, SparqlPatterns |
| B-12 | Harder legacy programs as test cases | backlog | SparqlRules, applications |
| B-13 | Two cosmetic leftovers of the `srl` review | backlog, **low priority** (Q-26) | SparqlRules |

---

## B-1. Source maps as structured data, for agents and for compilers

**The developer's words (2026-11-05):** "Put the tabular ingest with SourceMaps onto the SparqlRules
project backlog. I want support for modeling the SourceMaps to structured data so that either AI
agents can use it or compilers can read it to build deterministic mapping scripts or other output."

**What exists.** SparqlPatterns defines `spat:SourceMap` ("the correspondence between a source data
field and a spat:var") with `spat:mapFrom`, `spat:mapFromString` (a column header, a JSON key, an
XML step, matched literally), `spat:mapTo` (a `spat:LiteralVariable`), `spat:mapFirst`,
`spat:mapEach`, `spat:concat` and `spat:stringBefore`; the classes `spat:TabularDataSource`,
`spat:DocumentDataSource` and `spat:GraphDataSource`, which carry no properties at all; and
normalization `gist:Requirement` individuals (trim, collapse whitespace, separators) used by IRI
minting policies. SparqlRules refuses a pattern scoped to a `spat:TabularDataSource` (RB-6.46),
though VOC-1.19 describes it as a SPARQL Anything source, and reads no source map.

**What is missing before a map can be read by a machine, not only by a person:**

- *The source:* where it is (IRI or path), its media type, and per format what a reader needs:
  delimiter, quoting, header row, encoding, sheet (tabular); root and item path (JSON, XML).
- *Rows:* what one item is, how it is identified (a key column, the line number), and how items in
  several sources join (Drugs@FDA, the application's first real source, is several tab-delimited
  tables keyed by application number).
- *Values:* typed parsing -- a target datatype plus the lexical format of the source (`MM/dd/yyyy`,
  `yyyyMMdd`) -- what counts as empty or null, splitting a multi-valued cell, and the existing
  transforms (`concat`, `stringBefore`, the normalization requirements) as an ordered pipeline.
- *Failure policy:* what a value that does not parse does: refuse the batch, naming source and line
  (what the application needs: a date that fails to parse must never drop its row silently), skip
  and report, or record as invalid. Today nothing says.
- *Provenance per row:* source and line, for error messages and so that a record of the ingest
  (RUN-4) can say where each triple came from.
- *Shapes,* so that a map an agent writes, or a compiler reads, can be validated first.

**Consumers, which the model must serve without favouring one:**

1. *An AI agent* given the map and a file writes the RDF, or the script: the map is its contract,
   scope notes say the intent, shapes check its output.
2. *A compiler* emits a deterministic mapping script from the map. Candidate targets: a SPARQL
   Anything CONSTRUCT (stays SPARQL, matches VOC-1.19's reading); a Python lift (validates values,
   reports by line); an RML or YARRRML document (a community standard, so a map is portable).
3. *Other output:* documentation of the data contract; a SHACL description of the expected source.

**Approach, when it starts:** specs in both repositories (R-20; SparqlPatterns has not adopted the
development rules, so its branch follows its own practice); the model and shapes in SparqlPatterns;
a suite of (source file, map, expected RDF) cases worked out by hand, like the conformance suite;
one reference compiler target in SparqlRules; then the ingest path: the lift writes a staging graph,
and a recorded rule copies it in, so every row arrives with a transaction time.

**Decisions (R-19):** adopt or align with RML instead of extending `spat:` (gist-first, but RML
already models most of the source side); which compiler target first; whether the failure policy
is a vocabulary term or a compiler option; whether the compiler is a `sparqlrules` command
(`sparqlrules lift`) or a package of its own.

**Approach, decided by the developer 2026-11-05 (Q-5): reuse RML, neither run it nor copy it.**
RML (RML-Core, RML-IO, RML-LV, RML-FNML) is a W3C Knowledge Graph Construction Community Group
specification on a proposed Working Group's track to W3C Recommendations in 2027; engines exist
(RMLMapper; Morph-KGC in Python, which loads into an Oxigraph store). So SparqlRules does not
become an RML engine (a large spec, already implemented elsewhere), and SparqlPatterns does not
copy RML's design under `spat:` (a fork of a standard, without its tools, test cases or
portability; and gist has no source-access vocabulary to prefer). Instead, in layers:

1. *Sources are described in RML-IO's own terms*, unchanged: `rml:LogicalSource`, `rml:source`,
   `rml:referenceFormulation`, `rml:iterator`, `rml:null`, and RML-LV for joins. The RML version
   used is pinned by hash, as applications pin gist, since the drafts can still change.
2. *`spat:SourceMap` stays, for what RML does not do:* binding a source field (an RML reference,
   e.g. the column `ApprovalDate`) to a pattern variable (`v:start`). The rule's patterns, IRI
   templates and `spat:requiresDatatype` already state the output's shape, so a pattern and its
   source maps carry everything an RML triples map would, and the triples maps are generated, not
   authored.
3. *`spat:` adds only what RML leaves to each engine:* the source's lexical format as data (a date
   pattern such as `MM/dd/yyyy`, not a function call), the failure policy for a value that does not
   parse (refuse the batch naming source and line, skip and report, or record as invalid; to be
   confirmed against RML-Core's own treatment of ill-typed values before adding a term), and
   provenance per row.
4. *Compiler outputs, all from one model:* an RML document, executed by an existing engine
   (Morph-KGC first: Python, as SparqlRules is); YARRRML, RML's readable form, for people and agents;
   a SPARQL Anything CONSTRUCT, the all-SPARQL path VOC-1.19 describes; and SHACL shapes that check
   what an agent or engine produced. Later, possibly, the reverse: patterns read from an existing
   RML mapping.

The compiler refuses `rml:` terms it does not implement, as it refuses unimplemented `srul:`,
`spat:` and `gist:` terms, so that a map using (say) RML-LV joins is never compiled with them
silently missing. The RML output is tested against the community group's RML test cases, for the
subset it emits, as well as by hand-worked (source, map, expected RDF) cases.

**For the application:** its sprint S4 (a typed-date tabular lift) is the first consumer. It does
not wait for B-1: it hand-writes the RML (or YARRRML) mapping B-1 would generate, runs it with
Morph-KGC into a staging graph, and ingests that with a recorded rule; B-1 later generates the same
mapping from patterns and source maps.

---

## B-2. Validity dates on a rule set (planned)

**The developer's words (2026-11-05):** "Make a plan to fix point 3. on validity dates."

**The gap.** `srul:RuleSet`'s own scope note says a set "can carry a label, a definition, and its
own validity period ... a clinical guideline that is revised is a revised rule SET". The compiler
refuses any property on a rule set but `srul:strategy`, `srul:maxIterations`, `srul:forEach` and
`srul:orderBy` ("is not a property the compiler implements"), so a validity period cannot be
stated. It refuses rather than ignores, rightly, so accepting dates means giving them a meaning.

**Plan.** Branch `feature/rule-set-validity`, stacked on `feature/history` (step 6 uses the log).

1. *Request and specs* (R-2): this item as Q-4's answer; requirements in VOC-3 (the term), SHP-4
   (the shape), RB-1 and RB-4 (loading), RUN-1 (the run-time check), RUN-4 (the log). Commit first.
2. *Vocabulary:* no new term for the dates. A rule set may state one start and one end from gist's
   date properties (decision 1), meaning the interval in which the set's conclusions are in force:
   its valid time, not the time it was written or run. VOC-3 scope note; the RuleSet scope note
   then says what the compiler does with it.
3. *Shape:* at most one start and one end, each `xsd:dateTime`; start before end (a SPARQL
   constraint); a negative case for each in `example_rule_invalid.trig` and `verify.py`.
4. *Compiler:* `RuleBase.valid` gives `(start, end)`, either `None`; `rb.in_force(t)` says whether
   `t` falls in the interval (decision 2); the listing's header says "in force from ... to ...".
   **The compiled SPARQL does not change** (R-7).
5. *Run time:* `Runner.run(valid_at=None)`. Given a time, a rule set not in force at it is refused
   before anything runs ("<set> is not in force on <t>: in force from ... to ..."). `None` checks
   nothing, so existing callers are unaffected (decision 3).
6. *History:* a recorded run whose rule base has a set writes the set's description into the log
   once (`<set> a srul:RuleSet ; skos:prefLabel ... ; <its dates>`), so "which version of the
   guideline concluded this, and was it in force for the date in question" is one query over the
   store: every record already names its set (`gist:isBasedOn`).
7. *Conformance:* dates accepted and listed; a run at a time outside the interval refused; inside
   it run; an open-ended set; start after end refused; two starts refused; the log's description.
   `expected.trig` by hand.
8. *Close:* CHANGELOG (bump B: a capability), the usage skill (R-11), the reviewer (R-10), stop at
   a reviewed branch.

**Decisions (R-19), made by the developer 2026-11-05 (Q-5): each recommendation below is taken.**

1. *Which gist properties.* Recommended: any subproperty of `gist:startDateTime` / `gist:endDateTime`
   that gist core declares, read from gist core rather than listed (so `gist:actualStartDate` works,
   as the application's fixtures write it), at most one of each. Alternative: only
   `gist:actualStartDateTime` / `gist:actualEndDateTime`.
2. *Bounds.* Recommended: half-open, `[start, end)`, so a guideline revised on a day has exactly one
   version in force that day. (The application's authorisation rule uses inclusive bounds; that is
   a different question, about licences, not versions.)
3. *Meaning at run time.* Recommended: the opt-in check above (refuse a set not in force at
   `valid_at`). Alternatives: descriptive only (accepted and logged, never checked), which bends
   "refuse rather than ignore"; or choosing among versions automatically, which needs decision 4.
4. *Versions of one guideline.* Which rule sets are versions of the same thing? Recommended: not
   yet; the application names its rulesets in `sparqlrules.toml` and asks each `in_force(t)`. Later,
   a relation between sets (a gist term if one fits, else `srul:`), and `Manifest.in_force(t)`.

**For the application:** its sprint S7 becomes two versions of an osteoarthritis-treatment guideline
as dated rule sets (1999 to the 2004 withdrawal; from then on), run as of a decision date, with the
records saying which version concluded what, and a leakage test that a guideline revised after the
decision date is never applied to it. Until B-2 lands, the fallback is dates on a `chrx:Guideline`
node beside each set.

---

## B-3. Preview what a rule would change, without running it

**The developer's words (2026-11-05):** "Put 4 on the backlog."

**The gap.** `rb.construct(r)` gives what a rule would add, as a CONSTRUCT; nothing gives what a
rewrite would remove, or the net change against the store as it is. The application's paper
frames this as "review before merge": see the exact facts a rule would add or remove, first.

**Sketch.** With `delta` (BE-1.16) this is small: run the rule's SELECT, instantiate its templates
as RUN-2.6 does, and return `backend.delta(gone, added)` without writing -- the exact
`(removed, inserted)` the application would make now. As `Runner.preview(rule)` (one rule, against
the store as it is) and, harder, a dry run of a whole rule base, where each rule must see the ones
before it: on a copy of the store (cheap in memory, not on a server), or by accumulating the
deltas in memory.

**Decisions (R-19):** one rule, or a whole run; whether a dry run on Fuseki is supported or refused.

---

## B-4. The scope of taking back a recorded change

**The developer's words (2026-11-05):** "Put 1 on the backlog. I'm still not sure what option is best
for the recall scope."

**Today (RUN-4.18).** `History.undo` takes back the latest records only, newest first, checks the
store still matches, and **erases** them: the record and its graphs are dropped. Exact, and right
for a mistake or a test, but it removes transaction time: after it, the history no longer says the
change ever happened.

**Options:**

1. *Latest only, erasing* (today). Simple, exact. No way to take back an older change alone, and an
   audit trail loses what was undone.
2. *Revert any record, by a new one:* `History.revert(n)` writes a new record whose change is the
   inverse of record n's, refusing if any later record touched the same quads (a conflict). The
   history only grows: a reverted change and its reversal are both moments, and "known at" before
   the revert still shows the change. The analogue of `git revert`, and what the application's paper
   means by "revert".
3. *Revert a range or a cascade:* revert n and every later record that depends on it, newest first,
   as one record or several. Needs a dependency notion between records (shared quads, or rule
   dependencies).
4. *Erase any record.* Rejected: it rewrites history under later records, whose changes were made
   against a state that would then never have existed.

**What the choice turns on:** whether a history is an audit trail (append-only: option 2, keeping
option 1 as a rollback for mistakes) or working state (option 1 suffices); how conflicts are
reported; and whether a revert names what it reverts (a `srul:` term from the reversal to the
record).

**Decision, by the developer 2026-11-05 (Q-5): option 2, with option 1 kept as a rollback, and
option 3's limit stated.** The reason is what a history is for. Transaction time is append-only by
definition: an erased record makes "what did the store believe at moment k" answer differently
depending on when it is asked, which is the one guarantee an application reasoning about "what was
once true" cannot give up. And a revert distinguishes two removals an erasing undo cannot: a fact
removed because the world changed (a rule retracted it, with a valid-time end), and a fact removed
because it was never true (a revert of the record that asserted it), such as a source's error or a
retracted claim. So:

- `History.revert(n)` writes a new record whose added and removed graphs are record n's, swapped,
  refused (before anything is written) if a later record added or removed any of the same quads,
  naming the first. The new record says what it reverts, with a new term (proposed
  `srul:reverts`, from the reverting record to the reverted one). Readers of the history are
  unchanged: a revert is a moment like any other, so reconstructing a past state and the collapse
  of the record handle it as they are.
- `History.undo` stays, renamed `History.rollback` (the developer's choice, Q-6), documented as
  rewriting history, for mistakes nobody has read yet and for tests.
- Option 3 is not built: knowing which later records depended on a reverted one needs what each
  application *read*, which the history does not record. Stated in the spec as a limit: after a
  revert, re-running the rules refreshes Construct outputs whole, but an Assert's output whose
  support was reverted stays until something removes it.
- Option 4 stays rejected. Erasure demanded by data governance (personal data) is a different
  operation, outside the reasoning history, and is not part of B-4.

---

## Items B-5 to B-12: the review of November 2026

**The developer's words (2026-11-30, Q-20):** "Make sure these recommendations become part of the work
plan for SparqlRules."

The recommendations come from a review the developer commissioned on 2026-11-29, which compared these
rules with Datalog, SPARQL 1.2 RL, SHACL 1.2 Inference Rules, SPIN and SWRL against the W3C drafts of
November 2026: SPARQL 1.2 Query (Working Draft, 19 November), SPARQL 1.2 RL (26 November; it was "SHACL
1.2 Rules" until 12 November) and SHACL 1.2 Inference Rules (23 November). Its finding, in one line: the
W3C now has a rules language with written stratified semantics and no RDF form (SPARQL-RL) and one with an
RDF form and hand-set layers (SHACL 1.2 Inference Rules); `srul:` rules can be both, for their assert
fragment, once the `srl` target is shown to mean what SPARQL-RL means.

Suggested order: B-5, B-6, then B-7 and B-11 (documentation), B-8, B-12, B-9 and B-10. The order is the
developer's to change (R-19).

---

## B-5. SPARQL 1.2 RL: re-pin, finish, and check on an independent engine

**Source:** review recommendations 1 and 2. Recommendation 2, build the `srl` target, was done the same
night as Phase 4 of Q-7 (Q-18); this item keeps what remains.

**What exists.** On `feature/sparql12-targets`: the target setting (TGT-1), `sparql12` with triple terms
(TT-1) and `srl` (SRL-1), with the guide `documentation/sparql-rl.md` and the skills (Phase 5, reviewed:
APPROVE, 2026-11-30). `srl` is compile-only, checked against documents written by hand and refusals in
the conformance suite. SRL-1.1 pins the Working Draft of 12 November 2026. Since then SPARQL-RL has had drafts dated
15 and 26 November; the 26 November draft marks issue 1445 (blank nodes in rule bodies under the in-use
conditions) as a feature at risk. Two independent implementations are reported, neither installed or
run here: Eyeleng, in JavaScript (github.com/eyereasoner/eyeleng), and a Lean 4 one in factoidal-core
whose pull request 163 reports 239 of 239 W3C suite cases passing. The sparql-engines skill's "no
SPARQL-RL engine is known" (2026-11-13) is out of date; correct it once one is measured (R-12).

**Steps.**

1. Copy the 26 November draft into the sparql-engines skill's `docs/` (R-12) and compare it with the
   12 November copy. Each change that touches SRL-1 becomes a `[changed vNEXT]` requirement; then re-pin
   SRL-1.1 and the listing header (SRL-1.3).
2. ~~Settle the two points Q-18 left open~~: done, the developer accepted both defaults (SRL-1.6, SRL-1.10;
   Q-19 on `feature/sparql12-targets`).
3. Phase 5 of Q-7 is done (reviewed, APPROVE). The merge waits for the developer's word (R-8); the
   developer asked on 2026-11-30 to keep the work on its branch for now.
4. A spike (R-12): install one engine and measure whether it reads the `srl` output. Then a conformance
   path: for each case whose `[srl]` table compiles, evaluate the document on the case's input with the
   engine, add its inference graph to the input, and compare with `expected.trig` through the shared
   comparison (R-3). Report how many agree. A disagreement is a finding, never a loosened comparison.

**Progress (`feature/sparql12-targets`, 2026-11-30).** Step 1 done (Q-22): SRL-1 follows the WD of
26 November 2026; nothing `srl` writes changed but the header date. Step 4's spike done (Q-23): Eyeleng
2.0.12 accepted all 39 `srl` texts of the cases whose `[srl]` table compiles, and 36 agree with
`expected.trig` (the 3 `history/*` cases on the default graph); 2 differ as SRL-1.15 and SRL-1.16 say;
1 differs by Eyeleng's floating-point `xsd:decimal`. Details: SRL-1.14 and the sparql-engines skill,
whose `spikes/eyeleng_conformance.py` reruns it.

**For later (Q-24):** Eyeleng is not in the conformance suite yet. When it is taken up, as a backend or a
test reference (Eyeleng or its successor eyemind): `bindExpression/multiply-zero` needs a
`[known_failures]` entry for its decimals, and its typing of whole results as `xsd:integer` shows only once
F-5 is fixed. Neither is reported to Eyeleng yet (the developer, Q-24).

**Decisions (R-19):** which engine; whether it is only a test reference or becomes a backend that runs
`srl` rule bases for users. ~~Whether `srl` tracks each new draft~~: each Working Draft (Q-22).

**SparqlPatterns:** its `feature/sparql12-targets` (`6116017`, the triple-term wording of
`spat:SparqlPattern` and `spat:LiteralVariable`) is merged together with this branch.

---

## B-6. Fix the High findings before the rules are offered to anyone outside

**Source:** review recommendation 3. The case for rules as data rests on governance; it cannot ship
with known High findings.

**What exists.** `specs/FINDINGS.md` ranks F-1 to F-6 High, open since 2026-10-29: F-1 (a rule reading
`?t a ?c` does not depend on one writing `?t a ex:C`, so the derived order can be wrong), F-2 (a
multi-line literal re-indented in the generic INSERT), F-3 (`srul:filterText` can close its `FILTER(`
and splice in SPARQL), F-4 (`--script` without `--item` processes every item at once), F-5 (the
conformance comparison accepts a wrong numeric datatype), F-6 (two examples derive nothing from their
own data). The review also names F-16 (a `srul:ToFixpoint` set cannot hold the cycle its scope note
promises) and F-29 (the README says rdflib rounds halves away from zero, against measurement).

**Approach.** Each fix is its own change: a strict xfail of the correct behaviour first (R-3), then the
fix, with a changelog line. F-1, F-5 and F-16 change which rule bases are accepted, their order, or the
reference, so they need the developer's agreement (R-7).

**Decisions (R-19):** the order of the fixes; for F-16, whether `ToFixpoint` sets may hold a cycle (as
SPARQL-RL's open dependencies allow) or the scope note is narrowed; for F-5, whether numbers keep being
compared by value across datatypes.

---

## B-7. Say where the Datalog fragment ends

**Source:** review recommendation 4.

**What exists.** SRL-1.11 lists what the `srl` target refuses: Rewrite and Construct modes, patterns in
named graphs, archiving rules, `srul:forEach`, `spat:oneOf` generators, `srul:bindText` and
`srul:filterText`, an aggregation over a negative condition, and an order SPARQL-RL's dependencies
disagree with. Inside that line a rule base means what SPARQL-RL means (SRL-1.2); outside it, `srul:` is
a graph-transformation language described by its own specs (RB-, EMIT-, RUN-).

**To do.** A page in `documentation/` and a README section that state the line, written from or checked
against the RB-6 refusal rows so the two cannot drift, with the reason each feature falls outside.
Possibly a `sparqlrules check` line saying, per ruleset, whether it lies inside.

**Decisions (R-19):** the wording; whether `check` reports it (a change of CLI output, a B).

**SparqlPatterns:** its README's "similar to Datalog and SPIN" may be updated to point here.

---

## B-8. Expression functions: align with SHACL 1.2 node expressions; named functions

**Source:** review recommendation 5. SHACL 1.2 node expressions also write computations as RDF trees,
so trees alone no longer set `srul:` apart, and a private function list is a cost to users.

**What exists.** `srul:Function` is a closed list (`srul:_Function_add` … `srul:_Function_roundHalfAwayFromZero`);
the developer chose on 2026-11-14 not to add the SPARQL 1.2 built-ins for now. SHACL 1.2 Inference Rules'
examples write expressions with function IRIs such as `sparql:multiply`; the SHACL 1.2 Node Expressions
draft itself has not been read here yet.

**To do.** Copy SHACL 1.2 Node Expressions into the sparql-engines skill (R-12) and map each
`srul:_Function_` member to its function IRI there, if one exists. Options, in increasing reach: (a) a
`skos:exactMatch` from each member, with no change to rules (R-7); (b) accept those IRIs as
`srul:function` values too; (c) accept node expressions as written. Separately, named user-defined
functions: one definition of "base × rate / 100, rounded" that several rules call, inlined at compile
time.

**Decisions (R-19):** which option; the terms for a named function and its parameters.

---

## B-9. Take part in the W3C Data Shapes WG's issues 1202 and 1303

**Source:** review recommendation 6.

**The issues.** 1202, in SHACL 1.2 Inference Rules: link that document with SPARQL-RL (its draft
suggests `sh:ruleProcessor "SRL 1.2"`). 1303, in SPARQL-RL: an algorithm to translate SPARQL-RL to
SPARQL. SparqlRules has both directions for the shared fragment: `srul:` to SPARQL (EMIT-1, EMIT-2) and
`srul:` to SPARQL-RL (SRL-1), so it is a worked example of rules in RDF whose meaning is SPARQL-RL's.

**To do.** Draft the comments, with examples from the conformance suite, for the developer to read.
Nothing is posted unless the developer asks for that action (R-9), and no application or customer is
named (Q-12).

---

## B-10. An output in SHACL 1.2 Inference Rules

**Source:** review recommendation 7: for clients who require SHACL artefacts.

**Sketch.** A target writing each rule as an `sh:SPARQLRule` with `sh:construct`, `sh:layer` taken from
the derived order and `sh:runOnce` for SPARQL-RL's run-once rules. Before any requirement: read the
draft's evaluation of a layer, which treats "expected derived triples" in its own way at the end of each
layer, and decide whether assert rules keep their meaning under it; Rewrite and Construct modes have no
counterpart and would be refused, as under `srl`.

**Decisions (R-19):** whether to build it at all, after the spike.

---

## B-11. State the closed world and the numeric model in the vocabulary

**Source:** review recommendation 8.

**What exists.** A negative condition is negation as failure over the store, a closed-world reading
that OWL's open world does not share; nothing in the vocabulary says so. The README's backends table
gives each engine's arithmetic (oxigraph 18 fraction digits, division truncated; Fuseki 24, division
rounded; rdflib Python `Decimal`), and `srul:_Function_roundHalfAwayFromZero` compiles to an `IF` every
backend agrees on. SPARQL 1.2 changes neither (its Appendix A lists no numeric change).

**To do.** Scope notes on `srul:hasNegativeCondition` and the arithmetic `srul:Function` members; a
requirement fixing the numeric differences per backend, with conformance cases at the edges (division,
rounding of halves, many digits); a README paragraph on running rules beside OWL reasoning.

**SparqlPatterns (R-20):** check whether `spat:SparqlPattern`'s scope note needs the closed-world
sentence, since a pattern used as a negative condition is read that way.

---

## B-12. Harder legacy programs as test cases

**Source:** review recommendation 9, carried over from October.

**Why.** The evidence so far rests on an arithmetic-heavy program with no file handling, no stateful
loops and generated data. `srul:forEach` and the Rewrite mode now give stateful loops somewhere to go.

**To do.** Encode programs with file handling and stateful loops in applications, each with a
differential test against the legacy program's own output, and record here what the vocabulary could
not express. Program and customer names stay in the applications, out of this repository (Q-12).

---

## B-13. Two cosmetic leftovers of the `srl` review

**Source:** the Phase 5 review of `feature/sparql12-targets` (Q-19), non-blocking; put here with low
priority by the developer on 2026-11-30 (Q-26).

1. **The dialect message under `srl`.** `RuleBase(..., target="srl", dialect="foo")` is refused by RB-6.4,
   which runs before RB-6.121, so the message offers `jena` and `allegrograph`, which `srl` then refuses
   (reproduced 2026-11-30). Either check the target first or name only `generic` under `srl`. The message
   is visible to applications, so the wording is the developer's (R-19).
2. **`srl.compile(assume=)`.** The review's note on it was not saved. What the code does: `compile()`
   under `srl` refuses an `item` (RB-6.123) but still passes `assume`, the variables the planner treats
   as bound before the body, on to `rule_text`. SPARQL-RL has no `srul:forEach` and no `VALUES` to bind
   them, so a non-empty `assume` can only place a FILTER or SET before what it reads, which SRL §4.2.4
   forbids. To check first; then refuse a non-empty `assume` under `srl` or document it.
