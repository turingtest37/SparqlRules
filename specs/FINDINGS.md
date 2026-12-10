# Findings for triage

Suspected bugs found while writing the retrofit specs on 2026-10-29, merged across areas and ranked. None
is fixed: each is current behaviour, specified as such, until the developer decides (rule R-1). Each row
names the spec IDs that describe it; the spec's "Suspected bugs" section has the details.

**Evidence:** *lead* = reproduced by the lead agent, with the probe in this session; *agent* = reproduced
by the retrofit agent that found it; *code* = read from the code, not run.

Suggested handling for a fix: a strict xfail test of the correct behaviour first (R-3), then the fix as its
own change with a changelog line. A fix that changes results is a B bump (R-6).

## High: wrong results without an error, or a broken guarantee

| # | Finding | Spec | Where | Evidence |
|---|---|---|---|---|
| F-1 | **Fixed in vNEXT** (branch `fix/high-findings`, RB-5.5): `rdf:type` meets every `(rdf:type, C)`; no order, edge or refusal of the examples, the suite or lab-safety changed. A rule that reads `?t a ?c` does not depend on one that writes `?t a ex:C`: the read key is `rdf:type`, the write key `(rdf:type, ex:C)`, and they never match. The derived order can run the reader first, so it misses the types. (With any other predicate the order is right.) | RB-5.2, RB-5.B1 | `rulebase.py:1013-1016, 1064-1066` | lead |
| F-2 | **Fixed in vNEXT** (branch `fix/high-findings`, EMIT-2.19): `emit.indent_sparql` leaves a line that begins inside a long string as it is; every other compiled text byte-identical (3708 compared). The generic dialect's INSERT re-indents its WHERE body with `textwrap.indent`, which also indents the lines of a multi-line `"""…"""` literal. The compiled update then looks for (or writes) a different string than the runner's SELECT path: a match on `"""line one\nline two"""` adds the triple through the runner and nothing through the update. Hits Fuseki (generic dialect), `compile` listings and `--script`. | EMIT-2.4, EMIT-2.5 | `emit.py:384, 397-398` | lead |
| F-3 | **Fixed in vNEXT** (branch `fix/high-findings`, RB-3.17, RB-3.18, RB-6.136): every SPARQL string form is skipped, a quote that does not close a string is refused, and so is a `\u`/`\U` escape, which rdflib decodes before parsing (RB-6.138). `check_text` does not treat single-quoted SPARQL strings as strings, so a `srul:filterText` with a `'"'` can close its `FILTER(` and add more SPARQL; the compiler accepts it and splices it in unchanged. The README promises refusal of "filter text that could change the query around it". | RB-3.1, RB-3.B1 | `expr.py:17, 34` | lead (accepted and spliced; no working payload built) |
| F-4 | **Fixed in vNEXT** (branch `fix/high-findings`, CLI-1.16): refused, exit 2, without `--item`; `RuleBase.script({})` unchanged (EMIT-2.12). `sparqlrules compile --script` (and `script({})`) on a `srul:forEach` rule set without `--item` exits 0 with the item variables unbound and no VALUES: run as written, it processes every item at once (the booking example accepts all pending requests in one pass). | CLI-1.16, EMIT-2.12 | `cli.py:69-72`, `emit.py:424-445` | lead |
| F-5 | **Fixed in vNEXT** (branch `fix/high-findings`, CONF-3.3): numbers compared by datatype and value; `aggregation` and `bindExpression/roundHalfAwayFromZero` re-worked by hand as decimals; rdflib's `-ROUND(x)` typed `xsd:integer` is a `[known_failures]` entry. The conformance comparison compares numbers by value across numeric datatypes, so a wrong result datatype passes (`bindExpression/arithmetic` still passes with its expected `9.0` changed to `xsd:integer` or `xsd:double`). This is a tolerance on the reference that R-3 says must be fixed in the spec: it is now (CONF-3), but whether to keep it is the developer's call. | CONF-3.B1 | `conformance.py:35, 54-55` | agent |
| F-6 | **Fixed in vNEXT** (branch `fix/high-findings`, VOC-5.23): their patterns name the data graph with `srul:inGraph`, and a test runs every example that carries data on its own file. `examples/example_aggregation_rule.trig` and `example_for_each_rule_set.trig` keep their data in a named graph but their patterns have no `srul:inGraph`, so run on their own data they derive nothing (70 → 70 and 125 → 125 quads); their comments and `examples/README.md` say they run. Tests only compile them. | VOC-5, VOC-3 | the two example files | lead |

