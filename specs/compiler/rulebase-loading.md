# RB-1 Rule base: loading, options and vocabulary terms

Retrofit specification of the current behaviour of `sparqlrules.rulebase.RuleBase` construction,
its options, the single-value helpers, the term check against `ns.TERMS`, and how rules and
patterns are read from TriG. Variables and minting are in `rulebase-variables-and-minting.md`
(RB-2), per-rule checks and expressions in `rulebase-rule-checks.md` (RB-3), modes, rule sets and
steps in `rulebase-modes-and-steps.md` (RB-4), dependencies and order in `rulebase-ordering.md`
(RB-5), and every refusal message in `rulebase-refusals.md` (RB-6).

## Purpose

`RuleBase(paths, reference=None, *, output_prefixes=None, require_in_graph=False,
dialect="generic", target="sparql11")` reads one or more TriG rule files, resolves every rule, pattern, variable,
binding, filter, aggregation, template, rule set and archiving rule they declare, and refuses
(raises `RuleError`) anything that would silently match nothing or mean something other than it
says. The constructed object is both the checked model (`rules`, `steps`, ...) and, through its
base class `emit.Emitter`, the SPARQL writer.

## Requirements

- **RB-1.1** [since v0.1.0] `RuleError` is defined in `expr.py` as a subclass of `ValueError`
  and re-exported as `sparqlrules.RuleError` and from `rulebase`. Every refusal described in
  RB-6 raises it. (Some defects raise other exceptions; see Suspected bugs.)
- **RB-1.2** [since v0.1.0] `paths` is normalised by `_paths`: `None` → `[]`; a `str` or
  `Path` → `[Path(x)]`; any other iterable → `[Path(p) for p in x]`. An empty list is accepted
  and yields a rule base with no rules and no steps (`label == "rules"`); nothing refuses it.
- **RB-1.3** [since v0.1.0] All files are parsed, in the given order, into one
  `rdflib.Dataset()` (`self.ds`, `default_union` False) with `format="trig"` regardless of the
  file extension. A parse failure raises RB-6.3 naming the path and rdflib's message.
- **RB-1.4** [since v0.1.0] For each file the prefixes declared in its text are collected into
  `self.declared_prefixes` with the regex `(?mi)^\s*@?prefix\s+([\w.-]*):` (Turtle `@prefix` and
  SPARQL-style `PREFIX`, the empty prefix included as `""`). The set is not read anywhere else.
- **RB-1.5** [since v0.1.0] `self.meta` is the dataset's default graph (`default_graph(ds)`:
  `ds.default_graph` on rdflib ≥ 7.2, else `ds.default_context`). Rules, rule sets, variables,
  bindings, filters, aggregations, templates, memberships and archiving rules are all read from
  `meta`; pattern triples are read from the named graph whose name is the pattern IRI.
- **RB-1.6** [since v0.1.0] `reference`: if it is an `rdflib.Graph` (a `Dataset` included) it is
  used as is; otherwise it is passed to `load_reference`, which builds
  `Dataset(default_union=True)` and parses each path; the format is `"trig"` when
  `rdflib.util.guess_format` returns `None`, `"turtle"` or `"trig"`, else the guessed format. A
  parse failure raises RB-6.2. `None` gives an empty dataset. The reference is used by the
  dependency check (RB-5.4) and loaded by the runner.
- **RB-1.7** [since v0.1.0] `dialect` must be one of `DIALECTS = ("generic", "allegrograph",
  "jena")` (exact, case-sensitive), else RB-6.4. The check happens after the files and the
  reference are parsed and before any rule content is checked.
