# SRL-1. SPARQL-RL generation (the `srl` target)

ID prefix `SRL-1.`. The developer's request is Q-7 (2026-11-13). This file specifies:
- what the `srl` target (TGT-1) writes for a rule base;
- what it refuses;
- the check that the SPARQL-RL rule set means what the srul: rules mean.

It follows **SPARQL 1.2 RL, W3C Working Draft 26 November 2026** (`.claude/skills/sparql-engines/docs/
w3c-sparql12-rl.html`, cited below as "SRL §n"). A later draft that changes anything used here is a
change to these requirements, made with a `[changed …]` tag. The target follows each Working Draft as it
is published, not only Candidate Recommendations (the developer, 2026-11-30, Q-22).

## Purpose

SPARQL-RL is a Datalog-style rules language. A rule is `RULE <iri>? { head } WHERE { body }`. The engine
does three things:
- it orders the rules into strata by their dependencies (SRL §4.3, §4.4);
- it evaluates each stratum until nothing new is inferred;
- it returns the *inference graph*: the new triples only, of one base graph (SRL §3.10).

There are no named graphs and no deletion. A srul: rule base whose steps all add triples to the default
graph can be written as one SPARQL-RL rule set, and this file says how. For anything else, the target
refuses the whole rule base and gives every reason (Q-7). The target is compile-only: no SPARQL-RL engine
was available when this was written (read 2026-11-13: the draft names no implementations, and Jena 5.6.0
has none). The text is therefore checked against expected text written by hand, not by running it
(SRL-1.14). A spike on 2026-11-30 (Q-23) ran the texts on Eyeleng, outside the suite: see SRL-1.14.

## Requirements

### What compiles, and what it means

- **SRL-1.1** [since vNEXT] [changed vNEXT: the WD of 26 November 2026, was 12 November, Q-22] **Draft.**
  The output is SPARQL-RL as the WD of 26 November 2026 defines it: the grammar of SRL §7.6, well-formed
  by SRL §4.2.
  - What that draft changed from 12 November, and why none of it changes a text the target writes:
    `WHERE DATA` and `NOT DATA` are now `WHERE GROUND` and `NOT GROUND` (the target writes neither);
    a new SRL §4.2.3 says how blank nodes in a rule body are in use, a feature at risk (issue 1445),
    and the target never writes a blank node in a body (RB-6.65 refuses one in a pattern); the
    well-formedness section is therefore §4.2.4, was §4.2.3.
- **SRL-1.2** [since vNEXT] **Scope and meaning.** A rule base compiles when SRL-1.11 finds no refusal.
  Then every step is a `srul:Rule` in assert mode with every pattern unscoped (the default graph),
  there is no `srul:forEach`, and the steps' order agrees with SPARQL-RL's dependencies (SRL-1.10).
  - **Meaning:** for any dataset D, take G, D's default graph with the rule base's reference data
    added. Evaluate the compiled rule set on base graph G, and add the inference graph to G. The result
    is the default graph a `sparqlrules` run of the same rule base leaves on D (RUN-1).
  - Two exceptions: the run-time datatype refusal of SRL-1.15, and the iteration limit of SRL-1.16. A
    third is a suspected bug, not yet decided (suspected bug 4, F-37): a computation that fails.
  - This is a claim about two languages. No engine can check it today, so it is stated in the coverage
    matrix as an area with a missing reference (SRL-1.14).

### The document

- **SRL-1.3** [since vNEXT] [changed vNEXT: the header names the WD of 26 November 2026, SRL-1.1, Q-22] **`listing()` under `srl`** returns, in this order:
  1. The header, each line starting `# `:
     ```
     # SPARQL 1.2 RL (W3C Working Draft 26 November 2026), compiled from <set or "rules">.
     # The result is the inference graph: the new triples only. Evaluate it on the
     # default graph of the data with the reference data added, and add it to that graph.
     # Order the rules run in under sparqlrules, which SPARQL-RL's strata agree with:
     #   1. <label>
     #   2. <label>
     ```
     `<set>` is the rule set's IRI in angle brackets when there is a `srul:RuleSet`, else the word
     `rules`. One numbered line follows per step, in `steps` order.
  2. One line `VERSION "1.2"`.
  3. The `PREFIX` lines of EMIT-2.2: the same prefixes, sorted. The allegrograph lines never appear
     (TGT-1.2).
  4. A blank line, then each step's rule text (SRL-1.4), in `steps` order, separated by one blank line.

  The text ends with one newline.
