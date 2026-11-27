# SHP-4 — SHACL shapes for the `srul:` vocabulary

## Purpose

`ontologies/SparqlRulesShapes.ttl` holds the SHACL shapes that check what can be seen from a rule
base's own default-graph triples. They are always used together with SparqlPatterns'
`SparqlPatternsShapes.ttl` (variables, slots, mints, `oneOf`, `requiresDatatype` — not specified here).
This file specifies every shape: its targets, constraints, exact `sh:message` and severity; what the
shapes deliberately leave to the compiler; and the two SPARQL queries that stand in for the one
check SHACL cannot make (the derived interface).

## Requirements

- **SHP-4.1** `[since v0.1.0]` The shapes ontology is `<https://w3id.org/sparqlrules/ontology/SparqlRulesShapes>`,
  `owl:Ontology`, `owl:imports <https://w3id.org/sparqlrules/ontology/SparqlRulesDefinitions>`,
  `skos:definition "Validation shapes for the SparqlRules rule and graph-rewrite vocabulary."`,
  `skos:prefLabel "SparqlRules Shapes"`. Shape IRIs use prefix `sruls:` =
  `https://w3id.org/sparqlrules/ontology/SparqlRulesShapes/` (also the `@base`).
- **SHP-4.2** `[since v0.1.0]` Every constraint has severity `sh:Violation` (the SHACL default; two
  property shapes state it explicitly, SHP-4.6, SHP-4.7). There is no `sh:Warning` or `sh:Info`.
  Closed enumerations (strategy, rewrite mode, function, aggregate function) are checked with
  `sh:in`, not `sh:class`, so validation needs no copy of `SparqlRulesDefinitions.ttl` in the data
  graph; `sh:class` is used only for `spat:LiteralVariable`, `srul:Rule` and `srul:ArchivingRule`,
  which must therefore be asserted explicitly in the data (no inference). Integers use
  `sh:datatype xsd:integer` (bare Turtle `10` is `xsd:integer`), never a derived type.
- **SHP-4.3** `[since v0.1.0]` `sruls:RuleShape` — `sh:targetClass srul:Rule`, six property shapes:
  | path | constraints | `sh:name` |
  |---|---|---|
  | `srul:hasMatchPattern` | `minCount 1`, `nodeKind sh:IRI` | "match pattern" |
  | `srul:hasConstructPattern` | `minCount 1`, `nodeKind sh:IRI` [changed vNEXT: no `maxCount`, VOC-1.21] | "construct pattern" |
  | `srul:hasNegativeCondition` | `nodeKind sh:IRI` | — |
  | `srul:strategy` | `maxCount 1`, `sh:in (srul:Once srul:ToFixpoint)` | — |
  | `srul:maxIterations` | `maxCount 1`, `datatype xsd:integer`, `minInclusive 1` | — |
  | `srul:rewriteMode` | `minCount 1`, `maxCount 1`, `sh:in (srul:_RewriteMode_construct srul:_RewriteMode_assert srul:_RewriteMode_rewrite)` | "rewrite mode" |
  Each property shape has one `sh:message` used for any of its constraints (table under Errors).
- **SHP-4.4** `[since v0.1.0]` `sruls:ConstructModeShape` — `targetClass srul:Rule`;
  `sh:or ( [ sh:not [ sh:path srul:rewriteMode ; sh:hasValue srul:_RewriteMode_construct ] ]
  [ sh:property [ sh:path srul:hasConstructPattern ; sh:minCount 1 ; sh:node [ sh:property [
  sh:path srul:inGraph ; sh:minCount 1 ; sh:nodeKind sh:IRI ] ] ] ] )`: every construct pattern
  of a Construct rule has an IRI `srul:inGraph` [changed vNEXT: was the path
  `( srul:hasConstructPattern srul:inGraph )`, which one graph among several would satisfy]. Whether that IRI is a constant (not a graph
  variable) and that no other rule writes it are left to the compiler.
- **SHP-4.5** `[since v0.1.0]` `sruls:ConstructOnceShape` — `targetClass srul:Rule`;
  `sh:or ( [ sh:not [ rewriteMode hasValue construct ] ] [ sh:path srul:strategy ; sh:not [ sh:in
  ( srul:ToFixpoint ) ] ] )`: a Construct rule's strategy is never `ToFixpoint` (absent is fine).