- **RB-1.8** [since v0.1.0] Output prefixes: `self.prefixes` maps each prefix bound in
  `meta.namespace_manager` whose name is in `output_prefixes` (default
  `DEFAULT_OUTPUT_PREFIXES = ("rdf", "rdfs", "owl", "xsd")`) to its namespace string. Because
  rdflib binds `owl`, `rdf`, `rdfs`, `xsd` (and others) by default, these exist even when no
  file declares them, and an `output_prefixes` entry may name a prefix the files never
  declared. `self.ns` maps every non-empty bound prefix (rdflib's defaults included) to its
  namespace; it is the `initNs` for `items()` (RB-4.20).
- **RB-1.9** [since v0.1.0] `require_in_graph=True` refuses any match, negative or construct
  pattern of a rule with no `srul:inGraph` (RB-6.68). It is not applied to the
  `srul:forEach` pattern.
- **RB-1.10** [since v0.1.0] [changed vNEXT: stage (3) also checks the target (TGT-1.1, 1.2), and stage (19), the SPARQL-RL checks, runs under `srl` (SRL-1.12)] Construction order (which determines which refusal is reported
  first): (1) parse files (RB-1.3); (2) reference (RB-1.6); (3) dialect (RB-1.7), then target (RB-1.23);
  (4) prefixes; (5) `Expressions(self)`; (6) `_load_variables` (RB-2.1–RB-2.12: variable texts,
  literal variables, namespace, datatypes, enumerations); (7) `_check_terms` (RB-1.13);
  (8) `_templates` (RB-2.15–RB-2.19); (9) rule-set count (RB-4.11); (10) `_load_for_each` (RB-4.16);
  (11) `_members` (RB-4.11, RB-4.12); (12) archiving rules (RB-4.7); (13) every rule loaded (`_load`,
  RB-1.17) in order; (14) for each rule in order: `_check` (RB-3) then `_dependencies`
  (RB-5.1); (15) `_check_construct_outputs` (RB-4.4); (16) `_check_for_each` if a forEach set
  (RB-4.18); (17) `derived_order` (no rule set) or `_check_set` (RB-5.7; RB-5.8 and RB-4.14);
  (18) `_order_steps` (RB-4.9); (19) under `target="srl"` only, the SPARQL-RL checks (SRL-1.10 to 1.12).
- **RB-1.11** [since v0.1.0] Single-valued properties (`_one(s, p, label)`): the values of `p`
  on `s` are sorted; more than one raises RB-6.11 (`{label or s}: {n} values for {q(p)}, which
  takes one`); none returns `None`. `_one` is used for `srul:strategy`, `srul:maxIterations`
  (rules and the set), `srul:inGraph`, `spat:requiresDatatype`, `spat:oneOf`,
  `spat:namespace`, `spat:localTemplate`, `spat:slotName`, `spat:hasSlotValue`,
  `srul:archivesGraph`, `srul:archiveIriTemplate`. Other single-valued properties are counted
  in place with their own messages (RB-6), except `spat:variableText` and `skos:prefLabel`,
  which are not checked (see Suspected bugs).
- **RB-1.12** [since v0.1.0] Names in messages: `_q(p)` writes an IRI in the `srul:`,
  `spat:` or `gist:` namespace as `prefix:local`, anything else as `p.n3()`. `_q_any(t)` does
  the same for `xsd:`, `rdf:`, `rdfs:`. `_label(iri)` is `str(skos:prefLabel)` (any one value,
  via `Graph.value`) or `str(iri)`. A rule base with no rule set has `label == "rules"`.
- **RB-1.13** [since v0.1.0] Term check (`_check_terms`), first part: for each `(class, typed
  subjects, properties)` in (`srul:Rule`, subjects typed `srul:Rule`, `RULE_ONLY`) and
  (`srul:ArchivingRule`, subjects typed `srul:ArchivingRule`, `TERMS["archiving rule"]`), in
  sorted property order then sorted subject order, a subject carrying such a property that is
  not typed with the class raises RB-6.17. `RULE_ONLY` is `TERMS["rule"]` minus
  `srul:strategy` and `srul:maxIterations`.
- **RB-1.14** [since v0.1.0] Term check, second part: each node is given the set of *kinds*
  below; for each node (sorted by `str`) and each of its predicates (sorted), a predicate whose
  IRI starts with the `srul:`, `spat:` or `gist:` namespace and is in neither `ANNOTATIONS`
  nor `TERMS[k]` for any of the node's kinds is refused: with RB-6.18 if it is in `REFUSED`,
  else RB-6.19. Predicates outside those three namespaces are never checked. Nodes of no kind
  are never checked.

  | Kind | Nodes |
  |---|---|
  | rule | subjects typed `srul:Rule` |
  | rule set | subjects typed `srul:RuleSet` |
  | membership | subjects of `gist:isMemberOf` |
  | pattern | objects of `srul:hasMatchPattern`, `srul:hasConstructPattern`, `srul:hasNegativeCondition` of typed rules; objects of `srul:forEach` (any subject) |
  | variable | subjects of `spat:variableText` |
  | binding | objects of `srul:hasBinding` (any subject) |
  | filter condition | objects of `srul:hasFilterCondition` |
  | aggregation | objects of `srul:hasAggregation` |
  | template slot | objects of `spat:hasSlot` |
  | minting function | objects of `spat:isMintedBy` |
  | archiving rule | subjects typed `srul:ArchivingRule` |
  | expression | blank nodes with a `srul:function`, reached from every `srul:bindExpression` / `srul:filterExpression` object and recursively through `srul:args` lists |

- **RB-1.15** [since v0.1.0] `ns.TERMS` (the properties implemented per kind):

  | Kind | Implemented properties |
  |---|---|
  | rule | `srul:hasMatchPattern`, `hasConstructPattern`, `hasNegativeCondition`, `hasBinding`, `hasFilterCondition`, `hasAggregation`, `rewriteMode`, `strategy`, `maxIterations` |
  | rule set | `srul:forEach`, `srul:orderBy`, `srul:strategy`, `srul:maxIterations` |
  | membership | `gist:isMemberOf`, `gist:providesOrderFor`, `gist:sequence`, `gist:isFirstMemberOf` |
  | pattern | `srul:inGraph`, `gist:idText` [since vNEXT: VOC-1.22] |
  | variable | `spat:variableText`, `requiresDatatype`, `oneOf`, `iriTemplate`, `isMintedBy`, `hasSlot` |
  | binding | `srul:bindsVariable`, `bindExpression`, `bindText` |
  | filter condition | `srul:filterExpression`, `filterText` |
  | aggregation | `srul:aggregateFunction`, `aggregatesVariable`, `bindsVariable` |
  | expression | `srul:function`, `srul:args` |
  | template slot | `spat:slotName`, `spat:hasSlotValue` |
  | minting function | `spat:namespace`, `spat:localTemplate`, `gist:conformsTo` |
  | archiving rule | `srul:archivesGraph`, `srul:archiveIriTemplate` |

  `ANNOTATIONS = {srul:sourceReference}` is allowed on a node of any kind. `REFUSED` gives two
  terms their own reason: `spat:instructionText` ("is guidance for a person or a model, which a
  compiler cannot execute; state the condition as a pattern, a filter or a binding") and
  `gist:precedesDirectly` ("is deliberately unsupported: order a rule set with gist:sequence").
  `gist:conformsTo` is allowed on a minting function but never read.
- **RB-1.16** [since v0.1.0] Patterns (`_part(p)` → `Part(iri, scope, triples)`): the triples
  are the named graph `p` of `self.ds`, sorted by `(str(s), p != rdf:type, str(p), str(o))`
  (so within a subject `rdf:type` comes first). An empty graph raises RB-6.44. `scope` is
  `_one(p, srul:inGraph, "pattern {p}")`: `None` (the default graph), a constant IRI, a
  declared variable IRI, a blank node (refused later, RB-6.69) or a literal. A literal that is
  not `^^spat:var` raises RB-6.45; a `"?x"^^spat:var` literal is accepted as a graph variable.
  A scope typed `spat:TabularDataSource` in `meta` raises RB-6.46 (on any pattern, R
  included). The pattern node need not be typed `spat:SparqlPattern`.
- **RB-1.22** [since vNEXT] Pattern identifiers (`_load_pattern_ids`, VOC-1.22), loaded after the
  term check. The patterns of the rule base are every node of the kind "pattern" (RB-1.14) and
  every subject typed `spat:SparqlPattern`. For each, its `gist:idText` values: more than one
  raises RB-6.110; one that is not a literal, or has a language tag, or a datatype other than
  `xsd:string`, raises RB-6.111. `RuleBase.pattern_ids` maps each pattern that has one to its
  identifier as a plain `Literal`; `RuleBase.patterns` is the set of every pattern.
- **RB-1.17** [since v0.1.0] Rule loading (`_load(iri)`), in this order: exactly one
  `srul:rewriteMode`, one of `srul:_RewriteMode_assert`, `_rewrite`, `_construct` (RB-6.55);
  at least one `srul:hasConstructPattern` (RB-6.56) [changed vNEXT: was exactly one]; every `srul:hasMatchPattern` (sorted) read
  with `_part`, at least one (RB-6.57); each `srul:hasAggregation` (sorted) with exactly one
  `aggregateFunction`, `aggregatesVariable`, `bindsVariable` (RB-6.58), the function a key of
  `AGGREGATES` (RB-6.59), kept as the tuple `(function, folded var IRI, bound var IRI)`; each
  `srul:hasBinding` (sorted) with exactly one `bindsVariable` and exactly one of
  `bindExpression` / `bindText` (RB-6.60) → `Binding(node, var, tree, text)` (`text` is
  `str()` of the literal, whatever its datatype); each `srul:hasFilterCondition` (sorted) with
  exactly one of `filterExpression` / `filterText` (RB-6.61) → `Filter(node, tree, text)`;
  strategy (RB-4.2); an aggregating rule must be `srul:Once` (RB-6.62); then the negative
  conditions (sorted, `_part`) and the construct patterns (sorted, `_part`). All rules are loaded before
  any is checked.
- **RB-1.18** [since v0.1.0] `Rule` fields: `iri`, `label`, `match` [Part], `negatives` [Part],
  `construct_patterns` [Part] (sorted by IRI) [changed vNEXT: was `construct`, one Part; RB-1.21], `bindings` [Binding] (dependency order after checking, RB-3.11), `filters`
  [Filter], `aggregations` [(fn, folded, bound)], `mode` (default assert), `strategy` (default
  `srul:Once`), `max_iterations` (int or None), `minted`, `verified` (variable IRIs),
  `enum_constraints`, `enum_generators`, `enum_nac_only` (variable texts), `typed_outputs`
  {text: datatype}, `graph_reads`, `clears`, `reads`, `writes` (sets). Properties: `rewrite`
  (mode is rewrite), `constructs` (mode is construct), `mode_name` (the text after the last
  `_` of the mode IRI: `assert`, `rewrite`, `construct`). `Rule`, `Archive` compare by identity
  (`eq=False`). `Filter.__str__` is its text, or `str(iri)` for a tree.
- **RB-1.19** [since v0.1.0] Public attributes after construction: `paths`, `ds`, `meta`,
  `reference`, `require_in_graph`, `dialect`, `prefixes`, `ns`, `declared_prefixes`, `exprs`,
  `var_text`, `text_var`, `literal_vars`, `datatypes`, `enum_text`, `templates`, `rule_set`,
  `label`, `for_each`, `order_by`, `item_vars`, `positions` (only with a rule set),
  `archives`, `rules`, `construct_outputs`, `set_strategy`, `set_max_iterations`, `steps`.
  Properties: `ordered` (= `rules`), `uses_graphs` (true if any rule's match, negative or
  construct pattern has a scope, or there is an archiving rule, or the forEach pattern has a
  scope).
- **RB-1.20** [since v0.1.0] `term(t)`: a declared variable IRI → its text; a `^^spat:var`
  literal → its string; an IRI starting with a namespace in `self.prefixes` whose remainder
  fully matches `LOCAL_NAME = [A-Za-z_][A-Za-z0-9_-]*` → `prefix:local` (first matching prefix
  in dict order); anything else → `t.n3()`. `is_var(t)`: `t` is a key of `var_text`, or a
  literal of datatype `spat:var` (declared or not).
- **RB-1.21** [since vNEXT] `Rule.construct` is a read-only property: the rule's one construct
  pattern. For a rule with several it raises `RuleError` `{label}: has {n} construct patterns;
  read Rule.construct_patterns`. So code written for one R keeps working for every rule base it
  could load before (R-7). The package itself reads only `construct_patterns`. Tested by
  `test_multi_construct_python_api`.
- **RB-1.23** [since vNEXT] `target` must be one of `TARGETS = ("sparql11", "sparql12", "srl")`
  (exact, case-sensitive), else RB-6.120; under `"srl"` the dialect must be `"generic"`, else RB-6.121.
  Both are checked right after the dialect (RB-1.10, stage 3). The value is kept as `self.target`. What
  each target writes and accepts: TGT-1.

## Specifications

Constants in `rulebase.py`: `SLOT_NAME = [A-Za-z_][A-Za-z0-9_]*`, `ENCODED =
[A-Za-z0-9._~%-]*`, `ABSOLUTE = [A-Za-z][A-Za-z0-9+.-]*:[^\x00-\x20<>"{}|^`\\]*`,
`LOCAL_NAME = [A-Za-z_][A-Za-z0-9_-]*`, `ANY = "*"`, `DEFAULT_OUTPUT_PREFIXES = ("rdf",
"rdfs", "owl", "xsd")`, `_SLOT_CHAR = [A-Za-z0-9._~%-]`, `DIALECTS = ("generic",
"allegrograph", "jena")`.

Namespaces (`ns.py`): `SPAT = https://w3id.org/sparqlpatterns/ns/`, `SRUL =
https://w3id.org/sparqlrules/ns/`, `GIST = https://w3id.org/semanticarts/ns/ontology/gist/`.

## Errors and warnings

All are `RuleError` (no warnings are emitted). Exact texts are in RB-6: file and option errors
RB-6.2–RB-6.4; single values RB-6.11–RB-6.13; terms RB-6.17–RB-6.19; patterns RB-6.44–RB-6.46;
rule loading RB-6.55–RB-6.62.

## Usage

```trig
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix ex: <https://example.org/t/> .
@prefix v:  <https://example.org/t/var/> .     # variables in a namespace of their own
@prefix :   <https://example.org/t/rules/> .
v:t a spat:SparqlVariable ; spat:variableText "?t" .
:Copy a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :Copy_L ; srul:hasConstructPattern :Copy_R .
:Copy_L a spat:SparqlPattern ; srul:inGraph ex:work .
:Copy_R a spat:SparqlPattern ; srul:inGraph ex:done .
:Copy_L { v:t a ex:Task . }
:Copy_R { v:t a ex:Done . }
```

```python
rb = RuleBase(["rules.trig"], ["reference.ttl"], output_prefixes=["rdf", "ex"], dialect="jena")
```

A property the compiler does not implement is refused, not ignored:
`:Copy srul:priority 3 .` → `.../Copy (a rule): srul:priority is not a property the compiler
implements on a rule; it would be ignored`.

## Implementation map

| Requirement | File:line | Symbol |
|---|---|---|
| RB-1.1 | expr.py:21; `__init__.py`:3 | `RuleError` |
| RB-1.2 | rulebase.py:217 | `_paths` |
| RB-1.3, 1.4, 1.5 | rulebase.py:253–264, 211 | `RuleBase.__init__`, `default_graph` |
| RB-1.6 | rulebase.py:225, 265 | `load_reference` |
| RB-1.7 | rulebase.py:239, 267–269 | `DIALECTS` |
| RB-1.8 | rulebase.py:47, 270–272 | `prefixes`, `ns` |
| RB-1.9 | rulebase.py:773–775 | `_check` |
| RB-1.10 | rulebase.py:253–304 | `RuleBase.__init__` |
| RB-1.11 | rulebase.py:364 | `_one` |
| RB-1.12 | rulebase.py:358, 489, 654 | `_q`, `_q_any`, `_label` |
| RB-1.13, 1.14 | rulebase.py:395–440 | `_check_terms` |
| RB-1.15 | ns.py:63–93 | `TERMS`, `ANNOTATIONS`, `RULE_ONLY`, `REFUSED` |
| RB-1.16 | rulebase.py:657 | `_part`, `Part` (122) |
| RB-1.22 | rulebase.py | `_load_pattern_ids`, `pattern_ids`, `patterns` |
| RB-1.17 | rulebase.py:697 | `_load`, `Binding` (129), `Filter` (137) |
| RB-1.18 | rulebase.py:147–188 | `Rule` |
| RB-1.19 | rulebase.py:345–354 | `ordered`, `uses_graphs` |
| RB-1.20 | rulebase.py:608–620 | `is_var`, `term` |
| RB-1.23 | rulebase.py `TARGETS`, `check_target` | `RuleBase.__init__` |

## Testing

| ID | Verified by |
|---|---|
| RB-1.1 | indirectly by every refusal test (`pytest.raises(RuleError)`) |
| RB-1.2 | none (empty-list behaviour untested) |
| RB-1.3 | every test that builds a `RuleBase`; the parse-failure message: none |
| RB-1.4 | none |
| RB-1.5 | indirectly by all tests |
| RB-1.6 | `tests/test_reference_and_vocab.py::test_reference_keeps_its_named_graphs`, `test_dependency_check_reads_every_reference_graph`, `test_plain_turtle_reference_still_loads`; parse failure: none |
| RB-1.7 | `tests/test_compile.py::test_unknown_dialect_is_refused`, `test_allegrograph_pragma_only_in_its_dialect`, `test_jena_dialect_writes_a_plain_insert` |
| RB-1.8 | indirectly (`output_prefixes=["rdf","ex"]` in `test_compile.py`); default set: none |
| RB-1.9 | `tests/test_compile.py::test_require_in_graph` |
| RB-1.10 | none (order of refusals not tested) |
| RB-1.11 | conformance `refuse/two-strategies` |
| RB-1.12 | indirectly through message substrings in conformance `expect_error` |
| RB-1.13 | conformance `refuse/untyped-rule` |
| RB-1.14, 1.15 | conformance `refuse/unknown-term`, `refuse/instruction-text`, `refuse/precedes-directly`; `tests/test_compile.py::test_slot_value_is_named_by_has_slot_value` (template slot kind) |
| RB-1.16 | conformance `refuse/literal-in-graph`, `refuse/tabular-source`, `inGraph/constant`; empty pattern: none |
| RB-1.17 | conformance `assert/basic`, `rewrite`, `construct/basic`, `aggregation`, `bindText/concat`, `filterText`; the individual load refusals: see RB-6 |
| RB-1.18 | indirectly; `tests/test_compile.py::test_a_minted_graph_is_read_with_a_check_and_written_without_one` (`minted`, `verified`) |
| RB-1.19 | `uses_graphs`: indirectly through the rdflib backend tests; `ordered`: none |
| RB-1.20 | `tests/test_compile.py::test_rewrite_keeps_the_interface_and_its_graph` (prefixed output) |
| RB-1.23 | `tests/test_targets.py` (TGT-1 Testing) |

## Suspected bugs

- **RB-1.B1** Rule-set properties on a subject that is not typed `srul:RuleSet` are silently
  ignored (rulebase.py:278, 401). The "not typed" check (RB-1.13) covers rule parts and
  archiving-rule parts only. Scenario: `:S srul:forEach :Items ; srul:orderBy ( v:t )` plus
  two memberships, with `a srul:RuleSet` missing or misspelt. The rule base loads with
  `rule_set None`, `for_each None`, and the rules run once in derived order, not per item in
  the declared order. Verified by a probe.
- **RB-1.B2** `spat:variableText` with two values is not refused (rulebase.py:445). The dict
  comprehension keeps whichever value rdflib yields last. This breaks the CLAUDE.md promise
  that a property taking one value is refused with two. Scenario: `v:x spat:variableText "?x",
  "?y"` loads, and the variable means either `?x` or `?y`. Verified by a probe.
- **RB-1.B3** `declared_prefixes` is computed and never used (rulebase.py:257, 263). The
  docstring says `output_prefixes` are "the prefixes (declared in the rule files)", but a
  prefix rdflib binds by default (for example `schema`, `foaf`) is accepted even though no
  rule file declares it.
- **RB-1.B4** Some refusal texts print internal representations or bad grammar. The rewrite
  mode message prints a Python list repr (`(found [rdflib.term.URIRef('…/_RewriteMode_bogus')])`).
  The kind message reads "(a archiving rule)" and "on a archiving rule". Cosmetic.
- **RB-1.B5** A literal graph scope `"?g"^^spat:var` is accepted as a graph variable and need
  not be declared (rulebase.py:662). The `srul:inGraph` scopeNote says "no literal can name a
  graph, so there is not even a literal spelling to reject". Scenario: `:A_L srul:inGraph
  "?h"^^spat:var` compiles to `GRAPH ?h`, and `?h` is declared nowhere. Verified by a probe.
- **RB-1.B6** With several `skos:prefLabel` values, `_label` takes an arbitrary one
  (rulebase.py:655). Messages and the listing header may then name a rule differently between
  runs or rdflib versions. Low.
- **RB-1.B7** `self.prefixes` (RB-1.8) is read from rdflib's namespace manager, which binds about 28
  prefixes of its own and renames a file's prefix that collides with one (`org` becomes `org1`). Scenario:
  a rule file declares `@prefix org: <https://mock.com/org/>` and lists `org` in `output_prefixes`: the
  compiled SPARQL has `PREFIX org: <http://www.w3.org/ns/org#>`, and the file's `org:` IRIs are written in
  full. The SPARQL is still correct. RB-2.26 reads the files' own declarations instead. Found 2026-12-08
  (F-36), not fixed.
