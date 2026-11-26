# RUN-3 Construct output graphs and archiving steps at run time

## Purpose

Two kinds of step manage whole graphs rather than adding matches: a Construct rule
(`srul:_RewriteMode_construct`) owns a constant graph that holds only its output, which the
runner empties once per run before the first rule that writes it; and a `srul:ArchivingRule`
(`rulebase.Archive`) copies a named graph into a new graph named from the run's time. This file
specifies what the runner does for both, including the run-time guard that keeps other rules
from writing a Construct output through a graph variable. The load-time refusals (constant graph
required, not ToFixpoint, not in a forEach set, …) belong to the compiler specs; they are listed
here only where the runner relies on them.

## Requirements

### Construct output graphs

- **RUN-3.1** [since v0.1.0] [changed vNEXT: while a history records, the output is not cleared but its quads are deleted by its first writer, RUN-4.13] Each pattern rule has `r.clears`: for a Construct rule, the set
  of its construct patterns' constant `srul:inGraph`s [changed vNEXT: several, VOC-1.21]; for any other rule, empty. Just before the
  first application of a rule in a pass, the runner empties every graph in
  `r.clears − self._cleared` (sorted by IRI) with `backend.clear(g)` and adds it to
  `self._cleared`. `self._cleared` is reset at the start of each `run()`, so each output graph is
  cleared exactly once per run, before its first writer; when two Construct rules share a graph,
  the second one adds to what the first wrote. Rules that run before the first writer still read
  the previous run's output.
- **RUN-3.2** [since v0.1.0] Clearing is not counted. A Construct rule's report count is what its
  application inserted after the clear (via `apply()` or the in-store size difference); triples
  removed by the clear are never reported. Measured: `construct/refresh` reports 4 on the first
  run and 4 again on an identical second run (oxigraph and rdflib).
- **RUN-3.3** [since v0.1.0] `backend.clear(g)` is, for every backend, the update
  `CLEAR SILENT GRAPH <g>` sent through `backend.update` (queued on fuseki). The IRI is written
  between angle brackets without escaping.
- **RUN-3.4** [since v0.1.0] Run-time guard. `rb.guarded(r)` is true when the rule base has at
  least one Construct output and either (a) `r` is not a Construct rule and one of its construct
  patterns' `srul:inGraph` [changed vNEXT] is a variable that could name an output graph (a plain graph variable
  always could; a variable with an IRI template only if the template could mint that IRI), or
  (b) `r` is a Construct rule and one of its match patterns is in a graph variable that could
  name its own output. A guarded rule always runs on the SELECT path (RUN-2.1); before anything
  is written, every row is checked: (a) each construct pattern's instantiated write graph, in IRI
  order, for a non-Construct rule, must not be a Construct output (RUN-3-E1); (b) for a Construct rule, the value of each match
  pattern's graph variable must not be in `r.clears` (RUN-3-E2). The first offending row raises;
  nothing of that application is written.
