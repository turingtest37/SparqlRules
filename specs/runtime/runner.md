# RUN-1 Runner: run order, passes, items and the report

## Purpose

`sparqlrules.Runner` executes a checked `RuleBase` against a store (a backend, see BE-1). It
walks `RuleBase.steps` in order, repeats rules and rule sets as their `srul:strategy` says, runs
a `srul:forEach` set once per item, and returns a report of what each step changed. This file
covers the run loop; how one rule is applied is RUN-2, Construct graphs and archiving steps are
RUN-3. It also covers the convenience functions `run_graph` / `run_dataset` and the worked job
`examples/lab-safety/run.py`.

This is a retrofit: it describes the behaviour at commit `2559223` (branch
`feature/agent-dev-rules`), oddities included.

## Requirements

### Construction and loading

- **RUN-1.1** [since v0.1.0] [changed vNEXT: a fourth parameter, `history=None`; with a `History` the constructor also checks the rule base against it, RUN-4.2, RUN-4.15] `Runner(rb, backend="oxigraph", store=None)`. When `backend` is a
  `str` it is passed to `make_backend(backend, store=store, uses_graphs=rb.uses_graphs)` (BE-1.6);
  any other object is used as the backend as-is and `store` is ignored. The constructor runs no
  query and touches no store.
- **RUN-1.2** [since v0.1.0] `Runner.load(data)` forwards `data` unchanged to
  `backend.load(data)`: an rdflib `Graph` (into the default graph), an rdflib `Dataset` (quads,
  its default graph into the default graph), or TriG text. Loading adds to what the store
  holds; nothing is emptied. The runner never loads `rb.reference` by itself; callers (and
  `run_graph` / `run_dataset`) load it explicitly.

### `run()` signature, state and return value

- **RUN-1.3** [since v0.1.0] `Runner.run(items=None, for_each=True, log=None, count=False,
  now=None) -> list`. Each call resets the per-run state: the compiled-text cache and per-rule
  variable cache (RUN-2.9), `self.report = []`, `self.log = log`, the set of Construct graphs
  already cleared (RUN-3.1), and recomputes the planner fan-outs when the backend sets
  `wants_fanout` (only rdflib; `backend.fanouts()`), else `None`.
- **RUN-1.4** [since v0.1.0] The run's time: `now` if given, else `datetime.now(timezone.utc)`
  at the start of `run()`. A naive `datetime` (no `tzinfo`) is refused with a `RuleError` before
  anything runs (RUN-1-E1), whether or not the rule base has archiving rules. The stored value
  `self.now` is converted to UTC with microseconds set to 0. One run uses one time for every
  archiving step.
- **RUN-1.5** [since v0.1.0] `run()` returns `self.report`: a list of tuples
  `(label, changed, seconds)`, one per step executed, appended in execution order. A step run
  once per item and/or once per set pass appears once per (pass, item). `label` is the rule's
  `skos:prefLabel` or, without one, its IRI as a string. `changed` is an `int`, or `None` where
  the rule ran as an update in the store and its count was not needed (RUN-2.2). `seconds` is a
  `float` from `time.time()` differences (wall clock).
- **RUN-1.6** [since v0.1.0] `changed` for a pattern rule is the sum over its applications of
  what each application returned (RUN-2.6); for an archiving step it is the copied triple count
  plus 2 (RUN-3.6). For a Construct rule it counts only the triples re-inserted, never the
  triples its clear removed (RUN-3.2).
- **RUN-1.7** [since v0.1.0] With `log` (a callable taking one `str`), after each step the runner
  calls `log(f"  {i:2d}. {label:<66} +{n:<7} {secs:6.2f}s")`, where `i` is the 1-based position
  of the step in `rb.steps`, `n` the integer count (always an integer: a log forces counting,
  RUN-2.2). A log also makes the report's `changed` exact for every rule.
- **RUN-1.8** [since v0.1.0] `count=True` forces every rule's count to be exact (RUN-2.2), at the
  cost of a count query before and after each in-store assert.

### Run order and passes

- **RUN-1.9** [since v0.1.0] A pass executes `rb.steps` in list order. `rb.steps` is fixed by the
  rule base: with a `srul:RuleSet`, the members in `gist:sequence` order (archiving rules among
  them); without one, every archiving rule first (in IRI order), then the pattern rules in the
  derived dependency order. The runner never reorders steps.
