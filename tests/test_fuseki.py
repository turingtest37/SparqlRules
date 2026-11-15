"""The fuseki backend's own behaviour, on the dataset at $SPARQLRULES_FUSEKI_TEST (skipped
without one). The conformance suite and the backend-parametrized tests cover running rules."""

import os

import pytest
from rdflib import Literal, URIRef
from rdflib.namespace import XSD

from sparqlrules.backends import ALL, StoreError, make_backend
from sparqlrules.backends.fuseki import TEST_ENV, FusekiBackend, scratch, term_text

pytestmark = pytest.mark.skipif(not os.environ.get(TEST_ENV), reason=f"${TEST_ENV} is not set")

EX = "https://example.org/f/"
S, P, G = URIRef(EX + "s"), URIRef(EX + "p"), URIRef(EX + "g")


@pytest.fixture
def be():
    return scratch()


def test_terms_survive_the_round_trip(be):
    lits = [Literal('quote " backslash \\ newline\n tab\t'), Literal("chat", lang="fr"),
            Literal("é ☃"), Literal("2024-01-02", datatype=XSD.date), Literal(URIRef(EX + "x"))]
    quads = {(S, P, o, g) for o in lits for g in (None, G)}
    assert be.apply(set(), quads) == len(quads)
    assert be.existing(quads) == quads
    assert {(s, p, o, None) for s, p, o in be.default_graph()} == {q for q in quads if q[3] is None}


def test_existing_answers_for_the_quad_as_asked(be):
    """TDB2 keeps a decimal by value (2.50 comes back as 2.5); the check still finds it."""
    q = (S, P, Literal("2.50", datatype=XSD.decimal), G)
    be.apply(set(), {q})
    assert be.existing({q}) == {q}
    assert be.apply(set(), {q}) == 0


def test_apply_is_one_delete_insert(be):
    a, b, c = ((S, P, Literal(n), G) for n in (1, 2, 3))
    be.apply(set(), {a, b})
    # b is deleted and inserted, so it stays; c is not there, so deleting it changes nothing
    assert be.apply({a, b, c}, {b}) == 1
    assert be.existing({a, b, c}) == {b}


def test_updates_wait_for_the_next_read(be):
    be.update(f"INSERT DATA {{ GRAPH <{G}> {{ <{S}> <{P}> 1 }} }}")
    be.update(f"INSERT DATA {{ GRAPH <{G}> {{ <{S}> <{P}> 2 }} }}")
    assert len(be._pending) == 2                      # held back ...
    assert be.count(G) == 2                           # ... and sent before the read
    assert not be._pending


def test_a_failing_batch_names_its_updates(be):
    be.update("# Rule one\nINSERT DATA { <urn:a> <urn:b> <urn:c> }")
    be.update("# Rule two\nINSERT DATA { this is not SPARQL }")
    with pytest.raises(StoreError, match="none of which was applied: # Rule one; # Rule two"):
        be.flush()
    assert be.count(ALL) == 0                         # the request is one transaction


def test_select_binds_with_a_values_clause(be):
    be.apply(set(), {(S, P, Literal(1), None), (URIRef(EX + "t"), P, Literal(2), None)})
    rows = be.select("SELECT ?s ?o WHERE { ?s ?p ?o }", ["?s", "?o"], {"?s": S})
    assert rows == [{"?s": S, "?o": Literal(1)}]


def test_make_backend_takes_the_url():
    be = make_backend("fuseki:http://127.0.0.1:1/x/")
    assert isinstance(be, FusekiBackend) and be.url == "http://127.0.0.1:1/x"
    with pytest.raises(StoreError, match="not reachable"):
        be.count(None)


def test_term_text_is_ntriples():
    assert term_text(Literal("a\nb")) == '"a\\nb"'
    assert term_text(Literal("1", datatype=XSD.integer)) == f'"1"^^<{XSD.integer}>'
    assert term_text(Literal("x", datatype=XSD.string)) == '"x"'


def test_sparql12_updates_go_in_one_request(be):
    """BE-3.16: two compiled sparql12 updates, each with its VERSION and PREFIX lines, joined by ';' in
    one request, both applied."""
    head = 'VERSION "1.2-basic"\nPREFIX ex: <https://example.org/f/>\n'
    be.update(f"# Rule one\n{head}INSERT DATA {{ GRAPH ex:g {{ ex:s ex:p 1 }} }}")
    be.update(f"# Rule two\n{head}INSERT DATA {{ GRAPH ex:g {{ ex:s ex:p 2 }} }}")
    assert len(be._pending) == 2
    assert be.count(G) == 2
