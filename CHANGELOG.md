# Changelog

Every change to code, tests, vocabulary, examples, CI or dependencies has a line here (rule R-4 in
[`specs/rules/dev-rules.md`](specs/rules/dev-rules.md)). The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are `A.B.C` as defined in rule R-6. Changes
before this file was started (2026-10-28) are not listed; the published history starts at `ade8489`
(2026-11-19), one commit that holds them all.

## [Unreleased]

### Added
- Development rules (`specs/rules/dev-rules.md`), the developer's requests verbatim, and a progress file.
- Specifications of the current behaviour of every area (`specs/`, indexed in `specs/README.md`) and the
  suspected bugs found while writing them, ranked for triage (`specs/FINDINGS.md`). Nothing was fixed.
- `CHANGELOG.md`.
- Agent hooks in `.claude/hooks/`: `git_guard.py` blocks a code commit without a changelog line, force-pushes,
  pushes to `develop` and hand-made tags; `uncommitted_stop.py` blocks ending a turn once while files are
  uncommitted. `.claude/settings.json` wires them and asks before any write to GitHub. Tests in
  `tests/test_hooks.py`. The guard also counts files named in `git commit PATH`, force flags inside short-flag
  clusters (`-uf`), `git push origin HEAD` from `develop`, a `cd` earlier in the command (variables expanded; unresolvable ones ignored), and ignores
  heredoc bodies and separators inside quotes.
- A read-only `reviewer` agent (`.claude/agents/reviewer.md`) for reviews before merge.
- The usage skills `sparqlrules-add-rule` and `sparqlrules-update-deps` now live in `skills/`, versioned with
  the code; `~/.claude/skills/` links to them. `sparqlrules-update-deps` merges into `develop` only when asked.
- CI (`.github/workflows/ci.yml`): pytest and `verify.py` on Python 3.11 and 3.12 for pushes and pull
  requests, with SparqlPatterns checked out beside it (same-named branch, else `develop`; needs the
  `SPARQLPATTERNS_TOKEN` secret).
- Release workflow (`.github/workflows/release.yml`, `.github/scripts/release_info.py`): a new
  `## [vX.Y.Z] - title - date` heading on `develop` is tested, tagged and released with its changelog section.
- `build/` is ignored; test reports go there.
- A `sparqlrules-usage` skill (commands, Python API, backends, `sparqlrules.toml`, pitfalls) in `skills/`.
- A `sparql-engines` knowledge skill (`.claude/skills/sparql-engines/`) with measured engine differences,
  pitfalls, and offline copies of the SPARQL 1.1, SHACL, TriG, RDF 1.1, pyoxigraph, rdflib, pySHACL and Fuseki docs.
- A test that `sparqlrules.__version__` equals `pyproject.toml`'s version.
- The terms a run's history is written in (VOC-6): `gistr:RuleApplication` (a `gist:Event`),
  `gistr:appliedRule` (a `gist:isBasedOn`), `gistr:addedGraph`, `gistr:removedGraph`, `gistr:targetGraph`,
  `gistr:_Graph_default`, and the shape `gistrs:RuleApplicationShape` (SHP-4.23), with an example record and
  its negative (`examples/example_history.trig`, `example_history_invalid.trig`) checked by `verify.py`.
- A run's history (RUN-4): `Runner(rb, backend, history=History(base))` (also `run_graph` and `run_dataset`)
  writes, with each application that changes the store and in the same request, a record of it: the rule,
  its rule set, start and end, a `gist:sequence` continuing from the store's highest, and added and removed
  graphs holding its exact net change. While recording every rule takes the SELECT path (also on Fuseki), a
  Construct refresh is recorded as one net change instead of a clear, and an archive's copy is recorded. A
  rule base that could read or write the history's graphs is refused. Construct output shared by several writers is refreshed
  without churn: the last writer removes what none derived again (`history/construct-two-writers`).
  A forEach pattern that could read the history is refused too (`history/refuse-forEach-graph-variable`),
  as is an rdflib backend given a plain Graph; `undo` refuses a count below 1 and sends what it undid before
  a refusal. The Fuseki blank-node refusal names the history.
  Without a history nothing changes.
