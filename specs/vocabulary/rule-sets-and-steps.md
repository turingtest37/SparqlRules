# VOC-3 — Rule sets, per-item iteration and archiving rules

## Purpose

How rules are grouped and ordered into a job: `srul:RuleSet` with reified `gist:OrderedMember`
membership, the set's own strategy, per-item processing (`srul:forEach`, `srul:orderBy`), and
the one non-pattern step, `srul:ArchivingRule`. Source: `ontologies/SparqlRulesDefinitions.ttl`.
Shapes: SHP-4.16–4.19.

## Requirements

### Rule sets and membership

- **VOC-3.1** `[since v0.1.0]` `srul:RuleSet` (`rdfs:subClassOf gist:OrderedCollection`, prefLabel
  "Rule Set"): "An ordered collection of Rules, applied in sequence as a unit." A set is a resource
  with an IRI, so it can carry a label, a definition and its own validity period (a revised
  guideline is a revised rule *set*). Order is a declaration of intent, not a proof of confluence.
- **VOC-3.2** `[since v0.1.0]` Membership and order come from gist and are not restated: each member
  is a `gist:OrderedMember` carrying `gist:isMemberOf` → the set, `gist:providesOrderFor` → the
  member (a `srul:Rule` or a `srul:ArchivingRule`), and `gist:sequence` → its integer position.
  The position belongs to the membership, so one rule can sit at different positions in different
  sets. A set must have at least one member; each member exactly one `providesOrderFor` (typed
  `srul:Rule` or `srul:ArchivingRule` in the validated data) and exactly one `xsd:integer`
  `gist:sequence` (SHP-4.16, SHP-4.18). `rdf:List` is not used for membership (SPARQL cannot
  recover a position from a list).
- **VOC-3.3** `[since v0.1.0]` `gist:precedesDirectly` (relative order) is "Deliberately
  unsupported, and refused rather than ignored". `gist:isFirstMemberOf` may be stated (the
  lab-safety example does); the shapes do not check it ("contradicting gist:sequence" is left to the
  engine), and the compiler refuses a contradiction. Also left to the engine: two members at the same
  position, one rule at two positions.
- **VOC-3.4** `[since v0.1.0]` A set may carry `srul:strategy` (≤1, `Once`/`ToFixpoint`) and
  `srul:maxIterations` (≤1, `xsd:integer` ≥1) (VOC-1.16, VOC-1.18; SHP-4.16). The set's strategy
  governs how many times the whole ordered pass is made, "which is what a cascade needs when a later
  rule feeds an earlier one"; each member still iterates by its own strategy. For a `forEach` set
  `srul:Once` "is nearly always right". A `ToFixpoint` set may not contain a Construct rule
  (VOC-1.14), an archiving rule (VOC-3.8) or — per the `hasAggregation` scopeNote — an aggregating
  rule; none of these is in the shapes (compiler only).

### Per-item iteration

- **VOC-3.5** `[since v0.1.0]` `srul:forEach` (`owl:ObjectProperty`, domain `srul:RuleSet`, range
  `spat:SparqlPattern`): the items a set processes one at a time. Each match of the pattern is one
  item. The items are fixed when the set starts: the pattern is matched **once**, against the graph
  as it was, and its matches are sorted by `srul:orderBy`. Then for each item in turn every member
  rule runs once, in `gist:sequence` order, against the graph as the previous rules and items left
  it, with each variable of the forEach pattern bound to the item's value (a `VALUES` clause). A
  member that mentions no item variable is not restricted and runs against the whole graph once per
  item ("usually a mistake"; the compiler refuses it). The pattern only selects; it is never
  written; a member that should act only on items in some state says so in its own match pattern
  or negative condition, so that the set can be rerun. Example: `:Postings srul:forEach
  :Postings_Items ; srul:orderBy ( :_seq ) .` Purpose: work whose outcome depends on order
  (running totals, first come first served, counters), which neither a single pass nor a fixpoint
  reproduces.
- **VOC-3.6** `[since v0.1.0]` `srul:orderBy` (`owl:ObjectProperty`, domain `srul:RuleSet`, range
  `rdf:List`): a list of declared variables of the forEach pattern, compared left to right, each
  ascending. A set with `forEach` states exactly one non-empty `orderBy`, and an `orderBy` needs a
  `forEach` (SHP-4.17). The order must be **total**: two items equal on every key make the engine
  refuse to run (checked when the set starts, against the data), rather than break the tie
  arbitrarily. Values compare as SPARQL ORDER BY: numbers numerically, strings by code point,
  dates/times chronologically; mixing kinds under one key is refused.