## Medium

| # | Finding | Spec | Evidence |
|---|---|---|---|
| F-37 | Under the `srl` target, a computation that fails means something else: SPARQL-RL's `SET` drops the solution, `sparqlrules`' `BIND` keeps it and writes R without the value's triples (RUN-2.6). So SRL-1.2's "same meaning" fails for such a rule; `bindExpression/divide-by-zero` compiles under `srl` and differs. Found by the review of B-7 and B-11, 2026-11-30; how to resolve it is the developer's. | SRL-1 suspected bug 4 | draft §5, §6.5; reviewer |
| F-7 | A rewrite whose match is scoped by a graph variable can delete from a Construct output graph; neither the static check nor the run-time guard sees it. | RUN-3.5, RB-4.B1 | agent |
| F-8 | `Runner.run(for_each=False)` leaves the forEach pattern out of every member query: item variables L doesn't bind stay unbound (`forEach/graphs` copies nothing) and the pattern's `oneOf`/datatype restrictions are lost. | EMIT-1.7, RUN-1.17 | agent |
| F-9 | Items passed with `items=` run in the caller's order, unsorted, not de-duplicated, not checked against the forEach pattern (reversed `forEach/order` gives wrong balances; a repeated item runs twice). `items=[{}]` runs the members unrestricted. | RUN-1.16 | agent |
| F-10 | In an aggregating rule, a filter or outer negative condition that reads a matched variable adds it to GROUP BY (`SUM(?a)` with a filter on `?k` gives one total per kind), against the `srul:hasAggregation` scopeNote. | EMIT-1.17 | agent |
| F-11 | A blank-node forEach item written as a VALUES row is invalid SPARQL: a syntax error from the engine, not a `RuleError`; on Fuseki every member is written that way. | RUN-2.3, BE-3.11 | agent |
| F-12 | The rdflib backend refuses ("this rule base writes named graphs; run it on a Dataset") when only the *data* has named graphs; oxigraph runs the same job. | BE-1.13 | agent |
| F-13 | rdflib treats `"x"` and `"x"^^xsd:string` as different terms; oxigraph (and RDF 1.1) as the same: a rule constant `"x"` matches a typed string only on oxigraph. | BE-1.11 | lead |
| F-14 | rdflib's prepared-query cache is keyed by rule IRI for the backend's lifetime: a reused backend runs the old query for a changed rule with the same IRI. | BE-2.10 | agent |
| F-15 | Rule-set properties on a subject not typed `srul:RuleSet` are silently ignored: drop or misspell the type and the forEach set vanishes; rules run once in derived order. | RB-1.B1 | agent |
| F-16 | **Fixed in vNEXT** (branch `fix/high-findings`, RB-5.8): a ToFixpoint set accepts a later rule feeding an earlier one through its match patterns, if nothing it feeds feeds a closed read (RB-6.137); through a negative condition or a rewrite's deletion it is still refused; `script()` refuses a cascade. A `srul:ToFixpoint` rule set cannot hold the cascade the `srul:strategy` scopeNote promises (A x→y, B y→x is refused "whose output it reads"). | RB-5.B2 | agent |
| F-17 | A cyclic expression tree makes loading loop forever; a cyclic `rdf:rest` list raises rdflib's `ValueError`, not `RuleError`. | RB-3.B2 | agent |
| F-18 | ExpressionShape rejects a `bindExpression` that copies a variable, which BindingShape's message allows and the compiler compiles: `sparqlrules check` fails its shacl stage on a valid rule. | VOC-2.9, SHP-4.11 | agent |
| F-19 | A `skos:prefLabel` with a newline breaks the `#` comment header: rdflib's `parseUpdate` rejects the listing, and on Fuseki the rule fails every run. | EMIT-2.3, EMIT-2.11 | agent |
| F-20 | **Fixed in vNEXT** (branch `fix/unresolved-import`). `sparqlrules check` crashes with a traceback (exit 1) on an unresolved `owl:imports` or a rule file that is not valid TriG, instead of a FAIL line; later rulesets are not checked. Now an unresolved import is a FAIL line in `imports` (with a close match the vocabularies have), the stages that read the vocabulary fail as not checked, and an unparsable file fails its ruleset only (CLI-2.22, CLI-2.23); `tests/test_check.py`. | CLI-2.4, VAL-5.5 | agent |
| F-21 | `compile --item` makes every value an IRI, so a forEach set with a literal item variable cannot be compiled from the command line; the `--item` path compiles `rb.rules`, not `rb.steps` (archive steps, Construct clearing and the header disappear), and ignores unknown names. | CLI-1.15, CLI-1.16, EMIT-2.13 | agent |
| F-22 | `sparqlrules conformance /nonexistent` reports "0 cases" and exits 0, so a mistyped path in CI passes. | CLI-1.22 | agent |
| F-23 | Misspelt top-level tables in `sparqlrules.toml` are ignored: `[[checks]]` instead of `[[check]]` and the app's checks never run, yet `check` says ALL PASS. | APP-3.4 | agent |
| F-24 | Checks that pass vacuously: pytest never runs the conformance shapes check, and no pytest touches `SparqlRulesShapes.ttl` (only `verify.py`, which pytest does not run); `verify.py`'s `NoMode` needle matches another focus node; `test_examples` uses `match=""` for the invalid example. | CONF-3.B2, VOC-5.9, TEST-1.B1 | agent |
| F-25 | The comparison matches blank nodes by label, not isomorphism: an unchanged blank node from input to expected fails on both backends. Latent: no case uses one. | CONF-3.B3 | agent |
| F-26 | Variables: two `spat:variableText` values are not refused (one is picked); `"?x"` and `"$x"` are two variables but one SPARQL variable; `"$__s"` passes the `?__` reservation. | RB-1.B2, RB-2.B1 | agent |
| F-27 | The compiler accepts a `"?g"^^spat:var` literal as `srul:inGraph`, which the vocabulary, the shapes and a negative example say is invalid. | VOC-1.19, RB-1.B5 | agent |
| F-28 | A predicate variable is resolved from the reference data only, and a partial answer is treated as complete, so a dependency can be missed. | RB-5.B3 | code |
| F-30 | **Fixed on `feature/history`.** On Fuseki, a rewrite the runner applies itself (counted, `count=True`, a log, or any rule while a history is kept) did not delete a literal stored in another form than rdflib's (`"01"^^xsd:integer`, `"…Z"^^xsd:dateTime`): `from_json` rebuilt it normalized (`"1"`, `"…+00:00"`), `existing()` asked for that term, Fuseki did not hold it, and the deletion was dropped; the inserted copy was rewritten into rdflib's form. Found by the reviewer of `feature/history`, reproduced with `run(count=True)` and no history. Fixed by reading literals with `normalize=False` (BE-3.5); case `rewrite/non-canonical-literals`. | BE-3.5, RUN-2.7 | `fuseki.py:84-94` | reviewer |
| F-31 | A rewrite's interface (what it repeats in R to keep) counts as written when rules are ordered, so a rewrite and a rule whose negative condition reads that interface are refused as a cycle that is not there. Found moving an application's rules here (a "currently indicated unless withdrawn" assert and a "supersede the withdrawn indication" rewrite). Not fixed: the fix changes which rule bases are accepted and their derived order (R-7). | RB-5.B4 | `rulebase.py` `_dependencies` | lead |
| F-29 | **Fixed in vNEXT** (branch `fix/high-findings`, Q-27): the README and the note now say every backend rounds halves toward positive infinity, measured on all three (BE-1.12). `README.md` (backends table) and the warning text in `check.py:126-127` say rdflib's `ROUND` rounds halves away from zero, against the spec. On decimals, rdflib 7.6.0 and oxigraph 0.5.12 both give −2, 3, 0, 1 for −2.5, 2.5, −0.5, 0.5, the spec's answer, as BE-1.12 says; on doubles too (rdflib `0`, oxigraph `-0` for −0.5). Measured 2026-10-29. | BE-1.12 | lead |
| F-32 | **Fixed in vNEXT** (branch `findings/construct-clear-order`): a rule's own graphs are listed in IRI order (EMIT-2.11 item 3); `test_listing_orders_a_rules_construct_graphs`. The compiled listing writes a multi-graph Construct rule's "holds Construct output only" lines in `set` order, which follows Python's per-process string hashing: `multiConstruct/construct-two-graphs` prints `badges, staff` under 6 of `PYTHONHASHSEED` 0–7 and `staff, badges` under 2. `sparqlrules compile` output, and a `listing` golden file checked by `sparqlrules check`, can change from run to run with no change in the rules. Results are unaffected (the runner and `script()` clear in sorted order). Introduced with Q-9 (several construct patterns); recorded on 2026-11-28 at the developer's request and fixed the same day (Q-14). (`emit.py:541-545`, `rulebase.py:1028`.) | EMIT-2.11 (suspected bug 7) | lead |