- **SHP-4.6** `[since v0.1.0]` `sruls:ConstructPatternNoInstructionShape` —
  `sh:targetObjectsOf srul:hasConstructPattern`; `spat:instructionText` `maxCount 0`,
  `severity sh:Violation`.
- **SHP-4.7** `[since v0.1.0]` `sruls:NegativeConditionShape` — `sh:targetObjectsOf
  srul:hasNegativeCondition`; `spat:instructionText` `maxCount 0`, `severity sh:Violation`.
- **SHP-4.8** `[since v0.1.0]` `sruls:SparqlPatternShape` — `sh:targetClass spat:SparqlPattern`;
  `srul:inGraph` `maxCount 1`, `nodeKind sh:IRI`, `sh:name "in graph"`. Only arity and node kind
  are checked: variable-vs-constant needs a lookup, and "a graph variable used by R is bound by L"
  needs both pattern graphs (left to the compiler). Untyped patterns are not targeted.
  [changed vNEXT: and `gist:idText` (SHP-4.25).]
- **SHP-4.25** `[since vNEXT]` `sruls:SparqlPatternShape` also constrains `gist:idText` (VOC-1.22):
  `maxCount 1`, `datatype xsd:string`, `sh:name "identifier"`. The message is in the table below.
- **SHP-4.9** `[since v0.1.0]` `sruls:BindingShape` — `sh:targetObjectsOf srul:hasBinding`
  (typed or not):
  | path | constraints | `sh:name` |
  |---|---|---|
  | `srul:bindText` | `maxCount 1`, `datatype xsd:string`, `pattern "\S"` | "bind text" |
  | `srul:bindExpression` | `maxCount 1`, `nodeKind sh:BlankNodeOrIRI` | "bind expression" |
  | `srul:bindText` | `sh:not [ sh:pattern "^\s*BIND\s*\(" ; sh:flags "i" ]` | — |
  | `srul:bindsVariable` | `minCount 1`, `maxCount 1`, `nodeKind sh:IRI`, `sh:class spat:LiteralVariable` | "binds variable" |
  No `minCount` on `bindText`/`bindExpression` (SHP-4.10 checks exactly-one). `xsd:string` excludes
  language-tagged strings and `spat:var` literals.
- **SHP-4.10** `[since v0.1.0]` `sruls:BindingValueShape` — `targetObjectsOf srul:hasBinding`;
  `sh:xone ( [ sh:path srul:bindText ; sh:minCount 1 ] [ sh:path srul:bindExpression ; sh:minCount 1 ] )`.
  A separate shape so its node-level message is not also reported for BindingShape's constraints.
- **SHP-4.11** `[since v0.1.0]` `sruls:ExpressionShape` — four targets: `targetObjectsOf
  srul:bindExpression`, `targetObjectsOf srul:filterExpression`, `targetSubjectsOf srul:function`,
  `targetSubjectsOf srul:args`. `srul:function` `minCount 1`, `maxCount 1`, `sh:in
  (srul:_Function_add srul:_Function_subtract srul:_Function_multiply srul:_Function_divide
  srul:_Function_lessThan srul:_Function_lessThanOrEqual srul:_Function_and srul:_Function_if
  srul:_Function_roundHalfAwayFromZero srul:_Function_substring)`, `sh:name "function"`;
  `srul:args` `minCount 1`, `maxCount 1`, `sh:name "args"`. Not checked: that `args` is a list,
  non-empty, of the right arity, or that IRI arguments are declared variables; a nested node with
  neither `function` nor `args` is not a target.
- **SHP-4.12** `[since v0.1.0]` `sruls:AggregationShape` — `targetObjectsOf srul:hasAggregation`:
  `srul:aggregateFunction` `minCount 1`, `maxCount 1`, `sh:in (srul:_Aggregate_sum
  srul:_Aggregate_count srul:_Aggregate_min srul:_Aggregate_max srul:_Aggregate_avg)`
  ("aggregate function"); `srul:aggregatesVariable` `minCount 1`, `maxCount 1`, `nodeKind sh:IRI`
  ("aggregates variable"); `srul:bindsVariable` `minCount 1`, `maxCount 1`, `nodeKind sh:IRI`
  ("binds variable").