- **RUN-1.10** [since v0.1.0] Set strategy. The rule set's strategy is `rb.set_strategy`
  (`srul:Once` when there is no rule set) and its limit `rb.set_max_iterations`. Under
  `srul:Once` the runner makes exactly one pass. Under `srul:ToFixpoint` it makes up to `limit`
  passes and stops after the first pass whose total change is 0; if pass number `limit` still
  changed something, it raises RUN-1-E2. The total change of a pass is the sum of the integer
  counts of its steps (a `None` count adds 1 for an in-store application, RUN-2.6; this cannot
  occur under a ToFixpoint set because counting is then forced).
- **RUN-1.11** [since v0.1.0] Rule strategy. Within a pass, a rule with `srul:Once` is applied
  once. A rule with `srul:ToFixpoint` is applied up to `r.max_iterations` times and stops after
  the first application that returns 0 (or `None`/falsy); if application number
  `r.max_iterations` still returned a non-zero count, RUN-1-E3 is raised. Consequently a rule
  whose closure needs exactly N changing applications needs `srul:maxIterations` ≥ N + 1 —
  N changing applications with limit N is an error even though the N+1st would change nothing
  (measured: a two-step chain with `maxIterations 2` is refused on oxigraph and rdflib).
- **RUN-1.12** [since v0.1.0] There is no transaction around a run. Every application is written
  to the store as it happens (or queued and flushed, for a batching backend). When a run raises
  (RUN-1-E2, RUN-1-E3, a `RuleError` from RUN-2/RUN-3, a store error), what earlier steps and
  applications wrote stays in the store; the report built so far is not returned.
- **RUN-1.13** [since v0.1.0] `run()` calls `backend.flush()` in a `finally` block after the
  passes, so a batching backend (fuseki) sends its held-back updates both on success and when
  the run raises. (A naive `now` is refused before the `try`, so nothing is flushed then; nothing
  is pending either.)

### `srul:forEach` sets

- **RUN-1.14** [since v0.1.0] The runner iterates items when the rule base has a `srul:forEach`
  pattern (`rb.for_each is not None`) and `for_each=True`. In each pass it takes the items —
  the caller's `items` if given, otherwise `Runner.items()` evaluated at the start of that pass —
  and runs one complete pass over `rb.steps` per item, in item order; the pass's total is the sum
  over items. Each item sees what earlier items wrote.
- **RUN-1.15** [since v0.1.0] `Runner.items()` runs `rb.item_query()` (a
  `SELECT DISTINCT <item vars> WHERE { <oneOf VALUES> <forEach pattern> <datatype FILTERs> }`)
  through `backend.select(query, rb.item_vars, {})` and returns `rb.sort_items(rows)`: rows of
  `{"?var": term}` sorted by the `srul:orderBy` keys compared as `term.toPython()` values,
  refused when a key mixes Python kinds other than int/Decimal/float (RUN-1-E4) or two rows tie
  on every key (RUN-1-E5).
- **RUN-1.16** [since v0.1.0] Caller items: `items` is an iterable of dicts. Each is normalised
  once, before the first pass, by `rb.normalize_item`: keys may be written with or without the
  leading `?`; a value that is not an rdflib `URIRef`/`Literal`/`BNode` becomes
  `URIRef(str(value))`; every item variable must be bound (RUN-1-E6) and every item variable with
  a `spat:requiresDatatype` must carry an accepted datatype (RUN-1-E7). An empty dict (or
  `None` element) normalises to `{}` without those checks. Caller items are used **in the order
  given**: they are not sorted by `srul:orderBy`, not checked for ties or duplicates, and not
  checked against the `srul:forEach` pattern (measured: reversing the three items of
  `forEach/order` gives t1, t2, t3 a `balanceBefore` of 5, -2, 0 instead of 0, 5, 12; passing t1
  twice runs it twice).
  The same list is reused in every pass of a ToFixpoint set.
- **RUN-1.17** [since v0.1.0] `for_each=False` on a `srul:forEach` rule base runs one plain pass
  (`plain=True`, RUN-2.4): each member rule runs once, with no item bound and no item variable
  assumed bound. The `srul:forEach` pattern itself — and the `spat:oneOf` and
  `spat:requiresDatatype` restrictions on its variables — is **not** part of the members'
  queries, so the members match whatever their own patterns match (measured: on
  `oneOf/forEach-items`, `for_each=False` processes the credit t2 that the items exclude). Caller
  `items` are ignored when `for_each=False` or when the rule base has no `srul:forEach`.