## Low

Listed in the specs' "Suspected bugs" sections; in short:
- **CLI and app** (CLI-, APP-, LOC-, VAL-): non-editable install fails; lock hashes only `ontologies/` and
  `queries/`; bad input gives a traceback and exit 1 instead of exit 2; `GIST_CORE` never checked; negatives
  copy same-named rule files over each other; `expect` ignored for `stage = "shacl"`; a string where a list
  is expected is read per character; duplicate ruleset names; the `backend` setting is unused by every
  subcommand; `--unroll 0` drops ToFixpoint rules; gist core notes leak across rulesets; `endswith` version
  match; `--only "a, b"`; missing keys raise `KeyError`; archive refusal says `now=` not `--now`;
  `--now`/`--unroll` ignored without `--script`; `conformance` hard-codes gist core 14.1.0; `golden` also
  fails on the declared-order check; lock `dirty`/`unknown` comparisons.
- **Rule base** (RB-): `KeyError` for a template on an undeclared subject; naive vs zoned `dateTime` in
  `orderBy` raises `TypeError`; variable IRIs without `/` or `#` are refused; literal `oneOf` members in
  subject position dropped; an archive forces a rule set needlessly; the forEach pattern skips per-pattern
  checks; misleading messages; `bare()` doesn't escape newlines; **F-34**: which bad rule-set membership a
  refusal names changes between processes (RB-4.B8, found 2026-11-30, not fixed); **F-38**: `output_prefixes` takes
  rdflib's bindings, not the files', so a file's own `org:` (or any prefix rdflib binds by default) is
  renamed `org1:` and `PREFIX org:` names the W3C namespace; the SPARQL stays correct, the file's IRIs
  are written in full (RB-1.B7, found by the reviewer of Q-31 on 2026-12-08, not fixed).
