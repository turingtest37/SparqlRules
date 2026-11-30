# VOC-2 — Filters, bindings, expressions and aggregations

## Purpose

The terms by which a rule tests and computes values a pattern alone cannot express: scalar tests
(`srul:hasFilterCondition`), computed values (`srul:hasBinding`), the target-neutral expression
trees both may use (`srul:Expression`, `srul:Function`), and folds across matches
(`srul:hasAggregation`). Source: `ontologies/SparqlRuleDefinitions.ttl`. Shapes for these terms
are SHP-4.9–4.15; the core rule terms are VOC-1.

## Requirements

### Filter conditions

- **VOC-2.1** `[since v0.1.0]` `srul:hasFilterCondition` (`owl:ObjectProperty`, domain
  `srul:Rule`, range `srul:FilterCondition`): "A scalar test the matched solution must satisfy for
  the rule to fire. Compiles to a SPARQL FILTER." Zero or more, conjunctive; each compiles to its
  **own** `FILTER` rather than one `&&` chain. The escape hatch for comparison ("these two differ",
  "contains", "before"), which no BGP expresses. Prefer a triple wherever one will do. An engine
  may restrict the expression language (barring braces, hence EXISTS, is "the usual line").
- **VOC-2.2** `[since v0.1.0]` `srul:FilterCondition` (`subClassOf gist:Specification`): "A scalar
  test on values a match pattern has already bound. Carries its test as exactly one of filterText
  (a SPARQL expression) or filterExpression (an expression tree)." An individual (so it can be
  annotated); it is found through `srul:hasFilterCondition`, not through its type — an untyped
  condition is still checked (SHP-4.14) and still run.
- **VOC-2.3** `[since v0.1.0]` `srul:filterText` (`owl:DatatypeProperty`, `rdfs:subPropertyOf
  gist:containedText`, domain `srul:FilterCondition`, **no rdfs:range**): one SPARQL expression,
  the body of the FILTER. An expression, not a clause: write `CONTAINS(?a, ?b)`, not
  `FILTER(CONTAINS(?a, ?b))`. Every variable it mentions must be bound by the match pattern, a
  `spat:oneOf` (VALUES), a binding, an aggregation or a template's BIND. Outside quoted strings and
  `<IRIs>`: no `{` or `}`, no `#`, no `;`, balanced parentheses that never close more than they
  open, and no prefixed names (the compiled query carries no PREFIX lines, so write
  `<http://www.w3.org/2001/XMLSchema#integer>`). The shapes check only presence, plain-string type,
  non-blankness and "not a FILTER clause" (SHP-4.14); the character rules and boundness are the
  compiler's (`expr.check_text`).
- **VOC-2.4** `[since v0.1.0]` `srul:filterExpression` (`owl:ObjectProperty`, domain
  `srul:FilterCondition`, range `srul:Expression`): the test as an expression tree that evaluates
  to a boolean; the alternative to `filterText` — a condition carries exactly one of the two
  (SHP-4.15). A filter is evaluated after the bindings, so a test may read a computed value.

### Bindings

- **VOC-2.5** `[since v0.1.0]` `srul:hasBinding` (domain `srul:Rule`, range `srul:Binding`): a
  value the rule computes from what it matched and names, usable by R, a filter, a negative
  condition or a `spat:iriTemplate` slot. Compiles to a SPARQL `BIND`. Zero or more. The bound
  variable must be **fresh** (not also matched, enumerated or minted). Every variable its expression
  reads must already be bound (SPARQL would otherwise leave the binding unbound and silently drop
  every construct triple mentioning it). A binding may read another binding: an engine orders them
  by dependency, not by authoring order, and refuses a cycle. Bindings are evaluated after the
  match pattern, any VALUES clause and any aggregation, and before any iriTemplate — so a binding
  may read a total and a template may read a binding, but a binding may not read a minted
  variable. Typical use: cleaning a value before it is minted into an IRI.
