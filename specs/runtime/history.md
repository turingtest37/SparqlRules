# RUN-4 History: a record of every change a run makes

## Purpose

An opt-in record of what each rule application changed, written into the store beside the data:
the exact quads it added, the exact quads it removed, which rule did it, when, and its place in
a total order. With it a store holds its own transaction time, so an application can rebuild any
graph as it stood after any recorded change (replaying the record backwards from the live graph,
or forwards from nothing), ask when one triple was asserted or retracted and by which rule,
**revert** any recorded change by recording its reversal, and **roll back** the latest changes
exactly. Without it (the default) nothing here applies and the runner
behaves as RUN-1 to RUN-3 say, byte for byte.

Requested by the developer on 2026-11-05 (Q-3); revert and the name rollback on 2026-11-05 (Q-5,
Q-6, backlog B-4). The vocabulary terms the record uses are VOC-6.

Revert and rollback differ in what they do to the history, and that is the point of having both.
A history is a store's transaction time, and transaction time is append-only: a **revert** adds a
record (a `srul:Reversion`) whose change is the inverse of an earlier record's, so the history
still says what was believed before it, that it was taken back, and when. It also tells apart two
removals an erasing operation cannot: a fact a rule removed because the world changed, and a fact
reverted because it was never true. A **rollback** erases the latest records and their changes, as
if they had never happened: for a mistake nobody has read yet, and for tests.

## Requirements

### Turning it on