### Convenience functions

- **RUN-1.18** [since v0.1.0] [changed vNEXT: both functions take `history=None` and pass it to the `Runner`, RUN-4.2] `run_graph(rb, data, backend="oxigraph", for_each=True,
  items=None, now=None) -> Graph`: a new `Runner(rb, backend)`, `load(rb.reference)`,
  `load(data)`, `run(items=items, for_each=for_each, now=now)`, then
  `runner.backend.default_graph()`. `run_dataset(...)` is the same but returns
  `runner.backend.dataset()`. Neither takes `log`, `count` or `store`. On rdflib the returned
  graph/dataset is the live store object, not a copy (BE-2.14).
- **RUN-1.19** [since v0.1.0] `sparqlrules/__init__.py` exports `Runner`, `run_graph`,
  `run_dataset`; `run.__all__` is `["Runner", "run_graph", "run_dataset", "URIRef"]`.

### The worked job: `examples/lab-safety/run.py`

- **RUN-1.20** [since v0.1.0] `python examples/lab-safety/run.py [--backend oxigraph|rdflib]`
  (default `oxigraph`; `fuseki` is not a choice). It reads `data.trig` beside the script and the
  rule files `01-flag-elevated-alt.trig`, `02-open-safety-review.trig`, `lab-safety.trig`; it
  uses in-memory stores only. In order it:
  1. prints, for each rule in `rb.rules`, `\n---- {label} compiles to ----\n` and
     `rb.compile(r)` (generic dialect);
  2. runs a rule base of `02-open-safety-review.trig` alone on a fresh store with the data and
     prints the report under the title `Out of order: OpenSafetyReview alone, before anything is
     flagged`;
  3. on a second fresh store, counts the triples of graph
     `urn:sparqlrules:example:labsafety` (the extract), runs the full set and prints the report
     under `Night 1: the NightlyLabSafety set`;
  4. lists, from graph `urn:sparqlrules:example:labsafety:derived`, the subjects typed
     `<http://example.org/labsafety/ns/ElevatedLiverEnzyme>` (sorted) and each
     `SafetyReview` with its `reviews` subject and `triggeredBy` result (sorted), with the
     prefixes `http://example.org/labsafety/data/` and `.../ns/` stripped;
  5. runs the same runner again and prints `Night 2: the same set, run again`;
  6. prints `The extract was never written to: {n} triples before, {m} after.`
