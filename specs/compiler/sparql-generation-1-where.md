# EMIT-1. SPARQL generation: terms and the planned WHERE body

ID prefix `EMIT-1.` — file 1 of the SPARQL-generation spec. File 2
([`sparql-generation-2-updates.md`](sparql-generation-2-updates.md), `EMIT-2.`) covers the update
forms per mode and dialect, the prologue, the listing and the script. The rule base that feeds this
code (loading, checks, the `Rule` fields) is specified in the `rulebase-*.md` files beside this one.

## Purpose

`emit.Emitter` is a mix-in base class of `rulebase.RuleBase`. Given a checked rule (`rulebase.Rule`), it
writes the SPARQL 1.1 text for the rule's WHERE body, and wraps it either as a SELECT the runner
evaluates itself (`select()`) or as an update (file 2). The body is *planned*: match triples come in
a join order the compiler picks, and each filter, binding, mint, check and negative condition is
written as soon as everything it reads is bound. This file says, for every kind of rule part, what
text is written and where it goes. A retrofit: it describes the code at the retrofit baseline (version
0.1.0), oddities included.

Emitter reads these RuleBase attributes: `var_text` (variable IRI → `?name`), `prefixes`, `dialect`,
`templates` (minted variable IRI → `(template, {slot name: ?var})`), `datatypes` (`?name` → required
datatype IRI), `enum_text` (`?name` → oneOf members), `item_vars` (sorted `?names` of the forEach
pattern), `for_each`, and the methods `term`, `is_var`, `part_vars`, `binding_reads`, `filter_reads`,
`binding_sparql`, `filter_sparql`, `datatype_test`, `rule_vars`, `normalize_item`.

## Requirements

### Terms and triples

- **EMIT-1.1** [since v0.1.0] **Term text** (`RuleBase.term`). A declared variable IRI is written as its
  `spat:variableText`, verbatim (e.g. `?_Person_1`). A literal of datatype `spat:var` is written as its
  lexical form (`"?idText"^^spat:var` → `?idText`). Any other IRI is written `prefix:local` when some
  output prefix's namespace is a string prefix of it and the remainder fully matches
  `[A-Za-z_][A-Za-z0-9_-]*`; the first such prefix in the rule files' namespace-manager order wins.
  Otherwise the IRI is `<...>`. Any other term (a literal) is written by rdflib's `n3()` with no
  namespace manager: datatypes as full `<...>` IRIs (`"5"^^<http://www.w3.org/2001/XMLSchema#integer>`),
  language tags as `"x"@en`, and a string that contains a newline in the long form `"""..."""` with the
  newline kept raw. The output prefixes are `rdf`, `rdfs`, `owl`, `xsd` by default (see EMIT-2.2).