### Archiving rules

- **VOC-3.7** `[since v0.1.0]` `srul:ArchivingRule` (`rdfs:subClassOf gist:Specification`,
  prefLabel "Archiving Rule"): "A step of a rule set that copies a named graph, exactly, into a new
  graph whose IRI is minted from the time of the run." It is **not** a `srul:Rule` (each run
  creates a new graph: the one deliberately non-deterministic operation). The copy holds exactly the
  source's triples; what the copy is, is said in the default graph in PROV-O:
  `<copy> prov:wasDerivedFrom <source> ; prov:generatedAtTime "…"^^xsd:dateTime`. A target that
  already holds triples is refused rather than merged into.
- **VOC-3.8** `[since v0.1.0]` An archiving rule is a member of a `srul:RuleSet` like a rule, and its
  position is what it captures: before a Construct rule that refreshes its graph it keeps the
  previous output; after, the new one. So a rule base that also writes the archived graph must
  declare that order. It runs once per run: it may not be a member of a `srul:forEach` set or of a
  `srul:ToFixpoint` set.
- **VOC-3.9** `[since v0.1.0]` `srul:archivesGraph` (`owl:ObjectProperty`, domain
  `srul:ArchivingRule`, **no range**): the named graph to copy — exactly one, an IRI (SHP-4.19), a
  constant graph, never a variable ("decided when the rule is written, not by the data"; the
  compiler refuses a declared variable).
- **VOC-3.10** `[since v0.1.0]` `srul:archiveIriTemplate` (`owl:DatatypeProperty`, `subPropertyOf
  gist:containedText`, domain `srul:ArchivingRule`, range `xsd:string`): the IRI of the created
  graph, an RFC 6570 Level 1 template with exactly one slot, `{timestamp}`. Example
  `https://example.org/archive/staff/{timestamp}`. `{timestamp}` is the time the run started, in
  UTC, to the second, written `YYYYMMDDTHHMMSSZ` (e.g. `20261024T221530Z`) — letters and digits only,
  so it needs no escaping and sorts in time order. Every archiving rule in a run uses the same time.
  The template must be absolute, as `spat:iriTemplate`'s must. Shape: exactly one `xsd:string`
  matching `^[a-zA-Z][a-zA-Z0-9+.-]*:[^{}]*\{timestamp\}[^{}]*$` (SHP-4.19).

## Specifications

### Domain / range / cardinality

| Property | Type | Domain | Range | Cardinality (enforced by) |
|---|---|---|---|---|
| `gist:isMemberOf` (inverse, from the set) | Object | `gist:OrderedMember` | the set | ≥1 per `srul:RuleSet` (shape + compiler) |
| `gist:providesOrderFor` | Object | member | `srul:Rule` or `srul:ArchivingRule` | exactly 1 (shape + compiler) |
| `gist:sequence` | Datatype | member | `xsd:integer` | exactly 1 (shape + compiler) |
| `strategy` / `maxIterations` on a set | — | `RuleSet` | as VOC-1 | ≤1 each (shape) |
| `forEach` | Object | `RuleSet` | `spat:SparqlPattern` | exactly 1 when either `forEach` or `orderBy` is present (shape + compiler) |
| `orderBy` | Object | `RuleSet` | `rdf:List` | exactly 1, not `rdf:nil`, when either is present (shape + compiler) |
| `archivesGraph` | Object | `ArchivingRule` | — (IRI) | exactly 1 (shape + compiler) |
| `archiveIriTemplate` | Datatype ⊑ `gist:containedText` | `ArchivingRule` | `xsd:string` | exactly 1, one `{timestamp}` slot, absolute (shape + compiler) |

### Timestamp format

`{timestamp}` = run start converted to UTC, `strftime("%Y%m%dT%H%M%SZ")`, e.g. a run at
2026-10-24 22:15:30 UTC writes `20261024T221530Z`. `prov:generatedAtTime` is written as an
`xsd:dateTime` (`%Y-%m-%dT%H:%M:%SZ` in the runner).

### Placement rules for an archiving rule (vocabulary level)

| Set kind | Archiving rule allowed |
|---|---|
| plain set, `srul:Once` | yes, at its declared `gist:sequence` |
| `srul:forEach` set | no |
| `srul:ToFixpoint` set | no |
| no rule set, and a rule writes the archived graph | no — order must be declared (compiler) |