- **RUN-1.21** [since v0.1.0] A report is printed as the title on its own line, then one line
  `f"  {label:18} Assert  +{n} triples"` per entry whose count is truthy (the word `Assert` is
  hard-coded whatever the rule's mode; a `None` count is treated as "did not fire"), or
  `  (no firings -- nothing new to derive)` when none. The current output is: alone → no
  firings; night 1 → `Flag elevated ALT +3`, `Open safety review +9`; night 2 → no firings;
  extract 44 triples before and after (measured on oxigraph).

## Specifications

### Report tuple

| Field | Type | Value |
|---|---|---|
| 0 | `str` | `skos:prefLabel` of the rule / archiving rule, else its IRI |
| 1 | `int` or `None` | triples changed (RUN-1.6); `None` only for an uncounted in-store application |
| 2 | `float` | seconds, wall clock, from just before the step's Construct clears to after its last application |

### Loop structure (pseudo-code of `run` / `_pass`)

```
rounds = 1 if set_strategy == Once else set_max_iterations
for _ in range(rounds):
    if for_each set and for_each=True:
        changed = sum(_pass(item) for item in (given or items()))
    else:
        changed = _pass(None, plain = rb.for_each is not None)
    if set_strategy == Once or not changed: return report
raise RuleError("<set label>: still deriving after <limit> passes")
finally: backend.flush()

_pass(item):
  for i, step in enumerate(rb.steps, 1):
    Archive  -> n = _archive(step)                               (RUN-3)
    Rule     -> clear its not-yet-cleared Construct graphs       (RUN-3)
                apply once (Once) or until 0 (ToFixpoint, ≤ max_iterations, else error)
    append (label, n or None, secs); log if a log was given
```

## Errors and warnings

All are raised as exceptions; nothing is logged as a warning.

| ID | Type | Exact message | When |
|---|---|---|---|
| RUN-1-E1 | `RuleError` | `the run's time must say its time zone (a naive datetime is ambiguous)` | `now` without `tzinfo` |
| RUN-1-E2 | `RuleError` | `{rb.label}: still deriving after {limit} passes` | ToFixpoint set changed on its last allowed pass |
| RUN-1-E3 | `RuleError` | `{r.label}: still deriving after {r.max_iterations} applications` | ToFixpoint rule changed on its last allowed application |
| RUN-1-E4 | `RuleError` | `srul:orderBy key {k} mixes {kinds}` (kinds: sorted Python type names joined by `, `) | matched items mix kinds on a key |
| RUN-1-E5 | `RuleError` | `two items tie on srul:orderBy {k1, k2…} = {key tuple}` | two matched items share every key |
| RUN-1-E6 | `RuleError` | `the item does not bind {missing}` (`missing` a Python list repr, e.g. `['?seq']`) | caller item lacks an item variable |
| RUN-1-E7 | `RuleError` | `the item binds {v} to {term.n3()}, but {v} requires {datatype}` | caller item value of the wrong datatype |
| — | `RuleError` / `StoreError` / other | from RUN-2, RUN-3, BE-* | propagated unchanged |

`rb.label` is the rule set's `skos:prefLabel` (or IRI); `"rules"` when there is no rule set.

## Usage

```python
from datetime import datetime, timezone
from sparqlrules import RuleBase, Runner

rb = RuleBase(["rules.trig"], ["reference.ttl"])
run = Runner(rb, "rdflib")                 # or "oxigraph" (default), "fuseki:<url>"
run.load(rb.reference)
run.load(open("data.trig").read())
report = run.run(now=datetime(2026, 10, 24, 22, 15, 30, tzinfo=timezone.utc),
                 log=print)                # count every rule, print a line per step
for label, n, secs in report:
    ...
# a forEach set over items the caller chooses (run in the order given):
run.run(items=[{"g": "https://example.org/job/1"}])
```

## Implementation map

| Requirement | File | Symbol | Lines |
|---|---|---|---|
| RUN-1.1 | `src/sparqlrules/run.py` | `Runner.__init__` | 42–47 |
| RUN-1.2 | `src/sparqlrules/run.py` | `Runner.load` | 49–51 |
| RUN-1.3–1.8, 1.10, 1.12–1.14, 1.17 | `src/sparqlrules/run.py` | `Runner.run` | 53–88 |
| RUN-1.4, E1 | `src/sparqlrules/rulebase.py` | `archive_stamp` | 204–208 |
| RUN-1.5–1.7, 1.9, 1.11 | `src/sparqlrules/run.py` | `Runner._pass` | 95–125 |
| RUN-1.9 | `src/sparqlrules/rulebase.py` | `RuleBase._order_steps`, `RuleBase.__init__` | 306–322, 253–304 |
| RUN-1.10 | `src/sparqlrules/rulebase.py` | `RuleBase._check_set`, `_strategy` | 960–985, 381–391 |
| RUN-1.15, E4, E5 | `src/sparqlrules/run.py`; `rulebase.py` | `Runner.items`; `RuleBase.item_query`, `sort_items` | 90–93; 1089–1108 |
| RUN-1.16, E6, E7 | `src/sparqlrules/rulebase.py` | `RuleBase.normalize_item` | 1116–1132 |
| RUN-1.17 | `src/sparqlrules/emit.py` | `Emitter._plan` (no forEach pattern is ever emitted into a member) | 167–241 |
| RUN-1.18, 1.19 | `src/sparqlrules/run.py`; `__init__.py` | `run_graph`, `run_dataset`, `__all__` | 250–269 |
| RUN-1.20, 1.21 | `examples/lab-safety/run.py` | `main`, `report_firings`, `triples_in`, `short` | 1–80 |

## Testing

| ID | Verified by |
|---|---|
| RUN-1.1, 1.2 | indirectly by every runner test (`tests/test_compile.py::test_rewrite_runs_in_its_graph`, `tests/test_examples.py::test_lab_safety`, conformance) |
| RUN-1.3, 1.5, 1.6 | `tests/test_examples.py::test_lab_safety` (counts `[3, 9]`, then `[0, 0]`), `::test_lab_safety_review_alone_finds_nothing`, `tests/test_compile.py::test_rewrite_runs_in_its_graph` (`report[0][1] == 2`) |
| RUN-1.4 | conformance `archive/*` (fixed `run_time`); naive-datetime refusal: **no test** |
| RUN-1.7 (log format) | **no test** |
| RUN-1.8 | `tests/test_compile.py::test_assert_in_store_counts_only_new_triples` |
| RUN-1.9 | conformance `order/*`, `archive/before-refresh`, `archive/after-refresh` |
| RUN-1.10 | set-level `srul:ToFixpoint` run: **no test** (only refusals: `archive/refuse-fixpoint-set`, `construct/refuse-fixpoint-set`, `refuse/fixpoint-set-aggregation`); RUN-1-E2: **no test** |
| RUN-1.11, E3 | conformance `ToFixpoint/converges`, `ToFixpoint/limit` |
| RUN-1.12, 1.13 | **no test** (fuseki flush on success only via `tests/test_fuseki.py`, skipped without `$SPARQLRULES_FUSEKI_TEST`) |
| RUN-1.14, 1.15 | conformance `forEach/order`, `forEach/graphs`, `oneOf/forEach-items`, `requiresDatatype/forEach-items`; E5: `forEach/tie`; E4: **no test** |
| RUN-1.16, E6, E7 | **no test** |
| RUN-1.17 | **no test** |
| RUN-1.18, 1.19 | **no test** (`run_graph`/`run_dataset` are not called by any test) |
| RUN-1.20, 1.21 | `tests/test_examples.py::test_lab_safety` checks the same counts and derived graph, but the script itself is not run by any test |

No requirement here is compared against an independent reference other than the hand-written
`expected.trig` files of the conformance cases.

## Suspected bugs

1. **RUN-1.17 — `for_each=False` drops the item restriction** (`src/sparqlrules/run.py:83`,
   with `emit.py` `_plan`). The docstring says the set then runs "every rule fired for every item
   at once", but no member query contains the `srul:forEach` pattern, so the members run over
   everything their own patterns match. Scenario (measured, oxigraph and rdflib):
   `validation/conformance/oneOf/forEach-items` with `run(for_each=False)` marks t1, t2 and t3
   `ex:processed ex:Yes`, though t2 is a credit and not an item (`run()` marks only t1 and t3).
   Severity: medium.
2. **RUN-1.16 — caller items run unsorted and unchecked** (`run.py:76`, `run.py:80`). Items given
   through `items=` skip `sort_items`, the tie check, duplicate removal and the `srul:forEach`
   pattern, so the result depends on the caller's order. Scenario (measured): `forEach/order`
   with items `[t3, t2, t1]` writes `balanceBefore` 0, -2, 5 for t3, t2, t1 instead of 12, 5, 0
   for t3, t2, t1 (the final balance is 10 either way); the same item given twice is applied
   twice. Severity: medium.
3. **RUN-1.16 — an empty item dict bypasses validation** (`rulebase.py:1119–1120`, used at
   `run.py:76`). `normalize_item({})` returns `{}` without the "does not bind" check; the pass
   then runs with no binding but with the item variables assumed bound, i.e. unrestricted over
   the whole graph. Scenario: `run(items=[{}])` on a forEach set whose member writes per ?g runs
   it for every graph instead of refusing. Severity: low.
4. **RUN-1.11 — a closure that converges exactly at the limit is refused**
   (`run.py:113–119`). The last allowed application is never followed by a confirming one, so a
   rule needing N changing applications must declare `maxIterations` N+1. Scenario (measured): a
   chain `a→b→c` marking predecessors with `maxIterations 2` raises "still deriving after 2
   applications" although application 3 would add nothing. Same for sets (`run.py:78–86`).
   Severity: low (could be intended as "hard limit").
5. **RUN-1.13 — a flush failure masks the original error** (`run.py:87–88`). If a run raises a
   `RuleError` and the `finally: backend.flush()` then raises a `FusekiError`, the caller sees
   only the store error (the `RuleError` survives only as `__context__`). Scenario: on fuseki a
   ToFixpoint limit error while a batch holding a malformed update is pending. Severity: low.
6. **RUN-1.21 — the example prints "Assert" for every rule and hides uncounted rules**
   (`examples/lab-safety/run.py:31–35`). Harmless for the two assert rules shipped, but a rewrite
   would be labelled Assert, and a `None` count (an in-store rule) is shown as "no firings".
   Severity: low.
