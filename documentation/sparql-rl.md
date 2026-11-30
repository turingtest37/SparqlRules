# SPARQL-RL: rules for a rules engine

**SPARQL 1.2 RL** ("SPARQL-RL") is a W3C draft rules language: a set of
`RULE <iri> { head } WHERE { body }` rules that an engine orders by their dependencies and applies until
nothing new is inferred. Under `target = "srl"`, SparqlRules writes a rule base as one SPARQL-RL rule set,
for an engine that runs SPARQL-RL instead of SPARQL Update.

It follows the **W3C Working Draft of 26 November 2026**. The draft is still changing. The target follows
each Working Draft as it is published, so the output may change with it. The exact behaviour is specified in
[`specs/compiler/srl-generation.md`](../specs/compiler/srl-generation.md) (SRL-1) and
[`specs/compiler/targets.md`](../specs/compiler/targets.md) (TGT-1).

**Compile-only.** SparqlRules writes the text but cannot run it: `Runner` refuses an `srl` rule base.
Independent engines exist (Eyeleng ran every compiling case once, outside the test suite, on 2026-11-30;
see SRL-1.14), but none is part of SparqlRules yet. The text is checked against documents written by hand, not by
running it (see *What is checked* below).

## Turning it on

```toml
[[ruleset]]
name = "orders"
rules = ["rules/orders.trig"]
target = "srl"
```

```bash
sparqlrules compile orders > orders.srl        # or: sparqlrules compile orders --target srl
```

```python
rb = RuleBase(["rules/orders.trig"], target="srl")
open("orders.srl", "w").write(rb.listing())
```

`srl` takes the `generic` dialect only. `select`, `construct`, `script`, `request`, `item_query` and
`archive_text` write SPARQL, so under `srl` each raises
`<method>() writes SPARQL, and this rule base's target is srl`.

## What it writes

`examples/example_aggregation_rule.trig` sums each order's lines, counts them, and rounds their mean. It
compiles to this (`output_prefixes=["rdf", "xsd", "ex"]`, the datatype list shortened):

```
# SPARQL 1.2 RL (W3C Working Draft 26 November 2026), compiled from rules.
# The result is the inference graph: the new triples only. Evaluate it on the
# default graph of the data with the reference data added, and add it to that graph.
# Order the rules run in under sparqlrules, which SPARQL-RL's strata agree with:
#   1. Total, count and mean line amount per order
VERSION "1.2"
PREFIX ex: <http://example.org/orders/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>

# Total, count and mean line amount per order
# <http://example.org/orderrules/OrderTotals>  (assert, once)
# sparqlrules refuses a computed ?lines that is not a xsd:integer; a SPARQL-RL engine does not check it
...
RULE <http://example.org/orderrules/OrderTotals> {
  ?_O ex:lineCount ?lines .
  ?_O ex:meanLine ?mean .
  ?_O ex:total ?total .
}
WHERE {
  GROUP BY ?_O {
    ?_O a ex:Order .
    ?_O ex:hasLine ?_Line .
    ?_Line ex:amount ?amount .
    FILTER(DATATYPE(?amount) IN (xsd:byte, xsd:int, xsd:integer, ...))
  } [ ?total := SUM(?amount), ?lines := COUNT(?amount) ]
  SET ( ?mean := IF((?total / ?lines) < 0, -ROUND(-(?total / ?lines)), ROUND((?total / ?lines))) )
}
```

The body is in the order SparqlRules plans the SPARQL WHERE: the match triples in join order, and each
other element as soon as everything it reads is bound. SPARQL-RL needs that, since a FILTER or SET may
read only what an earlier element binds.

| In the rule | In SPARQL-RL |
|---|---|
| R (assert, default graph) | the head |
| L's triples | body triples |
| `srul:bindExpression`, a minted variable | `SET ( ?v := expr )` |
| `srul:filterExpression`, a datatype check, a check of a matched minted IRI | `FILTER(...)` |
| a `spat:oneOf` that constrains a matched variable | `FILTER(?v IN (...))`, once `?v` is bound |
| a pattern's identifier (`gist:idText`) | `SET ( ?x := "id" )`, first |
| a negative condition | `NOT { ... }`; its own variables are renamed `?__n<k>_<name>`, since SPARQL-RL bars reusing them |
| `srul:hasAggregation` | `GROUP BY keys { ... } [ ?a := SUM(?x), ... ]`; with no keys, `GROUP { } [ ..., ?__matches := COUNT(*) ]` and `FILTER(?__matches > 0)`, so no match means no total, as in SPARQL |
| `avg` | `SUM` and `COUNT`, then `SET ( ?v := (?sum / ?count) )`: SPARQL-RL has no AVG, and SPARQL defines AVG this way |
| triple terms ([`triple-terms.md`](triple-terms.md)) | `<<( s p o )>>`, as in SPARQL 1.2 |