- `gistr:Reversion` (a `gist:Event`, disjoint with `gistr:RuleApplication`) and `gistr:reverts`, for a
  record that takes an earlier one's change back (VOC-6.8 to 6.10), with `gistrs:ReversionShape` (SHP-4.24);
  the example history gains a reversion, and its negative two broken ones.
- `gistr:HistoryRecord` (a `gist:Event`), the superclass of `gistr:RuleApplication` and `gistr:Reversion`, now the
  domain of `gistr:addedGraph` and `gistr:removedGraph` and the range of `gistr:reverts` (VOC-6.3, VOC-6.11): with
  `RuleApplication` as the domain, every reversion made the vocabulary and its log inconsistent under HermiT.
  `verify.py` checks that no history property's domain or range excludes a kind of record (VOC-6.12).
- `History.revert(backend, n)` takes record n back by writing its inverse as a new record, a `gistr:Reversion`, so the
  history only grows; refused for a missing record, one already reverted, one under a later standing change to the
  same quads, or a store changed outside any record (RUN-4.19 to 4.22). Readers count reversions as records.
- Renamed `History.undo` to `History.rollback`, and its error messages with it (RUN-4.18; unreleased).
- Reading and undoing a history: `History.latest`, `History.records` (`sparqlrules.Record`) and
  `History.undo`, which takes back the latest records exactly and refuses if the store changed since
  (RUN-4.16 to 4.18); `tests/test_history.py`. The `sparqlrules-usage` skill describes the history.
- Conformance feature `history` and a `[history] base` key in `case.toml`; nine `history/*` cases, plus
  `assert/copy-graph` (an unconstrained predicate variable) and `nac/nac-only-resource-variable`, which had
  no case.
- A `target` setting for the language rules compile to (TGT-1): `RuleBase(target=)`, `target` in
  `sparqlrules.toml`, `compile --target` and `conformance --target`; the conformance report gains a `target`
  column. `sparql11`, the default, writes exactly the text it wrote before. `sparql12` writes the same text
  after a `VERSION "1.2-basic"` line; it runs on oxigraph and Fuseki, and `Runner` refuses rdflib for it.
  The conformance suite runs under `sparql12` too.
- Files in RDF 1.2 syntax (triple terms, `<<( s p o )>>`) can be read (TT-1.9, TT-1.12, TT-1.13). Every
  TriG, Turtle, N-Triples and N-Quads parse goes through `sparqlrules.rdfio.parse`, which reads a file with
  rdflib's parser exactly as before and only falls back to pyoxigraph when rdflib cannot parse it; a triple
  term is then an `rdfio.TripleTerm` node. Every test, example and conformance text compiles as before
  (compared for all of them, three dialects, both SPARQL targets). On that fallback an explicit
  `"x"^^xsd:string` reads as `"x"` and language tags are lowercased. A rule file holding a triple term,
  which was refused as `not valid TriG`, now loads: under `sparql11` it is refused by RB-6.124.
