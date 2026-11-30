# RB-4 Rule base: modes, strategies, Construct outputs, rule sets, forEach and steps

Retrofit specification of what `RuleBase` decides about each rule's mode and strategy. It
covers the graphs a Construct rule owns, `srul:RuleSet` membership, `srul:forEach` items,
`srul:ArchivingRule` steps, and the final `steps` list. Exact refusal texts are in
`rulebase-refusals.md` (RB-6). The dependency analysis and order are in `rulebase-ordering.md`
(RB-5).

## Purpose

To fix, before anything runs, what each step does, how often, and in which order. It refuses
combinations whose outcome would depend on how many times, or how many items, a step is
repeated.

## Requirements

### Modes and strategies

- **RB-4.1** [since v0.1.0] Modes: `srul:_RewriteMode_assert` (adds R), `_rewrite` (deletes
  L∖I, adds R∖I) and `_construct` (writes a graph of its own). The rule base works out what a
  rewrite deletes with `Emitter.rewrite_templates(r)`. It returns `(L∖I, R∖I)`, each as a list
  of `(scope, [triples])` grouped by scope in first-seen order. Here I is the set of
  `(scope, triple)` pairs that occur identically, variables included, in some match pattern
  and in R (in any construct pattern [changed vNEXT: VOC-1.21]). A match triple in another graph is not in I. The deleted groups count as writes
  (RB-5.1, RB-4.5, RB-4.13).
- **RB-4.2** [since v0.1.0] Strategy of a rule or of the set (`_strategy(s, label)`):
  - `srul:strategy` is single-valued and defaults to `srul:Once`; it must be `srul:Once` or
    `srul:ToFixpoint` (RB-6.14);
  - `srul:ToFixpoint` requires `srul:maxIterations` (RB-6.15);
  - `srul:Once` with `srul:maxIterations` is refused (RB-6.16);
  - the limit must be an `xsd:integer` literal that is not a boolean (RB-6.12), and at least 1
    (RB-6.13).

  The result is `(strategy, int or None)`.
- **RB-4.3** [since v0.1.0] `_integer(v, label, what, least=None)` accepts a `Literal` whose
  `toPython()` is an `int` and not a `bool`, with datatype `xsd:integer` (or none). Anything
  else, `xsd:int` or a plain `"3"` for example, raises RB-6.12.

### Construct outputs

