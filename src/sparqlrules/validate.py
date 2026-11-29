"""Checks that read the rules as data, against the vocabularies: their imports resolve, every
srul:/spat:/gist: term they use is declared, they conform to the shapes, and no rule has an
empty derived interface."""

from __future__ import annotations

import warnings
from pathlib import Path

from rdflib import Dataset, Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF

from .ns import GIST, SPAT, SRUL
from .rulebase import default_graph
from . import rdfio

CHECKED = {"srul": str(SRUL), "spat": str(SPAT), "gist": str(GIST)}


def load_rules(paths) -> Dataset:
    ds = Dataset()
    for p in paths:
        rdfio.parse(ds, str(p), format="trig")
    return ds


def closure(paths, vocab, missing: list | None = None) -> dict | None:
    """Follow owl:imports from the rules' default graph; every import must resolve to a local
    file. Returns {ontology IRI: (file, graph)} in load order, the rules first -- or None when
    the rules import nothing, and are checked against the standard vocabularies instead.

    An import that does not resolve raises FileNotFoundError, unless `missing` is a list: then
    (imported IRI, importing ontology IRI) is appended to it and the walk goes on (VAL-5.5)."""
    ds = load_rules(paths)
    meta = default_graph(ds)
    onto = meta.value(None, RDF.type, OWL.Ontology)
    if onto is None or not list(meta.objects(onto, OWL.imports)):
        return None
    seen, todo = {}, [(onto, Path(paths[0]), meta)]
    while todo:
        iri, path, g = todo.pop(0)
        seen[iri] = (path, g)
        for imp in g.objects(None, OWL.imports):
            if imp in seen or any(imp == t[0] for t in todo):
                continue
            target = vocab.resolve(imp)
            if target is None or not Path(target).is_file():
                if missing is None:
                    raise FileNotFoundError(f"owl:imports <{imp}> does not resolve to a local file")
                if all(imp != m[0] for m in missing):
                    missing.append((imp, iri))
                continue
            todo.append((imp, Path(target), rdfio.parse(Graph(), target, format="turtle")))
    return seen


def vocabulary(paths, vocab, missing: list | None = None) -> tuple:
    """(the vocabulary graph the rules are checked against, the closure or None). `missing` as
    for closure (VAL-5.6)."""
    found = closure(paths, vocab, missing)
    g = Graph()
    if found is None:
        for f in vocab.definitions:
            rdfio.parse(g, f, format="turtle")
        return g, None
    rule_files = {Path(p).resolve() for p in paths}
    for iri, (path, graph) in found.items():
        if Path(path).resolve() not in rule_files:
            g += graph
    return g, found


def used_terms(ds: Dataset) -> set:
    out = set()
    for s, p, o, _ in ds.quads():
        # An imported ontology's IRI is not a term, even one that falls in a checked namespace.
        for t in (s, p) if p == OWL.imports else (s, p, o):
            if isinstance(t, Literal) and t.datatype is not None:
                t = t.datatype
            if isinstance(t, URIRef) and any(str(t).startswith(n) for n in CHECKED.values()):
                out.add(t)
    return out


def undeclared(terms, vocabulary: Graph) -> list:
    declared = set(vocabulary.subjects(RDF.type, None))
    return [t for t in sorted(terms) if t not in declared]


def shapes_graph(vocab) -> Graph:
    g = Graph()
    for f in vocab.shapes:
        rdfio.parse(g, f, format="turtle")
    return g


def shacl(data: Graph, shapes: Graph, vocabulary: Graph) -> tuple:
    """(conforms, report). The vocabulary is merged in so the shapes see the declarations the
    rules rely on; inference stays off, as in a plain triplestore."""
    from pyshacl import validate
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        conforms, _, text = validate(data + vocabulary, shacl_graph=shapes, inference="none",
                                     allow_warnings=True)
    return conforms, text


def empty_interface(ds: Dataset, vocab) -> list:
    """The rules queries/empty_interface.rq flags: an R that shares nothing with its L."""
    query = vocab.query("empty_interface.rq").read_text()
    copy = Dataset(default_union=True)
    for q in ds.quads():
        copy.add(q)
        # TT-1.4: the query cannot look inside a triple term, so its own triples join its pattern
        for inner in list(rdfio.inner_triples(q[:3]))[1:]:
            copy.add((*inner, q[3]))
    return sorted(str(row[0]) for row in copy.query(query))