- **RUN-4.1** [since vNEXT] `History(base, clock=None, actor=None)` (`sparqlrules.History`,
  defined in `src/sparqlrules/history.py`). `base` is the IRI every history graph and record is
  named under: a `str` matching the absolute-IRI form (`[A-Za-z][A-Za-z0-9+.-]*:` then no space,
  `<>"{}|^`\`) and ending in `:`, `/` or `#`; anything else is refused (RUN-4-E1). `clock` is a
  callable returning an aware `datetime` (default: `datetime.now(timezone.utc)`); `actor` an IRI
  (`str` or `URIRef`) recorded as the participant of every record, or `None`.
- **RUN-4.2** [since vNEXT] `Runner(rb, backend="oxigraph", store=None, history=None)`. With
  `history=None` the runner is exactly RUN-1 … RUN-3. With a `History`, the constructor checks
  the rule base against the history's graphs (RUN-4.15) and every run records (RUN-4.4 onward).
  `run_graph` and `run_dataset` take the same keyword and pass it on (RUN-1.18).
  A history is kept in named graphs, so a backend made from a name is made with named graphs
  (`make_backend(..., uses_graphs=True)`), whatever the rules use; a backend that cannot hold
  named graphs (the rdflib backend given a plain `Graph`) is refused (RUN-4-E6).
- **RUN-4.3** [since vNEXT] There is no `sparqlrules.toml` setting: no CLI command runs rules
  against a store an application keeps, so the history is a choice made in code.

### What is recorded

- **RUN-4.4** [since vNEXT] An *application* is one call of the runner's apply step for one
  pattern rule (RUN-2), or one archiving step (RUN-3.6). Each application that changes the store
  writes exactly one record; an application that changes nothing writes none. So the last,
  unproductive application of a `srul:ToFixpoint` rule leaves no record, a re-run that derives
  nothing new leaves none, and each round of a fixpoint, each pass of a `srul:ToFixpoint` set and
  each `srul:forEach` item is a record of its own.
- **RUN-4.5** [since vNEXT] What an application changed is its *net* change, computed before it is
  written (`backend.delta`, BE-1.16): `removed` = the quads it deletes that the store holds and
  does not also insert; `inserted` = the quads it inserts that the store does not hold, or holds
  and also deletes, minus those it also deletes. The two sets are disjoint. A rewrite's interface
  I is in neither, because a quad both deleted and inserted stays. The store's resulting state is
  the one RUN-2.7 gives.
- **RUN-4.6** [since vNEXT] The record and the change are written by one `backend.write` call
  (BE-1.17): the data's removals and insertions, and the record's quads, together. On a batching
  backend (fuseki) they are queued as one update operation and sent in one request.
- **RUN-4.7** [since vNEXT] `Runner.load` is not recorded. Data loaded directly has no
  transaction time; an application that wants its arrivals recorded loads them into a staging
  graph and copies them in with a rule.

### The record

- **RUN-4.8** [since vNEXT] Names, with `n` the record's sequence number written in decimal and
  `k` the target's position (from 1) among the graphs the record touched, sorted with the default
  graph first and named graphs by IRI:

  | Thing | IRI |
  |---|---|
  | the log graph | `{base}log` |
  | record `n` | `{base}{n}` |
  | what record `n` added to its `k`-th graph | `{base}{n}/added/{k}` |
  | what record `n` removed from its `k`-th graph | `{base}{n}/removed/{k}` |

  An added (removed) graph exists only when the record added (removed) something in that target.
- **RUN-4.9** [since vNEXT] In the log graph, record `n` is:

  ```trig
  <{base}log> {
    <{base}{n}> a srul:RuleApplication ;
        gist:sequence n ;                               # xsd:integer
        srul:appliedRule <the srul:Rule or srul:ArchivingRule> ;
        gist:isBasedOn <the srul:RuleSet> ;            # only when the rule base has one
        gist:actualStartDateTime "…"^^xsd:dateTime ;    # clock() before the application's query
        gist:actualEndDateTime "…"^^xsd:dateTime ;      # clock() once the change is known
        gist:hasParticipant <actor> ;                   # only when History(actor=) is given
        srul:addedGraph <{base}{n}/added/{k}> ;        # one per target it added to
        srul:removedGraph <{base}{n}/removed/{k}> .    # one per target it removed from
    <{base}{n}/added/{k}> srul:targetGraph <target> .  # srul:_Graph_default for the default graph
    <{base}{n}/removed/{k}> srul:targetGraph <target> .
  }
  <{base}{n}/added/{k}>   { the triples added to that target }
  <{base}{n}/removed/{k}> { the triples removed from it }
  ```

  Times are UTC, truncated to the millisecond, and written as rdflib writes an `xsd:dateTime`:
  `YYYY-MM-DDTHH:MM:SS+00:00`, with a six-digit fraction (`.250000`) only when the milliseconds
  are not 0. Not the canonical `Z` form: rdflib rewrites every `xsd:dateTime` it builds or reads
  into this form, so a term written as `Z` would not equal itself read back -- measured
  2026-11-05, rdflib 7.6.0, the rdflib backend's dataset then differs from the parsed reference,
  and on Fuseki 5.6.0 (mem) a `DELETE DATA` of the re-read term leaves the stored one in place.
- **RUN-4.10** [since vNEXT] Sequence numbers. At the start of each `run()`, the history reads
  `MAX(gist:sequence)` over the records in the log graph -- `srul:RuleApplication`s and
  `srul:Reversion`s (RUN-4.19) -- (0 when there are none)
  and numbers the run's records from the next integer, in the order they are written. So numbers
  continue across runs and across Runners that share a store, and every record is totally ordered
  by `gist:sequence`. Two runs writing to one store at the same time are not supported (there is
  no transaction around a run, RUN-1.12).

### How recording changes a run

- **RUN-4.11** [since vNEXT] While recording, every rule application takes the SELECT path
  (RUN-2.1 changes: the in-store condition also requires `history is None`), on every backend,
  because a change made inside the store cannot be seen quad by quad. On fuseki, then, a change
  involving a blank node is refused (BE-3-E3), as for any counted rewrite.
- **RUN-4.12** [since vNEXT] While recording, every count is exact (RUN-2.2 changes: `exact` is
  also true when a history is given), so the report never holds `None`.
- **RUN-4.13** [since vNEXT] Construct output graphs (RUN-3.1 changes). While recording, the
  runner does not `CLEAR` a Construct rule's output before its first writer. It reads what the
  graph holds then (its *old output*), and refreshes it as net changes instead: each writer's
  application adds what it derives that the store does not hold, and the graph's *last writer*
  in `rb.steps` (`RuleBase.last_writer(graph)`) also removes the old output that no writer of the
  graph derived in this run. So output a writer derives again is in no record, a quad only a later
  writer derives is never removed and put back, a re-run over unchanged input records nothing, and
  the final state is the one clearing and refilling gives. The report's count for each writer
  stays what RUN-3.2 says: the quads it produced that earlier writers of the graph in this run had
  not (all of them, for the first writer), not the net change. A Construct rule that writes several
  graphs (VOC-1.21) does this for each graph, with the quads it derives in that graph, and makes one
  record of the whole change; its count is the sum over its graphs [changed vNEXT]
  (`test_construct_two_graphs_under_a_history`).
- **RUN-4.14** [since vNEXT] Archiving steps (RUN-3.6 changes). While recording, the copy is not
  an `ADD` in the store: the runner reads the source's quads and writes them into the target, with
  the two `prov:` triples, through one `write`, recorded as the archiving rule's application. The
  refusals RUN-3-E3 and RUN-3-E4 still come first, and the count is still `copied + 2`.

### Refusals

- **RUN-4.15** [since vNEXT] At `Runner` construction, with a history, the rule base is refused
  when a rule could read or write the history's graphs:
  - a pattern (match, negative condition or construct), the rule set's `srul:forEach` pattern
    (which the item query reads), or an archiving rule names a constant
    graph whose IRI starts with `base`, or the archive's target template could (RUN-4-E2);
  - a pattern's graph is a variable with a template (`rulebase.Minted`) whose text before its
    first slot starts with `base`, or is a prefix of it (RUN-4-E2);
  - a pattern's graph is a variable with no template, which ranges over every named graph
    (RUN-4-E3).

  The default graph never holds history.

### Reading, reverting and rolling back

- **RUN-4.16** [since vNEXT] `History.latest(backend) -> int`: the highest sequence number of any
  record (rule application or reversion) in the log graph, 0 when there is none.
- **RUN-4.17** [since vNEXT] `History.records(backend) -> list[Record]`, every record of either
  kind, by sequence number, where `Record` is a frozen dataclass: `sequence: int`, `iri: URIRef`,
  `rule: URIRef | None` (`None` for a reversion), `rule_set: URIRef | None`, `started: datetime`,
  `ended: datetime`, `actor: URIRef | None`, `added: dict`, `removed: dict` (each target graph,
  `None` for the default graph, to a frozenset of `(s, p, o)` triples), and `reverts: int | None`
  (for a reversion, the sequence number of the record it reverts; else `None`).
- **RUN-4.18** [since vNEXT] [changed vNEXT: renamed from `undo` at the developer's choice, Q-6; the
  errors' wording follows] `History.rollback(backend, count=1) -> list[int]`. Rolls back the latest
  `count` records of either kind, newest first, and returns their sequence numbers. For each one it first checks
  that every quad the record added is still in the store and none it removed is (with
  `backend.delta`); otherwise it refuses (RUN-4-E5) before writing anything for that record. Then
  one `write` puts back what the record removed, takes out what it added, and deletes the record:
  its quads in the log graph and the triples of its added and removed graphs. The sequence
  numbers after a rollback continue from the new maximum. Only the latest records can be rolled
  back; an older one is reverted instead (RUN-4.19). A `count` below 1, or larger than the number
  of records, is refused before anything is rolled back (RUN-4-E4). If a record is refused
  (RUN-4-E5), the records rolled back before it stay rolled back, and are sent to the store
  (`backend.flush()`) before the refusal is raised. Rolling back a reversion takes the reversal
  back too, so the record it reverted is in force again and may be reverted again.
- **RUN-4.19** [since vNEXT] `History.revert(backend, sequence) -> int`. Reverts the record numbered
  `sequence`, of either kind, by writing a new record, a `srul:Reversion`, and returns its sequence
  number (the latest plus one). Its change is the recorded one inverted, graph by graph: it removes
  what the reverted record added and adds back what it removed. Refused, before anything is written:
  - when no record has that number (RUN-4-E7);
  - when a reversion that stands already reverts it (RUN-4-E8);
  - when a later record that stands added or removed, in the same graph, any quad the reverted
    record added or removed: that record's change rests on this one, and reverting under it would
    undo part of a change the history still says is in force (RUN-4-E9, naming the earliest such
    record and the first such quad, in sorted order);
  - when the store no longer holds what the record added, or holds what it removed, although no
    later record says so (a change outside any recorded run) (RUN-4-E10).
  A later record *stands* unless a later reversion cancels it, and the two then change nothing in
  net: going from the newest record down, a reversion that is not yet cancelled cancels itself and
  the record it reverts, when that record is also later than the one being reverted. So after
  record 2 changed what record 1 did and record 3 reverted record 2, record 1 can be reverted; a
  reversion of a record older than the one being reverted cancels nothing, and stands.
- **RUN-4.20** [since vNEXT] The reversion's record is written as RUN-4.8 and RUN-4.9 say for a rule
  application, with these differences: it is typed `srul:Reversion`, not `srul:RuleApplication`;
  it has no `srul:appliedRule` and no `gist:isBasedOn`; it has `srul:reverts <the reverted
  record>`; and its start and end are the history's clock when `revert` begins and when the change
  is known (the start is read before the record is looked up or checked). It names the history's
  actor, if any, with `gist:hasParticipant`. The change and the
  record go in one `backend.write`, flushed before `revert` returns.
- **RUN-4.21** [since vNEXT] A reversion is a record like any other for every reader: reconstructing a
  graph as of a record (Specifications) and the collapse of the records handle it unchanged, since
  its added and removed graphs say what it changed. What a reverted record asserted is, after the
  reversion, a fact that was believed and then taken back; a reader that needs to tell that from a
  removal by a rule looks for `srul:reverts`.
- **RUN-4.22** [since vNEXT] Not done: reverting what depended on a reverted record. A history records
  what each change wrote, not what it read, so a rule's later output derived from a reverted fact is
  not found or reverted with it (RUN-4-E9 refuses only where a later record touched the same quads).
  After a revert, running the rules again refreshes every Construct output whole (RUN-4.13); an
  Assert's output whose support was reverted stays until something removes it.

## Specifications

### The record, worked through

A rewrite in a set `:Set`, recorded under `urn:h:` as record 7, deleting `:a :p :b` and adding
`:a :q :b` in the graph `:g`:

```trig
<urn:h:log> {
  <urn:h:7> a srul:RuleApplication ; gist:sequence 7 ;
      srul:appliedRule :Swap ; gist:isBasedOn :Set ;
      gist:actualStartDateTime "2026-11-05T12:00:00+00:00"^^xsd:dateTime ;
      gist:actualEndDateTime   "2026-11-05T12:00:00+00:00"^^xsd:dateTime ;
      srul:addedGraph <urn:h:7/added/1> ; srul:removedGraph <urn:h:7/removed/1> .
  <urn:h:7/added/1>   srul:targetGraph :g .
  <urn:h:7/removed/1> srul:targetGraph :g .
}
<urn:h:7/added/1>   { :a :q :b . }
<urn:h:7/removed/1> { :a :p :b . }
```

### Reconstructing a graph (what the record is for)

The graph `G` as of record `k`: a triple is in it when the latest record numbered at most `k`
whose added or removed graph for `G` holds it, added it. Equivalently, from the live graph: take
out what every later record added to `G` and put back what it removed, newest first. Neither
needs anything beyond the record, provided every change to `G` was made by a recorded run.

## Errors and warnings

| ID | Type | Exact message | When |
|---|---|---|---|
| RUN-4-E1 | `RuleError` | `the history's base must be an absolute IRI ending in ':', '/' or '#': {base!r}` | `History(base)` |
| RUN-4-E2 | `RuleError` | `{label}: reads or writes <{graph}>, which is inside the history <{base}>` | RUN-4.15, a constant graph or template (`graph` is the template text) |
| RUN-4-E3 | `RuleError` | `{label}: a graph variable with no template could name the history's graphs; give it a template, or run without a history` | RUN-4.15 |
| RUN-4-E4 | `RuleError` | `cannot roll back {count} records: the history holds {n}` | `rollback` |
| RUN-4-E5 | `RuleError` | `cannot roll back record {n}: the store changed since it was made ({quad})` | `rollback`, the first quad that differs |
| RUN-4-E6 | `RuleError` | `a history is kept in named graphs: give the rdflib backend a Dataset, not a Graph` | `Runner(..., history=)` with a backend whose `has_graphs` is false |
| RUN-4-E7 | `RuleError` | `cannot revert record {n}: the history has no record {n}` | `revert` |
| RUN-4-E8 | `RuleError` | `cannot revert record {n}: record {m} already reverts it` | `revert` |
| RUN-4-E9 | `RuleError` | `cannot revert record {n}: record {m}, made later, also changed {quad}; revert record {m} first` | `revert`, the lowest such `m`, its first quad |
| RUN-4-E10 | `RuleError` | `cannot revert record {n}: the store changed since it was made ({quad}), outside any record` | `revert`, the first quad that differs |

## Usage

```python
from sparqlrules import History, Runner, RuleBase
h = History("urn:example:history:")
run = Runner(RuleBase(["rules.trig"]), "oxigraph", history=h)
run.load(data)
run.run()
h.records(run.backend)[-1].removed      # what the last change took away, by graph
n = h.revert(run.backend, 3)            # take record 3 back, as a new record: the history only grows
h.rollback(run.backend)                 # erase the latest record (here the reversion), as if never made
```

## Implementation map

| Requirement | File | Symbol |
|---|---|---|
| RUN-4.1, 4.8–4.10, 4.16–4.21 | `src/sparqlrules/history.py` | `History`, `Record` (`revert`, `rollback`) |
| RUN-4.2, 4.4–4.7, 4.11–4.14 | `src/sparqlrules/run.py` | `Runner.__init__`, `run`, `_pass`, `_apply`, `_archive` |
| RUN-4.15 | `src/sparqlrules/history.py` | `History.check` |

## Testing

| Requirement | Test |
|---|---|
| RUN-4.4–4.14 | conformance cases `validation/conformance/history/*` (feature `history`, CONF-2.13) |
| RUN-4.13 | `history/construct-refresh`, `history/construct-two-writers`, `tests/test_history.py` |
| RUN-4.15 | `history/refuse-history-graph`, `history/refuse-graph-variable`, `tests/test_history.py` |
| RUN-4.1, 4.2, 4.10, 4.11, 4.16–4.21 | `tests/test_history.py` |
| RUN-4.6, 4.11 on fuseki | every test in `tests/test_history.py` and every `history/*` case, run on fuseki with `$SPARQLRULES_FUSEKI_TEST` |

## Suspected bugs

None known. F-30 (Fuseki deleting non-canonical literals), which every recorded rule on Fuseki
would have hit, is fixed on this branch. Not recorded, by choice: a `srul:forEach` item's values (the record names the rule,
not the item it ran for).