- **RUN-3.5** [since v0.1.0] Only the construct patterns' graphs are guarded. Graphs a rewrite
  deletes from (its match patterns' graphs, L∖I) are not part of `guarded` nor of the row check,
  and negative conditions' graph variables are not checked (see Suspected bugs 1).

### Archiving steps

- **RUN-3.6** [since v0.1.0] [changed vNEXT: while a history records, the copy is read and written by the runner and recorded, RUN-4.14] An `Archive` step (`iri`, `label`, `source` a constant graph IRI,
  `template` with exactly one slot `{timestamp}`) does, in order:
  1. `target = URIRef(template.replace("{timestamp}", stamp))`, where `stamp` is the run's time
     in UTC formatted `%Y%m%dT%H%M%SZ` (e.g. `20261024T221530Z`);
  2. refuse (RUN-3-E3) when `target == source` or `target` is a Construct output graph;
  3. refuse (RUN-3-E4) when `backend.count(str(target))` is non-zero;
  4. `backend.copy(source, target)` — the update `ADD SILENT GRAPH <source> TO GRAPH <target>`
     (a missing or empty source copies nothing, without error);
  5. `copied = backend.count(str(target))`;
  6. `backend.apply(set(), {(target, prov:wasDerivedFrom, source, None), (target,
     prov:generatedAtTime, "YYYY-MM-DDTHH:MM:SSZ"^^xsd:dateTime, None)})`, i.e. two triples in the
     **default graph**, the time formatted `%Y-%m-%dT%H:%M:%SZ` in UTC;
  7. returns `copied + 2` as the step's count, whatever `apply` returned.
- **RUN-3.7** [since v0.1.0] Archive steps run where they stand in `rb.steps` (RUN-1.9), so their
  position decides whether they capture a graph before or after the rules that write it. They are
  logged like rules (RUN-1.7). The load-time checks guarantee an archiving rule is never in a
  `srul:forEach` or `srul:ToFixpoint` set, two archiving rules never share a template, and,
  without a rule set, no rule may write the archived graph.
- **RUN-3.8** [since v0.1.0] Because the target name has one-second resolution and the existence
  check counts triples, two runs in the same second archiving a non-empty graph are refused
  (RUN-3-E4); archiving an **empty** source twice in the same second is not refused (the target
  still has 0 triples) and reports 2 again.

## Specifications

### Archive output

| Item | Value |
|---|---|
| Target IRI | `template` with `{timestamp}` → `YYYYMMDDTHHMMSSZ` (UTC) |
| Copy | every triple of `source` added to `target` (`ADD SILENT GRAPH`) |
| Provenance (default graph) | `<target> prov:wasDerivedFrom <source>` and `<target> prov:generatedAtTime "YYYY-MM-DDTHH:MM:SSZ"^^xsd:dateTime` |
| Report count | triples in `target` after the copy + 2 |

`prov:` = `http://www.w3.org/ns/prov#`, `xsd:` = `http://www.w3.org/2001/XMLSchema#`.

## Errors and warnings

| ID | Type | Exact message | When |
|---|---|---|---|
| RUN-3-E1 | `RuleError` | `{r.label}: writes <{g}>, which holds only the output of Construct rule {owner.label}` | a non-Construct rule's graph variable is bound to a Construct output |
| RUN-3-E2 | `RuleError` | `{r.label}: reads <{g}>, the graph it writes` | a Construct rule's match graph variable is bound to its own output |
| RUN-3-E3 | `RuleError` | `{a.label}: its copy <{target}> would be the graph it copies, or a Construct output` | target equals source or is a Construct output |
| RUN-3-E4 | `RuleError` | `{a.label}: <{target}> already holds triples; an archive is a new graph, not merged into one (two runs within a second?)` | target non-empty |

RUN-3-E1 has the same text as the load-time refusal of a constant write to a Construct output.

## Usage

```python
from datetime import datetime, timezone
run = Runner(RuleBase(["archive.trig"]), "oxigraph")
run.load(data)
run.run(now=datetime(2026, 10, 24, 22, 15, 30, tzinfo=timezone.utc))
# copy named from the template, e.g. https://example.org/snap/20261024T221530Z
```

## Implementation map

| Requirement | File | Symbol | Lines |
|---|---|---|---|
| RUN-3.1, 3.2 | `src/sparqlrules/run.py` | `Runner._pass` (clear loop), `Runner.run` (`_cleared` reset) | 110–112, 69 |
| RUN-3.1 (`clears`) | `src/sparqlrules/rulebase.py` | `RuleBase._check_construct_outputs` | 918–945 |
| RUN-3.3 | `src/sparqlrules/backends/base.py` | `Backend.clear` | 31–33 |
| RUN-3.4 | `src/sparqlrules/rulebase.py`; `run.py` | `RuleBase.guarded`, `could_name`; `Runner._guard` | 1033–1043, 1028–1031; 195–209 |
| RUN-3.6–3.8 | `src/sparqlrules/run.py` | `Runner._archive` | 180–193 |
| RUN-3.6 | `src/sparqlrules/rulebase.py` | `Archive.target`, `archive_stamp` | 200–208 |
| RUN-3.6 (copy) | `src/sparqlrules/backends/base.py` | `Backend.copy` | 35–37 |
| RUN-3.7 | `src/sparqlrules/rulebase.py` | `_order_steps`, `_check_for_each`, `_check_set` | 306–322, 947–985 |

## Testing

| ID | Verified by |
|---|---|
| RUN-3.1 | conformance `construct/basic`, `construct/refresh`, `construct/two-writers`, `construct/reader-after`, `archive/before-refresh`, `archive/after-refresh` |
| RUN-3.2 | **no test** of the reported count |
| RUN-3.3 | through the construct cases on each backend |
| RUN-3.4, E1 | conformance `construct/refuse-other-writer-runtime`; `tests/test_compile.py::test_the_runner_guards_a_construct_output_only_where_a_graph_could_reach_it` (`guarded` only) |
| RUN-3.4 E2 | **no test** |
| RUN-3.5 | **no test** |
| RUN-3.6 | conformance `archive/basic`, `archive/empty-source` |
| RUN-3.6 E3 | **no test** |
| RUN-3.6 E4 | conformance `archive/refuse-existing-target` |
| RUN-3.7 | conformance `archive/before-refresh`, `archive/after-refresh`, `archive/refuse-*` (load time) |
| RUN-3.8 | **no test** |

## Suspected bugs

1. **RUN-3.5 — a rewrite can delete from a Construct output through a graph variable**
   (`rulebase.py:1033–1043`, `run.py:195–209`). Neither `guarded` nor `_guard` looks at the graphs
   a rewrite deletes from, so the "holds only its output" invariant can be broken at run time
   without a refusal. Scenario (measured, oxigraph and rdflib): Construct rule B writes
   `ex:ann a ex:Staff` into `ex:out`; rewrite Z with L `GRAPH ?g { ?t a ex:Staff }` and R in
   `ex:log` runs after it, deletes the triple from `ex:out` and leaves it empty; no error.
   Severity: medium.
2. **RUN-3.2 — Construct counts ignore what the clear removed** (`run.py:110–122`). A refresh that
   only removes stale output reports 0, and an unchanged refresh reports the full output size, so
   the report cannot tell "changed" from "unchanged". Scenario (measured): `construct/refresh`
   run twice reports 4 both times. Severity: low.
3. **RUN-3.8 — the archive's "new graph" check misses empty copies** (`run.py:185–193`). The
   existence check counts triples in the target, so a second archive of an empty source in the
   same second is accepted and reported as +2 although it changed nothing. Scenario: two
   `run()` calls within one second on `archive/empty-source` data. Severity: low.
4. **RUN-3.6 — the count assumes the provenance triples are new** (`run.py:190–193`). The step
   returns `copied + 2` without looking at `apply()`'s result. Only reachable together with
   bug 3. Severity: low.