- **RB-4.4** [since v0.1.0] For every rule, `graph_reads` is the set of `_graph(scope)`
  (RB-5.3) over the match and negative patterns that have a scope. The default graph is never
  in it. For each Construct rule, in rule order:
  - each construct pattern's scope must be a constant IRI, so `None` or a variable is refused
    (RB-6.84);
  - its strategy must be `srul:Once` (RB-6.85);
  - no construct pattern's scope may be in its own `graph_reads` (RB-6.86).

  Only an exact constant match counts for the last check. Then `clears` is the set of the
  construct patterns' scopes [changed vNEXT: was `{R's scope}`; several construct patterns,
  VOC-1.21]. The checks run in that order, each over the construct patterns in IRI order.
- **RB-4.5** [since v0.1.0] `construct_outputs` maps each cleared graph to the Construct rule
  that writes it. With several Construct writers of one graph, the last in rule order is the
  one named. Several Construct rules may share a graph. For each non-Construct rule, every
  written scope (every construct pattern's scope [changed vNEXT], plus the deleted groups' scopes for a rewrite) equal to a key of
  `construct_outputs` raises RB-6.87. Only constant scopes can be equal; a graph variable is
  left to the run-time guard (RB-4.6).
- **RB-4.6** [since v0.1.0] `guarded(r)` says whether the runner must see this rule's rows.
  It is False when there are no Construct outputs. It is True for a non-Construct rule with a
  construct pattern whose scope is a variable that `could_name` (RB-5.10) a Construct output
  [changed vNEXT: any of its construct patterns]. It is True for a
  Construct rule with a match pattern whose scope is a variable that could name one of the
  rule's own `clears`. Otherwise it is False. Negative conditions and a rewrite's deletion
  scopes are not considered.

### Archiving rules

- **RB-4.7** [since v0.1.0] `_load_archive(iri)` → `Archive(iri, label, source, template)`:
  - `source = _one(srul:archivesGraph)` must be a `URIRef` that is not a declared variable.
    A missing value raises the same message (RB-6.8).
  - `template = _one(srul:archiveIriTemplate)` must be present (RB-6.9).
  - Its slot names, split as in RB-2.17, must be exactly `["timestamp"]` (RB-6.10).
  - It must pass `check_template` (RB-2.18).

  Unbalanced braces are not checked separately; `ABSOLUTE` rejects a stray `{` or `}`.
- **RB-4.8** [since v0.1.0] `archive_stamp(now)` refuses a naive `datetime` (RB-6.1).
  Otherwise it returns `now` in UTC, formatted `%Y%m%dT%H%M%SZ`, for example
  `20261024T221530Z`. `Archive.target(now)` is the template with `{timestamp}` replaced by
  the stamp, as a `URIRef`.
- **RB-4.9** [since v0.1.0] Steps (`_order_steps`):
  - **With no rule set,** each archiving rule (sorted by IRI) is checked against the rules.
    If any rule may write its source (RB-4.13), RB-6.6 is raised, naming those rules' labels
    joined by `, `. Then `steps = [*archives (sorted IRI), *rules (derived order)]`.
  - **With a rule set,** `steps` is the members in `gist:sequence` order, rules and archiving
    rules mixed.

  In both cases two archiving rules with the same template string raise RB-6.7. The first
  such template, in sorted order, is reported.
- **RB-4.10** [since v0.1.0] `rules` holds only the `srul:Rule`s and `archives` only the
  `Archive`s. A subject typed both `srul:Rule` and `srul:ArchivingRule` is treated as an
  archive. With no rule set, `rules` comes from typed rules sorted by IRI and then put in
  derived order (RB-5.7).

### Rule set

- **RB-4.11** [since v0.1.0] At most one subject is typed `srul:RuleSet` (RB-6.5). With one,
  `label` is its label (RB-1.12) and `_members` runs:
  - each subject of `gist:isMemberOf <set>` must have exactly one `gist:providesOrderFor` and
    one `gist:sequence` (RB-6.47);
  - the ordered subject must be typed `srul:Rule` or `srul:ArchivingRule` (RB-6.48);
  - the sequence must be an `xsd:integer` (RB-4.3; RB-6.12 with `what = "gist:sequence of
    <membership>"`, label = the set's label). It may be zero or negative.
- **RB-4.12** [since v0.1.0] After that:
  - no members raises RB-6.49;
  - members are sorted by sequence;
  - two equal sequences raise RB-6.50;
  - the same rule twice raises RB-6.51;
  - any typed `srul:Rule` or `srul:ArchivingRule` that is not a member raises RB-6.52,
    listing all of them sorted and joined by `, `;
  - if any subject has `gist:isFirstMemberOf <set>`, the set of such subjects must be exactly
    the lowest-sequence membership (RB-6.53).

  `positions` maps member IRI → sequence. The declared order is the order that runs: no
  re-sorting.
- **RB-4.13** [since v0.1.0] `_may_write(r, g)` is True if any construct pattern's scope [changed vNEXT], or for a rewrite any
  deleted group's scope, equals `g` or is a variable (any variable, a minted one included).
- **RB-4.14** [since v0.1.0] Set strategy (`_check_set`, after the order check RB-5.8): the
  set's own `_strategy` (RB-4.2), labelled with the set's label. Under `srul:ToFixpoint`:
  - the first archiving rule raises RB-6.92;
  - the first Construct rule raises RB-6.93;
  - any aggregating rules raise RB-6.94, listing their labels.
- **RB-4.15** [since v0.1.0] `set_strategy` and `set_max_iterations` are `srul:Once` and
  `None` unless `_check_set` ran. With no rule set they keep those defaults.

