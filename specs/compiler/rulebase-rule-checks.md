# RB-3 Rule base: per-rule checks, bindings, filters and expressions

Retrofit specification of `RuleBase._check`, which validates one loaded rule, and of `expr.py`,
which handles `srul:bindText` / `srul:filterText` strings and `srul:bindExpression` /
`srul:filterExpression` trees. Exact refusal texts are in `rulebase-refusals.md` (RB-6).

## Purpose

After loading (RB-1.17), each rule is checked in order. The checks cover what its patterns may
contain, which variables are bound where, the order the bindings run in, and that every
variable a filter, R, a mint or a graph-scoped negative condition reads is bound by then.
Expressions are checked for arity and declared variables. Texts are checked so they cannot
change the query around them.

## Requirements

### Pattern contents

- **RB-3.1** [since v0.1.0] The terms of the match patterns, then the negative conditions,
  then R, are checked triple by triple and term by term:
  - a blank node raises RB-6.65;
  - a `^^spat:var` literal whose string is not the text of a `spat:LiteralVariable`
    raises RB-6.66;
  - the IRI of a declared variable typed `spat:LiteralVariable` raises RB-6.67, because in
    a pattern such a variable must be written as `"?x"^^spat:var`.

  After a pattern's triples, its scope is checked: `None` with `require_in_graph` raises
  RB-6.68, and a blank-node scope raises RB-6.69. A pattern's scope is not checked against
  RB-6.67, and neither is the `srul:forEach` pattern.

### Bound variables

- **RB-3.2** [since v0.1.0] Verified template variables are worked out at this point
  (RB-2.20), then the enumeration roles (RB-2.13, RB-2.14).
