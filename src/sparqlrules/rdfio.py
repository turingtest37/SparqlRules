"""Reading RDF files, RDF 1.2 included (TT-1.9, TT-1.12, TT-1.13).

rdflib 7 cannot parse RDF 1.2 (triple terms, `<<( s p o )>>`). `parse` reads a file with rdflib's own
parser, exactly as before, and only when rdflib fails does it read it with pyoxigraph, which can. A
triple term is then held in the rdflib graph as a `TripleTerm` node.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pyoxigraph as ox
import rdflib.term
from rdflib import BNode, Dataset, Literal, URIRef
from rdflib.graph import ConjunctiveGraph, Graph
from rdflib.namespace import XSD, NamespaceManager
from rdflib.term import Node

XSD_STRING = str(XSD.string)


class TripleTerm(Node, tuple):
    """An RDF 1.2 triple term <<( s p o )>> as an rdflib node (TT-1.13)."""

    __slots__ = ()

    def __new__(cls, s, p, o):
        return tuple.__new__(cls, (s, p, o))

    @property
    def s(self):
        return self[0]

    @property
    def p(self):
        return self[1]

    @property
    def o(self):
        return self[2]

    def n3(self, namespace_manager=None) -> str:
        return "<<( " + " ".join(t.n3(namespace_manager) for t in self) + " )>>"

    def __repr__(self):
        return f"TripleTerm({self[0]!r}, {self[1]!r}, {self[2]!r})"

    def __str__(self):
        return self.n3()

    def __eq__(self, other):
        return isinstance(other, TripleTerm) and tuple.__eq__(self, other)

    def __ne__(self, other):
        return not self.__eq__(other)

    __hash__ = tuple.__hash__

    # Among other kinds of node: after blank nodes and IRIs, before literals, which rdflib makes the
    # greatest of all (Literal.__gt__); other kinds compare through rdflib's _ORDERING, set below.
    def _rank(self, other):
        return 0 if isinstance(other, TripleTerm) else (1 if isinstance(other, Literal) else -1)

    def __lt__(self, other):
        r = self._rank(other)
        return tuple.__lt__(self, other) if r == 0 else r > 0

    def __gt__(self, other):
        r = self._rank(other)
        return tuple.__gt__(self, other) if r == 0 else r < 0

    def __le__(self, other):
        return self == other or self < other

    def __ge__(self, other):
        return self == other or self > other


# rdflib's other nodes compare across kinds through this table (BNode 10, Variable 20, URIRef 30,
# Literal 40), which gives an unknown kind 0.
rdflib.term._ORDERING[TripleTerm] = 35


def atoms(triple):
    """The components of a triple, depth first, each triple term replaced by its own atoms."""
    for t in triple:
        if isinstance(t, TripleTerm):
            yield from atoms(t)
        else:
            yield t


def inner_triples(triple):
    """The triple, then each triple term inside it, depth first, as (s, p, o)."""
    yield tuple(triple)
    for t in triple:
        if isinstance(t, TripleTerm):
            yield from inner_triples(t)


def has_triple_term(triple) -> bool:
    return any(isinstance(t, TripleTerm) for t in triple)


_OX_FORMATS = {"trig": ox.RdfFormat.TRIG, "turtle": ox.RdfFormat.TURTLE, "nt": ox.RdfFormat.N_TRIPLES,
               "nquads": ox.RdfFormat.N_QUADS}
FORMATS = tuple(_OX_FORMATS)


def parse(graph: Graph, source=None, *, data=None, format: str, base: str | None = None) -> Graph:
    """Read `source` (a path) or `data` (text) into `graph`, a Graph or a Dataset (TT-1.12): with
    rdflib's parser if it can, else with pyoxigraph. If neither can, rdflib's exception is raised."""
    if format not in _OX_FORMATS:
        raise ValueError(f"rdfio.parse reads {', '.join(FORMATS)}, not {format!r}")
    if (source is None) == (data is None):
        raise ValueError("rdfio.parse takes a source or data, not both")
    try:
        _rdflib(graph, source, data, format, base)
    except Exception as first:
        try:
            quads, prefixes = _oxigraph(source, data, format, base)
        except ValueError:
            raise
        except Exception:
            raise first from None
        _add(graph, quads, prefixes)
    return graph


def _rdflib(graph, source, data, format, base):
    """Parse with rdflib into a graph of the same class, then copy it in, prefixes as the parser binds
    them, so that a failed parse leaves `graph` as it was."""
    tmp = type(graph)()
    tmp.namespace_manager  # bind rdflib's default prefixes now, so that only the parser's calls are recorded
    calls = []
    bind = NamespaceManager.bind

    # The parser binds through a namespace manager of a graph it makes on tmp's store, so the calls
    # are recorded on the class, for this store only. sparqlrules parses in one thread.
    def record(nm, prefix, namespace, *args, **kw):
        if nm.store is tmp.store:
            calls.append((prefix, namespace, args, kw))
        return bind(nm, prefix, namespace, *args, **kw)

    NamespaceManager.bind = record
    # rdflib logs warnings while it parses (an RDF 1.2 "<<(" reads to it as a bad IRI). They are held
    # back, and logged only if rdflib reads the file, so that a file it reads logs as it did before.
    held = _Hold()
    log = logging.getLogger("rdflib")
    log.addHandler(held)
    propagate, log.propagate = log.propagate, False
    try:
        if data is not None:
            tmp.parse(data=data, format=format, publicID=base)
        else:
            tmp.parse(str(source), format=format, publicID=base)
    finally:
        NamespaceManager.bind = bind
        log.removeHandler(held)
        log.propagate = propagate
    for record in held.records:
        log.handle(record)
    if isinstance(tmp, ConjunctiveGraph):
        default = _default(tmp).identifier
        _add(graph, [(s, p, o, None if _id(c) == default else _id(c))
                     for s, p, o, c in tmp.quads((None, None, None, None))], {})
    else:
        graph.addN((s, p, o, graph) for s, p, o in tmp)
    for prefix, namespace, args, kw in calls:
        graph.namespace_manager.bind(prefix, namespace, *args, **kw)


class _Hold(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append(record)


def _oxigraph(source, data, format, base):
    kw = {"format": _OX_FORMATS[format]}
    if data is not None:
        kw["input"] = data.encode("utf-8") if isinstance(data, str) else data
    else:
        kw["path"] = str(source)
        base = base or Path(source).absolute().as_uri()
    if base:
        kw["base_iri"] = base
    parser = ox.parse(**kw)
    bnodes = {}

    def term(t):
        if isinstance(t, ox.NamedNode):
            return URIRef(t.value)
        if isinstance(t, ox.BlankNode):
            if t.value not in bnodes:
                bnodes[t.value] = BNode()
            return bnodes[t.value]
        if isinstance(t, ox.Literal):
            if t.language:
                if getattr(t, "direction", None):
                    raise ValueError(f"a directional language tag is not supported: {t}")
                return Literal(t.value, lang=t.language)
            dt = t.datatype.value
            return Literal(t.value) if dt == XSD_STRING else Literal(t.value, datatype=URIRef(dt))
        if isinstance(t, ox.Triple):
            return TripleTerm(term(t.subject), term(t.predicate), term(t.object))
        raise TypeError(f"not an RDF term: {t!r}")

    quads = [(term(q.subject), term(q.predicate), term(q.object),
              None if isinstance(q.graph_name, ox.DefaultGraph) else term(q.graph_name)) for q in parser]
    return quads, dict(parser.prefixes or {})


def _id(c):
    # Dataset.quads gives a graph's identifier, ConjunctiveGraph.quads the graph itself.
    return getattr(c, "identifier", c)


def _default(ds):
    # rdflib >= 7.2 names it default_graph on a Dataset; a ConjunctiveGraph has default_context.
    g = getattr(ds, "default_graph", None) if isinstance(ds, Dataset) else None
    return ds.default_context if g is None else g


def _add(graph, quads, prefixes):
    if isinstance(graph, ConjunctiveGraph):
        default = _default(graph)
        named = graph.graph if isinstance(graph, Dataset) else graph.get_context
        graph.addN((s, p, o, default if g is None else named(g)) for s, p, o, g in quads)
    else:
        graph.addN((s, p, o, graph) for s, p, o, _ in quads)
    for prefix, namespace in prefixes.items():
        graph.bind(prefix, namespace)
