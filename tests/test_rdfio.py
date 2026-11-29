"""TT-1.9, TT-1.12, TT-1.13: reading files with rdflib's parser, and with pyoxigraph only for what rdflib
cannot read (RDF 1.2). Expected values are worked out by hand from the texts below; the rdflib path is
checked against rdflib's own parser, which it must match exactly."""

from pathlib import Path

import pyoxigraph as ox
import pytest
from rdflib import BNode, Dataset, Graph, Literal, URIRef
from rdflib.compare import to_isomorphic
from rdflib.namespace import XSD

from sparqlrules import RuleBase, RuleError
from sparqlrules.rdfio import TripleTerm, atoms, has_triple_term, parse

ROOT = Path(__file__).resolve().parent.parent
EX = "https://example.org/"


def U(x):
    return URIRef(EX + x)


def by_graph(ds):
    out = {}
    for s, p, o, c in ds.quads((None, None, None, None)):
        out.setdefault(str(getattr(c, "identifier", c)), Graph()).add((s, p, o))
    return {k: to_isomorphic(v) for k, v in out.items()}


# -- the rdflib path (TT-1.12) ---------------------------------------------------------------------

RDF11 = f"""PREFIX ex: <{EX}>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
ex:g {{ ex:a ex:p "x"^^xsd:string , "y" , "z"@EN ; ex:q [ ex:r 1 ] . }}
ex:b ex:p _:n . _:n ex:p ex:b .
"""


@pytest.mark.parametrize("cls", [Dataset, Graph])
@pytest.mark.parametrize("path", ["validation/conformance/assert/basic/rules.trig", "examples/example_rule.trig",
                                  "ontologies/SparqlRulesShapes.ttl"])
def test_a_file_rdflib_reads_reads_as_rdflib_reads_it(path, cls):
    """Same triples, graphs, blank-node structure and prefixes, in the same order (TT-1.12)."""
    fmt = "turtle" if path.endswith(".ttl") else "trig"
    ours, theirs = parse(cls(), ROOT / path, format=fmt), cls().parse(str(ROOT / path), format=fmt)
    if cls is Dataset:
        assert by_graph(ours) == by_graph(theirs)
    else:
        assert to_isomorphic(ours) == to_isomorphic(theirs)
    assert list(ours.namespaces()) == list(theirs.namespaces())


def test_rdflib_keeps_an_explicit_string_type_and_the_tag_case():
    ds = parse(Dataset(), data=RDF11, format="trig")
    objects = {o for o in ds.graph(U("g")).objects(U("a"), U("p"))}
    assert objects == {Literal("x", datatype=XSD.string), Literal("y"), Literal("z", lang="EN")}
    assert any(o.language == "EN" for o in objects if isinstance(o, Literal))


def test_files_parsed_into_one_dataset_bind_prefixes_as_rdflib_does():
    files = [ROOT / "validation/conformance/assert/basic/rules.trig", ROOT / "examples/example_rule.trig"]
    ours, theirs = Dataset(), Dataset()
    for f in files:
        parse(ours, f, format="trig")
        theirs.parse(str(f), format="trig")
    assert list(ours.namespaces()) == list(theirs.namespaces())
    assert by_graph(ours) == by_graph(theirs)


def test_a_file_neither_parser_reads_raises_rdflibs_exception():
    with pytest.raises(Exception) as ours:
        parse(Dataset(), data="ex:a ex:b .", format="trig")
    with pytest.raises(Exception) as theirs:
        Dataset().parse(data="ex:a ex:b .", format="trig")
    assert type(ours.value) is type(theirs.value) and str(ours.value) == str(theirs.value)


def test_a_failed_parse_leaves_the_graph_as_it_was():
    ds = parse(Dataset(), data=f"<{EX}a> <{EX}b> <{EX}c> .", format="trig")
    with pytest.raises(Exception):
        parse(ds, data=f"<{EX}d> <{EX}e> <{EX}f> . this is not TriG", format="trig")
    assert set(ds.quads((None, None, None, None))) == {(U("a"), U("b"), U("c"), ds.default_graph.identifier)}