- **SRL-1.4** [since vNEXT] **One rule.**
  - The header lines are those of EMIT-2.3:
    - `# <label>`;
    - `# <<iri>>  (assert, <strategy>)`;
    - for each typed output, the line of SRL-1.15;
    - for a rule applied to a fixpoint, the line of SRL-1.16.
  - Then:
    ```
    RULE <iri> {
      <head triple>
      ...
    }
    WHERE {
      <body element>
      ...
    }
    ```
  - `<iri>` is the rule's full IRI in angle brackets.
  - Head triples and body elements are indented two spaces, and the lines of a `NOT` or `GROUP` block
    two more.

### Head and body

- **SRL-1.5** [since vNEXT] **Head.**
  - The head is R's triples, one per line, in the order EMIT writes R's INSERT template. Each triple is
    written by `triple_text` (EMIT-1.1: prefixed names where an output prefix applies, `a` for
    `rdf:type`, ` .` at the end).
  - A literal variable `"?x"^^spat:var` is written `?x`.
  - Triple terms are written as TT-1.7 says.
- **SRL-1.6** [since vNEXT] **Body order.**
  - The body elements come in the order the planner (EMIT-1) gives the WHERE body: match triples in join
    order, and each other element as soon as everything it reads is bound. SPARQL-RL needs that order:
    a FILTER or SET may read only variables bound by earlier elements (SRL §4.2.4), and `NOT` is tried
    where it is written (SRL §6.5).
  - There are two differences, both because SPARQL-RL has no `VALUES`:
    - A `spat:oneOf` variable that constrains (EMIT-1, `enum_constraints`) is not bound at the start.
      Its `FILTER … IN` (SRL-1.7) is placed as soon as the variable is bound, like any filter: first among
      EMIT-1.10's pending items, before the datatype tests, one per variable sorted by name. The planner
      then does not count it as known when it picks the join order, so the triples may come in another
      order than in the SPARQL text.
    - A variable that takes a pattern's identifier (EMIT-1.22, `Rule.pattern_ids`) is bound at the start
      by an assignment, `SET ( ?x := "id" )`, one per variable, sorted by name (inside the `GROUP` of an
      aggregation, where EMIT-1.22 puts its `VALUES`). A triple pattern after it that uses the variable
      joins with that value: the variable is in scope and not in use (SRL §4.2.4). Proposed by the agent and
      accepted by the developer, 2026-11-30 (Q-19): the assignment makes the rule run-once (SRL-1.10).
      Pattern identifiers came with VOC-1.22 (Q-10), after these requirements were written.
- **SRL-1.7** [since vNEXT] **Elements.** Each EMIT element maps to a SPARQL-RL element. The expression
  texts are those EMIT writes: `expr.py` for trees, `mint_expr`, `datatype_test`.

  | EMIT element (SPARQL) | SPARQL-RL element |
  |---|---|
  | a block of match triples (never in GRAPH: SRL-1.11) | the triples, one per line, as `triple_text` writes them |
  | `BIND(<expr> AS ?v)` of a binding | `SET ( ?v := <expr> )` |
  | `FILTER<expr>` of a filter condition | `FILTER<expr>` |
  | `BIND(IRI(CONCAT(...)) AS ?v)`, a mint | `SET ( ?v := IRI(CONCAT(...)) )` |
  | `FILTER(?v = IRI(CONCAT(...)))`, a verified variable | the same FILTER |
  | `FILTER(DATATYPE(?v) IN (...))` or `FILTER(isLITERAL(?v))`, a datatype check | the same FILTER |
  | `VALUES ?v { m1 m2 }`, a `oneOf` constraint | `FILTER(?v IN (m1, m2))`, the members in the order EMIT sorts them |
  | `VALUES ?x { "id" }`, a pattern's identifier (EMIT-1.22) | `SET ( ?x := "id" )`, at the start (SRL-1.6) |
  | `# why` + `FILTER NOT EXISTS { [VALUES] [datatype FILTERs] triples }` | `# why`, then `NOT {`, the triples in the join order the NOT EXISTS has them (EMIT-1.9), then for each `oneOf` variable only this condition reads a `FILTER(?v IN (...))`, then the datatype FILTERs, then `}` |

  Inside `NOT`, the FILTERs come after the triples because they read variables those triples bind (SRL
  §4.2.4). SPARQL-RL's `NOT` holds only triples and FILTERs (SRL §7.6 [19], [20]).