### forEach sets

- **RB-4.16** [since v0.1.0] `_load_for_each` works on the rule set. If it has neither
  `srul:forEach` nor `srul:orderBy`, it is a plain set. Otherwise it needs exactly one of
  each (RB-6.54). The forEach object is read with `_part` (RB-1.16), so a literal or tabular
  scope is refused there. RB-3.1 is not applied to it.
- **RB-4.17** [since v0.1.0] The orderBy keys are the `Collection` at the `srul:orderBy`
  object. An empty list raises RB-6.63, and so does an IRI that is not a list. Each key must be
  a declared variable whose text is a variable of the forEach pattern (RB-6.64).
  `order_by` holds the key texts in list order, and `item_vars` is the sorted texts of every
  variable of the forEach pattern.
- **RB-4.18** [since v0.1.0] `_check_for_each`, after the Construct check, raises:
  - RB-6.88 for the first archiving rule;
  - RB-6.89 for the first Construct rule;
  - RB-6.90 for the first member whose `rule_vars` (RB-3.16) shares no variable with
    `item_vars`.
- **RB-4.19** [since v0.1.0] `item_query()` is the prologue, then `SELECT DISTINCT <item_vars
  joined by space> WHERE {`, then:
  - a `VALUES` line for each item variable that has a `oneOf`, members sorted (`enum_values`);
  - the forEach pattern as written by `group` (in its `GRAPH` if scoped);
  - `  FILTER(<datatype_test>)` for each item variable with a required datatype, sorted.

  Each line is indented by two spaces, and the query ends with `}`.
- **RB-4.20** [since v0.1.0] `sort_items(rows)`:
  - each key's values must be of one Python type (the type name of `toPython()`), except that
    `int`, `Decimal` and `float` may mix; otherwise RB-6.96;
  - rows are sorted ascending by the tuple of key values (`toPython()`); [changed vNEXT, Q-19] a value
    that is a triple term is its own key, of the kind `TripleTerm`, and sorts as TT-1.13 orders triple
    terms (it has no `toPython()`: such an item, possible since TT-1, made `Runner.items()` raise
    `AttributeError`);
  - two adjacent rows with equal tuples raise RB-6.97.

  `items(g)` runs `item_query()` on an rdflib graph or dataset with `initNs=self.ns` and
  returns the sorted rows as `{"?var": term}`. [changed vNEXT: it runs `item_query(version=False)`,
  the text without the `VERSION` line of EMIT-2.18, since rdflib parses no SPARQL 1.2 (TGT-1.9); under
  `sparql11` the two texts are the same] `item_query(version=True)` is the text with the prologue of
  EMIT-2.2/2.18.
- **RB-4.21** [since v0.1.0] `normalize_item(item)`:
  - `None` or `{}` gives `{}`;
  - a key without `?` gets one;
  - a value that is not an rdflib term becomes `URIRef(str(v))`;
  - any item variable missing raises RB-6.98 (the missing names as a Python list);
  - each item variable with a required datatype must pass `has_datatype` (RB-6.99), in sorted
    order.

  Extra keys are kept.

## Specifications

| Situation | No rule set | Rule set | forEach set |
|---|---|---|---|
| Order of rules | derived (RB-5.7) | declared, checked (RB-5.8) | declared, not checked |
| Archiving rules | first, sorted; refused if a rule may write the source | where declared | refused |
| Construct rules | allowed | allowed unless the set is ToFixpoint | refused |
| Aggregating rules | allowed (rule `Once`) | allowed unless the set is ToFixpoint | allowed |
| `set_strategy` | `Once` | the set's | the set's |

## Errors and warnings

All are `RuleError`. Exact texts: RB-6.1, 6.5–6.16, 6.47–6.54, 6.62–6.64, 6.84–6.99.

## Usage

