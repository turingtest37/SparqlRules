# VOC-6 — The history's terms

## Purpose

The `srul:` terms a run's history is written in (RUN-4). They describe changes to a store, not
rules: they never appear in a rule file, and the compiler does not read them there (a file
holding only a record loads as a rule base with no rules).
Everything gist already says is said in gist (`gist:Event`, `gist:sequence`, `gist:isBasedOn`,
`gist:hasParticipant`, `gist:actualStartDateTime`/`EndDateTime`); the terms below are only what
gist has no word for. Source: `ontologies/SparqlRulesDefinitions.ttl`. Shape: SHP-4.23.

## Requirements

- **VOC-6.1** `[since vNEXT]` `srul:RuleApplication` (`rdfs:subClassOf gist:Event`, prefLabel
  "Rule Application"): one application of a rule or an archiving rule that changed a store, as a
  history records it. Being a `gist:Event` with both an actual start and end, a reasoner classifies
  it as a `gist:HistoricalEvent`; the record never asserts that.
- **VOC-6.2** `[since vNEXT]` `srul:appliedRule` (`owl:ObjectProperty`, `rdfs:subPropertyOf
  gist:isBasedOn`, domain `srul:RuleApplication`): the `srul:Rule` or `srul:ArchivingRule`
  applied. A subproperty, so that `gist:isBasedOn` reaches both the rule and its rule set.
- **VOC-6.3** `[since vNEXT]` [changed vNEXT: domain `srul:HistoryRecord` (VOC-6.11), so that a
  reversion may have them; with `srul:RuleApplication` as the domain, every reversion made the
  vocabulary and the log inconsistent under an OWL reasoner, since the two classes are disjoint]
  `srul:addedGraph` and `srul:removedGraph` (`owl:ObjectProperty`, domain `srul:HistoryRecord`): a named graph holding exactly the triples the application added
  to (removed from) one graph of the store. One per graph changed in that direction.
- **VOC-6.4** `[since vNEXT]` `srul:targetGraph` (`owl:ObjectProperty`, `owl:FunctionalProperty`):
  of an added or removed graph, the graph of the store it describes.
- **VOC-6.5** `[since vNEXT]` `srul:_Graph_default` (`owl:NamedIndividual`): stands for a store's
  default graph, which has no IRI of its own, as a `srul:targetGraph`.
- **VOC-6.6** `[since vNEXT]` The record's order is `gist:sequence` on the application (an
  `xsd:integer`, from 1). gist gives `gist:sequence` only `gist:domainIncludes gist:OrderedMember`,
  so using it here adds no entailment. A history is deliberately not a `gist:OrderedCollection`:
  `gist:OrderedMember` is defined through `gist:Component`, which would make each application a
  component of the log.
- **VOC-6.7** `[since vNEXT]` Shape `sruls:RuleApplicationShape` (SHP-4.23): a
  `srul:RuleApplication` has exactly one `gist:sequence` (`xsd:integer`), exactly one
  `srul:appliedRule` (an IRI), exactly one `gist:actualStartDateTime` and one
  `gist:actualEndDateTime` (`xsd:dateTime`), at most one `gist:hasParticipant`, and at least one
  `srul:addedGraph` or `srul:removedGraph`; each added or removed graph has exactly one
  `srul:targetGraph` (an IRI). A record that changed nothing does not exist (RUN-4.4).

- **VOC-6.8** `[since vNEXT]` `srul:Reversion` (`rdfs:subClassOf gist:Event`, prefLabel
  "Reversion"): a record in a history that takes back an earlier record's change by making its
  inverse (RUN-4.19), so that the history only grows. Like a `srul:RuleApplication` it has a
  `gist:sequence`, an actual start and end, at most one participant, and added and removed graphs;
  unlike one, it applies no rule. `srul:Reversion` and `srul:RuleApplication` are disjoint.
- **VOC-6.9** `[since vNEXT]` `srul:reverts` (`owl:ObjectProperty`, `owl:FunctionalProperty`,
  domain `srul:Reversion`, range `srul:HistoryRecord`): the record whose
  change a reversion takes back. That a record is reverted by at most one standing reversion is
  checked by `revert` (RUN-4-E8), not declared (as inverse functional): a rolled-back reversion
  leaves the record free to be reverted again.
- **VOC-6.10** `[since vNEXT]` Shape `sruls:ReversionShape` (SHP-4.24): exactly one `gist:sequence`
  (`xsd:integer`), exactly one `srul:reverts` (an IRI), exactly one actual start and end
  (`xsd:dateTime`), at most one `gist:hasParticipant`, no `srul:appliedRule`, and at least one
  added or removed graph, each with exactly one `srul:targetGraph`.

- **VOC-6.11** `[since vNEXT]` `srul:HistoryRecord` (`rdfs:subClassOf gist:Event`, prefLabel
  "History Record"): anything a history records, in its one total order: a rule application or a
  reversion. `srul:RuleApplication` and `srul:Reversion` are its subclasses, disjoint with each
  other; the properties every record has are declared on it. The runner writes the subclass, never
  this class itself. The name is the agent's proposal (R-19).
- **VOC-6.12** `[since vNEXT]` No domain or range of a history property may exclude a kind of record:
  `validation/verify.py` checks that the domain of `srul:addedGraph` and `srul:removedGraph`, and
  the range of `srul:reverts`, is a superclass (in the vocabulary's own `rdfs:subClassOf`) of both
  `srul:RuleApplication` and `srul:Reversion`. SHACL cannot see this class of mistake: it does not
  apply domains.
## Specifications

| Term | Kind | Domain | Range / value |
|---|---|---|---|
| `srul:RuleApplication` | class ⊑ `srul:HistoryRecord` | | |
| `srul:appliedRule` | object property ⊑ `gist:isBasedOn` | `srul:RuleApplication` | a rule or archiving rule |
| `srul:addedGraph` | object property | `srul:HistoryRecord` | a named graph IRI |
| `srul:removedGraph` | object property | `srul:HistoryRecord` | a named graph IRI |
| `srul:targetGraph` | functional object property | | a graph IRI, or `srul:_Graph_default` |
| `srul:_Graph_default` | named individual | | |
| `srul:HistoryRecord` | class ⊑ `gist:Event` | | |
| `srul:Reversion` | class ⊑ `srul:HistoryRecord`, disjoint with `srul:RuleApplication` | | |
| `srul:reverts` | functional object property | `srul:Reversion` | `srul:HistoryRecord` |

## Errors and warnings

None: the terms are written by the runner, not by authors. `validation/verify.py` checks that
each is declared with a definition and a scope note, and that the shape accepts the record in
`examples/example_history.trig` and rejects `examples/example_history_invalid.trig`.

## Usage

See RUN-4.9.

## Implementation map

| Requirement | File |
|---|---|
| VOC-6.1–6.6 | `ontologies/SparqlRulesDefinitions.ttl` |
| VOC-6.7 | `ontologies/SparqlRulesShapes.ttl` (`sruls:RuleApplicationShape`) |
| VOC-6.8, 6.9 | `ontologies/SparqlRulesDefinitions.ttl` |
| VOC-6.10 | `ontologies/SparqlRulesShapes.ttl` (`sruls:ReversionShape`) |
| VOC-6 checks | `validation/verify.py` |

## Testing

`validation/verify.py` (declarations, the example and its negative) and `tests/test_history.py`
(every `history/*` case's expected log, and the log of a recorded run, conform to the shape).

## Suspected bugs

None known.