## Errors and warnings

Shape messages (`sh:Violation`):

| Situation | Exact message |
|---|---|
| set with no members, or a member failing RuleSetMemberShape | `A srul:RuleSet must have at least one gist:OrderedMember (via gist:isMemberOf), and each member must order exactly one srul:Rule or srul:ArchivingRule at exactly one integer gist:sequence. A set with no members applies nothing.` |
| member's `providesOrderFor` | `A rule-set member must name exactly one srul:Rule or srul:ArchivingRule with gist:providesOrderFor.` |
| member's `sequence` | `A rule-set member must carry exactly one integer gist:sequence. A member with no position cannot be ordered, and dropping it would run a shorter set without saying so.` |
| set strategy | `A rule set's srul:strategy must be srul:Once or srul:ToFixpoint.` |
| set maxIterations | `A rule set's srul:maxIterations must be a single integer of at least 1.` |
| `orderBy` without (or bad) `forEach` | `A rule set that iterates names exactly one srul:forEach pattern, by IRI. A srul:orderBy with no srul:forEach orders nothing.` |
| `forEach` without (or empty) `orderBy` | `A rule set with srul:forEach states exactly one non-empty srul:orderBy list. Without one, which item goes first would be up to the engine, and so would the result.` |
| `archivesGraph` | `An archiving rule names exactly one graph to copy, by IRI, with srul:archivesGraph.` |
| `archiveIriTemplate` | `An archiving rule states exactly one srul:archiveIriTemplate: an absolute IRI template whose only slot is {timestamp}.` |

Note: `RuleSetMemberShape` has no target of its own; it is reached only through RuleSetShape's
`sh:node`. When a member fails it, the top-level result has the **set** as focus node and the
RuleSetShape message; pyshacl (0.40.1) attaches the member's own failure (focus node = the member,
member message) as a nested `sh:detail` result, not as a top-level `sh:result` (observed on
`UnplacedSet_1` and `OrdersAPattern_1` in `example_rule_invalid.trig`).

Compiler messages for these terms (specified under `specs/compiler/`) include
`"{n} srul:RuleSets declared; a rule base has at most one"`, `"membership {mem} needs exactly one
gist:providesOrderFor and one gist:sequence"`, `"{mem} orders {x}, which is not a srul:Rule or a
srul:ArchivingRule"`, `"{label}: a srul:RuleSet with no members runs nothing"`, `"{label}: two
members share a gist:sequence"`, `"{label}: a rule is a member twice"`, `"…: a srul:Rule or
srul:ArchivingRule that is not a member of {label}, so it would never run; give it a
gist:OrderedMember"`, `"{label}: gist:isFirstMemberOf contradicts gist:sequence"`,
`"{label}: a srul:forEach set needs exactly one srul:forEach and one srul:orderBy"`,
`"{label}: srul:orderBy is empty"`, `"{label}: srul:orderBy names {k}, which the srul:forEach
pattern does not bind"`, `"{label}: srul:archivesGraph must name a constant graph by its IRI"`,
`"{label}: an archiving rule needs a srul:archiveIriTemplate"`, `"{label}: srul:archiveIriTemplate
{t} must have exactly one slot, {timestamp}"`, `"two archiving rules share the template {t}, so in
one run they would write the same graph"`, and the `ns.REFUSED` text for `gist:precedesDirectly`:
`"is deliberately unsupported: order a rule set with gist:sequence"`.

## Usage

```trig
:Nightly a srul:RuleSet ; skos:prefLabel "Nightly price list" .
:Nightly_1 a gist:OrderedMember ;
    gist:isMemberOf :Nightly ; gist:providesOrderFor :KeepPrices ; gist:sequence 1 .
:Nightly_2 a gist:OrderedMember ;
    gist:isMemberOf :Nightly ; gist:providesOrderFor :PublishPrices ; gist:sequence 2 .
:KeepPrices a srul:ArchivingRule ;
    srul:archivesGraph <http://example.org/shop/graph/prices> ;
    srul:archiveIriTemplate "http://example.org/shop/archive/prices/{timestamp}" .
```

Per-item set (from `examples/example_for_each_rule_set.trig`):

```trig
:Bookings a srul:RuleSet ;
    srul:forEach :Bookings_Items ; srul:orderBy ( v:_arrival ) ; srul:strategy srul:Once .
:Bookings_Items a spat:SparqlPattern .
:Bookings_Items { v:_Req a ex:Request ; ex:arrival "?arrival"^^spat:var ; ex:status ex:Pending . }
```