def test_only_the_four_formats_and_one_source():
    with pytest.raises(ValueError, match="not 'xml'"):
        parse(Graph(), data="", format="xml")
    with pytest.raises(ValueError, match="not both"):
        parse(Graph(), "x.ttl", data="", format="turtle")


# -- the pyoxigraph path (TT-1.12) ----------------------------------------------------------------

RDF12 = f"""PREFIX ex: <{EX}>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
ex:g {{ ex:r <http://www.w3.org/1999/02/22-rdf-syntax-ns#reifies> <<( ex:a ex:p "x"^^xsd:string )>> . }}
<< ex:a ex:says <<( ex:b ex:p "z"@EN )>> ~ ex:r2 >> ex:source _:s .
_:s ex:p _:s .
"""


def test_rdf12_falls_back_to_pyoxigraph_and_holds_triple_terms():
    ds = parse(Dataset(), data=RDF12, format="trig")
    reified = set(ds.graph(U("g")).objects(U("r"), None))
    # an explicit xsd:string reads as a plain literal on this path (TT-1.12)
    assert reified == {TripleTerm(U("a"), U("p"), Literal("x"))}
    nested = set(ds.default_graph.objects(U("r2"), URIRef("http://www.w3.org/1999/02/22-rdf-syntax-ns#reifies")))
    # nested, and the language tag lowercased
    assert nested == {TripleTerm(U("a"), U("says"), TripleTerm(U("b"), U("p"), Literal("z", lang="en")))}
    (s,) = set(ds.default_graph.objects(U("r2"), U("source")))
    assert isinstance(s, BNode) and (s, U("p"), s) in ds.default_graph
    assert ("ex", URIRef(EX)) in list(ds.namespaces())


def test_rdf12_into_a_graph_and_from_a_file(tmp_path):
    f = tmp_path / "t.ttl"
    f.write_text(f"PREFIX ex: <{EX}>\nex:a ex:p <<( ex:b ex:q <rel> )>> .\n")
    g = parse(Graph(), f, format="turtle")
    # a relative IRI resolves against the file, as rdflib resolves it
    assert set(g) == {(U("a"), U("p"), TripleTerm(U("b"), U("q"), URIRef(f.absolute().as_uri().rsplit("/", 1)[0] + "/rel")))}


def test_blank_nodes_are_fresh_per_parse():
    a = parse(Dataset(), data="_:x <http://e/p> <<( <http://e/a> <http://e/b> <http://e/c> )>> .", format="trig")
    b = parse(a, data="_:x <http://e/p> <<( <http://e/a> <http://e/b> <http://e/d> )>> .", format="trig")
    assert len({s for s, *_ in b.quads((None, None, None, None))}) == 2


def test_a_directional_language_tag_is_refused():
    with pytest.raises(ValueError, match="directional language tag"):
        parse(Graph(), data='<http://e/a> <http://e/p> "x"@en--ltr .', format="turtle")


@pytest.mark.parametrize("fmt", ["nt", "nquads"])
def test_line_formats_with_triple_terms(fmt):
    line = '<http://e/a> <http://e/p> <<( <http://e/b> <http://e/q> "1"^^<http://www.w3.org/2001/XMLSchema#integer> )>>'
    g = parse(Dataset() if fmt == "nquads" else Graph(), data=line + (" <http://e/g> .\n" if fmt == "nquads" else " .\n"), format=fmt)
    (o,) = {q[2] for q in (g.quads((None, None, None, None)) if fmt == "nquads" else g)}
    assert o == TripleTerm(URIRef("http://e/b"), URIRef("http://e/q"), Literal(1))


# -- TripleTerm (TT-1.13) -------------------------------------------------------------------------