- **EMIT-1.2** [since v0.1.0] **Triple text** (`triple_text`): `S P O .` with single spaces; the predicate
  `rdf:type` is written `a`. `rdf:type` anywhere other than the predicate position (e.g. inside the
  unpivot's `IF`, EMIT-2.5) is an ordinary term, `rdf:type` or `<...#type>`.
- **EMIT-1.3** [since v0.1.0] **Graphs** (`_wrap`). A pattern with no `srul:inGraph` (scope `None`) is
  written as bare triples, one per line, at the current indent: it matches the store's default graph
  only (whether the default graph is the union of named graphs is the store's setting, not the
  compiler's). A pattern with a scope is written
  `GRAPH <scope> {` / its triples indented two more spaces / `}`, where `<scope>` is the term text of a
  constant graph or of a graph variable (`GRAPH ?_Book {`). The same wrapping is used in the WHERE
  body, inside `FILTER NOT EXISTS`, and in INSERT/DELETE/CONSTRUCT templates.
- **EMIT-1.4** [since v0.1.0] **Authored order.** A pattern's triples arrive sorted by
  `(str(s), p != rdf:type, str(p), str(o))` (by `RuleBase._part`): per subject, its `rdf:type` triple
  first. Wherever no join order is applied (construct templates, the "not already there" guard, the
  listing's Items block), triples are written in this order.

### The WHERE body of a rule with no aggregation

- **EMIT-1.5** [since v0.1.0] **Line order** (`_plan`, body lines indented four spaces):
  1. the forEach item's `VALUES` row, when an item is given (EMIT-1.6);
  2. one `VALUES` line per spat:oneOf variable the rule uses as a constraint or a generator that
     is not already bound by step 1 or by the assumed variables (EMIT-1.8);
  2a. [since vNEXT] one `VALUES` line per variable that takes a pattern's identifier (EMIT-1.22);
  3. the match triples in join order (EMIT-1.9), grouped into graph blocks, interleaved with the
     pending items (EMIT-1.10) at the earliest point each is ready;
  4. any pending item never ready, in pending order.
- **EMIT-1.6** [since v0.1.0] **forEach item as VALUES** (`_values`). When `compile`/`select`/`construct`
  get a non-empty item, it is normalised (`normalize_item`: keys may omit `?`; non-term values become
  IRIs; every item variable must be present; datatype-required item variables are checked) and written
  as `VALUES (?a ?b) { (<v1> <v2>) }`: only the item variables the rule mentions (`rule_vars`), in
  `item_vars` order (sorted names), each value by `n3()` (full IRIs, full datatype IRIs). No line is
  written when the rule mentions none of them. Those variables count as bound from the start.
- **EMIT-1.7** [since v0.1.0] **Assumed variables** (`_assume`). With no item and `assume=None`, a rule
  base with a srul:forEach set compiles with every item variable *assumed bound* (no VALUES; they seed
  the planner's bound set and are projected by `select`, EMIT-1.19); a rule base without one assumes
  nothing. An explicit `assume` set replaces this. The runner passes `assume=item_vars` when it hands
  the item as bindings, and `assume=set()` when it inlines the item or runs a plain pass.
- **EMIT-1.8** [since v0.1.0] **spat:oneOf** (`enum_values`). A oneOf variable is written
  `VALUES ?v { m1 m2 ... }`, members by term text (EMIT-1.1) sorted as strings, one line per variable,
  variables sorted by name. Where it goes depends on its role (decided in `RuleBase._roles`):
  - *constraint* (L binds it) and *generator* (only R, a slot, a binding or a filter reads it): at the
    top of the body (EMIT-1.5 step 2), and then counted as bound;
  - *only inside negative conditions*: inside each `FILTER NOT EXISTS` whose pattern reads it, as the
    first lines of that block (EMIT-1.16), so the condition reads "none of these";
  - with an aggregation: constraints inside the innermost subquery, generators after the grouped
    subquery (EMIT-1.17).
- **EMIT-1.9** [since v0.1.0] **Join order** (`_plan` loop; `_join_order` for groups). Repeatedly pick,
  among the remaining match triples of all match patterns, the one with the greatest key:
  1. *selectivity* = `4·known(s) + w·known(o) + known(p)`, where `known(x)` is 1 for a constant or a
     variable already bound, and `w` = 1 when the triple is `rdf:type` or its object is a *shared
     value* (a variable that is an object somewhere in the rule's match triples and never a subject),
     else 3;
  2. *linked*: 1 if any of its variables is already bound;
  3. only when the runner passes data fan-out (the rdflib backend: per property, triples ÷ distinct
     objects in the default graph): `-1` if the subject is known, else `-fanout[p]` (default 1);
  4. (planner only) 1 if it belongs to the pattern of the graph block being written;
  5. earlier in the list (patterns in sorted IRI order, each in authored order, EMIT-1.4).

  After each pick its variables, and the pattern's graph variable (`GRAPH ?g` binds `?g`), become
  bound. Consecutive picks from the same pattern share one graph block; a pick from another pattern
  closes the block. `_join_order` (used for negative-condition groups) applies keys 1, 2, 3 and 5.
- **EMIT-1.10** [since v0.1.0] **Pending items and their placement.** Each pending item is
  `[needs, provides, text]`, kept in this list order:
  1. a datatype test for each variable the match patterns bind that has spat:requiresDatatype,
     sorted by name — needs that variable (EMIT-1.11);
  2. a template check for each variable in `r.verified` — needs the variable and its slot variables
     (EMIT-1.13);
  3. a `BIND` per binding, in `r.bindings` order (dependency order, from the rule base) — needs what
     its expression reads, provides its variable (EMIT-1.14);
  4. a `FILTER` per filter, in `r.filters` order — needs what it reads;
  5. a mint per variable in `r.minted` — needs its slot variables, provides the variable (EMIT-1.12);
  6. a negative condition per `r.negatives` — needs the variables it shares with what the rule binds
     (EMIT-1.16).

  *Flush*: write the first item in list order whose needs are all bound, add what it provides, and
  start again from the top; stop when none is ready. A flush runs once before the first triple; after
  each triple is placed, if any item is ready, the current graph block is closed (written) and a flush
  runs. So a graph block is split wherever something becomes ready inside it. Items never ready are
  appended at the end.
- **EMIT-1.11** [since v0.1.0] **spat:requiresDatatype on matched values** (`RuleBase.datatype_test`):
  `FILTER(DATATYPE(?v) IN (t1, t2, ...))` where the list is the required datatype and every built-in XSD
  datatype derived from it (`ns.accepted_datatypes`), each by term text, sorted as strings: e.g.
  `xsd:string` → `xsd:ENTITY, xsd:ID, xsd:IDREF, xsd:NCName, xsd:NMTOKEN, xsd:Name, xsd:language,
  xsd:normalizedString, xsd:string, xsd:token`; `xsd:integer` → the 13 integer types; `xsd:decimal` → 14.
  A requirement of `rdfs:Literal` is `FILTER(isLITERAL(?v))`. It is written for variables the match
  patterns bind; a variable bound only inside a negative condition is tested inside it (EMIT-1.16); a
  computed variable (binding, aggregation) gets no SPARQL test, only the header comment of EMIT-2.3
  (the runner checks it); an item variable bound by VALUES gets none (the item was checked by
  `normalize_item`).
- **EMIT-1.12** [since v0.1.0] **Minting** (`mint`, `mint_expr`):
  `BIND(IRI(CONCAT(p1, p2, ...)) AS ?v)`, where the template is cut at each `{name}` slot: literal text
  between slots becomes a SPARQL string (`Literal(text).n3()`, e.g. `"http://example.org/ops/check/"`),
  and each slot becomes `ENCODE_FOR_URI(STR(?slotvar))`. Empty text pieces are omitted; `CONCAT` is
  written even for a single piece.
- **EMIT-1.13** [since v0.1.0] **Reading a minted variable** (`verify`): a variable with a template that a
  match pattern reads is matched, not minted, and each row is kept only if
  `FILTER(?v = IRI(CONCAT(...)))` holds, with the same expression as EMIT-1.12. It is placed as soon as
  the variable and all its slot variables are bound, so also inside an aggregation's innermost
  subquery.
- **EMIT-1.14** [since v0.1.0] **Bindings and filters.** A binding is `BIND(<expr> AS ?v)`: a
  `srul:bindText` is written `(<text>)` verbatim inside the parentheses (`BIND((?n + 1) AS ?m)`); a
  `srul:bindExpression` tree is written per EMIT-1.15 with no added parentheses. A filter is
  `FILTER<test>`: a `srul:filterText` test is `(<text>)` (`FILTER(?seats <= ?left)`); a tree is its
  EMIT-1.15 text, wrapped in one more pair of parentheses unless it already starts with `(`.
- **EMIT-1.15** [since v0.1.0] **Expression trees** (`expr.Expressions.sparql`). A variable is its term
  text; an IRI constant is its term text (prefixed if allowed); a literal constant is written *bare*:
  `xsd:integer`, `xsd:decimal`, `xsd:boolean` as their lexical form (`5`, `2.50`, `true`), a plain or
  `xsd:string` literal with no language as `"..."` with `\` and `"` escaped, anything else by `n3()`.
  Functions (local name after `_Function_`):

  | function | SPARQL |
  |---|---|
  | add (2+ args) | `(a + b + ...)` |
  | subtract | `(a - b)` |
  | multiply (2+) | `(a * b * ...)` |
  | divide | `(a / b)` |
  | lessThan | `(a < b)` |
  | lessThanOrEqual | `(a <= b)` |
  | substring | `SUBSTR(a, b, c)` |
  | and (2+) | `(a && b && ...)` |
  | if | `IF(a, b, c)` |
  | roundHalfAwayFromZero | `IF(x < 0, -ROUND(-x), ROUND(x))` with `x` the argument's text |
- **EMIT-1.16** [since v0.1.0] **Negative conditions** (`not_exists`). Written as:

  ```
  # not <name>
  FILTER NOT EXISTS {
    VALUES ?e { ... }                 one per oneOf variable only negative conditions read, that this one reads
    FILTER(<datatype test of ?x>)     one per variable only this condition binds that requires a datatype, sorted
    <the condition's triples, in GRAPH if scoped, in _join_order against what the rule binds>
  }
  ```

  `<name>` is the condition pattern IRI's last segment after `/` or `#`. "What the rule binds"
  (`_bound`) is: every item variable, every match-pattern variable (graph variables included), every
  binding and aggregation output, every minted variable, and every oneOf generator. The condition is
  placed (EMIT-1.10) as soon as all its variables in that set are bound; so a condition that names a
  minted variable comes after the mint ("only if it is not there yet"), and one that shares nothing is
  written before the first triple.

### Aggregation

- **EMIT-1.17** [since v0.1.0] **A rule with srul:hasAggregation** (`_where`). The body is:

  ```
      { SELECT <group vars> (<FN>(?folded) AS ?out) ...
        WHERE { { SELECT DISTINCT <matched vars>
          WHERE {
            <inner lines, 10-space indent>
          } } }
        GROUP BY <group vars>          or, with no group variable:  HAVING (COUNT(*) > 0)
      }
      VALUES ?gen { ... }              per oneOf generator, sorted
      BIND(...)                        per binding, r.bindings order
      FILTER(...)                      per filter, r.filters order
      BIND(IRI(CONCAT(...)) AS ?m)     per minted variable
      # not ... FILTER NOT EXISTS {...}   per negative condition not placed inside
  ```

  - `<FN>` is `SUM`, `COUNT`, `MIN`, `MAX` or `AVG` (`ns.AGGREGATES`); the aggregations come in
    `r.aggregations` order (sorted aggregation node), separated by single spaces.
  - *inner variables* = item variables ∪ match-pattern variables. A negative condition whose variables
    are all inner goes inside; any other goes after the subquery.
  - *matched vars* (the DISTINCT projection, sorted) = match-pattern variables ∪ the item variables the
    rule mentions. The DISTINCT makes the fold count distinct matches, not stored duplicates.
  - *group vars* (sorted) = the variables read by R (including its graph variable), by bindings, by
    filters, by minted variables' slots, and by the outer negative conditions, minus the aggregation
    outputs, minus minted variables, minus folded variables, intersected with the inner variables.
  - *inner lines* are planned by EMIT-1.5/1.10 with only the match triples, the item VALUES row, the
    oneOf constraints, the datatype tests, the template checks and the inner negative conditions; no
    bindings, filters or mints.
  - The outer lines are not planned: they come in the fixed order shown.
  - `HAVING (COUNT(*) > 0)` keeps "no match" from producing one row with a `COUNT` of 0.

### Queries

- **EMIT-1.18** [since v0.1.0] **Indentation.** Body lines carry four spaces; each `GRAPH` block and
  `FILTER NOT EXISTS` block indents its contents two more. Update forms that nest the body re-indent it
  (EMIT-2.4, 2.5). Blank lines are never written inside a body.
- **EMIT-1.19** [since v0.1.0] **`select(r, item=None, assume=None, fanout=None)`** returns
  `(query, names)`:

  ```
  <prologue>SELECT DISTINCT ?a ?b ...
  WHERE {
  <body lines>
  }
  ```

  (a final newline after `}`). The projection, sorted, is: every variable in the triples the runner
  instantiates — for a rewrite, L∖I and R∖I (EMIT-2.7); otherwise R — plus their graph variables, plus
  the assumed variables (EMIT-1.7) the rule mentions, plus every computed variable that requires a
  datatype (`r.typed_outputs`, for the runner to check). With nothing to project the head is
  `(1 AS ?__one)` and `names` is `[]`. The text is the same in every dialect except for the
  allegrograph prologue lines (EMIT-2.2).
- **EMIT-1.20** [since v0.1.0] **`construct(r, item=None)`**: `<prologue>CONSTRUCT {` / R's groups
  (EMIT-2.16 [changed vNEXT]; or R∖I for a rewrite), each graph-wrapped per EMIT-1.3 at a two-space indent / `}` / `WHERE {` / body / `}`. Nothing
  in the package calls it.
- **EMIT-1.22** [since vNEXT] **Pattern identifiers** (VOC-1.22, RB-3.24). Each variable in
  `Rule.pattern_ids`, sorted by name, is written `VALUES ?x { "id" }`: the identifier as a
  plain string, escaped as `Literal.n3()` does. It is written after the `spat:oneOf` lines
  (EMIT-1.5 step 2a) and counts as bound from then on. VALUES is used rather than BIND
  because the same variable may also be matched in the data, and VALUES joins with that
  match where BIND would be refused. No datatype FILTER is written for it, since RB-3.24
  checked the datatype when the rule was compiled. With an aggregation the lines sit inside
  the innermost subquery, with the oneOf constraints (EMIT-1.17), and the variables are
  among the ones the distinct subquery projects. The identifier triple itself is written
  nowhere in the WHERE body.
- **EMIT-1.21** [since v0.1.0] **Reserved names.** The compiler's own variables are `?__s`, `?__p`, `?__o`,
  `?__t` (EMIT-2.5), `?__one`, and `?__unbound` with `?__s<k>`, `?__p<k>`, `?__o<k>` for k ≥ 1
  (EMIT-2.17) [changed vNEXT]; the rule base refuses user variables whose text starts `?__`.

## Specifications

### Placement summary

| Rule part | Text | Where |
|---|---|---|
| forEach item (given) | `VALUES (?a ?b) { (<x> <y>) }` | first line |
| oneOf constraint / generator | `VALUES ?v { ... }` | after the item row |
| match triple | `s p o .`, in `GRAPH g { }` if scoped | join order (EMIT-1.9) |
| matched variable with datatype | `FILTER(DATATYPE(?v) IN (...))` | once `?v` is bound |
| matched variable with a template | `FILTER(?v = IRI(CONCAT(...)))` | once `?v` and its slots are bound |
| binding | `BIND(expr AS ?v)` | once its inputs are bound |
| filter | `FILTER(expr)` | once its inputs are bound |
| minted variable | `BIND(IRI(CONCAT(...)) AS ?v)` | once its slots are bound |
| negative condition | `# not N` + `FILTER NOT EXISTS { }` | once its shared variables are bound |
| oneOf read only by negative conditions | `VALUES` inside each condition | first inside the block |
| aggregation | nested subqueries (EMIT-1.17) | whole body |

### Indentation of an aggregation body

| Text | Indent (spaces) |
|---|---|
| `{ SELECT <group> <aggs>` and the closing `}` | 4 |
| `WHERE { { SELECT DISTINCT ...`, `GROUP BY`/`HAVING` | 6 |
| `WHERE {` and `} } }` of the innermost subquery | 8 |
| inner lines | 10 |
| outer VALUES/BIND/FILTER/negative conditions | 4 |

## Errors and warnings

Emitter writes no warnings. The errors raised while writing a WHERE body:

| When | Exception and message |
|---|---|
| an item misses an item variable (`normalize_item`) | `RuleError: the item does not bind ['?x']` |
| an item value lacks a required datatype | `RuleError: the item binds ?v to "x", but ?v requires xsd:integer` |
| an expression names an unknown function | `RuleError: unknown function <IRI>` (normally refused at load) |

## Usage

All SPARQL below was produced by running the compiler (`RuleBase(...).listing()` / `.select()` /
`.compile()`), not written by hand.

**A negative condition with a oneOf read only inside it** — `validation/conformance/oneOf/nac-only/rules.trig`:

```trig
:Ordinary_L { v:p a ex:Person . }
:Ordinary_N { v:p ex:holds v:role . }
:Ordinary_R { v:p ex:ordinary ex:Yes . }
v:role a spat:SparqlVariable ; spat:variableText "?role" ; spat:oneOf ( ex:Admin ex:Owner ) .
```

compiles (generic dialect) to:

```sparql
# <https://example.org/conformance/rules/Ordinary>  (assert, once)
INSERT {
  ?p <https://example.org/conformance/ordinary> <https://example.org/conformance/Yes> .
}
WHERE {
  { SELECT DISTINCT ?p
    WHERE {
      ?p a <https://example.org/conformance/Person> .
      # not Ordinary_N
      FILTER NOT EXISTS {
        VALUES ?role { <https://example.org/conformance/Admin> <https://example.org/conformance/Owner> }
        ?p <https://example.org/conformance/holds> ?role .
      }
    } }
  # not already there
  FILTER NOT EXISTS {
    ?p <https://example.org/conformance/ordinary> <https://example.org/conformance/Yes> .
  }
}
```

**A datatype tested inside the condition that alone binds it** — `requiresDatatype/nac-only`
(`:NeedsAge_N { v:p ex:age "?age"^^spat:var . }`, `?age` requires `xsd:integer`), the condition:

```sparql
      # not NeedsAge_N
      FILTER NOT EXISTS {
        FILTER(DATATYPE(?age) IN (xsd:byte, xsd:int, xsd:integer, xsd:long, xsd:negativeInteger, xsd:nonNegativeInteger, xsd:nonPositiveInteger, xsd:positiveInteger, xsd:short, xsd:unsignedByte, xsd:unsignedInt, xsd:unsignedLong, xsd:unsignedShort))
        ?p <https://example.org/conformance/age> ?age .
      }
```

**Reading a minted variable** — `mint/read` (L reads `?card`, minted from `{name}`), the body:

```sparql
      ?p a <https://example.org/conformance/Person> .
      ?p <https://example.org/conformance/card> ?card .
      ?p <https://example.org/conformance/name> ?name .
      FILTER(DATATYPE(?name) IN (xsd:ENTITY, xsd:ID, xsd:IDREF, xsd:NCName, xsd:NMTOKEN, xsd:Name, xsd:language, xsd:normalizedString, xsd:string, xsd:token))
      FILTER(?card = IRI(CONCAT("https://example.org/conformance/data/card/", ENCODE_FOR_URI(STR(?name)))))
```

**Mint after a binding chain, graph blocks split by what becomes ready** — `examples/example_binding_rule.trig`:

```sparql
      GRAPH <http://example.org/bind/data> {
        ?_S <http://example.org/bind/amount> ?amt .
      }
      FILTER(DATATYPE(?amt) IN (xsd:byte, xsd:decimal, ...))
      BIND((MD5(STR(?amt))) AS ?disc)
      GRAPH <http://example.org/bind/data> {
        ?_S <http://example.org/bind/symbol> ?sym .
      }
      FILTER(DATATYPE(?sym) IN (xsd:ENTITY, ...))
      BIND((IF(STRSTARTS(?sym, "."), STRAFTER(?sym, "."), IF(CONTAINS(?sym, "."), STRBEFORE(?sym, "."), ?sym))) AS ?symNorm)
      BIND((REPLACE(UCASE(STR(?symNorm)), "\\W+", "-")) AS ?symKey)
      BIND((CONCAT(?symKey, "_", ?disc)) AS ?key)
      BIND(IRI(CONCAT("http://example.org/bind/holding/", ENCODE_FOR_URI(STR(?key)))) AS ?_H)
```

(the `IN (...)` lists are shortened here; the compiler writes them in full.)

**Aggregation with nothing to group by** — `aggregation/ungrouped` (`COUNT(?o) AS ?n`, R
`ex:shop ex:orderCount ?n`), the body inside the generic INSERT:

```sparql
      { SELECT (COUNT(?o) AS ?n)
        WHERE { { SELECT DISTINCT ?o
          WHERE {
            ?o a <https://example.org/conformance/Order> .
          } } }
        HAVING (COUNT(*) > 0)
      }
```

**A generator after the fold** — `oneOf/generate-aggregation`:

```sparql
      { SELECT ?c (COUNT(?o) AS ?n)
        WHERE { { SELECT DISTINCT ?c ?o
          WHERE {
            ?o a <https://example.org/conformance/Order> .
            ?o <https://example.org/conformance/customer> ?c .
          } } }
        GROUP BY ?c
      }
      VALUES ?team { <https://example.org/conformance/Audit> <https://example.org/conformance/Sales> }
```

**A forEach item** — `forEach/graphs`, `select(r, {"job": ..., "from": ex:g1, "to": ex:g2, "?seq": 1})`:

```sparql
SELECT DISTINCT ?o ?s ?to
WHERE {
    VALUES (?from ?to) { (<https://example.org/conformance/g1> <https://example.org/conformance/g2>) }
    GRAPH ?from {
      ?s <https://example.org/conformance/p> ?o .
    }
    FILTER(DATATYPE(?o) IN (xsd:byte, ...))
}
```

and the same rule with no item (the runner binds the item itself) projects the assumed `?from` too:
`SELECT DISTINCT ?from ?o ?s ?to`, with no VALUES line. A SELECT with nothing to project
(R all constants, nothing assumed) is `SELECT DISTINCT (1 AS ?__one)`.

## Implementation map

| ID | File | Symbol (lines) |
|---|---|---|
| EMIT-1.1 | `src/sparqlrules/rulebase.py` | `RuleBase.term` (611–620), `LOCAL_NAME` (45), prefixes (270–271) |
| EMIT-1.2 | `src/sparqlrules/emit.py` | `Emitter.triple_text` (50–52) |
| EMIT-1.3 | `src/sparqlrules/emit.py` | `Emitter._wrap` (54–59), `Emitter.group` (61–63) |
| EMIT-1.4 | `src/sparqlrules/rulebase.py` | `RuleBase._part` (657–667) |
| EMIT-1.5, 1.10 | `src/sparqlrules/emit.py` | `Emitter._plan` (167–241) |
| EMIT-1.6 | `src/sparqlrules/emit.py`, `rulebase.py` | `Emitter._values` (149–157), `RuleBase.normalize_item` (1116–1132) |
| EMIT-1.7 | `src/sparqlrules/emit.py` | `Emitter._assume` (286–289) |
| EMIT-1.8 | `src/sparqlrules/emit.py` | `Emitter.enum_values` (86–90); roles in `RuleBase._roles` (865–890) |
| EMIT-1.9 | `src/sparqlrules/emit.py` | `_plan` loop (217–239), `_join_order` (107–119), `_shared_values` (121–125), `_selectivity` (127–136), `_fanout_key` (138–145); fan-out from `backends/rdflib_.py` `RdflibBackend.fanouts` (85–92) |
| EMIT-1.11 | `src/sparqlrules/rulebase.py`, `ns.py` | `RuleBase.datatype_test` (496–502), `ns.accepted_datatypes` |
| EMIT-1.12, 1.13 | `src/sparqlrules/emit.py` | `mint_expr` (65–76), `mint` (78–79), `verify` (81–84), `SLOT` (33) |
| EMIT-1.14 | `src/sparqlrules/rulebase.py` | `binding_sparql` (634–635), `filter_sparql` (637–639) |
| EMIT-1.15 | `src/sparqlrules/expr.py` | `Expressions.sparql` (102–136), `bare` (51–58) |
| EMIT-1.16 | `src/sparqlrules/emit.py` | `Emitter.not_exists` (92–103), `Emitter._bound` (159–165) |
| EMIT-1.17 | `src/sparqlrules/emit.py` | `Emitter._where` (243–284); `ns.AGGREGATES` |
| EMIT-1.18 | `src/sparqlrules/emit.py` | indent arguments of `_where`, `_plan`, `not_exists` |
| EMIT-1.19 | `src/sparqlrules/emit.py` | `Emitter.select` (326–348) |
| EMIT-1.20 | `src/sparqlrules/emit.py` | `Emitter.construct` (350–358) |
| EMIT-1.21 | `src/sparqlrules/rulebase.py` | `_load_variables` (444–455, the `?__` check) |

## Testing

No test compares a whole compiled WHERE body as text, and no reference other than the conformance
suite's hand-worked `expected.trig` exists. The conformance cases run through `select()` on the
oxigraph and rdflib backends (and through the compiled update on Fuseki, only when
`$SPARQLRULES_FUSEKI_TEST` is set), so they verify the *meaning* of the body, not its layout.

| ID | Verified by |
|---|---|
| EMIT-1.1 | `tests/test_compile.py::test_rewrite_keeps_the_interface_and_its_graph` (prefixed names, `a`); the full-IRI fallback and literal forms: none |
| EMIT-1.2 | same test (`a ex:Task`); every conformance case indirectly |
| EMIT-1.3 | `test_rewrite_runs_in_its_graph`, `test_rewrite_keeps_the_interface_and_its_graph`; conformance `inGraph/constant`, `forEach/graphs`, `mint/graph`, `construct/*` |
| EMIT-1.4 | none |
| EMIT-1.5 | none as text; behaviour through every conformance case |
| EMIT-1.6 | conformance `forEach/graphs`, `forEach/order`, `forEach/tie`, `oneOf/forEach-items`, `requiresDatatype/forEach-items` (the runner inlines or binds the item) |
| EMIT-1.7 | none directly (exercised by the forEach conformance cases and the listing tests) |
| EMIT-1.8 | conformance `oneOf/constrain`, `oneOf/generate`, `oneOf/nac-only`, `oneOf/constrain-aggregation`, `oneOf/generate-aggregation`, `oneOf/predicate-order` |
| EMIT-1.9 | none: no test checks the order chosen (any order gives the same result) |
| EMIT-1.10 | none as placement; meaning through `bindExpression/*`, `bindText/concat`, `filterText*`, `filterExpression`, `mint/*`, `nac*` |
| EMIT-1.11 | conformance `requiresDatatype/match`, `/derived`, `/langString`, `/nac-only`, `/folded`, `/forEach-items` |
| EMIT-1.12 | `test_slot_value_is_named_by_has_slot_value` (text of the CONCAT); conformance `mint/iriTemplate`, `mint/isMintedBy`, `mint/graph`, `nac/minted` |
| EMIT-1.13 | `test_a_minted_graph_is_read_with_a_check_and_written_without_one` (exact FILTER text); conformance `mint/read`, `filterText/reads-minted` |
| EMIT-1.14 | conformance `bindText/concat`, `filterText`, `filterExpression` |
| EMIT-1.15 | conformance `bindExpression/add`, `/arithmetic`, `/compare-and-if`, `/multiply-zero`, `/roundHalfAwayFromZero`, `/substring` |
| EMIT-1.16 | conformance `nac`, `nac/minted`, `oneOf/nac-only`, `requiresDatatype/nac-only` |
| EMIT-1.17 | conformance `aggregation`, `aggregation/ungrouped`, `aggregation/ungrouped-empty`, `oneOf/*-aggregation`, `requiresDatatype/folded`; `examples/example_aggregation_rule.trig` compiles (`tests/test_examples.py::test_example_compiles`) |
| EMIT-1.18 | none |
| EMIT-1.19 | `test_jena_dialect_writes_a_plain_insert` (select identical across dialects); every conformance case runs it; `(1 AS ?__one)`: none |
| EMIT-1.20 | none |
| EMIT-1.21 | none in `tests/` for the `?__` refusal |

## Suspected bugs

1. **EMIT-1.17 — a filter on a matched variable after a fold splits the totals.** The group variables
   include every non-folded matched variable a filter (or an outer negative condition) reads. So
   `SUM(?a)` with `filterText "?k != <…/Tax>"` over `?o ex:line ?l . ?l ex:amount ?a ; ex:kind ?k`
   groups by `?o ?k` and asserts one total per kind (data: Food 10, Drink 5, Tax 2 → `10` and `5`, not
   `15`). The vocabulary's scopeNote on `srul:hasAggregation` lists the grouping variables as those
   read "in R, in a binding, in a template slot" — filters are not listed. (emit.py:253–263.) Medium.
2. **EMIT-1.7 — a plain pass of a forEach set never joins the forEach pattern.** With `assume=set()` and
   no item (the runner's `run(for_each=False)`), the WHERE has neither VALUES nor the forEach triples,
   so item variables the rule's own L does not bind stay unbound: `forEach/graphs` run with
   `for_each=False` copies nothing (`GRAPH ?to` unbound), although `Runner.run` documents it as "every
   rule fired for every item at once". (emit.py:286–289, 149–157.) Medium.
3. **EMIT-1.15 — an integral `xsd:decimal` constant becomes an integer.** `bare()` writes
   `"5"^^xsd:decimal` as `5`, which SPARQL reads as `xsd:integer`, so `add(?x, "5"^^xsd:decimal)` with
   an integer `?x` yields an `xsd:integer` instead of an `xsd:decimal` (the stored datatype differs).
   (expr.py:54–55.) Low.
4. **EMIT-1.20 — `construct()` writes `GRAPH` inside a CONSTRUCT template**, which SPARQL 1.1 does not
   allow: for `examples/example_rule.trig` rdflib answers `Expected ConstructQuery, found 'GRAPH'` and
   pyoxigraph a parse error. Nothing calls it today. (emit.py:355–358.) Low.
5. **EMIT-1.16 — `_bound` counts every item variable as bound even when nothing binds it** (plain
   pass, EMIT-1.7). A variable of the forEach pattern read only by a negative condition then gets no
   datatype test inside it, and the condition is not constrained on it. (emit.py:159–165.) Low.