## Using the result

A SPARQL-RL engine evaluates the rules on one *base graph* and returns the *inference graph*: the new
triples only. To get what a `sparqlrules` run gives, evaluate it on the data's default graph with the
rule base's reference data added, then add the inference graph to that graph. The header says so.

There are two differences, and the header names both where they apply:
- **A computed value's datatype.** `sparqlrules` refuses at run time a computed variable whose value does
  not have its `spat:requiresDatatype`. A SPARQL-RL engine does not check it.
- **`srul:maxIterations`.** `sparqlrules` raises an error when a rule is still deriving at the limit.
  SPARQL-RL has no limit; it applies the rule until nothing new is added.

## What is refused

SPARQL-RL has one graph and only adds. So a rule base compiles only when every step adds triples to the
default graph. Anything else is refused whole, with one error that lists every reason. Nothing is written,
and no partial rule set is offered:

```
rules: cannot be compiled to SPARQL-RL:
  - Close a matched order: a Rewrite deletes what it matched, and SPARQL-RL only adds
  - Close a matched order: pattern https://example.org/rules/OrderL is in a named graph (<https://example.org/data>), and SPARQL-RL has one graph
```

| Reason | What to do |
|---|---|
| `a Rewrite deletes what it matched` | SPARQL-RL cannot delete; use assert |
| `a Construct rule writes a graph of its own` | use assert into the default graph |
| `pattern … is in a named graph (…)` | drop `srul:inGraph`: SPARQL-RL reads and writes one graph |
| `an archiving rule copies a graph` | not expressible; archive outside SPARQL-RL |
| `a srul:forEach set runs its members once per item` | not expressible: SPARQL-RL has no items |
| `?v takes its values from spat:oneOf alone` | SPARQL-RL has no VALUES; bind `?v` in L, where its oneOf becomes a `FILTER IN` |
| `srul:bindText … is SPARQL text` / `srul:filterText …` | write it as a `srul:bindExpression` / `srul:filterExpression` tree: the compiler cannot tell whether text is SPARQL-RL |
| `aggregates over a match with a negative condition` | a SPARQL-RL GROUP holds no NOT: split it, a first rule marking the matches that pass the condition (`?o ex:counts true`), and the aggregation matching that mark |
| the order check, below | |

## The order check

A SPARQL-RL engine orders rules by its own dependencies: rule A depends on rule B when a triple pattern in
A's body could match a triple in B's head. SparqlRules runs rules in the order of its rule set, or in the
order it derives. The two give the same result only when they agree, and SparqlRules checks that they do:

- **`A reads what B writes but runs before it`.** Under SPARQL-RL, A would also see B's output. The usual
  cause is F-1: a rule reading `?x a ?c` and another writing `?x a ex:C`, which SparqlRules' own order does
  not link. Put B first in a `srul:RuleSet`.
- **`reads its own output in a negative condition`** (or `in its aggregation`, or `and is run-once in
  SPARQL-RL, since it computes a value`). SPARQL-RL defines no outcome for a rule that depends on itself
  through a NOT or a GROUP. A rule with a SET or a GROUP, or with a triple term holding a variable in its
  head, is a *run-once* rule, and the same goes for it. A common case is a "create it only if it isn't
  there" condition (`examples/example_nac_rule.trig`). SPARQL-RL never adds a triple twice, so where the
  condition only prevents a duplicate it can go. Where it also drops other matches, the rule has to be
  split.
- **`reads its own output but is applied once`.** SPARQL-RL would apply it until nothing new is added;
  `sparqlrules` applies it once. Make it `srul:ToFixpoint`, on the rule or on its rule set.

The check covers the steps no other reason refuses. Once those are fixed, it may find more.

## What is checked

- Every case of the conformance suite says what the `srl` target does with it, in its `[srl]` table: a
  SPARQL-RL document written by hand from the requirements (13 cases), the reason it is refused, or that
  it compiles. `sparqlrules conformance --target srl` checks them all.
- `tests/test_srl.py` checks each refusal by its message, the order check, and whole texts.
- **Not checked:** that an engine accepts the text and computes what `sparqlrules` computes. That needs a
  SPARQL-RL engine. Three points of the draft are listed for one to test first (SRL-1, *Suspected bugs*).