- **SHP-4.13** `[since v0.1.0]` `sruls:AggregatingRuleShape` — `targetSubjectsOf
  srul:hasAggregation`: `srul:strategy` `minCount 1`, `sh:in (srul:Once)` — the strategy must be
  **stated** (engines default differently); `srul:rewriteMode` `sh:in (srul:_RewriteMode_construct
  srul:_RewriteMode_assert)`.
- **SHP-4.14** `[since v0.1.0]` `sruls:FilterConditionShape` — `targetObjectsOf
  srul:hasFilterCondition` (typed or not; a dropped filter widens the rule): `srul:filterText`
  `maxCount 1`, `datatype xsd:string`, `pattern "\S"`, `sh:name "filter text"`; `srul:filterText`
  `sh:not [ sh:pattern "^\s*FILTER\s*\(" ; sh:flags "i" ]`; `srul:filterExpression` `maxCount 1`,
  `nodeKind sh:BlankNodeOrIRI`. The tokenizer-level restrictions are not here (a regex over the raw
  text would reject valid rules such as `DATATYPE(?n) = <http://www.w3.org/2001/XMLSchema#string>`).
- **SHP-4.15** `[since v0.1.0]` `sruls:FilterValueShape` — `targetObjectsOf srul:hasFilterCondition`;
  `sh:xone ( [ sh:path srul:filterText ; sh:minCount 1 ] [ sh:path srul:filterExpression ; sh:minCount 1 ] )`.
- **SHP-4.16** `[since v0.1.0]` `sruls:RuleSetShape` — `targetClass srul:RuleSet`:
  `[ sh:inversePath gist:isMemberOf ]` `minCount 1`, `sh:node sruls:RuleSetMemberShape`,
  `sh:name "member"`; `srul:strategy` `maxCount 1`, `sh:in (srul:Once srul:ToFixpoint)`;
  `srul:maxIterations` `maxCount 1`, `datatype xsd:integer`, `minInclusive 1`. Members are reached
  by the inverse path so only *rule* sets' members are constrained, not every
  `gist:OrderedCollection` in the data.
- **SHP-4.17** `[since v0.1.0]` `sruls:ForEachRuleSetShape` — `targetSubjectsOf srul:forEach` and
  `targetSubjectsOf srul:orderBy`: `srul:forEach` `minCount 1`, `maxCount 1`, `nodeKind sh:IRI`;
  `srul:orderBy` `minCount 1`, `maxCount 1`, `sh:not [ sh:hasValue rdf:nil ]`. Not checked: that the
  order variables belong to the forEach pattern, or that the order is total.
- **SHP-4.18** `[since v0.1.0]` `sruls:RuleSetMemberShape` — no target (used via `sh:node`):
  `gist:providesOrderFor` `minCount 1`, `maxCount 1`, `sh:or ( [ sh:class srul:Rule ] [ sh:class
  srul:ArchivingRule ] )`; `gist:sequence` `minCount 1`, `maxCount 1`, `datatype xsd:integer`.
  A set validated without the rules it orders fails this (the `sh:class` needs their types).
- **SHP-4.19** `[since v0.1.0]` `sruls:ArchivingRuleShape` — `targetClass srul:ArchivingRule`:
  `srul:archivesGraph` `minCount 1`, `maxCount 1`, `nodeKind sh:IRI`; `srul:archiveIriTemplate`
  `minCount 1`, `maxCount 1`, `datatype xsd:string`, `sh:pattern
  "^[a-zA-Z][a-zA-Z0-9+.-]*:[^{}]*\{timestamp\}[^{}]*$"` (a scheme, then exactly one `{timestamp}`,
  no other brace).