- **SRL-1.8** [since vNEXT] **Local variables of a negative condition are renamed.**
  - A negative condition's *local* variables are those it binds and the rest of the rule does not.
    Each is written `?__n<k>_<name>`, where `<k>` is the condition's 1-based position in the rule's
    negative conditions and `<name>` is the variable's name without `?`.
  - Why: after a `NOT`, its local variables are *in use*, and no later element may use them (SRL
    §4.2.2). Two conditions sharing a local name would otherwise make the rule ill-formed.
  - After a `GROUP` (SRL-1.9), *the rest of the rule* is what is in scope there: the group keys, the
    aggregation variables, and what the bindings and mints after the group bind. A matched variable that
    is not a key is *in use* after the group (SRL §4.2.2), so an outer negative condition that reads it
    reads it as a local, and it is renamed too. That is also what the SPARQL text means: there the
    condition follows the aggregation's subquery, which does not project the variable (EMIT-1.17). Found
    by the review of 2026-11-30 (Q-19): `?c ex:flag ?x . ?x ex:limit ?amount`, with `?amount` summed,
    was written with `?amount` unrenamed, which §4.2.4 forbids.
  - The datatype FILTERs inside a `NOT` are those EMIT writes in its `NOT EXISTS` (EMIT-1.10's local
    datatype tests), whatever the names.
  - The new name is used everywhere in that condition: its triples and the FILTERs inside its `NOT`.
  - Names starting `?__` are the compiler's already (RB-6 refuses them as declared variables), so a
    renamed variable cannot collide with one.
