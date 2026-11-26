"""A run's history (RUN-4): a record, kept in the store beside the data, of every change a run
makes -- the quads each rule application added and removed, which rule, when, and its place in
one total order -- so that a store holds its own transaction time.

    h = History("urn:example:history:")
    run = Runner(rb, "oxigraph", history=h)
    run.run()
    h.records(run.backend)      # every change, oldest first
    h.revert(run.backend, 3)    # take record 3 back by recording its inverse: the history only grows
    h.rollback(run.backend)     # erase the latest record and its change, as if never made

The record is written in gist wherever gist has a word, and in the srul: terms of VOC-6 where
it has none:

    <{base}log> {
      <{base}{n}> a srul:RuleApplication ; gist:sequence n ; srul:appliedRule <rule> ;
          gist:isBasedOn <rule set> ; gist:actualStartDateTime … ; gist:actualEndDateTime … ;
          gist:hasParticipant <actor> ;
          srul:addedGraph <{base}{n}/added/{k}> ; srul:removedGraph <{base}{n}/removed/{k}> .
      <{base}{n}/added/{k}> srul:targetGraph <the graph it changed> .
    }
    <{base}{n}/added/{k}> { what record n added to that graph }

The runner calls start() at the beginning of each run and record() for each application that
changed something; check() refuses a rule base that could read or write these graphs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone

from rdflib import Literal, URIRef
from rdflib.namespace import RDF, XSD

from .expr import RuleError
from .ns import GIST, SRUL
from .rulebase import ANY, Archive, Minted

BASE = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:[^\x00-\x20<>\"{}|^`\\]*[:/#]")
DEFAULT = SRUL._Graph_default


def stamp(dt: datetime) -> Literal:
    """An xsd:dateTime in UTC, to the millisecond, written as rdflib writes one (RUN-4.9):
    ISO 8601 with +00:00, and a fraction (of six digits) only when the milliseconds are not 0.
    Not the canonical Z form: rdflib rewrites every xsd:dateTime it reads into this one, and a
    term written otherwise would not equal itself read back (see the sparql-engines skill)."""
    dt = dt.astimezone(timezone.utc)
    return Literal(dt.replace(microsecond=dt.microsecond // 1000 * 1000), datatype=XSD.dateTime)


def _parse_stamp(lit) -> datetime:
    return datetime.fromisoformat(str(lit).replace("Z", "+00:00"))


@dataclass(frozen=True)
class Record:
    """One record of a history, a rule application or a reversion (RUN-4.17). added and removed map each graph it changed
    (None for the default graph) to the triples it added to or removed from it."""
    sequence: int
    iri: URIRef
    rule: URIRef | None          # None for a reversion
    rule_set: URIRef | None
    started: datetime
    ended: datetime
    actor: URIRef | None
    added: dict
    removed: dict
    reverts: int | None = None   # for a reversion, the sequence number of the record it reverts

    def quads(self, which: str) -> set:
        """The record's added or removed triples as quads in the graphs they belong to."""
        return {(s, p, o, g) for g, triples in getattr(self, which).items() for s, p, o in triples}