- **SHP-4.20** `[since v0.1.0]` The derived interface I is deliberately **not** a shape (pySHACL
  flattens the dataset and refuses GRAPH queries: "You performed a query operation requiring a
  dataset ... but operating currently on a single graph"). Instead:
  - `queries/derived_interface.rq` — `SELECT ?rule ?matchPattern ?constructPattern ?sharedVariable`:
    one row per (rule, match pattern, construct pattern, variable typed `spat:SparqlVariable` that
    appears as subject or object of some triple in `GRAPH ?matchPattern` and of some triple in
    `GRAPH ?constructPattern`), `ORDER BY ?rule ?sharedVariable`. Literal-position variables
    (`"?x"^^spat:var`) never match `?sharedVariable a spat:SparqlVariable`, so they are not listed.
  - `queries/empty_interface.rq` — `SELECT DISTINCT ?rule ?constructPattern`: rules having a match
    pattern and a construct pattern such that NO variable typed `spat:SparqlVariable` occurs (as
    subject or object) both in ANY of the rule's match-pattern graphs and in the construct-pattern
    graph; `ORDER BY ?rule`. Written with `FILTER NOT EXISTS` (not COUNT) because rdflib raises
    `NotBoundError` inside COUNT on unbound groups. A rule whose pattern graphs do not exist at all
    is reported as empty. With several construct patterns (VOC-1.21) each is tested on its own, so
  a construct pattern that shares no variable with L is reported even when another one does
  [since vNEXT].
  Both need a dataset-aware engine; in rdflib `Dataset.default_union = True` must be set first
  (TriG default-graph triples land in a context named after the file).
- **SHP-4.21** `[since v0.1.0]` Left to the compiler, by the shapes' own comments: the character
  restrictions on `filterText`/`bindText`; "every variable a filter or binding reads is bound";
  "a binding's variable is fresh"; a Construct graph being a constant and written by no other rule;
  a graph variable in R that L never binds; a minted variable that also appears in L; each
  function's arity and "every IRI argument is a declared variable"; order variables belonging to
  the forEach pattern and the order being total; two members at one position, one rule at two
  positions, `gist:isFirstMemberOf` contradicting `gist:sequence`; the empty interface (SHP-4.20).
- **SHP-4.22** `[since v0.1.0]` Consumers load this file together with
  `$SPARQLPATTERNS_DIR/ontologies/SparqlPatternsShapes.ttl` (default `../SparqlPatterns`) into one
  shapes graph and validate the rules' **default graph** only (pattern graphs are data, not
  validated): `validation/verify.py` (no vocabulary in the data, `inference` left at pyshacl's default `None` = none,
  `allow_warnings=True`; a missing SparqlPatterns shape file only prints a NOTE),
  `sparqlrules check` and `sparqlrules conformance` via `validate.shacl` (vocabulary merged into
  the data graph, `inference="none"`, `allow_warnings=True`; the shape files come from
  `vocab.Vocab.shapes`, SparqlPatternsShapes first).
- **SHP-4.23** `[since vNEXT]` `sruls:RuleApplicationShape`, target class `srul:RuleApplication`
  (VOC-6.7), for a history's log graph, not for rules: `gist:sequence` exactly 1, `xsd:integer`;
  `srul:appliedRule` exactly 1, `sh:IRI`; `gist:actualStartDateTime` and `gist:actualEndDateTime`
  exactly 1 each, `xsd:dateTime`; `gist:hasParticipant` at most 1; `sh:or` (at least one
  `srul:addedGraph`, at least one `srul:removedGraph`); each value of `srul:addedGraph` and
  `srul:removedGraph` is an IRI with exactly one `srul:targetGraph`, itself an IRI. Messages:
  "A rule application has exactly one integer gist:sequence.", "A rule application names exactly
  one srul:appliedRule, by IRI.", "A rule application has exactly one actual start and one actual
  end time, each an xsd:dateTime.", "A rule application has at most one participant.", "A rule
  application changed something: it has at least one srul:addedGraph or srul:removedGraph.",
  "An added or removed graph names exactly one srul:targetGraph, by IRI."
- **SHP-4.24** `[since vNEXT]` `sruls:ReversionShape`, target class `srul:Reversion` (VOC-6.10):
  `gist:sequence` exactly 1, `xsd:integer`; `srul:reverts` exactly 1, `sh:IRI`;
  `gist:actualStartDateTime` and `gist:actualEndDateTime` exactly 1 each, `xsd:dateTime`;
  `gist:hasParticipant` at most 1; `srul:appliedRule` none; `sh:or` (at least one added or removed
  graph), each an IRI conforming to `sruls:ChangeGraphShape`. Messages: "A reversion has exactly one
  integer gist:sequence.", "A reversion names exactly one record it reverts, by IRI, with
  srul:reverts.", "A reversion applies no rule: it has no srul:appliedRule.", "A reversion has
  exactly one actual start and one actual end time, each an xsd:dateTime.", "A reversion has at
  most one participant.", "A reversion changed something: it has at least one srul:addedGraph or
  srul:removedGraph.", and SHP-4.23's for the change graphs.

## Specifications

### Shape inventory

