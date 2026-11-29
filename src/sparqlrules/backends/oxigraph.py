"""pyoxigraph: an in-memory store with named graphs, fast enough to run each srul:forEach item's
rules as separate queries. Its decimals keep 18 fraction digits and its ROUND rounds halves
toward positive infinity, as the SPARQL spec says."""

from __future__ import annotations

import pyoxigraph as ox
from rdflib import BNode, Dataset, Graph, Literal, URIRef
from rdflib.namespace import XSD

from .base import ALL, Backend
from .. import rdfio
from ..rdfio import TripleTerm

XSD_STRING = str(XSD.string)


def to_ox(t):
    if isinstance(t, TripleTerm):
        return ox.Triple(to_ox(t.s), to_ox(t.p), to_ox(t.o))
    if isinstance(t, URIRef):
        return ox.NamedNode(str(t))
    if isinstance(t, BNode):
        return ox.BlankNode(str(t))
    if isinstance(t, Literal):
        if t.language:
            return ox.Literal(str(t), language=t.language)
        if t.datatype is not None:
            return ox.Literal(str(t), datatype=ox.NamedNode(str(t.datatype)))
        return ox.Literal(str(t))
    raise TypeError(f"not an RDF term: {t!r}")


def from_ox(t):
    if isinstance(t, ox.NamedNode):
        return URIRef(t.value)
    if isinstance(t, ox.BlankNode):
        return BNode(t.value)
    if isinstance(t, ox.Literal):
        if t.language:
            return Literal(t.value, lang=t.language)
        dt = t.datatype.value
        return Literal(t.value) if dt == XSD_STRING else Literal(t.value, datatype=URIRef(dt))
    if isinstance(t, ox.Triple):
        return TripleTerm(from_ox(t.subject), from_ox(t.predicate), from_ox(t.object))
    if isinstance(t, ox.DefaultGraph):
        return None
    raise TypeError(f"not an RDF term: {t!r}")


def graph_of(g):
    return ox.DefaultGraph() if g is None else ox.NamedNode(str(g))


class OxigraphBackend(Backend):
    # Assert rules as SELECTs the runner applies, not INSERTs in the store: measured faster here
    # (see run.py). OxigraphBackend(store, updates_in_store=True) runs the INSERTs instead.
    updates_in_store = False

    def __init__(self, store=None, updates_in_store: bool | None = None):
        self.store = ox.Store() if store is None else store
        if updates_in_store is not None:
            self.updates_in_store = updates_in_store

    def load(self, data):
        if isinstance(data, str):
            self.store.load(data.encode(), format=ox.RdfFormat.TRIG)
        elif isinstance(data, Dataset):
            self.store.extend(ox.Quad(to_ox(s), to_ox(p), to_ox(o), graph_of(None if _is_default(data, c) else c))
                              for s, p, o, c in data.quads())
        elif isinstance(data, Graph):
            if len(data):
                self.store.load(data.serialize(format="nt", encoding="utf-8"), format=ox.RdfFormat.N_TRIPLES)
        else:
            raise TypeError(f"cannot load {type(data).__name__}")

    def select(self, query: str, names: list, bindings: dict, key=None) -> list:
        subs = {ox.Variable(k[1:]): to_ox(v) for k, v in bindings.items()}
        out = []
        for sol in self.store.query(query, substitutions=subs) if subs else self.store.query(query):
            row = {}
            for n in names:
                v = sol[n[1:]]
                if v is not None:
                    row[n] = from_ox(v)
            out.append(row)
        return out

    def update(self, text: str):
        self.store.update(text)

    def count(self, graph) -> int:
        if graph is ALL:
            return len(self.store)
        where = "?s ?p ?o" if graph is None else f"GRAPH <{graph}> {{ ?s ?p ?o }}"
        rows = self.store.query(f"SELECT (COUNT(*) AS ?n) WHERE {{ {where} }}")
        return int(next(iter(rows))["n"].value)

    def _quad(self, q):
        s, p, o, g = q
        return ox.Quad(to_ox(s), to_ox(p), to_ox(o), graph_of(g))

    def contains(self, q) -> bool:
        return self._quad(q) in self.store

    def add(self, q):
        self.store.add(self._quad(q))

    def remove(self, q):
        self.store.remove(self._quad(q))

    def default_graph(self) -> Graph:
        nt = self.store.dump(format=ox.RdfFormat.N_TRIPLES, from_graph=ox.DefaultGraph())
        return rdfio.parse(Graph(), data=nt.decode(), format="nt")

    def dataset(self) -> Dataset:
        ds = Dataset()
        rdfio.parse(ds, data=self.store.dump(format=ox.RdfFormat.N_QUADS).decode(), format="nquads")
        return ds


def _is_default(ds: Dataset, c) -> bool:
    gid = c.identifier if isinstance(c, Graph) else c
    default = getattr(ds, "default_graph", None) or ds.default_context
    return gid is None or gid == default.identifier