- Triple terms in patterns under the `sparql12` target (TT-1): a match, negative, construct or
  `srul:forEach` pattern may hold `<<( s p o )>>` (or TriG's `<< s p o ~ v:r >>`), nested, with variables
  and literal variables inside, which are the pattern's variables like any other. The text announces
  `VERSION "1.2"`; the several-triple INSERT picks a triple term as `TRIPLE(…)`, since Jena 5.6.0 leaves
  `<<( ?a … )>>` unbound in a subquery that does not project `?a`. The runner, oxigraph and Fuseki read
  and write triple terms (BE-3.5 changed). New conformance feature `tripleTerms` (six cases) and the
  case table `[sparql11]` (CONF-2.15). A `srul:forEach` item may be a triple term; a text that writes
  one announces `VERSION "1.2"`, under `sparql11` too, whose VALUES row would otherwise not be SPARQL 1.1
  (F-33, TGT-1.6). A triple holding a triple term no longer goes into the reference query that narrows a
  predicate variable, where rdflib could not parse it (TT-1.6). Rule bases without triple terms compile
  as before.
- Examples of rules about statements, `examples/triple-terms/` (three rules over RDF 1.2 claims, with a
  `run.py` and a README showing the compiled SPARQL 1.2 and the results), and a guide,
  `documentation/triple-terms.md`, linked from the README, the examples' index, `app-layout.md` and the
  usage skills. `validation/verify.py` checks the examples' files (section 10).
- The `srl` target (SRL-1, Q-18): `listing()` and `compile --target srl` write the rule base as one SPARQL 1.2
  RL rule set (W3C Working Draft 26 November 2026), `RULE <iri> { R } WHERE { body }` per rule, with the body
  in the planner's order, `SET` for bindings, mints and a pattern's identifier, `FILTER IN` for a `oneOf`
  constraint, `NOT { }` with its own variables renamed apart, and `GROUP … [ ]` for an aggregation (AVG as
  SUM / COUNT). A rule base it cannot express is refused whole, with every reason (RB-6.122, RB-6.125 to
  6.135): named graphs, Rewrite, Construct, archiving, `srul:forEach`, a `oneOf` generator, `bindText` and
  `filterText`, an aggregation over a negative condition, and an order SPARQL-RL's dependencies disagree
  with. Compile-only: `Runner` refuses it, and the methods that write SPARQL raise RB-6.123. The
  conformance suite checks every case under `srl` against its new `[srl]` table (14 documents written by
  hand, 52 refusals, 25 that compile; CONF-2.14, CONF-3.18), and `tests/test_srl.py` the rest. The WHERE
  planner now builds typed elements that the SPARQL and SPARQL-RL writers render; every SPARQL text is
  unchanged (4,782 compared). New case `nac/shared-local-name`: two negative conditions each with their own
  `?c`. A guide, `documentation/sparql-rl.md`, linked from the README,
  `app-layout.md`, CLAUDE.md and the usage skills.
- From the review (Q-19): under `srl`, an outer negative condition of an aggregation that reads a folded
  variable renames it as its own (SRL-1.8), where it was written as is, which SPARQL-RL forbids; new case
  `aggregation/outer-nac-folded`. A `srul:orderBy` key bound to a triple term sorts (RB-4.20), where it
  raised `AttributeError`. On rdflib, an aggregating rule given a triple-term item is refused (TGT-1-E3)
  instead of failing with a parser error. A `[sparql11]` table without `expect_error` is a FAIL, not a
  `KeyError`. `rdflib<8` in `pyproject.toml`, since `rdfio` uses two rdflib internals.
- From the re-review: a text announces `VERSION "1.2"` only when the item variables it writes hold a triple
  term (TGT-1.6), not when another of the item's values does; such a rule then runs on rdflib, where it
  failed with a parser error. A test checks that every `expected.srl` in the suite is the whole listing,
  header comments included (SRL-1.3).

- Several `srul:hasConstructPattern` per rule (VOC-1.21): one R, their union, each pattern written into the graph
  its own `srul:inGraph` names, all from the same solution of L. Assert, rewrite and Construct rules; a Construct
  rule clears every graph it writes. In the generic and allegrograph dialects an R in several graphs compiles to
  one INSERT whose unpivot gives each graph its own columns (EMIT-2.17); in jena, one `GRAPH` block per graph.
  `Rule.construct_patterns`, `RuleBase.construct_groups(r)`, `examples/example_multi_construct_rule.trig`, and
  the conformance feature `multiConstruct` with 11 cases (`validation/conformance/multiConstruct/`), and
  `tests/test_multi_construct.py`.
- A pattern's identifier (VOC-1.22, Q-10). A pattern may carry one `gist:idText`, a plain string. A match
  pattern reads it with `<pattern> gist:idText "?x"^^spat:var`, which is answered from the rule base when the
  rule is compiled (`VALUES ?x { "id" }`) rather than matched in the data. So a slot can mint into an IRI the
  pattern a result came from. Ten refusals (RB-6.110 to 6.119). `sruls:SparqlPatternShape` checks the value
  (SHP-4.25). Also added: `RuleBase.pattern_ids`, `Rule.pattern_ids`,
  `examples/example_pattern_id_rule.trig`, the conformance feature `patternId` with 17 cases
  (`validation/conformance/patternId/`), and `tests/test_pattern_id.py`. No rule without an identifier triple
  compiles differently.
- Where the Datalog fragment ends (B-7, SRL-1.17): `documentation/datalog-fragment.md` says which rule bases
  mean what SPARQL 1.2 RL means, which part of Datalog they use, and why each feature outside the line is
  outside; a test keeps its table in step with the `srl` refusals. The README links it.
- The closed world and the numeric model (B-11): a scope note on `srul:hasNegativeCondition` says it is
  negation as failure, and the README how to run rules beside OWL reasoning; a scope note on
  `srul:Function` and `documentation/numeric-model.md` say what each store computes at the edges (BE-1.19,
  measured, pinned by `tests/test_numeric_model.py`, a double zero's sign included), including that a failed computation writes R without
  the triples holding its value. Two conformance cases, `bindExpression/decimal-exact` and
  `divide-by-zero`, pin what every store agrees on. Found: F-36, rdflib's numeric datatypes at the
  edges, and F-37: under the `srl` target a failed computation drops the match, which SRL-1.2 now lists
  as an exception, not resolved.

### Changed
- `srul:_Function_divide`'s definition no longer says "exactly": integer arguments give a decimal, kept to
  the precision of the store (BE-1.19, VOC-2.12). The scope notes of `srul:hasNegativeCondition` no longer
  say a rule has exactly one construct pattern (VOC-1.21).
- The refusal of a match that reads a minted variable without binding its slots (RB-6.70) now says where they come from: the rule's IRI, the match patterns that read it, its template, each slot and what binds it, the rules that mint it and where they find the missing slot, and a hint (RB-2.26, Q-31). Its first line is unchanged; IRIs are
  shown under the prefixes the rule files declare.
- A rule with two or more construct patterns now loads, where it was refused (RB-6.56 now reads `needs at least
  one srul:hasConstructPattern`); `sruls:RuleShape` drops its `maxCount 1`, and `sruls:ConstructModeShape` checks
  every construct pattern of a Construct rule, with the message `each of its construct patterns needs a
  srul:inGraph naming that graph`. `Rule.construct` is now a property that raises for a rule with several.
  A rule with one construct pattern compiles to the same text as before, in every dialect.
- **The vocabularies move to namespaces of their own.** `gistr:` <https://w3id.org/semanticarts/ns/rules/gist/>
  becomes `srul:` <https://w3id.org/sparqlrules/ns/> and `gistp:` <https://w3id.org/semanticarts/ns/patterns/gist/>
  becomes `spat:` <https://w3id.org/sparqlpatterns/ns/>; the shapes' prefixes become `sruls:` and `spats:`. The
  ontology IRIs move to `https://w3id.org/sparqlrules/ontology/SparqlRuleDefinitions` and `…/SparqlRulesShapes`,
  and `https://w3id.org/sparqlpatterns/ontology/SparqlPatternDefinitions` and `…/SparqlPatternsShapes`; the
  definitions files are now `ontologies/SparqlRuleDefinitions.ttl` (was `SparqlRulesDefinitions.ttl`) and, in
  SparqlPatterns, `ontologies/SparqlPatternDefinitions.ttl`; the shapes files are `SparqlRulesShapes.ttl` and
  `SparqlPatternsShapes.ttl`. An application whose rules import
  `https://w3id.org/sparqlrules/ontology/SparqlRulesDefinitionsX.x.x` must import `…/SparqlRuleDefinitionsX.x.x`. The Python names follow:
  `sparqlrules.SRUL` and `SPAT` (were `GISTR` and `GISTP`), `Vocab.srul_definitions` and `spat_definitions`, and
  the `terms` check reports by prefix `srul`/`spat`. Compiled SPARQL is unchanged apart from the IRIs (every
  example and conformance case compiled before and after, compared with the IRIs mapped back). The repositories
  move to github.com/turingtest37. `tools/migrate_namespaces.py DIR` moves an app's rules, tests and golden files
  (MIG-1, with tests: `.toml` prefix names, Python names, code in docs only, `--exclude` relative to DIR, line
  endings kept). `sparqlrules` names a SparqlPatterns checkout from before the move instead of failing with a
  traceback (LOC-4.17). The skills, specs and code comments no longer name an application or customer.
- CI checks SparqlPatterns out without a token, now that both repositories are public: the
  `SPARQLPATTERNS_TOKEN` secret is no longer used by `ci.yml` or `release.yml`.
- Licenses: Apache-2.0 for the software, CC BY 4.0 for the vocabulary and documentation (`LICENSE`,
  `LICENSE-CC-BY-4.0`, `NOTICE`; `license` in `pyproject.toml`, `dcterms:license` on the ontologies).
- Fixed (results change): on Fuseki, a rewrite the runner applies itself (counted, with a log or `count=True`, or any rule while a
  history is kept) now deletes a literal stored in a non-canonical form (`"01"^^xsd:integer`, a `Z`
  dateTime): results are read with `normalize=False`, as the store holds them (F-30, BE-3.5). This changes
  results on Fuseki for such data; case `rewrite/non-canonical-literals`.
- Every conformance comparison is recorded (`sparqlrules.conformance.REPORT`), and pytest writes them to
  `build/reports/reference-comparisons.json` and `.md` (CONF-3.13 to CONF-3.15). Results and CLI output
  are unchanged.
- A backend's `apply` is now `delta` (the net change, read from the store) then `write` (that change,
  written), both public (BE-1.16, BE-1.17), so a caller can see a change before it is made. Same results and
  the same requests on every backend; tested in `tests/test_backends.py`.
- `sparqlrules check` no longer crashes on an `owl:imports` that does not resolve or a rule file that is
  not TriG (F-20). The import is a `FAIL` line in `imports`, naming the ontology that imports it and,
  when one is close, the IRI the vocabularies have (`; the vocabularies have <…>`); `terms`, `shacl` and
  their negative cases fail as `not checked` instead of reading an incomplete vocabulary; `compile` and
  `golden` run as usual. An unparsable file fails its ruleset only, and later rulesets are checked
  (CLI-2.22, CLI-2.23). `validate.closure` and `validate.vocabulary` take an optional `missing` list;
  without it they raise as before (VAL-5.5, VAL-5.6).
- The compiled listing names a Construct rule's output graphs in IRI order (F-32, EMIT-2.11). For a rule
  with several construct patterns they came in hash order, so `sparqlrules compile` and a `listing` golden
  file could change from one run to the next; only such rules' listings change (every example and
  conformance case compared under eight hash seeds). Results are unchanged.

