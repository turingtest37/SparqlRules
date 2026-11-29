"""rdflib: pure Python, slow, and the reference the other backend is compared with.

rdflib orders a basic graph pattern's triples twice: once when it parses the query, by the
terms the text binds, and again before evaluating it, by the variables bound when evaluation
starts. Neither sees a variable bound partway through, so "every card cross-reference" can
come before "the cross-reference for this card". The runner's queries are already in join
order, so this backend prepares each once with the parse-time reordering off, marks its basic
graph patterns, and evaluates a marked one as written. Every other query rdflib runs is
untouched."""

from __future__ import annotations

from rdflib import Dataset, Graph, URIRef, Variable
from rdflib.plugins.sparql import CUSTOM_EVALS, prepareQuery
from rdflib.plugins.sparql import algebra as sparql_algebra
from rdflib.plugins.sparql.evaluate import evalBGP
from rdflib.plugins.sparql.parserutils import CompValue

from .base import ALL, Backend
from .. import rdfio


def _eval_in_written_order(ctx, part):
    if part.name == "BGP" and part.get("sparqlrules_keep_order"):
        return evalBGP(ctx, part.triples)
    raise NotImplementedError


CUSTOM_EVALS["sparqlrules_keep_order"] = _eval_in_written_order


def _keep_order(node):
    if isinstance(node, CompValue):
        if node.name == "BGP":
            node["sparqlrules_keep_order"] = True
        for v in node.values():
            _keep_order(v)
    elif isinstance(node, (list, tuple)):
        for v in node:
            _keep_order(v)


def prepare(text: str):
    saved = sparql_algebra.reorderTriples
    sparql_algebra.reorderTriples = list
    try:
        q = prepareQuery(text)
    finally:
        sparql_algebra.reorderTriples = saved
    _keep_order(q.algebra)
    return q


class RdflibBackend(Backend):
    wants_fanout = True

    def __init__(self, store=None, uses_graphs: bool = True):
        self.uses_graphs = uses_graphs or isinstance(store, Dataset)
        if store is not None:
            self.g = store
        else:
            self.g = Dataset() if self.uses_graphs else Graph()
        self._prepared = {}

    @property
    def has_graphs(self) -> bool:
        """Can this store hold named graphs? Not when it was given, or made as, a plain Graph."""
        return isinstance(self.g, Dataset)

    def _default(self) -> Graph:
        if isinstance(self.g, Dataset):
            g = getattr(self.g, "default_graph", None)
            return self.g.default_context if g is None else g
        return self.g

    def load(self, data):
        if isinstance(data, str):
            ds = Dataset()
            rdfio.parse(ds, data=data, format="trig")
            data = ds
        if isinstance(data, Dataset):
            dflt = getattr(data, "default_graph", None) or data.default_context
            for s, p, o, c in data.quads():
                gid = c.identifier if isinstance(c, Graph) else c
                self.add((s, p, o, None if gid in (None, dflt.identifier) else gid))
        else:
            target = self._default()
            for t in data:
                target.add(t)

    def fanouts(self) -> dict:
        """Per property: triples / distinct objects, the number of subjects expected to share
        one value."""
        count, values = {}, {}
        for _, p, o in self._default():
            count[p] = count.get(p, 0) + 1
            values.setdefault(p, set()).add(o)
        return {p: count[p] / len(values[p]) for p in count}

    def select(self, query: str, names: list, bindings: dict, key=None) -> list:
        if key is not None:
            if key not in self._prepared:
                self._prepared[key] = prepare(query)
            q = self._prepared[key]
        else:
            q = prepare(query)
        init = {Variable(k[1:]): v for k, v in bindings.items()}
        out = []
        for row in self.g.query(q, initBindings=init):
            d = row.asdict()
            out.append({n: d[n[1:]] for n in names if n[1:] in d})
        return out

    def update(self, text: str):
        self.g.update(text)

    def count(self, graph) -> int:
        if graph is ALL:
            return len(self.g)
        if graph is None:
            return len(self._default())
        return len(self.g.graph(URIRef(graph)))

    def _target(self, g):
        if g is None:
            return self._default()
        if not isinstance(self.g, Dataset):
            raise ValueError("this rule base writes named graphs; run it on a Dataset")
        return self.g.graph(URIRef(g))

    def contains(self, q) -> bool:
        return q[:3] in self._target(q[3])

    def add(self, q):
        self._target(q[3]).add(q[:3])

    def remove(self, q):
        self._target(q[3]).remove(q[:3])

    def default_graph(self) -> Graph:
        return self._default()

    def dataset(self) -> Dataset:
        if isinstance(self.g, Dataset):
            return self.g
        ds = Dataset()
        dflt = getattr(ds, "default_graph", None) or ds.default_context
        for t in self.g:
            dflt.add(t)
        return ds
