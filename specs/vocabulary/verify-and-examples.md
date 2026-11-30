# VOC-5 — `validation/verify.py` and the vocabulary examples

## Purpose

`validation/verify.py` is the vocabulary's own check: it parses the ontology, the shapes and the
examples, validates the good examples (must conform) and the bad one (must fail with each expected
finding), runs the derived-interface queries, and checks that each single-feature example does what
its comments say. `examples/*.trig` are the worked examples it checks. This file specifies the
script's behaviour and output exactly, and the content contract of the examples.

## Requirements

### Running verify.py

- **VOC-5.1** `[since v0.1.0]` Invocation: `python3 validation/verify.py` (or
  `.venv/bin/python validation/verify.py`), from any working directory; needs `rdflib` and
  `pyshacl`. It takes no arguments. It suppresses all Python warnings
  (`warnings.filterwarnings("ignore")`). `ROOT` is the parent of `validation/`.
- **VOC-5.2** `[since v0.1.0]` File lookup `p(name)`: the first existing file among
  `ROOT/ontologies/name`, `ROOT/examples/name`, `ROOT/examples/lab-safety/name`, `ROOT/queries/name`;
  otherwise it raises `FileNotFoundError("{name} is not in any of ontologies/, examples/,
  examples/lab-safety/, queries/ under {ROOT}")`.