| Shape | Target | Line |
|---|---|---|
| `RuleShape` | class `srul:Rule` | 24 |
| `ConstructModeShape` | class `srul:Rule` | 96 |
| `ConstructOnceShape` | class `srul:Rule` | 105 |
| `ConstructPatternNoInstructionShape` | objects of `hasConstructPattern` | 118 |
| `NegativeConditionShape` | objects of `hasNegativeCondition` | 129 |
| `SparqlPatternShape` | class `spat:SparqlPattern` | 146 |
| `BindingShape` | objects of `hasBinding` | 170 |
| `BindingValueShape` | objects of `hasBinding` | 211 |
| `ExpressionShape` | objects of `bindExpression`, `filterExpression`; subjects of `function`, `args` | 230 |
| `AggregationShape` | objects of `hasAggregation` | 262 |
| `AggregatingRuleShape` | subjects of `hasAggregation` | 296 |
| `FilterConditionShape` | objects of `hasFilterCondition` | 328 |
| `FilterValueShape` | objects of `hasFilterCondition` | 359 |
| `RuleSetShape` | class `srul:RuleSet` | 380 |
| `ForEachRuleSetShape` | subjects of `forEach`, `orderBy` | 411 |
| `RuleSetMemberShape` | (none; via `sh:node`) | 431 |
| `ArchivingRuleShape` | class `srul:ArchivingRule` | 479 |

## Errors and warnings

All `sh:Violation`. A property shape's single message is reported for any of its constraints.