class History:
    def __init__(self, base: str, clock=None, actor=None):
        base = str(base)
        if not BASE.fullmatch(base):
            raise RuleError(f"the history's base must be an absolute IRI ending in ':', '/' or '#': {base!r}")
        self.base = base
        self.log = URIRef(base + "log")
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.actor = None if actor is None else URIRef(str(actor))
        self._next = None

    # -- the runner's side ------------------------------------------------------------

    def check(self, rb):
        """RUN-4.15: refuse a rule base that could read or write the history's graphs."""
        for r in rb.rules:
            for part in (*r.match, *r.negatives, *r.construct_patterns):
                g = rb._graph(part.scope)
                if g is ANY:
                    raise RuleError(f"{r.label}: a graph variable with no template could name the history's "
                                    "graphs; give it a template, or run without a history")
                self._refuse(r.label, g)
        if rb.for_each is not None:        # the item query reads the forEach pattern's graph
            g = rb._graph(rb.for_each.scope)
            if g is ANY:
                raise RuleError(f"{rb.label}: a graph variable with no template could name the history's "
                                "graphs; give it a template, or run without a history")
            self._refuse(rb.label, g)
        for a in rb.steps:
            if isinstance(a, Archive):
                self._refuse(a.label, a.source)
                self._refuse(a.label, Minted(a.template))

    def _refuse(self, label, g):
        if g is None:
            return
        if isinstance(g, Minted):
            prefix = g.template.split("{", 1)[0]
            if prefix.startswith(self.base) or self.base.startswith(prefix):
                raise RuleError(f"{label}: reads or writes <{g.template}>, which is inside the history <{self.base}>")
        elif str(g).startswith(self.base):
            raise RuleError(f"{label}: reads or writes <{g}>, which is inside the history <{self.base}>")

    def start(self, backend):
        """At the start of a run: number its records on from the latest in the store (RUN-4.10)."""
        self._next = self.latest(backend) + 1

    def now(self) -> datetime:
        t = self.clock()
        if t.tzinfo is None:
            raise RuleError("the history's clock must give a time with its time zone")
        return t

    def record(self, rule, rule_set, started: datetime, removed: set, inserted: set) -> set:
        """The quads of the record of one application whose net change is (removed, inserted),
        both non-empty-or-not but not both empty (RUN-4.8, RUN-4.9). Numbers it."""
        if self._next is None:
            raise RuleError("History.record called outside a run")
        n, self._next = self._next, self._next + 1
        rec = URIRef(f"{self.base}{n}")
        head = {(rec, RDF.type, SRUL.RuleApplication, self.log),
                (rec, SRUL.appliedRule, URIRef(rule), self.log)}
        if rule_set is not None:
            head.add((rec, GIST.isBasedOn, URIRef(rule_set), self.log))
        return self._entry(n, head, started, removed, inserted)

    def _entry(self, n: int, head: set, started: datetime, removed: set, inserted: set) -> set:
        """Record n's quads (RUN-4.8, RUN-4.9, RUN-4.20): its kind-specific `head`, then what every
        record has -- sequence, times, participant -- and its change graphs."""
        rec = URIRef(f"{self.base}{n}")
        out = set(head) | {(rec, GIST.sequence, Literal(n), self.log),
                           (rec, GIST.actualStartDateTime, stamp(started), self.log),
                           (rec, GIST.actualEndDateTime, stamp(self.now()), self.log)}
        if self.actor is not None:
            out.add((rec, GIST.hasParticipant, self.actor, self.log))
        targets = sorted({q[3] for q in removed | inserted}, key=lambda g: (g is not None, str(g)))
        for k, target in enumerate(targets, 1):
            for kind, prop, quads in (("added", SRUL.addedGraph, inserted),
                                      ("removed", SRUL.removedGraph, removed)):
                here = [q for q in quads if q[3] == target]
                if not here:
                    continue
                dg = URIRef(f"{self.base}{n}/{kind}/{k}")
                out.add((rec, prop, dg, self.log))
                out.add((dg, SRUL.targetGraph, DEFAULT if target is None else target, self.log))
                out |= {(s, p, o, dg) for s, p, o, _ in here}
        return out

    # -- reading ----------------------------------------------------------------------

    def latest(self, backend) -> int:
        """The highest sequence number recorded, 0 when there is none (RUN-4.16)."""
        rows = backend.select(f"""SELECT (MAX(?n) AS ?m) WHERE {{ GRAPH <{self.log}> {{
            {self._kinds} <{GIST.sequence}> ?n }} }}""", ["?m"], {})
        m = rows[0].get("?m") if rows else None
        return 0 if m is None else int(m.toPython())

    def records(self, backend, sequence: int | None = None) -> list:
        """Every record, by sequence number (RUN-4.17); or only the one numbered `sequence`."""
        only = "" if sequence is None else f"FILTER(?n = {int(sequence)})"
        heads = backend.select(f"""SELECT ?r ?n ?rule ?set ?start ?end ?actor ?rn WHERE {{ GRAPH <{self.log}> {{
            {self._kinds} <{GIST.sequence}> ?n ;
               <{GIST.actualStartDateTime}> ?start ; <{GIST.actualEndDateTime}> ?end .
            OPTIONAL {{ ?r <{SRUL.appliedRule}> ?rule }}
            OPTIONAL {{ ?r <{GIST.isBasedOn}> ?set }}
            OPTIONAL {{ ?r <{GIST.hasParticipant}> ?actor }}
            OPTIONAL {{ ?r <{SRUL.reverts}> ?rv . ?rv <{GIST.sequence}> ?rn }}
            {only} }} }}""", ["?r", "?n", "?rule", "?set", "?start", "?end", "?actor", "?rn"], {})
        changes = backend.select(f"""SELECT ?r ?kind ?t ?s ?p ?o WHERE {{
            {{ GRAPH <{self.log}> {{ ?r <{SRUL.addedGraph}> ?dg ; <{GIST.sequence}> ?n . ?dg <{SRUL.targetGraph}> ?t }}
               BIND("added" AS ?kind) }}
            UNION
            {{ GRAPH <{self.log}> {{ ?r <{SRUL.removedGraph}> ?dg ; <{GIST.sequence}> ?n . ?dg <{SRUL.targetGraph}> ?t }}
               BIND("removed" AS ?kind) }}
            GRAPH ?dg {{ ?s ?p ?o }}
            {only} }}""", ["?r", "?kind", "?t", "?s", "?p", "?o"], {})
        delta = {}
        for c in changes:
            g = None if c["?t"] == DEFAULT else c["?t"]
            side = delta.setdefault(c["?r"], {"added": {}, "removed": {}})[str(c["?kind"])]
            side.setdefault(g, set()).add((c["?s"], c["?p"], c["?o"]))
        out = []
        for h in heads:
            d = delta.get(h["?r"], {"added": {}, "removed": {}})
            out.append(Record(sequence=int(h["?n"].toPython()), iri=h["?r"], rule=h.get("?rule"),
                              rule_set=h.get("?set"), started=_parse_stamp(h["?start"]),
                              ended=_parse_stamp(h["?end"]), actor=h.get("?actor"),
                              added={g: frozenset(ts) for g, ts in d["added"].items()},
                              removed={g: frozenset(ts) for g, ts in d["removed"].items()},
                              reverts=int(h["?rn"].toPython()) if h.get("?rn") is not None else None))
        return sorted(out, key=lambda r: r.sequence)

    @property
    def _kinds(self) -> str:
        """SPARQL binding ?r to a record of either kind (RUN-4.10, RUN-4.16, RUN-4.17)."""
        return (f"VALUES ?kind_ {{ <{SRUL.RuleApplication}> <{SRUL.Reversion}> }} "
                f"?r a ?kind_ ;")

    # -- revert -----------------------------------------------------------------------

    def revert(self, backend, sequence: int) -> int:
        """Take record `sequence` back by writing its inverse as a new record, a srul:Reversion;
        return the new record's number (RUN-4.19, RUN-4.20). The history only grows."""
        n = int(sequence)
        started = self.now()                # RUN-4.20: when revert begins
        recs = self.records(backend)
        by = {r.sequence: r for r in recs}
        if n not in by:
            raise RuleError(f"cannot revert record {n}: the history has no record {n}")
        later = [r for r in recs if r.sequence > n]
        # a later reversion cancels itself and the later record it reverts: the pair changes nothing
        cancelled = set()
        for r in sorted(later, key=lambda r: -r.sequence):
            if r.sequence not in cancelled and r.reverts is not None and r.reverts > n:
                cancelled |= {r.sequence, r.reverts}
        standing = [r for r in later if r.sequence not in cancelled]
        already = [r.sequence for r in standing if r.reverts == n]
        if already:
            raise RuleError(f"cannot revert record {n}: record {already[0]} already reverts it")
        target = by[n]
        added, removed = target.quads("added"), target.quads("removed")
        mine = added | removed
        for later in standing:
            common = sorted(mine & (later.quads("added") | later.quads("removed")), key=str)
            if common:
                raise RuleError(f"cannot revert record {n}: record {later.sequence}, made later, also "
                                f"changed {_show(common[0])}; revert record {later.sequence} first")
        _, absent = backend.delta(set(), added)
        present, _ = backend.delta(removed, set())
        changed = sorted(absent | present, key=str)
        if changed:
            raise RuleError(f"cannot revert record {n}: the store changed since it was made "
                            f"({_show(changed[0])}), outside any record")
        m = self.latest(backend) + 1
        rec = URIRef(f"{self.base}{m}")
        head = {(rec, RDF.type, SRUL.Reversion, self.log), (rec, SRUL.reverts, target.iri, self.log)}
        # the reversion removes what the record added, and adds back what it removed
        backend.write(added, removed | self._entry(m, head, started, added, removed))
        backend.flush()
        return m

    # -- rollback ---------------------------------------------------------------------

    def rollback(self, backend, count: int = 1) -> list:
        """Erase the latest `count` records, of either kind, and their changes, newest first,
        exactly, as if they had never been made; return their numbers (RUN-4.18). For a mistake
        nobody has read yet, or a test: to take a change back and keep the history, revert it."""
        rows = backend.select(f"""SELECT ?n WHERE {{ GRAPH <{self.log}> {{
            {self._kinds} <{GIST.sequence}> ?n }} }} ORDER BY DESC(?n)""", ["?n"], {})
        numbers = [int(r["?n"].toPython()) for r in rows]
        if count < 1 or count > len(numbers):
            raise RuleError(f"cannot roll back {count} records: the history holds {len(numbers)}")
        done = []
        try:
            self._rollback_each(backend, numbers[:count], done)
        finally:
            backend.flush()             # what was rolled back before a refusal is sent, not left queued
        return done

    def _rollback_each(self, backend, numbers, done):
        for n in numbers:
            rec = self.records(backend, n)[0]
            added, removed = rec.quads("added"), rec.quads("removed")
            _, absent = backend.delta(set(), added)
            present, _ = backend.delta(removed, set())
            changed = sorted(absent | present, key=str)
            if changed:
                s, p, o, g = changed[0]
                where = "" if g is None else f" in <{g}>"
                raise RuleError(f"cannot roll back record {n}: the store changed since it was made "
                                f"({s.n3()} {p.n3()} {o.n3()}{where})")
            own = backend.select(f"""SELECT ?s ?p ?o WHERE {{ GRAPH <{self.log}> {{
                {{ BIND(<{rec.iri}> AS ?s) ?s ?p ?o }}
                UNION {{ <{rec.iri}> <{SRUL.addedGraph}>|<{SRUL.removedGraph}> ?s . ?s ?p ?o }} }} }}""",
                                 ["?s", "?p", "?o"], {})
            graphs = backend.select(f"""SELECT ?dg ?s ?p ?o WHERE {{
                GRAPH <{self.log}> {{ <{rec.iri}> <{SRUL.addedGraph}>|<{SRUL.removedGraph}> ?dg }}
                GRAPH ?dg {{ ?s ?p ?o }} }}""", ["?dg", "?s", "?p", "?o"], {})
            mine = {(r["?s"], r["?p"], r["?o"], self.log) for r in own}
            mine |= {(r["?s"], r["?p"], r["?o"], r["?dg"]) for r in graphs}
            backend.write(added | mine, removed)
            done.append(n)


def _show(q) -> str:
    s, p, o, g = q
    return f"{s.n3()} {p.n3()} {o.n3()}" + ("" if g is None else f" in <{g}>")


__all__ = ["History", "Record", "stamp"]
