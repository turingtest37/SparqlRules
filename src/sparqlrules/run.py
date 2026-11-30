"""Run a rule base against a store.

Each rule runs as its srul:strategy says (once, or until it changes nothing, at most
srul:maxIterations times, where reaching the limit is an error). A srul:forEach set runs its
members once per item, in srul:orderBy order; the items are matched at the start of each pass,
or given by the caller (e.g. a job whose graph IRIs come from the command line).

Each rule's WHERE runs as a SELECT, and the runner instantiates the templates and applies the
result: an assert adds R, a rewrite deletes L minus I and inserts R minus I, as one SPARQL
DELETE/INSERT would. So the count of what changed is exact, for every mode. A backend can
instead run rules as their compiled updates, in the store (updates_in_store): an assert
always, counted by the size of the graph it writes before and after; a rewrite only when what
it changes need not be counted (a srul:Once rule in a srul:Once set, with no log), since a
rewrite can change triples without changing a graph's size. Neither local backend does by
default, because on pyoxigraph the INSERT's "only what is not there yet" form was measured at
twice the time of the SELECT (3,000 items). The fuseki backend does: a server's data would
otherwise make a round trip for every rule.

A backend may hold updates back and send them together (fuseki does, see backends/fuseki.py),
so a rule's time in the report is then the time to queue it; a log or count=True, which read
the store after every rule, make the times real again.

The rdflib backend prepares each query once, in the compiler's join order, and evaluates it as
written: rdflib re-orders a basic graph pattern by what is bound when evaluation starts, which
can put "every account" before "the account of this transaction" (see backends/rdflib_.py).
"""

from __future__ import annotations

import time
from datetime import datetime, timezone

from rdflib import BNode, Dataset, Graph, Literal, URIRef
from rdflib.namespace import PROV, XSD

from .backends import ALL, make_backend
from .history import History
from .ns import SRUL
from .rdfio import TripleTerm
from .rulebase import Archive, RuleBase, RuleError, archive_stamp