- **VOC-2.6** `[since v0.1.0]` `srul:Binding` (`subClassOf gist:Specification`; `owl:equivalentClass`
  the intersection of `gist:Specification` and `bindsVariable` exactly 1 (`owl:qualifiedCardinality
  1`, `owl:onClass spat:LiteralVariable`)): "A value computed from what a rule matched, and the
  variable it is bound to. Carries exactly one bindsVariable, and its value as exactly one of
  bindText (a SPARQL expression) or bindExpression (an expression tree)." An individual (usually a
  blank node in the examples) so it can be annotated.
- **VOC-2.7** `[since v0.1.0]` `srul:bindsVariable` (`owl:ObjectProperty`, domain
  `owl:unionOf (srul:Aggregation srul:Binding)`, range `spat:SparqlVariable`): the declared
  variable a binding's or an aggregation's value is bound to, named **by IRI** (never a
  `"?x"^^spat:var` literal). For a `srul:Binding` it must be a `spat:LiteralVariable` (a computed
  IRI is what `spat:iriTemplate` is for); for an aggregation either kind (min/max can return
  IRIs). The same freshness rule holds for both.
- **VOC-2.8** `[since v0.1.0]` `srul:bindText` (`owl:DatatypeProperty`, `subPropertyOf
  gist:containedText`, domain `srul:Binding`, **no rdfs:range**): one SPARQL expression, the body
  of the BIND. An expression, not a clause: the engine supplies `BIND`, the parentheses and
  `AS ?variable` (from `bindsVariable`). Write `MD5(STR(?amount))`, not
  `BIND(MD5(STR(?amount)) AS ?disc)`. Held to exactly the restrictions of `filterText` (VOC-2.3).
- **VOC-2.9** `[since v0.1.0]` `srul:bindExpression` (`owl:ObjectProperty`, domain `srul:Binding`,
  range `srul:Expression`): the value as an expression tree; a binding carries exactly one of
  `bindText`/`bindExpression`. Either form compiles to the same BIND and is ordered the same way.
  The tree is the form to author when a rule may be compiled to more than one target (SPARQL, Julia,
  Java); an engine reading only `bindText` may be given a *generated* copy, never edited by hand.
  Current behaviour: the compiler also accepts a declared variable IRI as the value (a copy,
  `BIND(?a AS ?b)`), and the BindingShape message advertises this, but ExpressionShape rejects it
  (see Suspected bugs).

### Expressions and functions

- **VOC-2.10** `[since v0.1.0]` `srul:Expression` (`subClassOf gist:Specification`): "One function
  applied to an ordered list of arguments, each a declared variable, a literal constant or another
  expression. Carries exactly one function and exactly one args." Example
  `[ srul:function srul:_Function_divide ; srul:args ( v:_base 100 ) ]`. Usually a blank node;
  found through `bindExpression`/`args` (and `filterExpression`), never through `rdf:type`, so an
  untyped node is as good as a typed one. Current behaviour: the compiler only accepts a **blank
  node** as an expression; an IRI-named expression is refused as "not a declared variable".
- **VOC-2.11** `[since v0.1.0]` `srul:function` (domain `srul:Expression`, range `srul:Function`):
  the operator. `srul:args` (domain `srul:Expression`, range `rdf:List`): the ordered arguments,
  read whole and in order. An IRI argument is always a declared `spat:SparqlVariable`; a constant is
  written as a literal (`100`, `0.5`, `"P"`); an IRI that is not a declared variable is refused
  rather than taken as a constant (a misspelt variable must not silently become a constant).