def test_triple_term_equality_hash_and_parts():
    t = TripleTerm(U("a"), U("p"), Literal("x"))
    assert t == TripleTerm(U("a"), U("p"), Literal("x")) and hash(t) == hash(TripleTerm(U("a"), U("p"), Literal("x")))
    assert t != (U("a"), U("p"), Literal("x")) and t != TripleTerm(U("a"), U("p"), Literal("y"))
    assert (t.s, t.p, t.o) == (U("a"), U("p"), Literal("x"))
    assert len({t, TripleTerm(U("a"), U("p"), Literal("x"))}) == 1


def test_triple_term_n3_and_order():
    g = Graph()
    g.bind("ex", EX)
    t = TripleTerm(U("a"), U("p"), TripleTerm(U("b"), U("q"), Literal("x")))
    assert t.n3() == f'<<( <{EX}a> <{EX}p> <<( <{EX}b> <{EX}q> "x" )>> )>>'
    assert t.n3(g.namespace_manager) == '<<( ex:a ex:p <<( ex:b ex:q "x" )>> )>>'
    u = TripleTerm(U("a"), U("a"), U("a"))
    mixed = [t, Literal("x"), U("a"), BNode("b"), u]
    # after blank nodes and IRIs, before literals (rdflib sorts literals last); by components among them
    assert sorted(mixed) == [BNode("b"), U("a"), u, t, Literal("x")]
    assert sorted(mixed, reverse=True) == [Literal("x"), t, u, U("a"), BNode("b")]
    assert t < Literal("x") and Literal("x") > t and U("a") < t and t > U("a") and BNode("b") < t


def test_atoms_walks_into_triple_terms():
    t = (U("s"), U("p"), TripleTerm(U("a"), U("b"), TripleTerm(U("c"), U("d"), Literal("e"))))
    assert list(atoms(t)) == [U("s"), U("p"), U("a"), U("b"), U("c"), U("d"), Literal("e")]
    assert has_triple_term(t) and not has_triple_term((U("s"), U("p"), U("o")))


@pytest.mark.parametrize("fmt,oxf", [("trig", ox.RdfFormat.TRIG), ("nquads", ox.RdfFormat.N_QUADS)])
def test_rdflib_serializes_triple_terms_and_they_read_back(fmt, oxf):
    ds = parse(Dataset(), data=RDF12, format="trig")
    text = ds.serialize(format=fmt)
    assert "<<(" in text
    assert len(list(ox.parse(input=text.encode(), format=oxf))) == len(set(ds.quads((None, None, None, None))))
    assert by_graph(parse(Dataset(), data=text, format=fmt)) == by_graph(ds)


# -- rule files (TT-1, Implementation map; RB-6.124) ---------------------------------------------

RULES = """@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix ex:   <https://example.org/> .
@prefix v:    <https://example.org/var/> .
@prefix :     <https://example.org/rules/> .
:Trust a srul:Rule ; skos:prefLabel "Trust" ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :L ; srul:hasConstructPattern :R .
:L a spat:SparqlPattern . :L { v:r rdf:reifies <<( v:who ex:worksFor v:org )>> . }
:R a spat:SparqlPattern . :R { v:who ex:worksFor v:org . }
v:r a spat:SparqlVariable ; spat:variableText "?r" .
v:who a spat:SparqlVariable ; spat:variableText "?who" .
v:org a spat:SparqlVariable ; spat:variableText "?org" .
"""


def test_a_rule_file_with_a_triple_term_loads_and_is_refused_under_sparql11(tmp_path):
    f = tmp_path / "rules.trig"
    f.write_text(RULES)
    with pytest.raises(RuleError, match=r"Trust: pattern https://example.org/rules/L holds a triple term, "
                                        r"which SPARQL 1\.1 cannot express; use target sparql12 or srl"):
        RuleBase([f])
    text = RuleBase([f], target="sparql12").listing()          # TT-1.7, TGT-1.6
    assert 'VERSION "1.2"' in text and "?r rdf:reifies <<( ?who <https://example.org/worksFor> ?org )>> ." in text