- **Generation** (EMIT-): `"5"^^xsd:decimal` written as `5` (result typed `xsd:integer`); unused `construct()`
  writes GRAPH in a CONSTRUCT template; `script()` ignores a ToFixpoint rule set; `ADD SILENT` merges into an
  existing archive copy.
- **Runtime** (RUN-, BE-): **F-36**: rdflib's numeric datatypes differ from SPARQL's at the edges: `1e0 / 0`
  is an error (not `INF`), a float times an integer and an integer product past 64 bits are decimals
  (BE-1 suspected bug 6, BE-1.19, found 2026-11-30, not fixed); **F-35**: rdflib decodes a `\u` escape inside a constant's literal before parsing,
  so a constant holding a backslash and `u0022` means `"` on rdflib only (BE-1 suspected bug 5, found
  2026-11-30, not fixed); `maxIterations N` needs N+1 for N changes (maybe intended); Construct counts ignore
  the clear; literal results differ per backend with no documented tolerance; counts reported `None`;
  `flush()` in `finally` can hide the first error; Fuseki: timeouts escape as `TimeoutError`, IRIs not
  escaped, `count(ALL)` doubles with a union default graph.
- **Vocabulary and shapes** (VOC-, SHP-): range `xsd:positiveInteger` but positiveInteger refused; shapes and
  compiler disagree in both directions on strategies, `maxIterations` and aggregation; `targetClass` shapes
  skip untyped nodes; `example_rule_invalid.trig` does not violate "exactly one constraint" each.