```trig
:Nightly a srul:RuleSet ; skos:prefLabel "Nightly" .
[] a gist:OrderedMember ; gist:isMemberOf :Nightly ; gist:providesOrderFor :Keep ;    gist:sequence 1 .
[] a gist:OrderedMember ; gist:isMemberOf :Nightly ; gist:providesOrderFor :Refresh ; gist:sequence 2 .
:Keep a srul:ArchivingRule ; srul:archivesGraph ex:staff ;
    srul:archiveIriTemplate "https://example.org/staff/{timestamp}" .
:Refresh a srul:Rule ; srul:rewriteMode srul:_RewriteMode_construct ;
    srul:hasMatchPattern :Refresh_L ; srul:hasConstructPattern :Refresh_R .
:Refresh_R srul:inGraph ex:staff .
```

`:Keep` at sequence 1 copies the previous output. At sequence 3 it would copy the new one.

## Implementation map

| Requirement | File:line | Symbol |
|---|---|---|
| RB-4.1 | emit.py:293–308; rulebase.py:178–188 | `rewrite_templates`, `Rule.rewrite`, `constructs` |
| RB-4.2, 4.3 | rulebase.py:372–391 | `_integer`, `_strategy` |
| RB-4.4, 4.5 | rulebase.py:918–945 | `_check_construct_outputs` |
| RB-4.6 | rulebase.py:1033–1043 | `guarded` |
| RB-4.7 | rulebase.py:330–344 | `_load_archive` |
| RB-4.8 | rulebase.py:192–208 | `Archive`, `archive_stamp` |
| RB-4.9, 4.10 | rulebase.py:286–322 | `__init__`, `_order_steps` |
| RB-4.11, 4.12 | rulebase.py:278–282, 669–695 | `__init__`, `_members` |
| RB-4.13 | rulebase.py:324–328 | `_may_write` |
| RB-4.14, 4.15 | rulebase.py:299, 960–983 | `_check_set` |
| RB-4.16, 4.17 | rulebase.py:742–758 | `_load_for_each` |
| RB-4.18 | rulebase.py:947–958 | `_check_for_each` |
| RB-4.19–4.21 | rulebase.py:1111–1150 | `item_query`, `sort_items`, `items`, `normalize_item` |

## Testing

| ID | Verified by |
|---|---|
| RB-4.1 | `tests/test_compile.py::test_rewrite_keeps_the_interface_and_its_graph`, `test_rewrite_runs_in_its_graph`; conformance `rewrite`, `assert/basic`, `construct/basic` |
| RB-4.2 | conformance `ToFixpoint/converges`, `ToFixpoint/limit`, `refuse/max-iterations-not-positive`, `refuse/max-iterations-once`, `refuse/two-strategies`; RB-6.14, 6.15: none |
| RB-4.3 | conformance `refuse/sequence-not-integer` |
| RB-4.4 | conformance `construct/refuse-no-graph`, `refuse-variable-graph`, `refuse-fixpoint`, `refuse-reads-own-output`, `construct/refresh` |
| RB-4.5 | conformance `construct/refuse-other-writer`, `construct/two-writers` |
| RB-4.6 | `tests/test_compile.py::test_the_runner_guards_a_construct_output_only_where_a_graph_could_reach_it`; conformance `construct/refuse-other-writer-runtime` (run-time guard) |
| RB-4.7 | conformance `archive/refuse-template`; RB-6.8, 6.9: none |
| RB-4.8 | conformance `archive/basic`, `archive/empty-source` (via `run_time`); RB-6.1: none |
| RB-4.9 | conformance `archive/refuse-undeclared-order`, `archive/before-refresh`, `archive/after-refresh`; `tests/test_examples.py::test_listing_and_script_are_each_one_request`; RB-6.7: none |
| RB-4.10 | `tests/test_examples.py::test_lab_safety` (rule order) |
| RB-4.11, 4.12 | conformance `refuse/empty-rule-set`, `refuse/sequence-not-integer`, `order/sequence`; RB-6.47, 6.48, 6.50–6.53: none |
| RB-4.13 | conformance `archive/refuse-undeclared-order` (constant scope); the variable case: none |
| RB-4.14 | conformance `archive/refuse-fixpoint-set`, `construct/refuse-fixpoint-set`, `refuse/fixpoint-set-aggregation` |
| RB-4.15 | none directly |
| RB-4.16, 4.17 | conformance `forEach/order`, `forEach/graphs`; RB-6.54, 6.63, 6.64: none |
| RB-4.18 | conformance `archive/refuse-forEach`, `construct/refuse-forEach`; RB-6.90: none |
| RB-4.19 | conformance `oneOf/forEach-items`, `requiresDatatype/forEach-items` |
| RB-4.20 | conformance `forEach/tie`, `forEach/order`; RB-6.96: none; the text without `VERSION`: `tests/test_targets.py::test_items_under_sparql12_run_on_rdflib` |
| RB-4.21 | none (RB-6.98, 6.99 untested) |

