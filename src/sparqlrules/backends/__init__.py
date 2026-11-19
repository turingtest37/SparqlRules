"""Stores a Runner can run against. Each takes and returns rdflib terms:

    load(data)                          an rdflib Graph or Dataset, or TriG text
    select(query, names, bindings, key) -> [{"?var": term}]; bindings bind variables first
    update(text)                        a SPARQL update, run in the store
    count(graph)                        triples in a graph (None: the default graph; ALL: every graph)
    apply(gone, added)                  remove, then add, (s, p, o, graph or None) quads, as one
                                        DELETE/INSERT would; returns how many changed
    default_graph() / dataset()         the result as rdflib
"""

import os

from .base import ALL, StoreError


def make_backend(name: str, store=None, uses_graphs: bool = True):
    """name: oxigraph, rdflib, or fuseki (fuseki:<dataset URL>, or the URL in $SPARQLRULES_FUSEKI)."""
    if name == "fuseki" or name.startswith("fuseki:"):
        from .fuseki import FusekiBackend
        return FusekiBackend(store or name.partition(":")[2] or None)
    if name == "oxigraph":
        from .oxigraph import OxigraphBackend
        return OxigraphBackend(store)
    if name == "rdflib":
        from .rdflib_ import RdflibBackend
        return RdflibBackend(store, uses_graphs=uses_graphs)
    raise ValueError(f"unknown backend {name!r}: use 'oxigraph', 'rdflib' or 'fuseki[:<url>]'")


def runnable() -> list:
    """The backends tests and the conformance suite can run here: oxigraph and rdflib, and
    fuseki when $SPARQLRULES_FUSEKI_TEST names a dataset they may empty."""
    return ["oxigraph", "rdflib"] + (["fuseki"] if os.environ.get("SPARQLRULES_FUSEKI_TEST") else [])


__all__ = ["ALL", "StoreError", "make_backend", "runnable"]