class Runner:
    def __init__(self, rb: RuleBase, backend="oxigraph", store=None, history: History | None = None):
        self.rb = rb
        self.history = history
        from .backends.rdflib_ import RdflibBackend
        if rb.target == "srl":          # TGT-1-E1
            raise RuleError("the srl target writes SPARQL-RL, which this runner cannot run; build the rule base "
                            "with target sparql11 or sparql12")
        if rb.target == "sparql12" and (backend == "rdflib" or isinstance(backend, RdflibBackend)):  # TGT-1-E2
            raise RuleError("the rdflib backend reads SPARQL 1.1 only; run target sparql12 on oxigraph or fuseki")
        if history is not None:
            history.check(rb)          # RUN-4.15: nothing may read or write the history's graphs
        # a history is kept in named graphs, so the store must have them (RUN-4.2)
        self.backend = make_backend(backend, store=store, uses_graphs=rb.uses_graphs or history is not None) \
            if isinstance(backend, str) else backend
        if history is not None and not getattr(self.backend, "has_graphs", True):
            raise RuleError("a history is kept in named graphs: give the rdflib backend a Dataset, not a Graph")
        self._fanout = None
        self._cache, self._vars = {}, {}
        self._old, self._derived = {}, {}

    def load(self, data):
        """Add data: an rdflib Graph (to the default graph) or Dataset, or TriG text."""
        self.backend.load(data)

    def run(self, items=None, for_each: bool = True, log=None, count: bool = False,
            now: datetime | None = None) -> list:
        """Run the rule base to completion. items: for a srul:forEach set, the items to run
        (each a dict of variable -> value); by default the pattern's matches. With
        for_each=False a srul:forEach set runs as one plain pass, every rule fired for every
        item at once. now: the run's time, which names an archiving rule's copy (default: the
        current time; it must carry a time zone). Returns [(rule label, triples changed or None,
        seconds)]: None where a rule ran as an update in the store and nothing needed its count.
        count=True (or a log) counts every rule, at the cost of a scan of the graph each assert
        writes."""
        rb = self.rb
        self._cache, self._vars = {}, {}
        self._count = count
        self._fanout = self.backend.fanouts() if self.backend.wants_fanout else None
        self.report = []
        self.log = log
        self._cleared = set()          # Construct output graphs emptied in this run
        # with a history, per Construct output graph: what it held before this run, and what its
        # writers have derived so far in this run (RUN-4.13)
        self._old, self._derived = {}, {}
        self.now = (datetime.now(timezone.utc) if now is None else now)
        archive_stamp(self.now)        # refuses a time with no zone
        self.now = self.now.astimezone(timezone.utc).replace(microsecond=0)
        strategy, limit = rb.set_strategy, rb.set_max_iterations
        rounds = 1 if strategy == SRUL.Once else limit
        iterate = rb.for_each is not None and for_each
        given = None if items is None else [rb.normalize_item(i) for i in items]
        if self.history is not None:
            self.history.start(self.backend)
        try:
            for _ in range(rounds):
                if iterate:
                    todo = given if given is not None else self.items()
                    changed = sum(self._pass(item) for item in todo)
                else:
                    changed = self._pass(None, plain=rb.for_each is not None)
                if strategy == SRUL.Once or not changed:
                    return self.report
            raise RuleError(f"{rb.label}: still deriving after {limit} passes")
        finally:
            self.backend.flush()

    def items(self) -> list:
        rb = self.rb
        rows = self.backend.select(rb.item_query(), rb.item_vars, {})
        return rb.sort_items(rows)

    def _pass(self, item: dict | None, plain: bool = False) -> int:
        total = 0
        for i, r in enumerate(self.rb.steps, 1):
            start, n = time.time(), 0
            if isinstance(r, Archive):
                n = self._archive(r)
                total += n
                self.report.append((r.label, n, time.time() - start))
                if self.log is not None:
                    self.log(f"  {i:2d}. {r.label:<66} +{n:<7} {time.time() - start:6.2f}s")
                continue
            rounds = 1 if r.strategy == SRUL.Once else r.max_iterations
            # Counting an in-store update costs a scan; counting what the runner applied is free.
            exact = (not self.backend.updates_in_store or r.strategy != SRUL.Once
                     or self.rb.set_strategy != SRUL.Once or self.log is not None or self._count
                     or self.history is not None)
            for g in sorted(r.clears - self._cleared):
                if self.history is None:
                    self.backend.clear(g)  # just before its first writer, so earlier members see the old output
                else:                      # RUN-4.13: the last writer deletes what is no longer derived
                    self._old[g], self._derived[g] = self._graph_quads(g), set()
                self._cleared.add(g)
            for _ in range(rounds):
                k = self._apply(r, item, exact, plain)
                n += k or 0
                if r.strategy == SRUL.Once or not k:
                    break
            else:
                raise RuleError(f"{r.label}: still deriving after {r.max_iterations} applications")
            total += n
            secs = time.time() - start
            self.report.append((r.label, n if exact else None, secs))
            if self.log is not None:
                self.log(f"  {i:2d}. {r.label:<66} +{n:<7} {secs:6.2f}s")
        return total

    def _apply(self, r, item, exact: bool, plain: bool) -> int:
        rb, be = self.rb, self.backend
        started = self.history.now() if self.history is not None else None
        # A rule runs as an update in the store when the backend can, except a rewrite whose change
        # must be counted, a rule whose computed values must have a datatype, and a rule whose
        # graph variable could land on a Construct rule's output (rb.guarded): those run as a
        # SELECT, so that the runner sees what they change. A graph variable with a template
        # names only graphs the template could mint, which may rule every output out.
        guarded = rb.guarded(r)
        in_store = (be.updates_in_store and (not r.rewrite or not exact)
                    and not r.typed_outputs and not guarded and self.history is None)
        # An aggregation's subquery must see the item itself, so it gets a VALUES row; so does
        # an update, which takes no bindings, and a query to a backend that takes none.
        inline = bool(item) and (bool(r.aggregations) or in_store or not be.takes_bindings)
        if r.iri not in self._vars:
            self._vars[r.iri] = rb.rule_vars(r)
        from .backends.rdflib_ import RdflibBackend
        if inline and isinstance(be, RdflibBackend):      # TGT-1-E3: rdflib reads no SPARQL 1.2
            for k in sorted(self._vars[r.iri] & set(item)):
                if isinstance(item[k], TripleTerm):
                    raise RuleError(f"{r.label}: the item binds {k} to a triple term, which the rdflib backend "
                                    "cannot read in a query; run it on oxigraph or fuseki")
        bindings = {} if inline or not item else {k: v for k, v in item.items() if k in self._vars[r.iri]}
        assume = set() if (inline or plain) else set(rb.item_vars) if rb.for_each is not None else set()
        if in_store:
            text = self._text(r, "update", item if inline else None, assume)
            if r.rewrite:                    # only when not counted: see in_store
                be.update(text)
                return 1
            dests = self._destinations(r, item)
            before = sum(be.count(d) for d in dests) if exact else 0
            be.update(text)
            return sum(be.count(d) for d in dests) - before if exact else 1
        query, names = self._text(r, "select", item if inline else None, assume)
        rows = be.select(query, names, bindings, key=None if inline else (r.iri, "select"))
        if guarded:
            self._guard(r, rows, bindings)
        if r.rewrite:
            delete, insert = rb.rewrite_templates(r)
        else:
            delete, insert = [], rb.construct_groups(r)
        gone, added = set(), set()
        for row in rows:
            sol = {**bindings, **row}
            for name, dt in r.typed_outputs.items():
                val = sol.get(name)
                if val is not None and not rb.has_datatype(name, val):
                    raise RuleError(f"{r.label}: computed {name} = {val.n3()}, but {name} requires "
                                    f"{rb._q_any(dt)}")
            for groups, out in ((delete, gone), (insert, added)):
                for scope, triples in groups:
                    g = self._instantiate(scope, sol)
                    if scope is not None and g is None:
                        continue
                    for t in triples:
                        q = tuple(self._instantiate(x, sol) for x in t)
                        if None not in q and well_formed(q, g):
                            out.add((*q, g))
        if self.history is None:
            return be.apply(gone, added)
        if not r.constructs:
            removed, inserted = be.delta(gone, added)
            self._write(r.iri, started, removed, inserted)
            return len(removed) + len(inserted)
        # RUN-4.13: a Construct rule's output is refreshed as one net change, not a CLEAR. Each writer
        # adds what is new; the graph's last writer in the run removes what no writer derived again.
        # The count is what RUN-3.2 says: what this writer produced that earlier writers had not.
        # A rule that writes several graphs (VOC-1.21) does this for each, with what it derives there.
        count, stale = 0, set()
        for g in sorted(r.clears):
            mine = {q for q in added if q[3] == g}
            count += len(mine - self._derived[g])
            self._derived[g] |= mine
            if self.rb.last_writer(g) is r:
                stale |= self._old[g] - self._derived[g]
        removed, inserted = be.delta(stale, added)
        self._write(r.iri, started, removed, inserted)
        return count

    def _write(self, rule, started, removed: set, inserted: set):
        """RUN-4.6: the change and its record in one write; nothing when nothing changed."""
        if removed or inserted:
            record = self.history.record(rule, self.rb.rule_set, started, removed, inserted)
            self.backend.write(removed, inserted | record)

    def _graph_quads(self, g) -> set:
        rows = self.backend.select(f"SELECT ?s ?p ?o WHERE {{ GRAPH <{g}> {{ ?s ?p ?o }} }}",
                                   ["?s", "?p", "?o"], {})
        return {(r["?s"], r["?p"], r["?o"], URIRef(g)) for r in rows}

    def _archive(self, a: Archive) -> int:
        """Copy the archived graph into its dated graph, and say what the copy is."""
        target, be = a.target(self.now), self.backend
        if target == a.source or target in self.rb.construct_outputs:
            raise RuleError(f"{a.label}: its copy <{target}> would be the graph it copies, or a Construct output")
        if be.count(str(target)):
            raise RuleError(f"{a.label}: <{target}> already holds triples; an archive is a new graph, not "
                            "merged into one (two runs within a second?)")
        prov = {(target, PROV.wasDerivedFrom, a.source, None),
                (target, PROV.generatedAtTime, Literal(self.now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                                       datatype=XSD.dateTime), None)}
        if self.history is not None:       # RUN-4.14: the copy, read and written here, and recorded
            started = self.history.now()
            copy = {(s, p, o, target) for s, p, o, _ in self._graph_quads(a.source)}
            removed, inserted = be.delta(set(), copy | prov)
            self._write(a.iri, started, removed, inserted)
            return len(copy) + 2
        be.copy(a.source, target)
        copied = be.count(str(target))
        be.apply(set(), prov)
        return copied + 2

    def _guard(self, r, rows, bindings):
        """A graph variable can land on a Construct rule's output at run time: refuse a write
        there by any other rule, and a Construct rule reading its own output."""
        rb = self.rb
        outputs = rb.construct_outputs
        for row in rows:
            sol = {**bindings, **row}
            for part in r.construct_patterns if not r.constructs else ():
                g = self._instantiate(part.scope, sol)
                if g in outputs:
                    raise RuleError(f"{r.label}: writes <{g}>, which holds only the output of Construct rule "
                                    f"{outputs[g].label}")
            for p in r.match:
                if r.constructs and p.scope is not None and rb.is_var(p.scope) and \
                        sol.get(rb.term(p.scope)) in r.clears:
                    raise RuleError(f"{r.label}: reads <{sol.get(rb.term(p.scope))}>, the graph it writes")

    def _text(self, r, form: str, item, assume):
        key = (r.iri, form, None if item is None else tuple(sorted((k, str(v)) for k, v in item.items())))
        if key in self._cache:
            return self._cache[key]
        if form == "update":
            text = self.rb.compile(r, item, assume=assume, fanout=self._fanout)
        else:
            text = self.rb.select(r, item, assume=assume, fanout=self._fanout)
        if item is None:
            self._cache[key] = text
        return text

    def _destinations(self, r, item) -> list:
        """The graphs an assert or Construct rule writes, to count what it adds (RUN-2.8): each
        group's constant graph, the default graph, the item's graph -- or, for a graph its own
        match binds, every graph, which is then counted alone."""
        out = []
        for scope, _ in self.rb.construct_groups(r):
            if scope is None or not self.rb.is_var(scope):
                d = None if scope is None else str(scope)
            else:
                name = self.rb.term(scope)
                d = str(item[name]) if item and name in item else ALL
            if d is ALL:
                return [ALL]
            if d not in out:
                out.append(d)
        return out

    def _instantiate(self, t, sol):
        if t is None:
            return None
        if isinstance(t, TripleTerm):           # TT-1.8: unbound inside leaves the whole term unbound
            parts = tuple(self._instantiate(x, sol) for x in t)
            return None if None in parts else TripleTerm(*parts)
        if self.rb.is_var(t):
            return sol.get(self.rb.term(t))
        return t