## Suspected bugs

- **RB-4.B1** (medium) A rewrite can delete from a Construct output through a graph variable,
  and nothing refuses it. The static check (rulebase.py:939–945) compares constant scopes only.
  `guarded` (rulebase.py:1040) looks only at R's scope, and the runner's `_guard` (run.py:195)
  does the same. Scenario: Construct rule `C` writes `ex:out`; rewrite rule `W` has L `{ ?t a
  ex:Out }` in `srul:inGraph v:g` and R in `ex:other`. It loads, `guarded(W)` is False, and
  at run time `W` deletes `?t a ex:Out` from `ex:out`. This breaks the
  `_RewriteMode_construct` scopeNote's "No other kind of rule may write it". Verified
  statically by a probe.
- **RB-4.B2** (low) `guarded` ignores negative conditions (rulebase.py:1042), though
  `graph_reads` counts them as reads (RB-4.4). A Construct rule whose negative condition is
  scoped by a graph variable that lands on its own output at run time is not refused, but a
  constant scope is.
- **RB-4.B3** (low) `_may_write` treats every graph variable as a possible writer of the
  archived graph (rulebase.py:328). It ignores the `Minted` refinement that the dependency
  check and `guarded` use. Scenario: with no rule set, a rule writing only into graphs minted
  from `https://example.org/m/{id}` forces a `srul:RuleSet` for an archive of `ex:keep`
  (RB-6.6), though it can never write `ex:keep`. Verified by a probe.
- **RB-4.B4** (low) `sort_items` crashes with `TypeError: can't compare offset-naive and
  offset-aware datetimes` when an orderBy key mixes `xsd:dateTime` values with and without a
  time zone (rulebase.py:1100–1104). Both have type name `datetime`, so the mixed-kind
  refusal does not catch it. Verified by a probe.
- **RB-4.B5** (low) `srul:orderBy v:t`, a single IRI rather than a list, gives the misleading
  "srul:orderBy is empty" (rulebase.py:751–753). Verified by a probe.
- **RB-4.B6** (low) The forEach pattern is not checked like a rule pattern (rulebase.py:749):
  - blank nodes are accepted and become `_:b` wildcards in `item_query`;
  - an undeclared `"?x"^^spat:var` is accepted;
  - `require_in_graph` is not applied.

  Verified (blank node) by a probe.
- **RB-4.B7** (low, doc) The `srul:forEach` scopeNote says a member that mentions no item
  variable "runs against the whole graph once per item -- usually a mistake". The code refuses
  it (RB-6.90).
- **RB-4.B8** (low; F-34, found 2026-11-30) Which membership a refusal of `_members` names depends on
  rdflib's iteration order, which changes between processes. Scenario: `examples/lab-safety/lab-safety.trig`
  read alone (its rules are in other files) is refused with
  `…/NightlyLabSafety_1 orders …/FlagElevatedALT, which is not a srul:Rule or a srul:ArchivingRule` in one
  run and `…/NightlyLabSafety_2 orders …/OpenSafetyReview, …` in another (measured: three runs, two
  messages). The refusal itself is right. Sorting the memberships first would make the message stable.