| ID | Shape / path | Exact `sh:message` |
|---|---|---|
| SHP-4.3 | RuleShape / `hasMatchPattern` | `A Rule must have at least one srul:hasMatchPattern (its L; several are a conjunction).` |
| SHP-4.3 | RuleShape / `hasConstructPattern` | `A Rule must have at least one srul:hasConstructPattern (its R; several are one R, written together).` [changed vNEXT] |
| SHP-4.3 | RuleShape / `hasNegativeCondition` | `srul:hasNegativeCondition must name a SparqlPattern by IRI; the pattern IS its named graph.` |
| SHP-4.3 | RuleShape / `strategy` | `srul:strategy must be srul:Once or srul:ToFixpoint.` |
| SHP-4.3 | RuleShape / `maxIterations` | `srul:maxIterations must be a single integer of at least 1. Zero or a negative bound cannot be satisfied by any run.` |
| SHP-4.3 | RuleShape / `rewriteMode` | `A Rule must state exactly one srul:rewriteMode, one of srul:_RewriteMode_construct, srul:_RewriteMode_assert or srul:_RewriteMode_rewrite. The fork between f(G), G union f(G) and DELETE/INSERT is semantic and must not be left implied.` |
| SHP-4.4 | ConstructModeShape | `A srul:_RewriteMode_construct rule writes its own graph, which a runner clears and fills again on each run: each of its construct patterns needs a srul:inGraph naming that graph.` [changed vNEXT] |
| SHP-4.5 | ConstructOnceShape | `A srul:_RewriteMode_construct rule computes f(G) once: it cannot be srul:ToFixpoint.` |
| SHP-4.6 | ConstructPatternNoInstructionShape | `A pattern used as srul:hasConstructPattern must not carry spat:instructionText: instruction such as a FILTER is meaningless in a construct template.` |
| SHP-4.7 | NegativeConditionShape | `A negative condition is a Basic Graph Pattern like any other SparqlPattern: no FILTER, OPTIONAL or UNION, and so no instructionText to splice into one. A test needing an inequality is not expressible as a NAC.` |
| SHP-4.8 | SparqlPatternShape / `inGraph` | `srul:inGraph must name a graph by IRI -- either a declared spat:SparqlVariable or a constant graph. No literal can name a graph.` |
| SHP-4.25 | SparqlPatternShape / `gist:idText` | `A pattern has at most one gist:idText, its identifier: a plain string. A match pattern reads it with <pattern> gist:idText "?x"^^spat:var.` |
| SHP-4.9 | BindingShape / `bindText` | `A binding carries exactly one non-blank srul:bindText string. A binding with no expression binds nothing, and whatever reads its variable reads nothing.` |
| SHP-4.9 | BindingShape / `bindExpression` | `A binding carries at most one srul:bindExpression: an expression node (a blank node), or a declared variable it copies -- not a literal.` |
| SHP-4.9 | BindingShape / `bindText` not-clause | `srul:bindText is an expression, not a clause: the engine supplies BIND, its parentheses and the AS ?variable. Write MD5(STR(?x)), not BIND(MD5(STR(?x)) AS ?y).` |
| SHP-4.9 | BindingShape / `bindsVariable` | `A binding names exactly one srul:bindsVariable, by IRI: a declared spat:LiteralVariable, as spat:hasSlotValue names one. A binding computes a value; a computed IRI is what spat:iriTemplate is for.` |
| SHP-4.10 | BindingValueShape | `A binding carries exactly one non-blank srul:bindText or one srul:bindExpression -- one, not both and not neither. With neither it binds nothing; with both, which value it binds would be a guess.` |
| SHP-4.11 | ExpressionShape / `function` | `An expression applies exactly one srul:function, one of the srul:Function members (srul:_Function_add ... srul:_Function_roundHalfAwayFromZero).` |
| SHP-4.11 | ExpressionShape / `args` | `An expression carries exactly one srul:args list. With none it has no operands; with two, which list it applies to would be a guess.` |
| SHP-4.12 | AggregationShape / `aggregateFunction` | `An aggregation applies exactly one srul:aggregateFunction: srul:_Aggregate_sum, _count, _min, _max or _avg.` |
| SHP-4.12 | AggregationShape / `aggregatesVariable` | `An aggregation folds exactly one srul:aggregatesVariable, named by IRI: a declared spat:SparqlVariable that L binds.` |
| SHP-4.12 | AggregationShape / `bindsVariable` | `An aggregation names exactly one srul:bindsVariable for its result, by IRI.` |
| SHP-4.13 | AggregatingRuleShape / `strategy` | `A rule with a srul:hasAggregation must state srul:strategy srul:Once. A sum re-taken after the rule adds to what it sums is wrong, and the old total stays beside the new one.` |
| SHP-4.13 | AggregatingRuleShape / `rewriteMode` | `A rule with a srul:hasAggregation cannot be a srul:_RewriteMode_rewrite: L \ I would be deleted from grouped matches, not single ones.` |
| SHP-4.14 | FilterConditionShape / `filterText` | `A filter condition carries exactly one non-blank srul:filterText string. A condition with no expression would silently widen the rule.` |
| SHP-4.14 | FilterConditionShape / `filterText` not-clause | `srul:filterText is an expression, not a clause: the engine supplies FILTER and its parentheses. Write ?a != ?b, not FILTER(?a != ?b).` |
| SHP-4.14 | FilterConditionShape / `filterExpression` | `A filter condition carries at most one srul:filterExpression, and it is an expression node, not a literal.` |
| SHP-4.15 | FilterValueShape | `A filter condition carries exactly one non-blank srul:filterText or one srul:filterExpression -- one, not both and not neither. With neither it would silently widen the rule; with both, which test applies would be a guess.` |
| SHP-4.16 | RuleSetShape / members | `A srul:RuleSet must have at least one gist:OrderedMember (via gist:isMemberOf), and each member must order exactly one srul:Rule or srul:ArchivingRule at exactly one integer gist:sequence. A set with no members applies nothing.` |
| SHP-4.16 | RuleSetShape / `strategy` | `A rule set's srul:strategy must be srul:Once or srul:ToFixpoint.` |
| SHP-4.16 | RuleSetShape / `maxIterations` | `A rule set's srul:maxIterations must be a single integer of at least 1.` |
| SHP-4.17 | ForEachRuleSetShape / `forEach` | `A rule set that iterates names exactly one srul:forEach pattern, by IRI. A srul:orderBy with no srul:forEach orders nothing.` |
| SHP-4.17 | ForEachRuleSetShape / `orderBy` | `A rule set with srul:forEach states exactly one non-empty srul:orderBy list. Without one, which item goes first would be up to the engine, and so would the result.` |
| SHP-4.18 | RuleSetMemberShape / `providesOrderFor` | `A rule-set member must name exactly one srul:Rule or srul:ArchivingRule with gist:providesOrderFor.` |
| SHP-4.18 | RuleSetMemberShape / `sequence` | `A rule-set member must carry exactly one integer gist:sequence. A member with no position cannot be ordered, and dropping it would run a shorter set without saying so.` |
| SHP-4.19 | ArchivingRuleShape / `archivesGraph` | `An archiving rule names exactly one graph to copy, by IRI, with srul:archivesGraph.` |
| SHP-4.19 | ArchivingRuleShape / `archiveIriTemplate` | `An archiving rule states exactly one srul:archiveIriTemplate: an absolute IRI template whose only slot is {timestamp}.` |

