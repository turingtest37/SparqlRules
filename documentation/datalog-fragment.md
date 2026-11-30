# Where the Datalog fragment ends

`srul:` rules are written as RDF and compiled to SPARQL. Part of what they can say is also a logic
program: a rule base inside that part means what the same rules mean in SPARQL 1.2 RL, the W3C's
Datalog-style rules language, and the `srl` target writes it in that language. The rest is a
graph-transformation language with a meaning of its own, given by SparqlRules' specifications. This page
says where the line runs, and why each feature on the far side of it is there.

The exact statements are in [`specs/compiler/srl-generation.md`](../specs/compiler/srl-generation.md)
(SRL-1) and [`specs/compiler/rulebase-refusals.md`](../specs/compiler/rulebase-refusals.md) (RB-6). A test
(`tests/test_documentation.py`) checks that the table below names exactly the refusals the compiler has.

## Testing a rule base

Compile it with the `srl` target:

```bash
sparqlrules compile RULESET --target srl
```

or `RuleBase(paths, target="srl")` in Python. A rule base inside the line compiles to one SPARQL-RL rule
set. One outside it is refused, with every reason at once, each of them a row of the table below. The
target only writes text; to run the rules, use the `sparql11` or `sparql12` target as usual.

## Inside the line

A rule base is inside when every step is an assert rule over the default graph, its order agrees with
SPARQL-RL's dependencies, and nothing in the table below applies. Then, for any data, evaluating the
SPARQL-RL rule set and adding its inferences gives the default graph a `sparqlrules` run leaves (SRL-1.2).
This was checked once on an independent engine (Eyeleng 2.0.12, 2026-11-30): it agreed on every
conformance case that compiles, apart from the two differences SRL-1.15 and SRL-1.16 name and its own
decimal arithmetic.

Inside the line, how much of Datalog is used depends on what the rules contain:

| The rules contain | What they are | Ends on its own? |
|---|---|---|
| assert rules whose match patterns join triples | positive Datalog: each rule a conjunctive query, its head the construct pattern | yes: the terms are those of the data |
| negative conditions | Datalog with stratified negation: a rule reading another's output in a negative condition runs after it has finished (SPARQL-RL's strata, SRL §4.4) | yes |
| aggregations | Datalog with stratified aggregation: a total is taken once its inputs are complete | yes |
| computed values (`srul:hasBinding`) or minted IRIs (`spat:iriTemplate`, `spat:isMintedBy`) | beyond Datalog: they invent terms the data does not hold, as the chase does | not always: a rule that feeds itself new terms can run forever |

That last row is why a `srul:ToFixpoint` rule or rule set needs `srul:maxIterations`: it is the backstop
when a rule keeps inventing terms. A run that is still deriving at the limit is refused, not cut short
silently.

Negative conditions read the store as it is when the rule runs: negation as failure, a closed-world
reading. See "Rules beside OWL reasoning" in the [README](../README.md).

## Outside the line

| Feature | Refused under `srl` | Why it is outside |
|---|---|---|
| Rewrite mode | RB-6.125 | It deletes what it matched. Datalog and SPARQL-RL only add, so their answer does not depend on the order rules run in; with deletion it does. |
| Construct mode | RB-6.126 | It writes a graph of its own, cleared and filled again on each run. SPARQL-RL has one graph. |
| A pattern in a named graph (`srul:inGraph`) | RB-6.127 | SPARQL-RL evaluates one base graph, with no named graphs. |
| An archiving rule | RB-6.128 | It copies a graph under a name taken from the run's time: a side effect, in a language with one graph. |
| A `srul:forEach` rule set | RB-6.129 | It runs its members once per item, in order, each item seeing what the ones before it changed. That is iteration with state, which a logic program does not have. |
| A variable only `spat:oneOf` binds (a generator) | RB-6.130 | It compiles to `VALUES`, which SPARQL-RL lacks. Write the values as facts in the data instead. |
| `srul:bindText`, `srul:filterText` | RB-6.131 | SPARQL text may use what SPARQL-RL lacks (BOUND, COALESCE, EXISTS, RAND, hashes), and the compiler cannot tell. Write it as an expression tree. |
| An aggregation over a match with a negative condition | RB-6.132 | A SPARQL-RL `GROUP` holds no `NOT`. |
| A rule that runs before a rule whose output it reads | RB-6.133 | SPARQL-RL would give it that output first, so the two answers differ. |
| A rule that reads its own output in a negative condition or an aggregation | RB-6.134 | No stratification allows it: the rule's answer would depend on itself. |
| A rule that reads its own output but is applied once | RB-6.135 | SPARQL-RL applies such a rule until nothing new is added. Make it `srul:ToFixpoint` and both mean the same. |

None of these is a defect of the rules: they are what makes `srul:` a graph-transformation language.
Rewrite mode in particular is how a rule base keeps state current (a status that moves from Open to
Closed), which a Datalog program cannot express.

## Related reading

- [`documentation/sparql-rl.md`](sparql-rl.md): the `srl` target in practice.
- [`documentation/numeric-model.md`](numeric-model.md): what computed values do at the edges, per store.