- **VOC-5.3** `[since v0.1.0]` Output: each section starts with a blank line and a header (exact
  headers in Specifications). Each check prints one line `"  PASS  {label}"` or `"  FAIL  {label}"`,
  followed by `"  {detail}"` when a detail is given (two spaces between label and detail). Any FAIL
  sets the global result to failed; checks continue. The last line is `ALL CHECKS PASSED` or
  `FAILURES ABOVE`, preceded by a blank line; exit status 0 or 1 respectively. An uncaught
  exception (outside section 1's try) aborts with a traceback and a non-zero status, without the
  final line.
- **VOC-5.4** `[since v0.1.0]` **§1 parsing**: each of 16 files is parsed (TriG into an
  `rdflib.Dataset`, Turtle into a `Graph`) and passes when its triple count (summed over all contexts
  for TriG) is at least the minimum in the table below; the detail is `"{n} triples"`. A parse
  exception is caught and reported as FAIL with the first 90 characters of the exception text.
- **VOC-5.5** `[since v0.1.0]` **§1b**: `SparqlRuleDefinitions.ttl` has no subject typed
  `srul:Rule`; label `no srul:Rule instances in the vocabulary`, detail `found [<local names>]`
  on failure. Only `Rule` is checked.
- **VOC-5.6** `[since v0.1.0]` **§2**: in `example_rule.trig` the named graph
  `http://example.org/rules/PersonToEmployee_L` holds exactly 4 triples (`L graph populated`) and
  `…_R` exactly 2 (`R graph populated`); detail `"{n} triples"`.
- **VOC-5.7** `[since v0.1.0]` **Shapes graph**: `SparqlRulesShapes.ttl` plus
  `{SPARQLPATTERNS_DIR or ROOT/../SparqlPatterns}/ontologies/SparqlPatternsShapes.ttl`. If the latter is
  missing, it prints `  NOTE  {path} not found -- SparqlVariable/TemplateSlot/LiteralVariable
  shapes will not be checked; clone SparqlPatterns as a sibling of this repo to get full coverage.`
  and continues with this repo's shapes only.
- **VOC-5.8** `[since v0.1.0]` **§3**: each of 12 good examples (list below), parsed as TriG into a
  plain `rdflib.Graph` (which keeps only the **default graph**), must conform
  (`pyshacl.validate(g, shacl_graph=shapes, allow_warnings=True)`); label `"{file} conforms"`, detail
  on failure the first line of the report text, truncated to 200 characters.
- **VOC-5.9** `[since v0.1.0]` **§4**: `example_rule_invalid.trig` (default graph only) must not
  conform (`example_rule_invalid.trig is rejected`). Then, for each of 35 expected findings, the
  report **text** must contain a needle (table below); label `"caught: {label}"`. Then each of 23
  focus nodes must appear as an `sh:focusNode` anywhere in the results graph (including nested
  `sh:detail` results); label `"caught by focus node: {node}"`; nodes resolve to
  `http://example.org/badrules/{node}`, except `_P_1` → `http://example.org/badrules/var/_P_1`.
  Finally it prints `"        ({k} violations reported)"` where k counts `Constraint Violation` in
  the text (61 at the time of writing).
- **VOC-5.10** `[since v0.1.0]` **§5 derived interface I — members**: runs
  `queries/derived_interface.rq` on a `Dataset` with `default_union = True`; rows reduced to
  (local name of `?rule`, local name of `?sharedVariable`). Expected exactly
  `{("PersonToEmployee", "_Person_1")}` for `example_rule.trig` and `{("BadVariable", "_D_1")}` for
  `example_rule_invalid.trig`. Prints `"    {file}"` then `"       {rule:18} I contains {var}"` per
  row; label `"interface members in {file}"`, detail on failure `"got {sorted rows}"`.
- **VOC-5.11** `[since v0.1.0]` **§6 derived interface I — empty**: runs `queries/empty_interface.rq`;
  expected local names: none for `example_rule.trig` and for `example_multi_match_rule.trig` (a
  match pattern that only narrows is not an empty interface), and exactly these 20 for
  `example_rule_invalid.trig`: `NoMode, InstructionOnR, TwoConstructs, EmptyInterface, BadStrategy,
  BadBudget, InstructionOnNac, EmptyFilter, FilterClause, NoBindText, BindClause, LiteralBinding,
  ResourceBinding, ConstructNoGraph, ConstructToFixpoint, BothValues, UnknownFunction,
  NoAggregateFunction, AggregateToFixpoint, BothFilters` (most have no pattern graphs at all, which
  also counts as empty). Prints `"       {rule:18} <-- EMPTY I"` per row or `"       (none)"`;
  label `"empty-I rules in {file}"`, detail `"got {sorted}, expected {sorted}"`.
- **VOC-5.12** `[since v0.1.0]` **§7 minting** (`example_minting_rule.trig`): exactly one subject of
  `spat:iriTemplate` (detail = list of local names); then, for it: template matches
  `^[a-zA-Z][a-zA-Z0-9+.-]*:`; does not start with `http://example.org/rules/`; has no two slots
  separated only by `[A-Za-z0-9._~-]*` (`\}[A-Za-z0-9._~-]*\{`); the set of `{slot}` names
  (`\{([a-zA-Z_][a-zA-Z0-9_]*)\}`) equals the set of `spat:slotName`s of its `spat:hasSlot`s; the
  variable does not occur (as subject or object) in the first rule's L graph and does occur in its R
  graph. Labels: `exactly one minted variable`, `template is an absolute IRI`, `template mints into
  a data namespace, not the rules namespace`, `slots are not separated by unreserved characters
  only`, `every {slot} in the template is bound` (detail `template has […], bound […]`), `minted
  variable does not appear in L`, `minted variable does appear in R`.
- **VOC-5.13** `[since v0.1.0]` **§7c rewrite** (`example_rewrite_rule.trig`, rule
  `http://example.org/rules/FlattenIdentifier`): with Lt, Rt the triple sets of L and R and I = Lt∩Rt:
  `I is non-empty` (|I| = 1, detail `"{n} triple(s)"`), `the person's type assertion is preserved`
  (`(v:_P rdf:type gist:Person) ∈ I`, `v:` = `http://example.org/rules/var/`), `L \ I is what gets
  deleted` (|Lt−Rt| = 3), `R \ I is what gets added` (|Rt−Lt| = 1), `the identifier node appears
  only in L` (`v:_I`).
- **VOC-5.14** `[since v0.1.0]` **§7d NAC** (`example_nac_rule.trig`, rule `…/rules/AssignReview`):
  `the rule declares one negative condition`; `the minted variable is absent from L`; `the minted
  variable is constructed in R`; `the negative condition guards the minted variable` (`v:_Task`);
  `strategy is ToFixpoint`; `a fixpoint budget is stated`.
- **VOC-5.15** `[since v0.1.0]` **§7e oneOf** (`example_oneof_rule.trig`, rule
  `…/rules/ComplianceChecks`, variable `v:_Reg`): `the enumerated variable is absent from L (so it
  generates)`; `the enumerated variable is used in R`; `the enumeration has three members` (detail
  sorted members, `['EU', 'JP', 'US']`); `the enumeration is not empty`; `a template slot is fed by
  the enumerated variable` (a `spat:hasSlotValue` of `v:_Check`'s slots is `v:_Reg`).
- **VOC-5.16** `[since v0.1.0]` **§7f aggregation** (`example_aggregation_rule.trig`, rule
  `http://example.org/orderrules/OrderTotals`, `OV:` = `…/orderrules/var/`): `the rule declares two
  aggregations`; `both fold the line amount` (`aggregatesVariable` set = {`OV:_amount`}); `the mean
  is an expression tree, not bindText`; `the tree reads both totals` (first arg of the outer tree is
  a tree whose args are exactly `[OV:_total, OV:_lines]`); `R does not read the folded variable`
  (`"?amount"^^spat:var` not in R); `a rule that aggregates is applied once`.
- **VOC-5.17** `[since v0.1.0]` **§7g forEach** (`example_for_each_rule_set.trig`, `BR:` =
  `http://example.org/bookingrules/`): `the set names its items and orders them by arrival`
  (`BR:Bookings srul:forEach BR:Bookings_Items` and `orderBy` = `[BV:_arrival]`); `the order
  variable is bound by the item pattern` (`"?arrival"^^spat:var` is an object in the item graph);
  `the item variable is shared with both member rules` (`BV:_Req` in L of `BR:Accept` and
  `BR:Reject`); `both members filter with trees, not text` (every condition has a
  `filterExpression` and the file has no `srul:filterText` at all); `accept and reject test
  complementary conditions` (sorted function local names = `["_Function_lessThan",
  "_Function_lessThanOrEqual"]`).
- **VOC-5.18** `[since v0.1.0]` **§7b** (printed after §7g): `example_rule.trig` has no subject of
  `spat:iriTemplate` (`no iriTemplate on a matched variable`).
- **VOC-5.19** `[since v0.1.0]` **§8 lab-safety**: `data.trig`, `01-flag-elevated-alt.trig`,
  `02-open-safety-review.trig`, `lab-safety.trig` parsed together into one `Graph` must conform
  (`lab-safety rules and set conform`); the members of
  `http://example.org/labsafety/rules/NightlyLabSafety` ordered by `gist:sequence` are
  `["FlagElevatedALT", "OpenSafetyReview"]` (`the set flags before it reviews`); the
  `filterText`s of `FlagElevatedALT` are exactly `["?value > 3 * ?uln"]` (`the threshold is a strict
  comparison of two bound values`); `…/rules/var/_Review` has a `spat:iriTemplate` ending
  `/review/{subject}` (`reviews are minted per subject, not per result`).

### Examples

- **VOC-5.20** `[since v0.1.0]` `examples/` holds 13 `*.trig` files: 12 good single-feature examples
  and `example_rule_invalid.trig`, plus `lab-safety/`. Every good example conforms to both shape
  files (VOC-5.8) and is compiled by `tests/test_examples.py` (`COMPILES`; `test_every_example_is_listed`
  requires the set of `*.trig` names to equal `COMPILES ∪ {example_rule_invalid.trig}`), and
  `example_rule_invalid.trig` is refused by the compiler (`test_example_is_refused`, any message).
- **VOC-5.21** `[since v0.1.0]` Example conventions (examples/README.md): variables live in their
  own namespace `<rules namespace>var/`, prefix `v:` (the compiler treats an undeclared IRI there as
  a misspelt variable); every `"?x"^^spat:var` is declared as a `spat:LiteralVariable` (also typed
  `spat:SparqlVariable`) with the same `spat:variableText` and a `spat:requiresDatatype`; a
  pattern with no `srul:inGraph` matches the default graph only.
- **VOC-5.22** `[since v0.1.0]` `example_rule_invalid.trig` (prefix `:` = `http://example.org/badrules/`,
  `v:` = `…/badrules/var/`) holds one deliberately broken construct per entry in the table below.
  Its header says each rule violates exactly one constraint; in fact the run reports 61 results for
  39 listed findings (see Suspected bugs).
- **VOC-5.23** `[since vNEXT]` (F-6, Q-27) **An example that carries its own data derives from it.** Run on
  its own file (`Runner(RuleBase([f]), backend).load(f.read_text())`, then `run()`), each of the six
  examples that hold data beside their rules adds at least one triple without a blank node:
  `example_aggregation_rule.trig`, `example_archiving_rule.trig`, `example_binding_rule.trig`,
  `example_for_each_rule_set.trig`, `example_graph_rule.trig`, `example_minting_function_rule.trig`.
  The two whose header works out a result give that result, worked by hand from their data:
  - aggregation: `ex:o1` total 65, line count 3, mean line 22 (65 / 3 rounded half away from zero);
    `ex:o2` 7, 1 and 7; `ex:o3`, which has no lines, nothing;
  - for-each: `ex:r1`, `ex:r2` and `ex:r4` accepted, `ex:r3` rejected, none left pending, and
    `ex:gala` with 0 seats left.
  Their data is in a named graph, so their patterns name it with `srul:inGraph`; the aggregation
  writes its totals to the default graph, and the for-each set rewrites the data graph in place.

## Specifications

### Section headers (exact, in print order)

`1. parsing` · `1b. the vocabulary declares no instances of its own terms` · `2. named graphs land
where authored` · `3. SHACL -- good examples must conform` · `4. SHACL -- bad example must FAIL, with
the expected findings` · `5. derived interface I -- members` · `6. derived interface I -- empty, the
modelling-error case` · `7. minting example -- the template is bound and self-consistent` ·
`7c. the rewrite example preserves what it means to preserve` · `7d. the NAC example guards its own
mint` · `7e. oneOf generates rather than constrains, and the same VALUES does both` · `7f. the
aggregation example folds, then computes from the fold` · `7g. the for-each example orders its items
and decides each with trees` · `7b. the good non-minting example has no templates left` · `8. the
lab-safety rule set -- a realistic, ordered, filtered job`.

### §1 parse minimums

| File | Format | Min triples | Observed |
|---|---|---|---|
| `SparqlRuleDefinitions.ttl` | turtle | 40 | 361 |
| `SparqlRulesShapes.ttl` | turtle | 15 | 342 |
| `example_rule.trig` | trig | 20 | 30 |
| `example_minting_rule.trig` | trig | 20 | 39 |
| `example_rewrite_rule.trig` | trig | 20 | 28 |
| `example_nac_rule.trig` | trig | 20 | 39 |
| `example_oneof_rule.trig` | trig | 20 | 54 |
| `example_graph_rule.trig` | trig | 20 | 21 |
| `example_aggregation_rule.trig` | trig | 40 | 70 |
| `example_for_each_rule_set.trig` | trig | 60 | 125 |
| `example_archiving_rule.trig` | trig | 20 | 37 |
| `example_rule_invalid.trig` | trig | 30 | 308 |
| `data.trig` | trig | 40 | 44 |
| `01-flag-elevated-alt.trig` | trig | 15 | 34 |
| `02-open-safety-review.trig` | trig | 25 | 48 |
| `lab-safety.trig` | trig | 10 | 13 |

Not in this list: `example_multi_match_rule.trig`, `example_binding_rule.trig`,
`example_minting_function_rule.trig` (they are parsed only in §3).

### §3 good examples (in order)

`example_rule.trig`, `example_minting_rule.trig`, `example_rewrite_rule.trig`, `example_nac_rule.trig`,
`example_oneof_rule.trig`, `example_graph_rule.trig`, `example_multi_match_rule.trig`,
`example_binding_rule.trig`, `example_minting_function_rule.trig`, `example_aggregation_rule.trig`,
`example_for_each_rule_set.trig`, `example_archiving_rule.trig`, `example_multi_construct_rule.trig`
[since vNEXT], `example_pattern_id_rule.trig` [since vNEXT: VOC-1.22].

### §4 expected findings (label → needle searched in the report text)

| Label | Needle |
|---|---|
| missing rewriteMode | `NoMode` |
| instructionText on R | `InstructionOnR_R` |
| bad variableText | `not a variable` |
| bad iriTemplate | `:_D_<id>` |
| template with no slot | `at least one slot` |
| slot with no name | `naming the slot` |
| relative template | `must expand to an absolute IRI` |
| ambiguous slot separator | `merge two things into one node` |
| unknown strategy | `must be srul:Once or srul:ToFixpoint` |
| zero maxIterations | `cannot be satisfied by any run` |
| instructionText on a NAC | `not expressible as a NAC` |
| empty oneOf list | `could never fire` |
| oneOf plus iriTemplate | `one says its value is enumerated` |
| literal slot value | `no longer accepted` |
| literal graph scope | `No literal can name a graph` |
| blank filterText | `exactly one non-blank srul:filterText` |
| filterText is a clause | `is an expression, not a clause` |
| blank bindText | `exactly one non-blank srul:bindText` |
| bindText is a clause | `the engine supplies BIND` |
| literal bindsVariable | `names exactly one srul:bindsVariable, by IRI` |
| template spelled twice | `not both: they are two spellings of one template` |
| function with no local part | `exactly one spat:localTemplate` |
| slot in a namespace | `with no {slot} in it` |
| bindText and bindExpression | `one, not both and not neither` |
| unknown function | `one of the srul:Function members` |
| aggregation with no function | `exactly one srul:aggregateFunction` |
| aggregation run to fixpoint | `must state srul:strategy srul:Once` |
| orderBy without forEach | `A srul:orderBy with no srul:forEach orders nothing` |
| forEach without orderBy | `states exactly one non-empty srul:orderBy list` |
| filterText and filterExpression | `srul:filterText or one srul:filterExpression` |
| Construct with no output graph | `needs a srul:inGraph naming that graph` |
| Construct run to a fixpoint | `computes f(G) once` |
| archive with no source | `names exactly one graph to copy` |
| archive template slot | `whose only slot is {timestamp}` |

Twelve needles depend on SparqlPatterns' `SparqlPatternsShapes.ttl`: the eleven messages `not a
variable`, `at least one slot`, `naming the slot`, `must expand to an absolute IRI`, `merge two
things into one node`, `could never fire`, `one says its value is enumerated`, `no longer accepted`,
`not both: they are two spellings…`, `exactly one spat:localTemplate`, `with no {slot} in it`, and
`:_D_<id>`, which appears in the text only as the value node of a SparqlPatternsShapes result.

§4 focus nodes: `EmptyFilter_F`, `FilterClause_F`, `EmptySet`, `UnplacedSet`, `OrdersAPattern`,
`NoBindText_B`, `BindClause_B`, `LiteralBinding_B`, `ResourceBinding_B`, `ConstructNoGraph`,
`ConstructToFixpoint`, `ArchiveNoSource`, `ArchiveBadTemplate`, `_P_1`, `_MintingFunction_noLocal`,
`_MintingFunction_slotInNamespace`, `BothValues_B`, `UnknownFunction_E`, `NoAggregateFunction_A`,
`AggregateToFixpoint`, `OrderWithoutItems`, `ItemsWithoutOrder`, `BothFilters_F`.

### Good examples

| File | Rule / set IRIs | Mode / strategy | Teaches |
|---|---|---|---|
| `example_rule.trig` | `:PersonToEmployee` | Construct (R in `<http://example.org/hr/employees>`) | L, R, variables as typed individuals, I = {`v:_Person_1`} |
| `example_minting_rule.trig` | `:PersonToEmployeeRecord` | Assert | `spat:iriTemplate "http://example.org/hr/employee/{id}"` fed by `v:_idText` |
| `example_minting_function_rule.trig` | `:MintHolding`, `:LabelHolding` | Construct, Once; both write `<http://example.org/mf/graph/holdings>` | `spat:isMintedBy` a shared `spat:MintingFunction` (`namespace "http://example.org/mf/data/"^^xsd:anyURI`, `localTemplate "_Holding_{sym}"`) |
| `example_binding_rule.trig` | `:MintHolding` | Construct, Once | four chained `bindText` bindings declared out of order; mint from `v:_key` |
| `example_rewrite_rule.trig` | `:FlattenIdentifier` | Rewrite | I by repetition; L∖I deleted |
| `example_nac_rule.trig` | `:AssignReview` | Assert, ToFixpoint, `maxIterations 10` | NAC guarding a mint |
| `example_oneof_rule.trig` | `:ComplianceChecks` | Assert, ToFixpoint, `maxIterations 5` | `spat:oneOf ( "EU" "US" "JP" )` as generator feeding a two-slot mint |
| `example_graph_rule.trig` | `:PerBook` | Assert, Once | `srul:inGraph v:_Book` (graph variable) on L and NAC |
| `example_multi_match_rule.trig` | `:MatchTradeToHolding` | Assert, Once | three match patterns in three constant graphs; R in `<…/trading/graph/work>` |
| `example_aggregation_rule.trig` | `<http://example.org/orderrules/OrderTotals>` | Assert, Once | sum + count, `bindExpression` tree, `srul:sourceReference` |
| `example_for_each_rule_set.trig` | set `BR:Bookings`; `BR:Accept`, `BR:Reject` | Rewrite, Once; set Once | `forEach`/`orderBy`, `filterExpression`, `bindExpression` |
| `example_archiving_rule.trig` | set `:Nightly`; `:KeepPrices` (archive, seq 1), `:PublishPrices` (Construct, seq 2) | — | `srul:ArchivingRule` before a refresh |

(`:` = `http://example.org/rules/` unless noted.)

### `example_rule_invalid.trig` negative cases

| Node (`:`/`v:` badrules) | Intended violation | Shape file |
|---|---|---|
| `:NoMode` | no `srul:rewriteMode` | Rules |
| `:InstructionOnR_R` | `spat:instructionText` on R | Rules |
| `:TwoConstructs` | a Construct rule with two construct patterns, the second with no `srul:inGraph` (SHP-4.4, checked by focus node) [changed vNEXT: was "two construct patterns", now legal] | Rules |
| `:TwoIds_P` [since vNEXT] | a pattern with two `gist:idText` values (SHP-4.25, checked by focus node) | Rules |
| `v:_D_1` | `variableText "not a variable"`; `iriTemplate ":_D_<id>"` | Patterns |
| `:EmptyInterface` | L and R share no variable (for `empty_interface.rq`) | query |
| `v:_G_1` | template with no slot | Patterns |
| `v:_H_1` | slot with no `slotName` | Patterns |
| `v:_I_1` | relative template `_Employee_{id}` | Patterns |
| `v:_J_1` | slots separated by `_` | Patterns |
| `:BadStrategy` | `strategy <http://example.org/NotAStrategy>` | Rules |
| `:BadBudget` | `maxIterations 0` | Rules |
| `<http://example.org/rules/InstructionOnNac_N>` | instructionText on a NAC (note: `rules/`, not `badrules/`) | Rules |
| `v:_K_1` | `oneOf ( )` | Patterns |
| `v:_L_1` | `oneOf` and `iriTemplate` | Patterns |
| `v:_M_1` | slot value `"?idText"^^spat:var` | Patterns |
| `:LiteralScope_L` | `inGraph "?_Book"^^spat:var` | Rules |
| `:EmptyFilter_F` / `:FilterClause_F` | `filterText "   "` / `"FILTER(?a < ?b)"` | Rules |
| `:NoBindText_B` / `:BindClause_B` | no value / `bindText "BIND(MD5(?x) AS ?y)"` | Rules |
| `:LiteralBinding_B` / `:ResourceBinding_B` | `bindsVariable "?y"^^spat:var` / a non-LiteralVariable | Rules |
| `:ConstructNoGraph` / `:ConstructToFixpoint` | Construct R without `inGraph` / Construct `ToFixpoint` | Rules |
| `:ArchiveNoSource` / `:ArchiveBadTemplate` | no `archivesGraph` / template slot `{when}` | Rules |
| `v:_P_1` | both `iriTemplate` and `isMintedBy` | Patterns |
| `:_MintingFunction_noLocal` / `:_MintingFunction_slotInNamespace` | no `localTemplate` / `{tenant}` in `namespace` | Patterns |
| `:EmptySet` / `:UnplacedSet` / `:OrdersAPattern` | no members / member without `sequence` / member orders a pattern | Rules |
| `:BothValues_B` / `:UnknownFunction_E` | text and tree / `function ex:power` | Rules |
| `:NoAggregateFunction_A` / `:AggregateToFixpoint` | no `aggregateFunction` / aggregating rule ToFixpoint | Rules |
| `:OrderWithoutItems` / `:ItemsWithoutOrder` / `:BothFilters_F` | `orderBy` alone / `forEach` alone / text and tree | Rules |

## Errors and warnings

| Where | Level | Exact text |
|---|---|---|
| unknown file name | exception | `{f} is not in any of ontologies/, examples/, examples/lab-safety/, queries/ under {ROOT}` |
| SparqlPatterns shapes missing | note (continues) | `  NOTE  {path} not found -- SparqlVariable/TemplateSlot/LiteralVariable shapes will not be checked; clone SparqlPatterns as a sibling of this repo to get full coverage.` |
| any failed check | `  FAIL  {label}[  {detail}]` | exit 1, final `FAILURES ABOVE` |
| all passed | — | final `ALL CHECKS PASSED`, exit 0 |

## Usage

```bash
.venv/bin/python validation/verify.py                 # sibling ../SparqlPatterns
SPARQLPATTERNS_DIR=/path/to/SparqlPatterns python3 validation/verify.py
```

## Implementation map

| ID | Where |
|---|---|
| VOC-5.1–5.3 | `validation/verify.py:15-47`, `397-398` |
| VOC-5.4 | `verify.py:49-72` |
| VOC-5.5 | `verify.py:74-84` |
| VOC-5.6 | `verify.py:86-92` |
| VOC-5.7 | `verify.py:99-107` |
| VOC-5.8 | `verify.py:109-118` |
| VOC-5.9 | `verify.py:120-176` |
| VOC-5.10 | `verify.py:178-193`; `queries/derived_interface.rq` |
| VOC-5.11 | `verify.py:195-217`; `queries/empty_interface.rq` |
| VOC-5.12–5.18 | `verify.py:219-365` |
| VOC-5.19 | `verify.py:367-395` |
| VOC-5.20 | `examples/*.trig`, `examples/README.md`; `tests/test_examples.py` `COMPILES`, `REFUSED` |
| VOC-5.21 | `examples/README.md` "Conventions the compiler relies on" |
| VOC-5.22 | `examples/example_rule_invalid.trig` |
| VOC-5.23 | `examples/example_aggregation_rule.trig`, `examples/example_for_each_rule_set.trig` (`srul:inGraph`); `tests/test_examples.py` `test_an_example_derives_from_its_own_data`, `test_the_worked_examples_give_their_worked_results` |

## Testing

`verify.py` is itself the test of VOC-1–3 and SHP-4; nothing tests verify.py. It is **not** run
by `pytest` (CLAUDE.md: "everything below except verify.py"). At the time of writing it prints
`ALL CHECKS PASSED` and exits 0.

| ID | Verified by |
|---|---|
| VOC-5.1–5.19 | **No test** (behaviour observed by running the script). |
| VOC-5.20 | `tests/test_examples.py::test_every_example_is_listed`, `test_example_compiles`, `test_listing_and_script_are_each_one_request`, `test_example_is_refused`. |
| VOC-5.21 | Indirect: `test_example_compiles` (the compiler would refuse an undeclared variable). |
| VOC-5.22 | verify.py §4, §5, §6. |

## Suspected bugs

1. **Fixed in vNEXT (VOC-5.23, F-6).** **Two examples never match their own data** (`examples/example_aggregation_rule.trig:38,71-72`,
   `examples/example_for_each_rule_set.trig:33,49,77,104`). Their data sits in named graphs
   (`<http://example.org/orders/data>`, `<http://example.org/booking/data>`) but their patterns have
   no `srul:inGraph`, so they read the default graph only. Scenario: `Runner(RuleBase([f]),
   "oxigraph").load(f.read_text()); run(count=True)` gives 0 triples for `OrderTotals` and no items
   for `Bookings`, while the comments promise totals for o1/o2 and r3 rejected, and
   `examples/README.md` marks both "runs". `tests/test_examples.py` only compiles them, so this goes
   unnoticed. Medium.
2. **`caught: missing rewriteMode` passes vacuously** (`verify.py:125`). The needle `NoMode` also
   occurs in `Value Node: :NoMode_L` of the `OrdersAPattern` result. Scenario: delete the
   `rewriteMode` property shape from `RuleShape`; the check still prints PASS. (The same weakness
   applies, less clearly, to `InstructionOnR_R`.) Low–medium.
3. **The invalid example's "exactly one constraint each" claim is false**
   (`example_rule_invalid.trig:4-6`, `83-85`). 61 results vs 39 listed: the 13 Construct rules
   without an R `inGraph` (`InstructionOnR`, `TwoConstructs`, `BadVariable`, `EmptyInterface`,
   `EmptyFilter`, `FilterClause`, `NoBindText`, `BindClause`, `LiteralBinding`, `ConstructToFixpoint`,
   `BothValues`, `UnknownFunction`, `BothFilters`) also fail ConstructModeShape; `v:_N_1`/`v:_N_2`
   lack `spat:requiresDatatype`; `v:_D_1` has 4 results; `OrderWithoutItems`/`ItemsWithoutOrder`
   also fail RuleSetShape (no members); `:EmptyInterface`, said to pass SHACL, does not. Scenario: a
   regression that drops one intended finding is masked by the extra ones only where a needle is
   unspecific (see 2). Low.
4. **Three examples skipped by §1** (`verify.py:50-65`): `example_multi_match_rule.trig`,
   `example_binding_rule.trig`, `example_minting_function_rule.trig`. Scenario: a TriG syntax error
   in one of them is not reported as `FAIL`; §3's unguarded `g.parse` raises, verify aborts with a
   traceback and never prints the remaining sections or the final line. Low.
5. **The NOTE implies SparqlPatterns is optional, but verify cannot pass without it**
   (`verify.py:102-107`). Scenario: no `../SparqlPatterns` → NOTE, then the 12 §4 needles that depend on
   `SparqlPatternsShapes.ttl` and focus nodes `_P_1`, `_MintingFunction_*` FAIL → `FAILURES ABOVE`.
   Low.
6. **Stale or wrong comments in examples**: `example_aggregation_rule.trig:18-19` "Compiles to:
   CONSTRUCT { … }" for an Assert rule; `example_rule.trig:100-102` cites a nonexistent
   "NonEmptyInterfaceShape warning"; `example_rewrite_rule.trig:91-92` says NAC vocabulary "does not
   exist yet". Low.
7. **Section 7b is printed after 7g** (`verify.py:359`), out of label order. Cosmetic. Low.