## Usage

```python
import rdflib, pyshacl
shapes = rdflib.Graph().parse("ontologies/SparqlRulesShapes.ttl")
shapes.parse("../SparqlPatterns/ontologies/SparqlPatternsShapes.ttl")
data = rdflib.Graph().parse("rules.trig", format="trig")   # plain Graph: default graph only
conforms, report_graph, text = pyshacl.validate(data, shacl_graph=shapes, allow_warnings=True)
```

Observed outcomes (pyshacl 0.40.1) for probes run while writing this spec: a rule with two
strategies `srul:Once, srul:ToFixpoint` under Construct → ConstructOnceShape message plus
`srul:strategy must be srul:Once or srul:ToFixpoint.`; `srul:args ()` → conforms;
`"urn:x:{timestamp}"` → conforms; `"http://x/{timestamp}/{timestamp}"` → archive-template message;
`srul:filterText "?a"^^spat:var` → filterText message; `srul:bindText " bind (1 AS ?b)"` →
bindText-clause message; `srul:bindText "MD5(?a)"@en` → bindText message.

## Implementation map

| ID | Where |
|---|---|
| SHP-4.1–4.19 | `ontologies/SparqlRulesShapes.ttl` (line per shape in the inventory) |
| SHP-4.20 | `SparqlRulesShapes.ttl:455-470` (comment); `queries/derived_interface.rq`; `queries/empty_interface.rq`; consumers `validation/verify.py` §5–§6, `src/sparqlrules/validate.py` `empty_interface` |
| SHP-4.21 | comments at `SparqlRulesShapes.ttl:92-95`, `141-145`, `165-169`, `225-229`, `318-327`, `373-379`, `408-410` |
| SHP-4.22 | `validation/verify.py:99-107,116,122`; `src/sparqlrules/validate.py` `shapes_graph`, `shacl`; `src/sparqlrules/vocab.py` `Vocab.shapes`; `src/sparqlrules/conformance.py` `check_shapes`; `src/sparqlrules/check.py` |

## Testing

No `pytest` test validates against `SparqlRulesShapes.ttl`. The shapes are exercised by
`validation/verify.py` (not run by pytest) and by the `== shapes` section of `sparqlrules
conformance` (`conformance.check_shapes`, CLI only; `tests/test_conformance.py` calls `run_case`
only), which requires every case that expects a result to conform.