- **Conformance** (CONF-, TEST-): crashes abort the CLI run without a summary; known failures keyed by
  backend only; unknown `case.toml` keys and misspelt backend keys ignored; mismatch detail capped at 3+3.
- **Triple terms** (TT-): **F-33** (**fixed in vNEXT**, Q-16: the text now announces `VERSION "1.2"`), under `sparql11` a `srul:forEach` item whose value is a triple term
  (bound from the data) is written into `compile`'s and the script's VALUES row as `<<( … )>>` with no
  `VERSION` line, which is not SPARQL 1.1; the runner's results are right on oxigraph and rdflib (measured
  2026-11-29). TT-1 suspected bug 1. Two more, found by the review of 2026-11-30 and **fixed in vNEXT**: a
  triple-term `srul:orderBy` key crashed `sort_items` (TT-1 bug 2), and on rdflib an aggregating rule given a
  triple-term item failed with a parser error, now refused (TGT-1-E3, TT-1 bug 3).

## Documentation that disagrees with the code

- `CLAUDE.md` says `compile` downloads gist core; it never locates the vocabularies (CLI-1).
- `validation/conformance/README.md` says "both backends"; there are three (CONF-2.B4).
- Stale example comments: `example_rule.trig:100-102`, `example_rewrite_rule.trig:91-92`,
  `example_aggregation_rule.trig:18-19` (VOC-5).
- scopeNotes: `inGraph` (literal variables), `forEach` (members with no item variable), `filterText`
  ("no PREFIX lines"); SparqlPatterns' `hasSlotValue` note (RB-1.B5, RB-4.B7, RB-3.B6, RB-2.B7). The last is
  in SparqlPatterns (R-20).

## Test gaps (R-3)

From the coverage matrix (`testing/coverage-matrix.md`) and each spec's Testing section:
- No test calls `cli.main`; `check.py`, `manifest.py`, `validate.py`, `testing.py`, `vocab.pins`,
  `write_lock` and the gist core download are untested (CLI-, APP-, LOC-, VAL-, TEST-4).
- The compiled update text runs against the reference only on Fuseki, which is skipped without
  `$SPARQLRULES_FUSEKI_TEST`; the `allegrograph` dialect is never executed (CONF-3, EMIT-2).
- About 118 `RuleError` sites against about 49 refusal tests; every `expr.py` refusal is untested (RB-6).
- No vocabulary-level conformance case for `srul:sourceReference`, `gist:isFirstMemberOf`, several match
  patterns or negative conditions, `filterExpression` functions other than `lessThan`, rewrite with
  `inGraph`, rewrite under ToFixpoint.
- No test cites requirement IDs yet (R-3); no strict xfail exists yet.