- **VOC-2.12** `[since v0.1.0]` `[changed vNEXT: the numeric model, B-11, Q-29]` `srul:Function` (`subClassOf gist:Specification`) is a closed
  enumeration of 10 members (table below). Members are added when a rule needs one and an engine
  can compile it. Each member's definition fixes its meaning independently of any target; where
  SPARQL's built-in differs (ROUND on negative halves) the definition wins.

  A scope note on `srul:Function` gives the numeric model: values follow SPARQL's numeric types (integer,
  decimal, float, double, with XPath's promotions), but how many digits a decimal keeps, how far an integer
  reaches, and some result datatypes depend on the store (BE-1.19, `documentation/numeric-model.md`); an
  error, such as a division by zero, leaves the value unbound, and the rule then writes R without the
  triples that hold it (RUN-2.6; under the `srl` target the rule infers nothing, F-37). `_Function_divide`'s definition no longer says "exactly": integer
  arguments give a decimal, never a truncated integer, kept to the store's precision. This makes the
  definition defer to the store, where VOC-2.12 says a definition fixes its meaning: a design question
  for the developer (R-19), not only wording.

### Aggregations
- **VOC-2.13** `[since v0.1.0]` `srul:hasAggregation` (domain `srul:Rule`, range
  `srul:Aggregation`): "A value the rule folds across all its matches -- a sum, a count, a minimum
  -- and names. Compiles to a GROUP BY subquery around the match pattern and the negative
  conditions." Zero or more, sharing one grouping. The grouping is **derived**: every variable the
  rest of the rule uses (in R, a binding, a template slot) that L binds, other than the folded
  variables; a matched variable read by nothing after the fold is folded away. A fold is not
  monotone, so an aggregating rule is applied `srul:Once` (the shape requires it to be **stated**,
  SHP-4.13), never under `_RewriteMode_rewrite`, and a `srul:ToFixpoint` rule set containing one is
  refused (compiler only).
- **VOC-2.14** `[since v0.1.0]` `srul:Aggregation` (`subClassOf gist:Specification`): "A value
  folded from one variable across all of a rule's matches, and the variable it is bound to. Carries
  exactly one aggregateFunction, one aggregatesVariable and one bindsVariable." An individual so it
  can be annotated.
- **VOC-2.15** `[since v0.1.0]` `srul:aggregateFunction` (domain `srul:Aggregation`, range
  `srul:AggregateFunction`): how the values are folded. `srul:aggregatesVariable` (domain
  `srul:Aggregation`, range `spat:SparqlVariable`): the declared variable, by IRI, whose values
  across matches are folded; it must be bound by L, and is consumed by the fold — nothing else in
  the rule may read it afterwards.
- **VOC-2.16** `[since v0.1.0]` `srul:AggregateFunction` (`subClassOf gist:Specification`) is a
  closed enumeration of 5 SPARQL 1.1 aggregates (table below). SAMPLE and GROUP_CONCAT are left
  out on purpose (arbitrary value / arbitrary order). Sum and count count **matches**, not distinct
  values; a group with no matches does not exist, so no total/count of zero is produced (a rule
  needing zero needs a second rule guarded by a negative condition).

## Specifications

### Domain / range / cardinality

| Property | Type | Domain | Range | Cardinality (enforced by) |
|---|---|---|---|---|
| `hasFilterCondition` | Object | `Rule` | `FilterCondition` | ≥0 |
| `filterText` | Datatype ⊑ `gist:containedText` | `FilterCondition` | — | ≤1, `xsd:string`, non-blank (shape) |
| `filterExpression` | Object | `FilterCondition` | `Expression` | ≤1, IRI or bnode (shape); exactly one of text/expression (shape + compiler) |
| `hasBinding` | Object | `Rule` | `Binding` | ≥0 |
| `bindsVariable` | Object | `Aggregation` ∪ `Binding` | `spat:SparqlVariable` | exactly 1, IRI; `spat:LiteralVariable` on a Binding (shape + compiler) |
| `bindText` | Datatype ⊑ `gist:containedText` | `Binding` | — | ≤1, `xsd:string`, non-blank (shape) |
| `bindExpression` | Object | `Binding` | `Expression` | ≤1, IRI or bnode (shape); exactly one of text/expression (shape + compiler) |
| `function` | Object | `Expression` | `Function` | exactly 1 of 10 (shape + compiler) |
| `args` | Object | `Expression` | `rdf:List` | exactly 1 (shape); arity per function (compiler) |
| `hasAggregation` | Object | `Rule` | `Aggregation` | ≥0 |
| `aggregateFunction` | Object | `Aggregation` | `AggregateFunction` | exactly 1 of 5 (shape + compiler) |
| `aggregatesVariable` | Object | `Aggregation` | `spat:SparqlVariable` | exactly 1, IRI (shape + compiler) |

