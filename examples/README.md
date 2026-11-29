# Examples

**Start with [`lab-safety/`](lab-safety/)**: a realistic clinical-trial monitoring job, meaning
a rule set with a filter, a mint, a guard, and a destination graph. Its README shows the SPARQL
the compiler produces and the results of running the set twice, copied from a real run.

**Rules about statements**: [`triple-terms/`](triple-terms/) holds three rules over RDF 1.2 claims
(statements with a source and a confidence): accept the trusted ones, accept or flag the rest by
confidence, and record which claim each derived fact came from. They need `target = "sparql12"`; its
README shows the compiled SPARQL 1.2 and the results. The guide is
[`documentation/triple-terms.md`](../documentation/triple-terms.md).

The single-feature examples each teach one part of the vocabulary. `validation/verify.py`
checks that every one conforms to the shapes and does what its comments claim.
`tests/test_examples.py` checks the last column: which ones the `sparqlrules` compiler runs.

| File | Mode | Teaches | Compiler |
|---|---|---|---|
| [`example_rule.trig`](example_rule.trig) | Construct | the basic shape: L, R, and variables as typed individuals; R writes a graph of its own | runs |
| [`example_minting_rule.trig`](example_minting_rule.trig) | Assert | minting a node with `spat:iriTemplate` and slots | runs |
| [`example_minting_function_rule.trig`](example_minting_function_rule.trig) | Construct | minting through a shared `spat:MintingFunction`; two Construct rules sharing one graph | runs |
| [`example_binding_rule.trig`](example_binding_rule.trig) | Construct | `srul:hasBinding` with `srul:bindText`: values computed from the match | runs |
| [`example_rewrite_rule.trig`](example_rewrite_rule.trig) | Rewrite | I authored by repetition; what gets deleted | runs |
| [`example_nac_rule.trig`](example_nac_rule.trig) | Assert | a negative condition guarding a mint; `ToFixpoint` and its budget | runs |
| [`example_oneof_rule.trig`](example_oneof_rule.trig) | Assert | `spat:oneOf` as a generator on the construct side | runs |
| [`example_graph_rule.trig`](example_graph_rule.trig) | Assert | `srul:inGraph` with a graph variable | runs |
| [`example_multi_match_rule.trig`](example_multi_match_rule.trig) | Assert | several match patterns joined as one L | runs |
| [`example_multi_construct_rule.trig`](example_multi_construct_rule.trig) | Assert | several construct patterns as one R, each writing its own graph; a minted IRI shared by both | runs |
| [`example_pattern_id_rule.trig`](example_pattern_id_rule.trig) | Assert | a pattern's `gist:idText` read by its own match pattern, and minted into each finding | runs |
| [`example_aggregation_rule.trig`](example_aggregation_rule.trig) | Assert | `srul:hasAggregation` (sum and count) and a `srul:bindExpression` tree computed from the totals | runs |
| [`example_for_each_rule_set.trig`](example_for_each_rule_set.trig) | Rewrite | `srul:forEach` and `srul:orderBy`: seats allocated first come first served, where a single pass would oversell; `srul:filterExpression` trees | runs |
| [`example_archiving_rule.trig`](example_archiving_rule.trig) | Construct | `srul:ArchivingRule`: a dated copy of a Construct rule's graph, kept before the refresh replaces it | runs |
| [`example_rule_invalid.trig`](example_rule_invalid.trig) | — | one rule per constraint violated: the negative test | refused, as it should be |
| [`example_history.trig`](example_history.trig) | — | a history: what a runner keeping one writes for two applications (`srul:RuleApplication`, added and removed graphs) | data, not rules |
| [`example_history_invalid.trig`](example_history_invalid.trig) | — | one broken history record per constraint: the negative test for the record's shape | data, not rules |

Every example the vocabulary defines now runs. `example_rule_invalid.trig` is refused on
purpose: `verify.py` checks that the shapes catch each mistake in it.

## Conventions the compiler relies on

- **Variables get their own namespace.** Each example declares its variables under
  `<rules namespace>var/` (prefix `v:`). The compiler treats an undeclared IRI in a variable
  namespace as a misspelt variable and refuses the rule, so rules and patterns must live
  elsewhere.
- **Every literal-position variable is declared.** A `"?x"^^spat:var` in a pattern needs a
  `spat:LiteralVariable` with the same `spat:variableText` and a `spat:requiresDatatype`.
  The datatype is enforced: a value of another type (other than one derived from it, as an
  `xsd:integer` is from `xsd:decimal`) does not match, and a computed one is an error.
- **Patterns name the graph they read.** A pattern with no `srul:inGraph` matches the default
  graph only. Data loaded into named graphs is read by scoping each pattern to its graph, as
  `lab-safety/` does.