| ID | Positive (conforms) | Negative (caught) |
|---|---|---|
| SHP-4.1–4.2 | verify.py §1 parse | **no test** of header or severities |
| SHP-4.3 | verify.py §3, §8; conformance shapes section | verify.py §4 `missing rewriteMode`, `unknown strategy`, `zero maxIterations` (`two construct patterns` removed in vNEXT: now legal). `hasNegativeCondition` nodeKind: **no negative case**. |
| SHP-4.4 | verify.py §3 (`example_rule.trig`, `example_multi_construct_rule.trig` etc.) | §4 `Construct with no output graph`, focus `ConstructNoGraph`; focus `TwoConstructs` (the second of two construct patterns has no graph) |
| SHP-4.5 | verify.py §3 | §4 `Construct run to a fixpoint`, focus `ConstructToFixpoint` |
| SHP-4.6 | verify.py §3 | §4 `instructionText on R` |
| SHP-4.7 | verify.py §3 (`example_nac_rule.trig`) | §4 `instructionText on a NAC` |
| SHP-4.8 | verify.py §3 (`example_graph_rule.trig`) | §4 `literal graph scope` |
| SHP-4.9 | verify.py §3 (`example_binding_rule.trig`) | §4 `blank bindText`, `bindText is a clause`, `literal bindsVariable`; focus `NoBindText_B`, `BindClause_B`, `LiteralBinding_B`, `ResourceBinding_B` |
| SHP-4.10 | verify.py §3 | §4 `bindText and bindExpression`, focus `BothValues_B` |
| SHP-4.11 | verify.py §3 (`example_aggregation_rule.trig`, `example_for_each_rule_set.trig`) | §4 `unknown function`, focus `UnknownFunction_E`. Missing `args`: **no negative case**. |
| SHP-4.12 | verify.py §3 | §4 `aggregation with no function`, focus `NoAggregateFunction_A`. `aggregatesVariable`/`bindsVariable` failures: **no negative case**. |
| SHP-4.13 | verify.py §3 | §4 `aggregation run to fixpoint`, focus `AggregateToFixpoint`. Rewrite branch: **no negative case**. |
| SHP-4.14 | verify.py §3, §8 | §4 `blank filterText`, `filterText is a clause`; focus `EmptyFilter_F`, `FilterClause_F` |
| SHP-4.15 | verify.py §3 | §4 `filterText and filterExpression`, focus `BothFilters_F` |
| SHP-4.16 | verify.py §3 (`example_for_each_rule_set.trig`, `example_archiving_rule.trig`), §8 | §4 focus `EmptySet`, `UnplacedSet`, `OrdersAPattern`. Set `strategy`/`maxIterations`: **no negative case**. |
| SHP-4.17 | verify.py §3 | §4 `orderBy without forEach`, `forEach without orderBy`; focus `OrderWithoutItems`, `ItemsWithoutOrder`. Empty `orderBy ()`: **no negative case**. |
| SHP-4.18 | verify.py §3 | via SHP-4.16 focus nodes (nested `sh:detail`) |
| SHP-4.19 | verify.py §3 (`example_archiving_rule.trig`) | §4 `archive with no source`, `archive template slot`; focus `ArchiveNoSource`, `ArchiveBadTemplate` |
| SHP-4.20 | verify.py §5 (`interface members in …`), §6 (`empty-I rules in …`); `sparqlrules check` stage `interface` | §6 `EmptyInterface` |
| SHP-4.21 | conformance `refuse/*`, `construct/refuse-*`, `mint/refuse-*`, `forEach/tie` (compiler side) | — |
| SHP-4.22 | verify.py header NOTE path | **no test** that verify and `validate.shacl` agree |

## Suspected bugs

1. **ExpressionShape contradicts BindingShape on variable copies** (`SparqlRulesShapes.ttl:190` vs
   `:232,239-255`). BindingShape's message says a `bindExpression` may be "a declared variable it
   copies", and the compiler compiles `BIND(?a AS ?b)`; but ExpressionShape targets every object of
   `srul:bindExpression` and requires `srul:function` and `srul:args`. Scenario: `[
   srul:bindsVariable v:b ; srul:bindExpression v:a ]` → two Violations ("An expression applies
   exactly one srul:function…", "An expression carries exactly one srul:args list…"). Medium.
2. **Misleading messages because one message covers several constraints** (SHP-4.3). Scenario A:
   `srul:strategy srul:Once, srul:ToFixpoint` reports "srul:strategy must be srul:Once or
   srul:ToFixpoint." though both values are legal (the failure is `maxCount`). Scenario B:
   `srul:hasMatchPattern []` (a blank node) reports "A Rule must have at least one
   srul:hasMatchPattern" though it has one (the failure is `nodeKind`). Low.
3. **ExpressionShape message ends its member range at the wrong member**
   (`SparqlRulesShapes.ttl:247`): "(srul:_Function_add ... srul:_Function_roundHalfAwayFromZero)"
   but `_Function_substring` is also allowed (last in `sh:in`). Low.
4. **`maxIterations` typed per the ontology's range is refused** (`SparqlRulesShapes.ttl:74,402` vs
   `SparqlRulesDefinitions.ttl:568`). Scenario: `srul:maxIterations "3"^^xsd:positiveInteger` →
   Violation. (Also in VOC-1.) Low.
5. **The comment that untyped conditions/bindings are still seen is true, but untyped rules,
   patterns and sets are not targeted at all** (`targetClass` at lines 26, 148, 382, 481). Scenario:
   a pattern missing `a spat:SparqlPattern` with `srul:inGraph "people"` conforms; a rule missing
   `a srul:Rule` with no mode conforms. The compiler refuses both, so low.
6. **Shapes are silent on several vocabulary "must"s** (ToFixpoint without `maxIterations`;
   `maxIterations` with `Once`; ToFixpoint/forEach sets holding Construct, archiving or aggregating
   members; aggregation with `Once` defaulted rather than stated passes the compiler but fails
   SHP-4.13 — the reverse direction). Scenario: `sparqlrules check` passes `shacl` and fails
   `compile`, or vice versa for an aggregating rule with no `srul:strategy`. Low.
