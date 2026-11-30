# RB-5 Rule base: dependencies and order

Retrofit specification of how `RuleBase` works out what each rule reads and writes, which rules
feed which, the derived order, and the check on a declared order. Exact refusal texts are in
`rulebase-refusals.md` (RB-6).

## Purpose

A rule must run after every rule whose output it reads. With no `srul:RuleSet` the order is
derived. With one (not forEach), the declared order is refused if it runs a rule before a rule
it reads from. Dependencies are tracked per graph and per property (or class), so rules that
use the same properties in different graphs do not depend on each other.

## Requirements

- **RB-5.1** [since v0.1.0] `_dependencies(r)` returns `(reads, writes)`, sets of
  `(graph, key)` pairs, and is stored in `r.reads` and `r.writes` right after `_check(r)`.
  - The *context* is every triple of the match patterns and negative conditions.
  - `reads` = `{(_graph(p.scope), k)}` over each match and negative pattern `p` and each key
    `k` of `_keys(p.triples, context)`.
  - The written groups are one `(scope, triples)` per construct pattern [changed vNEXT: was
    `[(R.scope, R.triples)]`, VOC-1.21], plus for a rewrite the deleted groups
    (`rewrite_templates(r)[0]`, RB-4.1).
  - `writes` = `{(_graph(scope), k)}` over the keys of each written group, also resolved
    against the same context.
- **RB-5.2** [since v0.1.0] `_keys(triples, context)` gives, for each triple `(s, p, o)`:
  - if `p` is a variable, every result of `_resolve_predicate_var(p, context)`;
  - else if `p` is `rdf:type` and `o` is not a variable, the pair `(rdf:type, o)`;
  - else `p`, which includes `rdf:type` with a variable class.
- **RB-5.3** [since v0.1.0] `_graph(scope)`:
  - `Minted(template)` for a variable with a template (RB-2.23);
  - `ANY` (`"*"`) for any other variable;
  - otherwise the scope itself: a constant IRI, or `None` for the default graph.
- **RB-5.4** [since v0.1.0] `_resolve_predicate_var(var, context)`:
  - If the variable has a `spat:oneOf`, the answer is the set of its members.
  - Otherwise, for each context triple `(s, p, o)` with a constant predicate that has `var`
    as subject or object, it runs on `self.reference` (every graph at once) the query
    `SELECT DISTINCT ?target WHERE { S <p> O . }`. In that query `var` becomes `?target`,
    each other variable a fresh `?x0`, `?x1`, … (numbered per triple), and constants are
    written in N3.
  - The union of all answers is the result. If it is empty, the result is `{ANY}`.