### Fixed
- F-29: the README and `sparqlrules check`'s ROUND note no longer say rdflib rounds halves away from zero;
  every backend rounds them toward positive infinity, as the SPARQL spec says (CLI-2.17, BE-1.12, measured
  on pyoxigraph, rdflib and Fuseki).
- F-6: `examples/example_aggregation_rule.trig` and `example_for_each_rule_set.trig` derived nothing from
  their own data, which sits in a named graph their patterns did not name. Their patterns now name it
  with `srul:inGraph`; `tests/test_examples.py` runs each example that carries data on its own file, and
  checks the two worked results on every backend (VOC-5.23).
- F-2: the generic dialect's INSERT indented the continuation lines of a long string (`"""…"""`, `'''…'''`)
  with the rest of its body, so on Fuseki, in a store running the updates, in `--script` and in the
  listing, a rule matched or wrote a different literal than through the runner's query. Such lines are now
  left as they are (EMIT-2.19). Lines are now split at line feeds only: `textwrap` also split a short
  string at U+2028, U+2029, U+0085 and a few control characters, so such texts change too, and are now
  written intact. Every other compiled text is unchanged.
- F-3: the check on `srul:bindText` and `srul:filterText` knew only double-quoted strings, so a `"` inside
  `'…'` hid the rest of the text from it, and a filter text could close its `FILTER(` and add SPARQL of
  its own. All four SPARQL string forms are now strings to it (RB-3.17), and a quote that does not close
  a string is refused (RB-6.136), as is a `\u` or `\U` escape, which rdflib decodes before parsing and
  oxigraph and Fuseki do not (RB-6.138, measured). Every rule base in the examples and the suite compiles
  as before. `check`'s ROUND and division notes no longer look inside single-quoted strings.
- F-5: the conformance suite compared numbers by value across datatypes, so a result of the wrong
  datatype passed. It now compares datatype and value (`2.50` still equals `2.5`; CONF-3.3). That showed
  two references written wrong by hand, now `xsd:decimal` as SPARQL says (`aggregation`'s means,
  `bindExpression/roundHalfAwayFromZero`), and one rdflib deviation, a `[known_failures]` entry: rdflib
  7.6.0 types `-ROUND(x)` as `xsd:integer`.
- F-4: `sparqlrules compile --script` on a rule base with a `srul:forEach` set, without `--item`, wrote a
  script that processes every item at once instead of one at a time in order, and exited 0. It is now
  refused (exit 2) and says why (CLI-1.16). `RuleBase.script({})` is unchanged (EMIT-2.12).
- F-1: a rule reading classes through a variable (`?t a ?c`) did not depend on one writing a constant
  class (`?t a ex:C`), nor the reverse, so the derived order could run the reader first and miss those
  types, and a declared order doing so was accepted. They now depend on each other (RB-5.5): the derived
  order can change, and such a declared order is refused (RB-6.91); a rule base with no rule set whose
  rules feed each other through classes is now refused as cyclic (RB-6.95) and needs a `srul:ToFixpoint`
  set. No example, conformance case or
  lab-safety rule base changes order. Under `srl`, that case now compiles in srul:'s order.
- F-16: a `srul:ToFixpoint` rule set refused a later rule feeding an earlier one, the cascade the
  `srul:strategy` scope note promises. It now accepts one when the earlier rule reads the later one's
  additions through its match patterns only, since the set repeats its pass until nothing changes
  (RB-5.8), provided no rule it feeds, directly or not, feeds a negative condition or deletes what another
  reads (RB-6.137, found by the review). Through a negative condition, or what a rewrite deletes, the
  first pass's conclusion would stay, so those orders are still refused. `script()` and `compile
  --script` refuse a set holding a cascade, which only the runner's repeated pass computes; the `srl`
  target still refuses it (SRL-1.10). The `srul:strategy` scope note says so.

Version bump: A (several construct patterns per rule and a pattern's identifier, both B, ride on it; the vocabularies' namespaces, ontology IRIs and file names change, and the Python names `GISTR`/`GISTP` become `SRUL`/`SPAT`; before that, B: a run's history: new vocabulary terms and an opt-in Runner option; a `target` setting; F-30 changes results on Fuseki for runner-applied rewrites over non-canonical literals; F-20, a B: `check` reports what it crashed on; F-32, a C: listing order only; F-29, a C: a note's text; F-6, a C: examples only; F-2, a B: results on Fuseki and in-store updates change for multi-line literals; F-3, a B: text a rule base could hold is now refused; F-5, a C: the test reference only; F-4, a B: a command that succeeded is refused; F-1, a B: derived orders and accepted declared orders change; F-16, a B: rule sets that were refused are accepted; B-7 and B-11, a C: documentation, scope notes and tests; RB-2.26, a C: a refusal's message gains lines)