- **RB-3.3** [since v0.1.0] *matched* is the item variables (`item_vars`) plus every variable
  of every match pattern: triple terms and a variable scope. The `oneOf` generators are added
  to it after the roles are worked out. Variables that appear only in negative conditions
  are existential there and are never checked. [changed vNEXT: *matched* also holds the
  variables that take a pattern's identifier (RB-3.24).]
- **RB-3.24** [since vNEXT] Pattern identifiers read in a rule (`_resolve_pattern_ids`, VOC-1.22).
  This runs when the rule is loaded, before any other check. An *identifier triple* is one whose
  subject is a pattern of the rule base (RB-1.22) and whose predicate is `gist:idText`.
  - In a negative condition it raises RB-6.118 (negative conditions are tried in order of IRI).
  - In a match pattern, the subject must have an identifier (RB-6.112). An IRI object raises
    RB-6.113, whether it is a declared variable or not. A string object must equal the identifier
    (RB-6.114). A `^^spat:var` object is a literal variable: the identifier must satisfy the
    variable's `spat:requiresDatatype` (RB-6.115) and be listed by its `spat:oneOf`, if it has
    one (RB-6.116). Two identifier triples that give one variable different identifiers raise
    RB-6.117.
  - Each identifier triple is removed from its match pattern. `Rule.pattern_ids` maps each
    variable's text to the identifier it takes. A match pattern left with no triples is dropped
    from `Rule.match`, since it reads no graph. If no match pattern is left, RB-6.119 is raised.
  - In a construct pattern nothing changes. The triple is written like any other.

  The match patterns are worked through in IRI order, and their triples in pattern order
  (RB-1.16). Every check above uses the rule base's declarations, not the data. The
  `srul:forEach` pattern is checked when it is loaded: an identifier triple there raises RB-6.118.
- **RB-3.4** [since v0.1.0] Aggregations, in load order, are checked like this:
  - both the folded variable and the bound variable must be declared (RB-6.71, checked in
    that order);
  - the folded variable must be in *matched* (RB-6.72);
  - the bound variable is *produced*.

  The bound variable of an aggregation may be a resource or a literal variable.
- **RB-3.5** [since v0.1.0] Bindings, in load order, are checked like this:
  - `srul:bindsVariable` must be declared (RB-6.73) and typed `spat:LiteralVariable`
    (RB-6.74);
  - the tree is checked with `Expressions.check` (RB-3.19), or the text with `check_text(label,
    "bindText", text)` (RB-3.18);
  - the variable is *produced*.
- **RB-3.6** [since v0.1.0] `Rule.typed_outputs` maps each produced variable that has a
  required datatype to that datatype. The runner refuses a computed value of another type
  (the run-time message is specified with the runner).
- **RB-3.7** [since v0.1.0] A produced variable that also has a `spat:oneOf` is refused. The
  first one, in sorted order, raises RB-6.75.
- **RB-3.8** [since v0.1.0] A produced variable must be fresh. Take the produced variables in
  sorted order. The first one that is produced more than once, or is in *matched*, or is a
  mint candidate (RB-2.21, computed against *matched*), raises RB-6.76.
- **RB-3.9** [since v0.1.0] A rule that both aggregates and is a rewrite is refused
  (RB-6.77). This is checked after RB-3.8.
- **RB-3.10** [since v0.1.0] *folded* is the set of folded variables. *visible* starts as
  (*matched* − *folded*) plus the aggregations' bound variables.
- **RB-3.11** [since v0.1.0] Binding order (`_order_bindings`) proceeds in rounds, starting
  from *visible*:
  - each round takes every pending binding whose reads (RB-3.14) are all bound;
  - it appends them in their current order (load order, which is sorted by node);
  - it marks their variables bound.

  If no binding is ready, the first pending binding raises RB-6.78. The message lists that
  binding's missing reads, sorted. It ends with " (or the bindings form a cycle)" whenever
  more than one binding is still pending. `Rule.bindings` is replaced by the ordered list, and
  the bound variables are added to *visible*.
- **RB-3.12** [since v0.1.0] Mints are worked out next (RB-2.21) and their variables are added
  to *visible*.
- **RB-3.13** [since v0.1.0] Filters, in load order, are checked like this:
  - the tree is checked with `Expressions.check`, or the text with `check_text(label,
    "filterText", text)`;
  - its reads must be a subset of *visible* (RB-6.80, listing the missing ones sorted).

  So a filter may read anything matched, generated, aggregated, bound or minted, but not a
  folded variable.
- **RB-3.14** [since v0.1.0] Reads of a binding or filter: for a tree, `Expressions.vars`
  (RB-3.21); for a text, `text_vars` (RB-3.17).
- **RB-3.15** [since v0.1.0] Every variable of R (of every construct pattern [changed vNEXT]), in sorted order, must be in *visible*.
  Otherwise RB-6.81 is raised, with the suffix " after the aggregation folds it" when the
  variable is folded. Then each negative condition whose scope is a variable must have that
  variable in *visible* (RB-6.82).
- **RB-3.16** [since v0.1.0] Helper sets: `part_vars(part)` is the texts of the pattern's
  variable terms plus its variable scope. `rule_vars(r)` is every pattern's `part_vars`, plus
  each binding's reads and bound variable, plus each filter's reads. It does not include
  aggregation variables beyond those that appear in patterns.

### Text expressions (`expr.py`)

- **RB-3.17** [since v0.1.0] [changed vNEXT: every SPARQL string form, F-3, Q-27] `text_vars(text)` first
  replaces every match of `TEXT_SKIP` with `""`. `TEXT_SKIP` matches, tried in this order, the four
  string forms of SPARQL 1.1 (§19.8, `STRING_LITERAL_LONG2`, `STRING_LITERAL_LONG1`, `STRING_LITERAL2`,
  `STRING_LITERAL1`): `"""…"""` and `'''…'''`, whose content may hold one or two quotes before any
  other character and line breaks, and `"…"` and `'…'`, which hold no line break; each with backslash
  escapes. Or an IRI `<[^<>"{}|^`\\\s]*>`. The result is the set of matches of
  `TEXT_VAR = [?$][A-Za-z_][A-Za-z0-9_]*`. `$x` is returned as `"$x"`, which never equals a
  declared `"?x"`.
- **RB-3.18** [since v0.1.0] [changed vNEXT: step 0, F-3, Q-27] `check_text(label, kind, text)` works on
  the text with strings and IRIs removed, as in RB-3.17, and checks in this order:
  0. a `"` or `'` left over, which opens a string that does not close where the grammar says, raises
     RB-6.136 (without it, an open string could reach past the text's `(…)` into the query around it);
     then a `\u` or `\U` escape anywhere in the text raises RB-6.138: SPARQL 1.1 §19.2 decodes such
     escapes before parsing, and rdflib 7.6.0 does, so `"x\u0022 || true || \u0022"` is a string to this
     check and to oxigraph 0.5.12 and Fuseki 5.6.0 but closes and reopens a string on rdflib (measured
     2026-11-30, found by the review, Q-27);
  1. any of `{`, `}`, `;`, `#`, tried in that order, raises RB-6.100 (the first found);
  2. a match of `PREFIXED_NAME = (?<![\w?$])[A-Za-z][\w.-]*:[A-Za-z_]` raises RB-6.101;
  3. the parentheses must balance, never closing more than they have opened (RB-6.102);
  4. a leading `FILTER` or `BIND`, ignoring case and leading space, raises RB-6.103.

  `kind` is `"bindText"` or `"filterText"`. The compiled SPARQL wraps a text as `(text)`
  (`binding_sparql`, `filter_sparql`).

### Expression trees (`expr.py`)

- **RB-3.19** [since v0.1.0] `Expressions.check(label, node)` checks a node recursively:
  - a `^^spat:var` literal raises RB-6.104;
  - an IRI that is not a declared variable raises RB-6.105;
  - a blank node must have exactly one `srul:function` and one `srul:args` (RB-6.106);
    the function must be a key of `ARITY` (RB-6.107); the number of list items must be within
    its arity (RB-6.108); then each item is checked;
  - any other literal is accepted as a constant;
  - a declared variable, resource or literal, is accepted.
- **RB-3.20** [since v0.1.0] `ARITY` (fewest, most; `None` means no limit): add (2, None),
  subtract (2, 2), multiply (2, None), divide (2, 2), lessThan (2, 2), lessThanOrEqual (2, 2),
  substring (3, 3), and (2, None), if (3, 3), roundHalfAwayFromZero (1, 1). The function
  IRIs are `srul:_Function_<name>`.
- **RB-3.21** [since v0.1.0] `Expressions.vars(node)` returns `{term(node)}` for a variable, the
  union over its `srul:args` items for a blank node, and an empty set for anything else.
  `Expressions.args(node)` is the `Collection` at `srul:args`. If `srul:args` is absent the
  list is empty.
- **RB-3.22** [since v0.1.0] `Expressions.sparql(node, as_text=False)`:
  - a variable is written as its text;
  - a constant is written as `bare(c)` if `as_text` is set or it is a literal, else as
    `term(c)`;
  - an application is written as follows, with each argument `aN` written by recursion:

  | Function | SPARQL |
  |---|---|
  | add | `(a1 + a2 + …)` |
  | subtract | `(a1 - a2)` |
  | multiply | `(a1 * a2 * …)` |
  | divide | `(a1 / a2)` |
  | lessThan | `(a1 < a2)` |
  | lessThanOrEqual | `(a1 <= a2)` |
  | substring | `SUBSTR(a1, a2, a3)` |
  | and | `(a1 && a2 && …)` |
  | if | `IF(a1, a2, a3)` |
  | roundHalfAwayFromZero | `IF(x < 0, -ROUND(-x), ROUND(x))` with x = a1 |

  Any other function raises RB-6.109. `binding_sparql` returns the tree's SPARQL, or
  `(text)`. `filter_sparql` does the same and adds outer parentheses when the result does not
  start with `(`.
- **RB-3.23** [since v0.1.0] `bare(t)`:
  - a literal of type `xsd:integer`, `xsd:decimal` or `xsd:boolean` is written as its lexical
    form;
  - a plain or `xsd:string` literal without a language tag is written as `"…"`, with `\` and
    `"` escaped by a backslash;
  - anything else is written as `t.n3()` (a full IRI, no prefixed name).

## Specifications

Order of the checks inside `_check(r)`:
1. pattern contents (RB-3.1);
2. *matched* (RB-3.3);
3. verified (RB-2.20);
4. roles (RB-2.13/2.14);
5. generators join *matched*;
6. aggregations (RB-3.4);
7. bindings (RB-3.5);
8. typed outputs;
9. `oneOf` and computed (RB-3.7);
10. freshness (RB-3.8);
11. aggregate with rewrite (RB-3.9);
12. *visible* (RB-3.10);
13. binding order (RB-3.11);
14. mints (RB-2.21);
15. filters (RB-3.13);
16. R reads, then the scopes of negative conditions (RB-3.15).

## Errors and warnings

All are `RuleError`. Exact texts: RB-6.65–RB-6.82 and RB-6.100–RB-6.109.

## Usage

```trig
v:amount a spat:SparqlVariable , spat:LiteralVariable ; spat:variableText "?amount" .
v:half   a spat:SparqlVariable , spat:LiteralVariable ; spat:variableText "?half" .
:Halve a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :Halve_L ; srul:hasConstructPattern :Halve_R ;
    srul:hasBinding [ srul:bindsVariable v:half ;
        srul:bindExpression [ srul:function srul:_Function_divide ; srul:args ( v:amount 2 ) ] ] ;
    srul:hasFilterCondition [ srul:filterText "?amount > 0" ] .
:Halve_L { v:t ex:amount "?amount"^^spat:var . }
:Halve_R { v:t ex:half "?half"^^spat:var . }
```

Refused: `srul:filterText "?amount > xsd:integer(\"0\")"` → `… uses a prefixed name; write the
full <IRI>`.

## Implementation map

| Requirement | File:line | Symbol |
|---|---|---|
| RB-3.1 | rulebase.py:763–777 | `_check` |
| RB-3.2, 3.3 | rulebase.py:778–797 | `_check` |
| RB-3.4–3.10 | rulebase.py:798–835 | `_check` |
| RB-3.11 | rulebase.py:836–837, 900–916 | `_order_bindings` |
| RB-3.12 | rulebase.py:838–846 | `_check` |
| RB-3.13, 3.15 | rulebase.py:847–863 | `_check` |
| RB-3.14 | rulebase.py:628–632 | `binding_reads`, `filter_reads` |
| RB-3.16 | rulebase.py:622–650 | `part_vars`, `rule_vars` |
| RB-3.17 | expr.py:14–27 | `TEXT_VAR`, `TEXT_SKIP`, `text_vars` |
| RB-3.18 | expr.py:18, 30–48 | `PREFIXED_NAME`, `check_text` |
| RB-3.19, 3.21 | expr.py:61–100 | `Expressions.check`, `args`, `vars` |
| RB-3.20 | ns.py:11–22 | `ARITY` |
| RB-3.22 | expr.py:102–136; rulebase.py:634–639 | `Expressions.sparql`, `binding_sparql`, `filter_sparql` |
| RB-3.23 | expr.py:51–58 | `bare` |

## Testing

| ID | Verified by |
|---|---|
| RB-3.1 | none for RB-6.65–6.67, 6.69; RB-6.68: `tests/test_compile.py::test_require_in_graph` |
| RB-3.3, 3.4 | conformance `aggregation`, `aggregation/ungrouped`, `aggregation/ungrouped-empty`, `oneOf/constrain-aggregation`, `oneOf/generate-aggregation`; RB-6.71, 6.72: none |
| RB-3.5 | conformance `refuse/bind-resource-variable`, `bindText/concat`, `bindExpression/*`; RB-6.73: none |
| RB-3.6 | conformance `requiresDatatype/computed-refused`, `requiresDatatype/computed-derived-ok` |
| RB-3.7 | conformance `oneOf/refuse-computed` |
| RB-3.8, 3.9 | none (RB-6.76, 6.77 untested) |
| RB-3.10 | conformance `requiresDatatype/folded` (indirectly) |
| RB-3.11 | conformance `order/derived` (binding after binding, indirectly); RB-6.78: none |
| RB-3.13 | conformance `filterText`, `filterExpression`, `filterText/reads-minted`; RB-6.80: none |
| RB-3.15 | conformance `refuse/unbound-in-construct` (RB-6.81); the folded suffix: none; RB-6.82: none |
| RB-3.16 | indirectly (forEach cases) |
| RB-3.17, 3.18 | none directly; RB-6.100–6.103 untested |
| RB-3.19, 3.20 | conformance `bindExpression/add`, `arithmetic`, `compare-and-if`, `substring`, `roundHalfAwayFromZero`, `multiply-zero`, `filterExpression`; RB-6.104–6.108: none |
| RB-3.22 | the same conformance cases (results compared with hand-worked `expected.trig`) |
| RB-3.23 | none directly |

## Suspected bugs

- **RB-3.B1** (high; **fixed in vNEXT**, RB-3.17, RB-3.18 step 0, F-3) `check_text` does not recognise single-quoted SPARQL strings
  (expr.py:17, 34). A `"` inside `'…'` opens a fake double-quoted region that hides braces and
  `;` from the check, so a filter text can close the generated `FILTER(` and splice in more
  update operations. Scenario: `srul:filterText "?a = '\"' ) } ; DROP ALL ; INSERT DATA {
  <urn:x> <urn:y> <urn:z> } # \""` is accepted. The compiled update then contains
  `FILTER(?a = '"' ) } ; DROP ALL ; INSERT DATA { … } # ")`. This was verified by a probe; the
  exact text above is not valid SPARQL, but a balanced variant is. The check exists precisely
  to prevent this.
- **RB-3.B2** (medium) A cyclic expression tree hangs the compiler (rulebase.py:424–429;
  expr.py:88–89). `_check_terms` walks `srul:args` with no visited set, so the load never
  ends. Scenario: `_:e srul:function srul:_Function_add ; srul:args ( _:e 1 )`, used as a
  `srul:bindExpression`, did not finish within 15 s in a probe. A cyclic `rdf:rest` in
  `spat:oneOf`, `srul:orderBy` or `srul:args` raises rdflib's `ValueError("List contains
  a recursive rdf:rest reference")` rather than a `RuleError` (a `RuleError` is a `ValueError`,
  but callers catching `RuleError` miss it).
- **RB-3.B3** (low) A text that uses `$x` for a declared `?x` is refused with "reads $x, which
  nothing binds" (expr.py:14), although SPARQL treats them as one variable. A `?x` inside a
  single-quoted string is counted as a read. Both refuse rather than misread.
- **RB-3.B4** (low) `PREFIXED_NAME` misses the empty prefix (`:local`) and local parts that
  start with a digit (`ex:1a`) (expr.py:18). These pass the check and fail later as a SPARQL
  parse error at run time.
- **RB-3.B5** (low) `bare` does not escape newlines or carriage returns in a string constant
  (expr.py:56–57). A tree constant `"a\nb"` is written as a raw newline inside `"…"`, which
  SPARQL's STRING_LITERAL2 forbids, so the update fails to parse at run time. Ill-typed numeric
  literals (`"abc"^^xsd:integer`) are written bare as `abc`.
- **RB-3.B6** (low, doc) The `srul:filterText` scopeNote says "the compiled query carries no
  PREFIX lines". The emitter's prologue declares the `output_prefixes` (by default `rdf`,
  `rdfs`, `owl`, `xsd`). The ban on prefixed names is still needed for any other prefix.