def well_formed(t, g) -> bool:
    """As SPARQL's DELETE/INSERT templates: an instantiation that is not legal RDF (a literal
    subject, a predicate or graph that is not an IRI) is skipped, not an error."""
    s, p, o = t
    return (isinstance(s, (URIRef, BNode)) and isinstance(p, URIRef)
            and (not isinstance(o, TripleTerm) or well_formed(o, None))     # TT-1.8, at any depth
            and (g is None or isinstance(g, URIRef)))


def run_graph(rb: RuleBase, data, backend: str = "oxigraph", for_each: bool = True, items=None,
              now: datetime | None = None, history: History | None = None) -> Graph:
    """The default graph after running rb over its reference data and `data`."""
    runner = Runner(rb, backend, history=history)
    runner.load(rb.reference)
    runner.load(data)
    runner.run(items=items, for_each=for_each, now=now)
    return runner.backend.default_graph()


def run_dataset(rb: RuleBase, data, backend: str = "oxigraph", for_each: bool = True, items=None,
                now: datetime | None = None, history: History | None = None) -> Dataset:
    runner = Runner(rb, backend, history=history)
    runner.load(rb.reference)
    runner.load(data)
    runner.run(items=items, for_each=for_each, now=now)
    return runner.backend.dataset()


__all__ = ["Runner", "run_graph", "run_dataset", "URIRef"]