- **RB-5.5** [since v0.1.0] [changed vNEXT: a class key meets `rdf:type`, F-1, D3 of Q-27] `_feeds(a, b)` (static) is True when either:
  - (i) a graph that `a` clears (a Construct output) meets (RB-2.25) a graph in
    `b.graph_reads`, whatever is read there; or
  - (ii) some write `(gw, kw)` of `a` and some read `(gr, kr)` of `b` have
    `graphs_meet(gw, gr)` and matching keys. Keys match when they are equal, when either is
    `ANY`, or when one is `rdf:type` (a class read or written through a variable, RB-5.2) and the
    other is `(rdf:type, C)` for any class `C`: `?t a ?c` reads every class, and `?t a ?c` in R
    can write any class. Two different constant classes still do not match.

  Before vNEXT key matching was plain equality, so `rdf:type` did not meet `(rdf:type, C)` and the
  dependency was missed (RB-5.B1). With the edge, the derived order changes (RB-5.7), and a declared
  order that runs the reader first is refused like any other (RB-5.8, the developer's D3, Q-27). A rule
  base with no rule set can also become cyclic and be refused (RB-6.95), when the edge closes a real
  cycle: `?t a ?c . ?c rdfs:subClassOf ?d` → `?t a ?d` beside `?t a ex:Person` → `?t a ex:Agent`. Such
  rules need a `srul:ToFixpoint` set, where the cycle is a cascade (RB-5.8). Accepted by the developer
  "for now", 2026-11-30 (Q-28); running such a rule base with a warning instead stays possible. None of the examples, the
  suite, lab-safety, or the three applications that pin this repository changed (checked 2026-11-30).
- **RB-5.6** [since v0.1.0] `dependency_edges()` is every ordered pair `(a, b)` of distinct
  rules in `self.rules` with `_feeds(a, b)`. It iterates `a` in rule order, then `b`. A rule
  that feeds itself makes no edge. Archiving rules take no part.
- **RB-5.7** [since v0.1.0] `derived_order(base=None)` (no rule set; also called by
  `sparqlrules check` with the rules sorted by IRI) is a layered topological sort, starting
  from `base`, or `self.rules` if no `base` is given. Each round:
  - it takes every pending rule that no other pending rule feeds;
  - it appends them in the order they have in `base`.

  If no rule is ready, RB-6.95 is raised, listing the labels of *every* pending rule (those
  in the cycle and those downstream of it) in base order. With no rule set,
  `self.rules = derived_order()`, starting from the rules sorted by IRI.
- **RB-5.8** [since v0.1.0] [changed vNEXT: a `srul:ToFixpoint` set accepts a cascade, F-16, D4 of Q-27]
  Declared order check (`_check_set`, a rule set without forEach). For each dependency edge `(a, b)`,
  if `positions[a] >= positions[b]` then RB-6.91 is raised for the first such edge, in
  `dependency_edges()` order, unless the edge is a **cascade** in a `srul:ToFixpoint` set:
  - the set's strategy is `srul:ToFixpoint`; and
  - `b` reads `a`'s output only through its match patterns: no key `a` *adds* (the keys of its construct
    patterns) meets a key of `b`'s negative conditions, and no key `a` *deletes* (a rewrite's deleted
    groups, RB-4.1) meets any key `b` reads, graphs and keys meeting as in RB-5.5; and
  - no rule fed by `b`, directly or through others (every rule reachable from `b` by dependency edges,
    `b` included), feeds another rule through a *closed* read: what it adds meeting a key of the other's
    negative conditions, or what it deletes meeting any key the other reads. Otherwise RB-6.137 is
    raised for the first such pair, in `dependency_edges()` order.

  The check runs in two rounds: first every edge, in `dependency_edges()` order, for RB-6.91; then each
  accepted cascade, in that same order, for RB-6.137. So an RB-6.91 refusal anywhere in the set comes
  before any RB-6.137.

  Why: the set repeats its whole ordered pass until a pass changes nothing (RUN-1.10), so a rule that
  runs before the rule feeding it sees that rule's additions on the next pass, and the fixpoint is the one
  the other order would reach. That is what the `srul:strategy` scope note promises ("a later rule feeds
  an earlier one"). It does not hold for what a negative condition reads, or for what a rewrite deletes:
  the earlier rule's first conclusion, drawn before the later rule ran, would stay. Those edges are
  refused as before. Nor does it hold one step further: every rule downstream of `b` keeps adding over
  the passes, so a rule reading its output in a negative condition, or a rewrite deleting what another
  read, can draw a first conclusion too early. Found by the review of 2026-11-30 (Q-27): the order B, C,
  A, with A feeding B and C reading B's output in a negative condition, gave C a conclusion the
  dependency order does not. (SPARQL-RL draws the same line: a cycle may pass through open dependencies only,
  SRL §4.3.) A ToFixpoint set already refuses archiving, Construct and aggregating rules (RB-6.92 to 6.94), and a
  set that does not converge raises RUN-1-E2 at run time. The `srl` target's own order check (SRL-1.10)
  is unchanged, so it still refuses such a set.
- **RB-5.9** [since v0.1.0] A forEach set skips the order check entirely. A later member
  reading an earlier member's output is accepted, and so is the reverse.
- **RB-5.10** [since v0.1.0] `could_name(scope, graphs)` is True if `graphs_meet(_graph(scope),
  g)` holds for some `g` in `graphs`. `guarded` (RB-4.6) uses it.

## Specifications

Graph meeting (RB-2.25), with scope kinds as rows and columns:

| | `None` | constant `c2` | `ANY` | `Minted t2` |
|---|---|---|---|---|
| `None` | True | False | False | False |
| constant `c1` | False | `c1 == c2` | True | `t2.could_be(c1)` |
| `ANY` | False | True | True | True |
| `Minted t1` | False | `t1.could_be(c2)` | True | `t1.overlaps(t2)` (or equal) |

## Errors and warnings

All are `RuleError`. Exact texts: RB-6.91 (declared order) and RB-6.95 (cycle).

## Usage

```trig
# :W writes ex:status in ex:work; :R reads ex:status in ex:work: :W -> :R.
:W_R a spat:SparqlPattern ; srul:inGraph ex:work .   :W_R { v:t ex:status ex:Open . }
:R_L a spat:SparqlPattern ; srul:inGraph ex:work .   :R_L { v:t ex:status ex:Open . }
# Read through a graph variable (GRAPH ?g) it still depends; read in ex:other, or in the
# default graph, it does not.
```

## Implementation map

| Requirement | File:line | Symbol |
|---|---|---|
| RB-5.1 | rulebase.py:295, 1045–1054 | `_dependencies` |
| RB-5.2 | rulebase.py:1008–1017 | `_keys` |
| RB-5.3 | rulebase.py:1019–1026 | `_graph` |
| RB-5.4 | rulebase.py:987–1006 | `_resolve_predicate_var` |
| RB-5.5 | rulebase.py:1056–1066 | `_feeds` |
| RB-5.6 | rulebase.py:1068–1069 | `dependency_edges` |
| RB-5.7 | rulebase.py:300–301, 1071–1085; check.py:200 | `derived_order` |
| RB-5.8, 5.9 | rulebase.py:960–969 | `_check_set` |
| RB-5.10 | rulebase.py:1028–1031 | `could_name` |

## Testing

| ID | Verified by |
|---|---|
| RB-5.1 | `tests/test_compile.py::test_a_rewrite_deletes_only_in_its_graph`; conformance `order/derived-deletion` |
| RB-5.2 | conformance `order/derived`; the `(rdf:type, C)` key: none directly |
| RB-5.3 | `tests/test_compile.py::test_dependencies_follow_the_graphs` (8 cases), `test_a_minted_graph_feeds_only_graphs_its_template_could_mint` (5 cases); conformance `mint/graph` |
| RB-5.4 | conformance `oneOf/predicate-order` (oneOf branch); `tests/test_reference_and_vocab.py::test_dependency_check_reads_every_reference_graph` (only that the reference sees every graph); the reference-query branch: none |
| RB-5.5 | `test_dependencies_follow_the_graphs`; conformance `construct/reader-after` (the clears branch) |
| RB-5.6 | the same tests |
| RB-5.7 | conformance `order/derived`, `order/derived-deletion`, `construct/reader-after`, `oneOf/predicate-order`; `tests/test_examples.py::test_lab_safety`; RB-6.95: none |
| RB-5.8 | conformance `order/sequence`, `order/sequence-graphs`, `order/sequence-refused`, `order/sequence-graphs-refused`, `mint/graph` |
| RB-5.9 | conformance `forEach/order` (indirectly) |
| RB-5.10 | `tests/test_compile.py::test_the_runner_guards_a_construct_output_only_where_a_graph_could_reach_it` |

## Suspected bugs

- **RB-5.B4** (medium) [found vNEXT] A rewrite's writes, for ordering, are all of its construct
  pattern plus L∖I (`_dependencies`, `written = [(r.construct.scope, r.construct.triples)]`), so
  the triples it repeats in R to keep them in I count as written although a rewrite never writes
  them. Scenario (measured 2026-11-05): `:Current` asserts `?d ex:current ?c` unless
  `?e a ex:Withdrawal ; ex:withdraws ?d` (a negative condition); `:Supersede` rewrites
  `?d ex:current ?c` to `?d ex:former ?c`, repeating `?e a ex:Withdrawal ; ex:withdraws ?d` in L
  and R so they stay. `:Current` feeds `:Supersede` (it writes `ex:current`), and `:Supersede` is
  taken to write `ex:withdraws`, which `:Current` reads, so the two are refused together as
  "cyclic rule dependencies". They are not: the only things `:Supersede` writes are `ex:current`
  (deleted) and `ex:former` (added). The fix would be `rewrite_templates(r)[1]` (R∖I) in place of
  R. Ranked F-31.

- **RB-5.B1** (high; **fixed in vNEXT**, RB-5.5, F-1) A class read through a variable never meets a class written as a
  constant, and vice versa, so the dependency is missed (rulebase.py:1013–1016,
  1064–1066). Writing `?t a ex:Flagged` gives the key `(rdf:type, ex:Flagged)`. Reading
  `?t a ?c` gives the key `rdf:type`. `same_key` compares them by equality and finds no
  match. Scenario: `:A_Read` (L `{ ?t a ?c }`, R `{ ?t ex:hadClass ?c }`) and `:B_Write`
  (R `{ ?t a ex:Flagged }`). There is no edge, so the derived order (IRI order) runs `A_Read`
  first and it never sees `ex:Flagged`. A declared order with `A_Read` first is also
  accepted. Verified by a probe (`dependency_edges() == []`). The result is silently wrong.
- **RB-5.B2** (medium; **fixed in vNEXT**, RB-5.8, F-16) The cascade the `srul:strategy` scopeNote promises cannot be written
  (rulebase.py:965–969). The note says a set's strategy "governs how many times the whole
  ordered pass is made, which is what a cascade needs when a later rule feeds an earlier
  one". `_check_set` refuses any later-feeds-earlier edge, even in a `srul:ToFixpoint` set.
  Scenario: set ToFixpoint with maxIterations 5, A (seq 1) `x→y`, B (seq 2) `y→x` → `runs A
  (sequence 1) no later than B (sequence 2), whose output it reads`. Verified by a probe.
- **RB-5.B3** (medium-low) A predicate variable is resolved from the reference data alone
  (rulebase.py:1004–1006). A non-empty partial answer is taken as complete. Scenario: a
  context triple `?imp tf:base ?p`, where the reference holds `tf:base ex:a`, but the run's
  own data (or another rule) also gives `tf:base ex:b`. The rule's reads and writes then omit
  `ex:b`, so a rule writing `ex:b` is not ordered before it. Found by reading the code; not
  probed.
