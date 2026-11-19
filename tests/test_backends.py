"""BE-1.16, BE-1.17, BE-1.3: a backend's delta and write, and apply as the two together, on every
runnable backend (fuseki too with $SPARQLRULES_FUSEKI_TEST). The expected sets are worked out by
hand from the quads below."""

import pytest
from rdflib import URIRef

from sparqlrules.backends import make_backend, runnable

E = "http://example.org/"
G = URIRef(E + "g")


def q(s, o, g=G):
    return (URIRef(E + s), URIRef(E + "p"), URIRef(E + o), g)


HELD = {q("a", "1"), q("b", "1"), q("c", "1", None)}
# delete a (held), b (held, but also inserted), x (not held); insert b, c (held), d (new)
GONE = {q("a", "1"), q("b", "1"), q("x", "1")}
ADDED = {q("b", "1"), q("c", "1", None), q("d", "1")}


def fresh(backend):
    be = make_backend(backend)
    be.write(set(), set(HELD))
    return be


def held(be) -> set:
    rows = be.select("SELECT ?s ?p ?o ?g WHERE { { ?s ?p ?o } UNION { GRAPH ?g { ?s ?p ?o } } }",
                     ["?s", "?p", "?o", "?g"], {})
    return {(r["?s"], r["?p"], r["?o"], r.get("?g")) for r in rows}


@pytest.mark.parametrize("backend", runnable())
def test_delta_is_the_net_change_and_writes_nothing(backend):
    """BE-1.16: removed = what is held and deleted but not inserted; inserted = what is not held."""
    be = fresh(backend)
    removed, inserted = be.delta(GONE, ADDED)
    assert removed == {q("a", "1")}
    assert inserted == {q("d", "1")}
    assert held(be) == HELD


@pytest.mark.parametrize("backend", runnable())
def test_write_is_unconditional(backend):
    """BE-1.17: write removes and adds exactly what it is given."""
    be = fresh(backend)
    be.write({q("a", "1")}, {q("d", "1"), q("e", "1", None)})
    assert held(be) == {q("b", "1"), q("c", "1", None), q("d", "1"), q("e", "1", None)}


@pytest.mark.parametrize("backend", runnable())
def test_apply_is_delta_then_write(backend):
    """BE-1.3: the same state and count as one DELETE/INSERT: b stays, a goes, d comes."""
    be = fresh(backend)
    assert be.apply(GONE, ADDED) == 2
    assert held(be) == {q("b", "1"), q("c", "1", None), q("d", "1")}