### `srul:Function` members

Arity is from the definitions and from the compiler's `ns.ARITY` (fewest, most); SPARQL emitted by
`expr.Expressions.sparql`.

| Member | prefLabel | Definition (verbatim) | Arity | SPARQL |
|---|---|---|---|---|
| `_Function_add` | add | The sum of two or more numeric arguments. | 2..∞ | `(a + b + …)` |
| `_Function_subtract` | subtract | The first of two numeric arguments minus the second. | 2 | `(a - b)` |
| `_Function_multiply` | multiply | The product of two or more numeric arguments. | 2..∞ | `(a * b * …)` |
| `_Function_divide` | divide | The first of two numeric arguments divided by the second: integer arguments give a decimal, never a truncated integer, kept to the precision of the store. [changed vNEXT: was "…by the second, exactly: …", B-11] | 2 | `(a / b)` |
| `_Function_lessThan` | less than | True when the first of two arguments is less than the second. Both are numbers, compared numerically, or both are strings, compared by code point; mixing the two is an error. | 2 | `(a < b)` |
| `_Function_lessThanOrEqual` | less than or equal | True when the first of two arguments is less than or equal to the second, compared as srul:_Function_lessThan compares them. | 2 | `(a <= b)` |
| `_Function_and` | and | True when every one of two or more boolean arguments is true. | 2..∞ | `(a && b && …)` |
| `_Function_if` | if | Of three arguments, the second when the first (a boolean) is true, otherwise the third. | 3 | `IF(a, b, c)` |
| `_Function_roundHalfAwayFromZero` | round half away from zero | Its one numeric argument rounded to the nearest integer, a half rounded away from zero: 2.5 to 3, -2.5 to -3. Commercial rounding, as financial arithmetic usually specifies it (Java's RoundingMode.HALF_UP). | 1 | `IF(x < 0, -ROUND(-x), ROUND(x))` |
| `_Function_substring` | substring | Of three arguments, the part of the first (a string) that starts at the second (a position, counting from 1) and is as long as the third (a count of characters). | 3 | `SUBSTR(a, b, c)` |

ScopeNotes: `lessThan` — strings compare by code point, so `YYYY-MM-DD` dates compare
chronologically and "9"/"10" do not compare as numbers. `roundHalfAwayFromZero` — not SPARQL's
ROUND (which takes -2.5 to -2); "A compiler to SPARQL emits IF(x < 0, -ROUND(-x), ROUND(x))."
`substring` — characters not bytes, from 1; a part running past the end stops at the end.

### `srul:AggregateFunction` members

| Member | prefLabel | Definition | SPARQL |
|---|---|---|---|
| `_Aggregate_sum` | sum | The sum of the values across the group's matches (SPARQL SUM). | `SUM` |
| `_Aggregate_count` | count | The number of the group's matches in which the variable is bound (SPARQL COUNT). | `COUNT` |
| `_Aggregate_min` | minimum | The least of the values across the group's matches (SPARQL MIN). | `MIN` |
| `_Aggregate_max` | maximum | The greatest of the values across the group's matches (SPARQL MAX). | `MAX` |
| `_Aggregate_avg` | average | The arithmetic mean of the values across the group's matches (SPARQL AVG). | `AVG` |

### Evaluation order within one rule (from the scopeNotes)

match pattern → VALUES (`spat:oneOf`) → aggregation (GROUP BY subquery) → bindings (dependency
order) → template BINDs (minting) → filters → negative conditions (each its own `FILTER NOT
EXISTS`, after the minting BIND).

## Errors and warnings

Shape messages (all `sh:Violation`; full table in SHP-4):

| Situation | Exact message |
|---|---|
| blank / non-string / two `filterText` | `A filter condition carries exactly one non-blank srul:filterText string. A condition with no expression would silently widen the rule.` |
| `filterText` is a FILTER clause | `srul:filterText is an expression, not a clause: the engine supplies FILTER and its parentheses. Write ?a != ?b, not FILTER(?a != ?b).` |
| literal / two `filterExpression` | `A filter condition carries at most one srul:filterExpression, and it is an expression node, not a literal.` |
| neither or both test forms | `A filter condition carries exactly one non-blank srul:filterText or one srul:filterExpression -- one, not both and not neither. With neither it would silently widen the rule; with both, which test applies would be a guess.` |
| blank / non-string / two `bindText` | `A binding carries exactly one non-blank srul:bindText string. A binding with no expression binds nothing, and whatever reads its variable reads nothing.` |
| `bindText` is a BIND clause | `srul:bindText is an expression, not a clause: the engine supplies BIND, its parentheses and the AS ?variable. Write MD5(STR(?x)), not BIND(MD5(STR(?x)) AS ?y).` |
| literal / two `bindExpression` | `A binding carries at most one srul:bindExpression: an expression node (a blank node), or a declared variable it copies -- not a literal.` |
| bad `bindsVariable` on a binding | `A binding names exactly one srul:bindsVariable, by IRI: a declared spat:LiteralVariable, as spat:hasSlotValue names one. A binding computes a value; a computed IRI is what spat:iriTemplate is for.` |
| neither or both value forms | `A binding carries exactly one non-blank srul:bindText or one srul:bindExpression -- one, not both and not neither. With neither it binds nothing; with both, which value it binds would be a guess.` |
| bad / missing `function` | `An expression applies exactly one srul:function, one of the srul:Function members (srul:_Function_add ... srul:_Function_roundHalfAwayFromZero).` |
| missing / two `args` | `An expression carries exactly one srul:args list. With none it has no operands; with two, which list it applies to would be a guess.` |
| bad aggregate function | `An aggregation applies exactly one srul:aggregateFunction: srul:_Aggregate_sum, _count, _min, _max or _avg.` |
| bad folded variable | `An aggregation folds exactly one srul:aggregatesVariable, named by IRI: a declared spat:SparqlVariable that L binds.` |
| bad result variable | `An aggregation names exactly one srul:bindsVariable for its result, by IRI.` |
| aggregating rule not stated Once | `A rule with a srul:hasAggregation must state srul:strategy srul:Once. A sum re-taken after the rule adds to what it sums is wrong, and the old total stays beside the new one.` |
| aggregating rule is Rewrite | `A rule with a srul:hasAggregation cannot be a srul:_RewriteMode_rewrite: L \ I would be deleted from grouped matches, not single ones.` |

Compiler messages for the same terms (specified under `specs/compiler/`), e.g.
`"{label}: binding {b} needs one srul:bindsVariable and exactly one of srul:bindExpression or
srul:bindText"`, `"{label}: filter condition {f} needs exactly one of srul:filterExpression or
srul:filterText"`, `"{label}: a srul:Aggregation needs exactly one aggregateFunction, one
aggregatesVariable and one bindsVariable"`, `"{label}: unknown srul:aggregateFunction {f}"`,
`"{label}: a rule that aggregates must be applied srul:Once"`, `"{r.label}: a rule that aggregates
cannot be a srul:_RewriteMode_rewrite"`, `"{label}: an expression needs exactly one srul:function
and one srul:args"`, `"{label}: unknown srul:function {f}"`, `"{label}: {name} takes {n}
argument(s), not {k}"` (or `takes at least {n} argument(s)`), `"{label}: expression names {iri},
which is not a declared variable"`, `"{label}: expression argument {lit} names a variable by its
text; outside a pattern, name the declared variable by its IRI"`, and from `expr.check_text`:
`"… contains '{ch}' outside a string or IRI"`, `"… uses a prefixed name; write the full <IRI>"`,
`"… has unbalanced parentheses"`, `"… is a clause; write the expression only"`.

## Usage

```trig
:OrderTotals a srul:Rule ;
    srul:hasMatchPattern :OrderTotals_L ; srul:hasConstructPattern :OrderTotals_R ;
    srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasAggregation
        [ srul:aggregateFunction srul:_Aggregate_sum ;
          srul:aggregatesVariable v:_amount ; srul:bindsVariable v:_total ] ,
        [ srul:aggregateFunction srul:_Aggregate_count ;
          srul:aggregatesVariable v:_amount ; srul:bindsVariable v:_lines ] ;
    srul:hasBinding [ srul:bindsVariable v:_mean ;
        srul:bindExpression [ srul:function srul:_Function_roundHalfAwayFromZero ;
            srul:args ( [ srul:function srul:_Function_divide ; srul:args ( v:_total v:_lines ) ] ) ] ] ;
    srul:hasFilterCondition [ srul:filterText "?total > 10" ] .
```

Text binding: `[ srul:bindsVariable v:_disc ; srul:bindText '''MD5(STR(?amt))''' ]` (from
`examples/example_binding_rule.trig`). Tree filter:
`[ srul:filterExpression [ srul:function srul:_Function_lessThanOrEqual ; srul:args ( v:_seats v:_left ) ] ]`.

## Implementation map

| ID | Where |
|---|---|
| VOC-2.1 | `SparqlRuleDefinitions.ttl:259-285` |
| VOC-2.2 | `SparqlRuleDefinitions.ttl:677-682` |
| VOC-2.3 | `SparqlRuleDefinitions.ttl:525-558`; `src/sparqlrules/expr.py` `check_text`, `text_vars` |
| VOC-2.4 | `SparqlRuleDefinitions.ttl:136-142` |
| VOC-2.5 | `SparqlRuleDefinitions.ttl:220-247`; `rulebase.RuleBase._order_bindings`, `_check` |
| VOC-2.6 | `SparqlRuleDefinitions.ttl:646-660` |
| VOC-2.7 | `SparqlRuleDefinitions.ttl:116-133` |
| VOC-2.8 | `SparqlRuleDefinitions.ttl:506-522`; `expr.check_text` |
| VOC-2.9 | `SparqlRuleDefinitions.ttl:94-113`; `rulebase.RuleBase._load`, `expr.Expressions.check` |
| VOC-2.10–2.11 | `SparqlRuleDefinitions.ttl:77-83`, `180-185`, `663-674`; `expr.Expressions` |
| VOC-2.12 | `SparqlRuleDefinitions.ttl:685-702`, `901-971`; `ns.ARITY`; `expr.Expressions.sparql` |
| VOC-2.13–2.15 | `SparqlRuleDefinitions.ttl:60-74`, `188-217`, `598-603`; `rulebase.RuleBase._load`, `_check`, `_check_set` |
| VOC-2.16 | `SparqlRuleDefinitions.ttl:590-595`, `864-898`; `ns.AGGREGATES` |

## Testing

| ID | Verified by |
|---|---|
| VOC-2.1 | conformance `filterText`, `filterExpression`; lab-safety (verify.py §8 `the threshold is a strict comparison of two bound values`; `tests/test_examples.py::test_lab_safety`). |
| VOC-2.2 | verify.py §4 focus nodes `EmptyFilter_F`, `FilterClause_F`, `BothFilters_F`. |
| VOC-2.3 | verify.py §4 `caught: blank filterText`, `caught: filterText is a clause`; conformance `filterText`, `filterText/reads-minted`. Tokenizer restrictions: tested only in the compiler's own suite, if at all — **no vocabulary-level test**. |
| VOC-2.4 | verify.py §4 `caught: filterText and filterExpression`, §7g `both members filter with trees, not text`; conformance `filterExpression`, `forEach/*`. |
| VOC-2.5 | conformance `bindText/concat`; `examples/example_binding_rule.trig` compiles (`tests/test_examples.py`). Cycle refusal (`rulebase.RuleBase._order_bindings`): **no test**. |
| VOC-2.6 | verify.py §4 focus nodes `NoBindText_B`, `BothValues_B`; `caught: bindText and bindExpression`. |
| VOC-2.7 | verify.py §4 `caught: literal bindsVariable`, focus nodes `LiteralBinding_B`, `ResourceBinding_B`; conformance `refuse/bind-resource-variable`. |
| VOC-2.8 | verify.py §4 `caught: blank bindText`, `caught: bindText is a clause`. |
| VOC-2.9 | verify.py §7f `the mean is an expression tree, not bindText`; conformance `bindExpression/*` (6 cases). Variable-copy value: **no test**. |
| VOC-2.10–2.11 | verify.py §4 `caught: unknown function`, focus node `UnknownFunction_E`; §7f `the tree reads both totals`. IRI-named expression node: **no test**. |
| VOC-2.12 | conformance `bindExpression/add`, `arithmetic`, `compare-and-if`, `multiply-zero`, `roundHalfAwayFromZero`, `substring`, `filterExpression`, `forEach/*`: every one of the 10 functions appears in at least one case (`_Function_and` and `_Function_divide` in `bindExpression/arithmetic` / `compare-and-if` / `requiresDatatype/computed-refused`). Arity refusals: **no conformance case**. |
| VOC-2.13 | verify.py §4 `caught: aggregation run to fixpoint`, focus node `AggregateToFixpoint`; §7f; conformance `aggregation`, `aggregation/ungrouped`, `aggregation/ungrouped-empty`, `oneOf/*-aggregation`, `requiresDatatype/folded`, `refuse/fixpoint-set-aggregation`. Rewrite refusal: SHACL **no negative case** in `example_rule_invalid.trig`; compiler **no conformance case**. |
| VOC-2.14–2.15 | verify.py §4 `caught: aggregation with no function`, focus node `NoAggregateFunction_A`; §7f `both fold the line amount`, `R does not read the folded variable`. |
| VOC-2.16 | conformance `aggregation` (uses all five: sum, count, min, max, avg), `aggregation/ungrouped*`, `oneOf/*-aggregation`. |

## Suspected bugs

1. **ExpressionShape rejects the variable-copy binding that BindingShape and the compiler accept**
   (`SparqlRulesShapes.ttl:190` message vs `:232` target `sh:targetObjectsOf srul:bindExpression`
   with `srul:function sh:minCount 1`; `expr.py:73` accepts a declared variable). Scenario:
   `[ srul:bindsVariable v:b ; srul:bindExpression v:a ]` compiles to `BIND(?a AS ?b)` (probed),
   but SHACL reports "An expression applies exactly one srul:function…" and "An expression carries
   exactly one srul:args list…", so `sparqlrules check` fails its `shacl` stage on a rule the
   compiler runs. Medium.
2. **IRI-named expression nodes: shapes accept, compiler refuses with a misleading message**
   (`SparqlRulesShapes.ttl:188,234` allow IRIs; `expr.py:73-74`). Scenario: `srul:bindExpression
   :E . :E srul:function srul:_Function_add ; srul:args ( v:a v:a )` conforms to the shapes, then
   the compiler says "expression names http://…/E, which is not a declared variable". The vocabulary
   says only "usually a blank node". Low.
3. **ExpressionShape message lists the wrong last member** (`SparqlRulesShapes.ttl:247`): "(srul:_Function_add
   ... srul:_Function_roundHalfAwayFromZero)" while `sh:in` ends with `srul:_Function_substring`.
   Scenario: an author reading the message never learns `_Function_substring` is allowed. Low.
4. **`srul:Binding`'s `owl:equivalentClass` is wider than the class's intent**
   (`SparqlRuleDefinitions.ttl:648-656`). Any `gist:Specification` with exactly one
   `bindsVariable` that is a `spat:LiteralVariable` is a `srul:Binding` — which includes every
   `srul:Aggregation` whose result variable is a literal variable (all of
   `example_aggregation_rule.trig`'s), if a reasoner can establish the cardinality (e.g. under a
   closed-world or functional-property assumption). Under plain OWA it is not entailed, so low.
