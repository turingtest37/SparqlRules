# Backlog

Work the developer has asked for that is not started, with what is known about it. An item
becomes requirements (R-1, R-2), with IDs in the spec it belongs to, when work on it starts.
Decisions marked **(R-19)** are the developer's. Request Q-4 (`rules/requests.md`) put these
here, on 2026-11-05, while an application (a temporal knowledge graph) moved onto
SparqlRules and found what it could not yet do.

| ID | Item | State | Repositories |
|---|---|---|---|
| B-1 | Source maps as structured data, for agents and for compilers | backlog, **approach decided** | SparqlPatterns (vocabulary), SparqlRules (compiler) |
| B-2 | Validity dates on a rule set | **planned, decisions made**: ready to start | SparqlRules |
| B-3 | Preview what a rule would change, without running it | backlog | SparqlRules |
| B-4 | The scope of taking back a recorded change (rollback, revert) | **in progress** on `feature/revert` (Q-6): RUN-4.18 to 4.22 | SparqlRules |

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