- **SRL-1.9** [since vNEXT] **Aggregation.** A rule with `srul:hasAggregation` puts one group element
  first in its body, then the rule's bindings, filters, mints and outer negative conditions (SRL-1.7) in
  planned order.
  - *Planned order* after the group: the keys and the aggregation variables are bound; an outer negative
    condition waits for the variables it shares with them and with the bindings and mints (SRL-1.8); the
    `SET` of
    each AVG comes first, in aggregation order. Then each binding, filter, mint and outer negative
    condition, in that order of kinds, is placed as soon as everything it reads is bound, the first ready
    one first (EMIT-1.10's rule, with no triples left to join). The SPARQL text lists them in a fixed order
    after its subquery, which a FILTER allows anywhere in its group. A SPARQL-RL FILTER or SET may read
    only what earlier elements bind (SRL §4.2.4).
  - **With keys:** `GROUP BY <keys> { <inner> } [ <assignments> ]`.
    - `<keys>` are the variables EMIT-1 groups by (`_where`'s `group`), sorted, separated by spaces.
    - `<inner>` is the planned match with its datatype checks, verified variables and `oneOf`
      constraints, as SRL-1.6 and SRL-1.7 write them.
    - `<assignments>` are written in `srul:hasAggregation` order, separated by `, `:
      `?v := SUM(?o)`, `COUNT(?o)`, `MIN(?o)` or `MAX(?o)`.
  - **AVG:** SPARQL-RL has no AVG (SRL §7.6 [28]). For the i-th aggregation, an `avg` writes two
    assignments, `?__avg<i>_sum := SUM(?o), ?__avg<i>_count := COUNT(?o)`. After the group comes
    `SET ( ?v := (?__avg<i>_sum / ?__avg<i>_count) )`. SPARQL defines Avg(M) as Sum(M) / Count(M)
    (`w3c-sparql11-query.html` §18.5.1), and SPARQL-RL's SUM and COUNT are SPARQL's (SRL §6.4), so the
    value and its datatype are the same.
  - **Without keys:** `GROUP { <inner> } [ <assignments>, ?__matches := COUNT(*) ]`, followed at once by
    `FILTER(?__matches > 0)`. A SPARQL-RL group with no `BY` always forms one group, even over no match
    (SRL §6.5). The filter keeps EMIT-1's meaning: no match means no total (`HAVING (COUNT(*) > 0)`).
  - **Counting matches:** EMIT-1 aggregates over the *distinct* bindings of the matched variables. A
    SPARQL-RL group pattern's solutions are already distinct over its variables: graph matching gives
    sets, and no group element duplicates a solution (SRL §6.1, §6.5). So no DISTINCT is needed, and
    none exists.
  - **Negative condition:** a SPARQL-RL group pattern cannot hold `NOT` (SRL §7.6 [23], [24]). An
    aggregation whose match has a negative condition (EMIT-1's inner negative conditions) is refused
    (RB-6.132).

### The meaning check and the refusals

- **SRL-1.10** [since vNEXT] **Order agreement.** The compiler builds SPARQL-RL's dependency graph of the
  compiled rules (SRL §4.3).
  - **Edges:** rule R1 depends on R2 when a triple pattern in R1's body matches a triple template in R2's
    head. The body pattern may be at the top level, inside `NOT`, or inside the `GROUP` pattern. *Match*
    means that some values for the variables of both make them equal, with the two rules' variables
    renamed apart, a repeated variable taking one value, constants equal as RDF terms, and triple terms
    matched component by component.
  - **Closed or open:** an edge is *closed* when the pattern is inside `NOT`, inside the `GROUP`, or R1
    is run-once. Otherwise it is *open*. R1 is run-once when its body has a SET (a binding, a mint, a
    pattern's identifier or an AVG) or a GROUP, or its head holds a triple term with a variable (SRL
    §3.5, §4.1).
  - **Which rules:** the check is made over the steps that no other reason of SRL-1.11 refuses. A
    refused step has no SPARQL-RL rule, so it has no dependencies to check; its own reasons are listed.
    Once they are fixed, the order check may find more. Proposed by the agent and accepted by the
    developer, 2026-11-30 (Q-19).
  - **What is accepted,** with `pos` the position in `steps`:
    - R1 ≠ R2: `pos(R2) < pos(R1)`, else RB-6.133;
    - R1 = R2 and the edge closed: refused (RB-6.134). SPARQL-RL defines no outcome for a cycle through
      a closed dependency (SRL §4.4.1).
    - R1 = R2 and the edge open: R1 must be applied to a fixpoint (its own strategy or its rule set's is
      `srul:ToFixpoint`), else RB-6.135.
  - **Why this gives SRL-1.2's meaning.** No rule reads a rule that runs after it, so srul:'s order is a
    stratification:
    - every closed edge goes to a strictly earlier rule;
    - the only cycles are open self-loops.

    In both languages each rule then runs on the complete output of everything it reads. A self-loop runs
    to its fixpoint in both, and a srul:ToFixpoint set's later passes add nothing. srul:'s own order
    (RB-5) may differ from SPARQL-RL's dependencies, so this check is needed:
    - RB-5 compared predicate keys, so until vNEXT it missed F-1 (`?t a ?c` read, `?t a ex:C` written); with
      RB-5.5 changed (F-1 fixed) srul: orders that case as SPARQL-RL does;
    - RB-5 resolves variable predicates against reference data.
- **SRL-1.11** [since vNEXT] **What is refused.** A step can be refused for any of these, each a row of
  RB-6:
  1. **Rewrite mode** (RB-6.125).
  2. **Construct mode** (RB-6.126).
  3. **A pattern in a named graph:** a match, negative or construct pattern with `srul:inGraph`
     (RB-6.127), one reason per pattern.
  4. **An archiving rule** (RB-6.128).
  5. **A `srul:forEach` set** (RB-6.129), once for the set.
  6. **A `spat:oneOf` generator:** a variable only its `oneOf` binds (`enum_generators`, RB-6.130).
  7. **SPARQL text:** `srul:bindText` or `srul:filterText` (RB-6.131). The compiler cannot tell
    whether such text is SPARQL-RL. It might use BOUND, COALESCE, EXISTS, RAND or a hash function, which
    SPARQL-RL lacks (SRL §5).
  8. **An aggregation over a match with a negative condition** (RB-6.132).
  9. **The order checks** of SRL-1.10 (RB-6.133 to 6.135).

  Expression trees need no check: every `srul:Function` and the mint's IRI, CONCAT, ENCODE_FOR_URI and
  STR are SPARQL-RL built-ins (SRL §7.6 [126]). So are `DATATYPE`, `isLITERAL`, `IN` and `IF`.
- **SRL-1.12** [since vNEXT] **One refusal for all of it.**
  - After the checks of RB-1 to RB-6, the SPARQL-RL checks run over every step. Reasons are collected in
    `steps` order, and within a step in SRL-1.11's order. The forEach reason comes first, before any
    step's.
  - If there is any reason, the rule base raises RB-6.122: one `RuleError` whose message is
    `{set}: cannot be compiled to SPARQL-RL:` followed by one line `  - {reason}` per reason.
  - Nothing is written, and no partial rule set is offered (Q-7).
- **SRL-1.13** [since vNEXT] **`compile(r, item=None, prologue=True, assume=None, fanout=None)` under `srl`**
  returns that rule's text (SRL-1.4). With `prologue`, the `VERSION` and `PREFIX` lines come first. A
  non-empty `item` is refused with RB-6.123, as `compile(item)`, since there are no items. `assume` and
  `fanout` act as in EMIT-1.

### What is not checked, and two differences

- **SRL-1.14** [since vNEXT] **No engine.**
  - **Not checked:** that an engine accepts the text, and that it computes the meaning SRL-1.2 claims.
  - **Checked:** that the text equals hand-written expected text (CONF-3.18), and that the rule base
    compiles or is refused as each case says.
  - When a SPARQL-RL engine is available, it becomes a backend, and the conformance suite runs it like
    the others. That is a new requirement.
  - Measured once, outside the suite (2026-11-30, Q-23; the sparql-engines skill, "Eyeleng"): Eyeleng
    2.0.12 accepted all 39 texts of the cases whose `[srl]` table compiles, and the input plus its
    inference graph equalled `expected.trig` in 36 (the three `history/*` cases on the default graph),
    apart from the two run-time exceptions of SRL-1.15 and SRL-1.16. The one other difference is
    Eyeleng's decimal arithmetic. Whether Eyeleng becomes a backend or a test reference is the
    developer's decision (R-19).
- **SRL-1.15** [since vNEXT] **Datatypes of computed values.** A `srul:Rule` whose computed variable
  requires a datatype (`typed_outputs`) is refused at run time by `sparqlrules` when the value has another
  type. A SPARQL-RL engine does not refuse it. As in the SPARQL text (EMIT-2.3), the header says so,
  with a line per variable:
  `# sparqlrules refuses a computed {v} that is not a {dt}; a SPARQL-RL engine does not check it`.
- **SRL-1.16** [since vNEXT] **Iteration limit** (proposed by the agent, 2026-11-13; accepted by the
  developer, 2026-11-14, Q-7).
  - A rule applied to a fixpoint always has a `srul:maxIterations` limit (RB-4.2). `sparqlrules` raises
    an error when the rule is still deriving at the limit, and SPARQL-RL has no limit.
  - Under SRL-1.10 no rule in a cycle is run-once, so no cycle makes new terms, and the evaluation ends.
    The two differ only where `sparqlrules` raises that error.
  - The rule is compiled, and its header says:
    `# srul:maxIterations {N} is not enforced: SPARQL-RL applies the rule until nothing new is added`.
  - For a rule set applied to a fixpoint, the header line names the set's limit and goes on every member.

- **SRL-1.17** [since vNEXT] (B-7, Q-29) **Where the fragment ends, for readers.**
  `documentation/datalog-fragment.md` states which rule bases mean what SPARQL-RL means (SRL-1.2) and which
  do not, and why:
  - one row per refusal of SRL-1.11, citing its RB-6 row, so the page lists exactly RB-6.125 to RB-6.135;
    `tests/test_documentation.py` checks that, so the page and the refusals cannot drift apart;
  - inside the line, which rule bases are Datalog proper and which go beyond it: assert rules over match
    patterns, with filters, are Datalog with built-ins; negative conditions make it stratified Datalog
    with negation (SRL §4.4); aggregation, stratified aggregation; computed values and minting make new
    terms, as Skolem terms do. Inside the line every rule that makes a term is run-once (SRL-1.10), one
    that feeds itself is refused (RB-6.134), so evaluation always ends (SRL-1.16). Evaluation that may not
    end, and the `srul:maxIterations` backstop, belong outside the line;
  - the exception of suspected bug 4 (F-37), until the developer resolves it;
  - outside the line, `srul:` is a graph-transformation language whose meaning is its own specs (RB-, EMIT-,
    RUN-).
  The README links it. `sparqlrules check` does not report the line: whether it should is the developer's
  (B-7, R-19).

## Specifications

### An example

A rule that totals each customer's orders: `?o ex:customer ?c . ?o ex:amount ?a`, summing `?a` into
`?t` per `?c`. This example is illustrative, written by hand from SRL-1.3 to 1.9. The conformance suite
holds the checked expected texts.

```
# Total each customer's orders
# <https://example.org/conformance/rules/Total>  (assert, once)
RULE <https://example.org/conformance/rules/Total> {
  ?c ex:total ?t .
}
WHERE {
  GROUP BY ?c {
    ?o ex:customer ?c .
    ?o ex:amount ?a .
  } [ ?t := SUM(?a) ]
}
```

### Refusal message

```
rules: cannot be compiled to SPARQL-RL:
  - Close a matched order: a Rewrite deletes what it matched, and SPARQL-RL only adds
  - Close a matched order: pattern https://example.org/rules/OrderL is in a named graph (<https://example.org/data>), and SPARQL-RL has one graph
```

## Errors and warnings

Every message is a row of RB-6, which holds the complete list:
- RB-6.122: the refusal;
- RB-6.123: a SPARQL-only method;
- RB-6.125 to RB-6.135: the reasons.

No warnings.

## Usage

```bash
sparqlrules compile billing --target srl > billing.srl
```

```python
rb = RuleBase(["rules.trig"], target="srl")
open("rules.srl", "w").write(rb.listing())
```

## Implementation map

Implemented 2026-11-30 (Q-18). Every SPARQL text of every example and conformance case, in every
dialect, under `sparql11` and `sparql12`, was identical before and after the planner was split into
elements (4,782 texts compared).

| ID | File | Symbol |
|---|---|---|
| SRL-1.3, 1.4, 1.13, 1.15, 1.16 | `src/sparqlrules/srl.py` | `listing`, `rule_text`, `compile`, `prologue`; called by `Emitter.listing` and `Emitter.compile` under `srl` |
| SRL-1.5, 1.7, 1.8 | `src/sparqlrules/srl.py` | `_triple`, `_lines`, `_not` |
| SRL-1.6 | `src/sparqlrules/emit.py` | `Emitter.elements` (`srl=True`) and the element classes `Values`, `Block`, `Assign`, `Test`, `Not`; the SPARQL text is `sparql_lines` of the same elements |
| SRL-1.9 | `src/sparqlrules/srl.py`, `emit.py` | `body`; `Emitter.grouping` (the keys, shared with EMIT-1.17), `Emitter.flush` |
| SRL-1.10 | `src/sparqlrules/srl.py` | `matches`, `run_once`, `body_patterns`, `order_reasons` |
| SRL-1.11, 1.12 | `src/sparqlrules/srl.py`, `rulebase.py` | `reasons`, `step_reasons`, `check`; `RuleBase.__init__` calls `check` last under `srl` |

## Testing

| ID | Test | Reference |
|---|---|---|
| SRL-1.3, 1.4, 1.13 | `tests/test_srl.py`: `test_the_listing_of_one_rule`, `test_compile_one_rule_with_and_without_the_prologue`, `test_a_rule_set_is_named_and_its_order_listed` | H (the whole text, by hand) |
| SRL-1.5 to 1.9 | `tests/test_srl.py`: `test_a_binding_and_a_mint_are_sets_and_a_filter_is_a_filter`, `test_a_oneof_constraint_is_a_filter_in_placed_when_bound`, `test_a_pattern_identifier_is_a_set_at_the_start`, `test_negative_conditions_rename_their_locals_apart`, `test_after_a_group_each_element_waits_for_what_it_reads`, `test_without_keys_the_group_counts_its_matches`, `test_a_triple_term_in_head_and_body`; the 14 `expected.srl` files of the suite (CONF-3.18), equal to the listing comments included: `assert/basic`, `aggregation` (keys, every function, AVG), `aggregation/ungrouped`, `bindExpression/compare-and-if`, `filterExpression`, `mint/iriTemplate`, `nac/shared-local-name` (two conditions sharing a local name), `oneOf/constrain`, `oneOf/constrain-aggregation`, `oneOf/nac-only`, `requiresDatatype/nac-only`, `ToFixpoint/converges`, `tripleTerms/nac`, `aggregation/outer-nac-folded` (a folded variable renamed in an outer `NOT`, SRL-1.8) | H |
| SRL-1.10 | `test_matching_a_template`, `test_a_reader_of_any_type_after_a_writer_of_one` (F-1: since its fix, compiled in srul:'s order), `test_a_predicate_known_from_the_reference_data_only` (RB-6.133), `test_a_closed_dependency_on_itself` (all three `{where}`), `test_an_open_dependency_on_itself` (once: refused; the rule's or the set's fixpoint: accepted), `test_a_refused_step_is_left_out_of_the_order_check`; `nac/minted`'s `[srl] refuses` | A / H |
| SRL-1.11, 1.12 | `test_the_spec_example_refusal`, `test_construct_mode_and_a_graph_variable`, `test_an_archiving_rule`, `test_a_for_each_set_comes_first`, `test_a_oneof_generator_and_sparql_text`, `test_an_aggregation_over_a_negative_condition`; `[srl] refuses` in 52 cases (25 more are `compiles = true`) | A / H |
| SRL-1.15, 1.16 | `test_the_header_says_what_sparql_rl_does_not_check` | A |

**Not tested:** the meaning (SRL-1.2, SRL-1.14). Recorded as missing references in
`specs/testing/coverage-matrix.md`.

## Suspected bugs

4. **A failed computation (F-37, found by the review of B-7 and B-11, 2026-11-30; not fixed).** SPARQL-RL's
   `SET` drops the solution when its expression is an error (SRL §5: "An error encountered in SET causes
   the current solution to be filtered out, whereas BIND does not"; §6.5, "Error: drop solution μ").
   `sparqlrules` binds with SPARQL's `BIND`, which keeps the solution with the variable unbound, and then
   writes R without the triples holding it (RUN-2.6). SRL-1.7 maps the one to the other, so for a rule
   whose computation fails SRL-1.2's meaning does not hold. Scenario: the conformance case
   `bindExpression/divide-by-zero` compiles under `srl`; `sparqlrules` writes `d:n1 ex:done ex:Yes`, the
   compiled rule set infers nothing for `d:n1`. How to resolve it is the developer's (R-19): a header line
   like SRL-1.15's, a refusal, or a change to what `sparqlrules` does with a failed computation.

The code is otherwise as specified. Three points of the draft are recorded here so that an engine, when
one is available, tests them first:
1. Whether a `GROUP` with keys and with no match for an incoming solution gives no solution. SRL §3.6
   says so; SRL-1.9 relies on it for keyed aggregation.
2. Whether SPARQL-RL's `NOT`, tried where it is written, means `FILTER NOT EXISTS` once every variable the
   condition shares with the rule is bound before it. SRL-1.6 places it after those variables.
3. Whether the draft keeps `IN` in filters. SRL-1.7 uses it for `oneOf` and datatype checks. §7.6 has it
   in the WDs of 12 and 26 November 2026.