## Implementation map

| ID | Where |
|---|---|
| VOC-3.1–3.3 | `SparqlRulesDefinitions.ttl:765-811`; compiler `rulebase.RuleBase._members`; `ns.REFUSED` |
| VOC-3.4 | `SparqlRulesDefinitions.ttl:453-471`, `770-774`; compiler `RuleBase._check_set` |
| VOC-3.5 | `SparqlRulesDefinitions.ttl:145-177`; compiler `RuleBase._load_for_each`, `_check_for_each`, `item_query`, `sort_items` |
| VOC-3.6 | `SparqlRulesDefinitions.ttl:422-442`; compiler `RuleBase._load_for_each`, `sort_items` |
| VOC-3.7–3.8 | `SparqlRulesDefinitions.ttl:620-643`; compiler `rulebase.Archive`, `RuleBase._load_archive`, `_order_steps`, `_check_for_each`, `_check_set`; `emit.py` (`ADD SILENT`, PROV insert); `run.py` (PROV triples) |
| VOC-3.9 | `SparqlRulesDefinitions.ttl:86-91`; `RuleBase._load_archive` |
| VOC-3.10 | `SparqlRulesDefinitions.ttl:490-503`; `rulebase.archive_stamp`, `Archive.target`, `RuleBase.check_template` |

## Testing

| ID | Verified by |
|---|---|
| VOC-3.1–3.2 | verify.py §4 focus nodes `EmptySet`, `UnplacedSet`, `OrdersAPattern`; §8 `the set flags before it reviews`; conformance `order/sequence`, `order/sequence-graphs`, `refuse/empty-rule-set`, `refuse/sequence-not-integer`. |
| VOC-3.3 | conformance `refuse/precedes-directly`. `isFirstMemberOf` contradiction, duplicate sequence, rule twice: **no conformance case** (compiler checks exist). |
| VOC-3.4 | conformance `construct/refuse-fixpoint-set`, `archive/refuse-fixpoint-set`, `refuse/fixpoint-set-aggregation`. A `ToFixpoint` set that converges: **no test** of the set-level strategy found by name. |
| VOC-3.5 | verify.py §7g; conformance `forEach/order`, `forEach/graphs`, `oneOf/forEach-items`, `requiresDatatype/forEach-items`, `construct/refuse-forEach`, `archive/refuse-forEach`. Member mentioning no item variable: **no conformance case**. |
| VOC-3.6 | verify.py §4 `caught: orderBy without forEach`, `caught: forEach without orderBy`; conformance `forEach/tie`. Mixed kinds under one key: **no test**. |
| VOC-3.7–3.8 | conformance `archive/basic`, `before-refresh`, `after-refresh`, `empty-source`, `refuse-existing-target`, `refuse-undeclared-order`; `tests/test_examples.py::test_a_comment_only_step_goes_with_the_next_update`. |
| VOC-3.9 | verify.py §4 `caught: archive with no source`, focus node `ArchiveNoSource`. Variable as source: **no test**. |
| VOC-3.10 | verify.py §4 `caught: archive template slot`, focus node `ArchiveBadTemplate`; conformance `archive/refuse-template`. Timestamp format: conformance `archive/*` via `run_time`. Two rules sharing a template: **no test**. |

## Suspected bugs

1. **Examples whose own data cannot be matched** — `examples/example_for_each_rule_set.trig`
   puts its data in `<http://example.org/booking/data>` (line 33) but `:Bookings_Items`, `:Accept_L`
   and `:Reject_L` have no `srul:inGraph`, so they match the default graph only (VOC-1.19).
   Scenario: loading the file as both rules and data (`Runner.load(file text)`, oxigraph) yields
   **no items** and changes nothing, while the header table promises r1/r2/r4 accepted and r3
   rejected; `examples/README.md` lists it as "runs". (The same defect in the aggregation example is
   listed in VOC-5.) Medium.
2. **No shape covers a set's placement rules**: a `ToFixpoint` set holding a Construct rule, an
   archiving rule or an aggregating rule, and a `forEach` set holding a Construct or archiving rule,
   all conform to SHACL; only the compiler refuses. Scenario: `sparqlrules check` passes `shacl`
   then fails `compile` with "would union its output over several passes". Low (documented as the
   compiler's job only for some of these in the shapes' comments).
