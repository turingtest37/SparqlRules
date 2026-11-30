"""TT-1: triple terms in patterns, under the sparql12 target. What they mean is checked against the
hand-worked tripleTerms/* conformance cases; these tests check the rest: the text in each place TT-1.7
lists, the version label (TGT-1.6), the compiled updates run in the store, the refusals and checks that
walk inside triple terms (TT-1.4), well-formedness (TT-1.8), dependencies (TT-1.6), Fuseki's terms
(BE-3.5), the empty-interface check, and the history. Expected values are worked out by hand."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from rdflib import BNode, Dataset, Literal, URIRef

from sparqlrules import History, RuleBase, RuleError, Runner
from sparqlrules.backends.fuseki import from_json, term_text
from sparqlrules.backends.oxigraph import OxigraphBackend
from sparqlrules.conformance import parse, quads
from sparqlrules.rdfio import TripleTerm
from sparqlrules.run import well_formed
from sparqlrules.validate import empty_interface
from sparqlrules.vocab import locate

SUITE = Path(__file__).resolve().parent.parent / "validation" / "conformance"
EX = "https://example.org/t/"
RDF_REIFIES = URIRef("http://www.w3.org/1999/02/22-rdf-syntax-ns#reifies")

HEAD = f"""@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix ex:   <{EX}> .
@prefix v:    <{EX}var/> .
@prefix :     <{EX}rules/> .
v:r a spat:SparqlVariable ; spat:variableText "?r" .
v:who a spat:SparqlVariable ; spat:variableText "?who" .
v:org a spat:SparqlVariable ; spat:variableText "?org" .
v:p a spat:SparqlVariable ; spat:variableText "?p" .
v:n a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?n" ;
    spat:requiresDatatype xsd:string .
"""


def rule(name, mode="assert", match=None, construct=None, negative=None):
    out = [f':{name} a srul:Rule ; skos:prefLabel "{name}" ; srul:rewriteMode srul:_RewriteMode_{mode} ;',
           f"    srul:hasMatchPattern :{name}_L ; srul:hasConstructPattern :{name}_R"
           + (f" ; srul:hasNegativeCondition :{name}_N ." if negative else " ."),
           f":{name}_L a spat:SparqlPattern . :{name}_L {{ {match} }}",
           f":{name}_R a spat:SparqlPattern . :{name}_R {{ {construct} }}"]
    if negative:
        out.append(f":{name}_N a spat:SparqlPattern . :{name}_N {{ {negative} }}")
    return "\n".join(out) + "\n"


def rb_of(tmp_path, *rules, target="sparql12", extra="", dialect="generic", name="r.trig"):
    f = tmp_path / name
    f.write_text(HEAD + extra + "".join(rules))
    return RuleBase([f], target=target, dialect=dialect)


REIFIED = "v:r rdf:reifies <<( v:who ex:worksFor v:org )>> ."


# -- text (TT-1.7, TGT-1.6) -------------------------------------------------------------------

def test_the_version_label_says_whether_triple_terms_are_used(tmp_path):
    plain = rb_of(tmp_path, rule("A", match="v:who ex:worksFor v:org .", construct="v:who a ex:Staff ."), name="a.trig")
    assert plain.prologue().startswith('VERSION "1.2-basic"\n')
    tt = rb_of(tmp_path, rule("B", match=REIFIED, construct="v:who ex:worksFor v:org ."), name="b.trig")
    assert tt.prologue().startswith('VERSION "1.2"\n')
    assert all('\nVERSION "1.2"\n' in t for t in (tt.compile(tt.rules[0]), tt.listing()))


def test_a_triple_term_is_written_in_every_place(tmp_path):
    """WHERE, NOT EXISTS, the INSERT template, the DELETE template, a CONSTRUCT template; `a` for
    rdf:type inside one; a nested one."""
    rb = rb_of(tmp_path,
               rule("Assert", match=REIFIED, construct="v:who ex:said <<( v:who a ex:Staff )>> .",
                    negative="v:p ex:denies <<( v:who ex:worksFor v:org )>> ."),
               rule("Rewrite", mode="rewrite", match="v:p ex:says <<( v:p ex:name \"?n\"^^spat:var )>> .",
                    construct="v:p ex:said <<( v:p ex:name <<( v:p ex:is \"?n\"^^spat:var )>> )>> ."))
    a, w = rb.rules
    text = rb.compile(a)
    assert f"?r rdf:reifies <<( ?who <{EX}worksFor> ?org )>> ." in text
    assert f"?p <{EX}denies> <<( ?who <{EX}worksFor> ?org )>> ." in text.split("NOT EXISTS")[1]
    assert f"?who <{EX}said> <<( ?who a <{EX}Staff> )>> ." in text.split("WHERE")[0]
    assert f"?who <{EX}said> <<( ?who a <{EX}Staff> )>> ." in rb.construct(a)
    rewrite = rb.compile(w)
    assert f"?p <{EX}says> <<( ?p <{EX}name> ?n )>> ." in rewrite.split("INSERT")[0]
    assert f"?p <{EX}said> <<( ?p <{EX}name> <<( ?p <{EX}is> ?n )>> )>> ." in rewrite


def test_the_unpivot_picks_a_triple_term_as_an_expression(tmp_path):
    """EMIT-2.5's several-triple INSERT (generic): the triple term is picked as TRIPLE(...) (TT-1.7)."""
    rb = rb_of(tmp_path, rule("Two", match="v:p a ex:Person ; ex:name \"?n\"^^spat:var .",
                              construct="v:p ex:says <<( v:p ex:name \"?n\"^^spat:var )>> . v:p a ex:Speaker ."))
    text = rb.compile(rb.rules[0])
    assert "VALUES ?__t { 1 2 }" in text
    # R's triples in the order the pattern sorts them: rdf:type first (RB-1)
    assert f"BIND(IF(?__t = 1, <{EX}Speaker>, TRIPLE(?p, <{EX}name>, ?n)) AS ?__o)" in text
    nested = rb_of(tmp_path, rule("Nest", match="v:p a ex:Person .",
                                  construct="v:p ex:said <<( v:p ex:said <<( v:p a ex:Person )>> )>> . v:p a ex:Speaker ."),
                   name="n.trig")
    assert f"TRIPLE(?p, <{EX}said>, TRIPLE(?p, rdf:type, <{EX}Person>))" in nested.compile(nested.rules[0])


@pytest.mark.parametrize("dialect", ["generic", "jena"])
def test_triple_term_cases_run_as_updates_in_the_store(dialect):
    """The compiled updates (generic: EMIT-2.4/2.5, the unpivot included; jena: a plain INSERT), run in
    the store, give each tripleTerms result case's hand-worked expected.trig."""
    ran = 0
    for case in sorted((SUITE / "tripleTerms").iterdir()):
        if not (case / "expected.trig").exists():
            continue
        rb = RuleBase([case / "rules.trig"], dialect=dialect, target="sparql12")
        run = Runner(rb, OxigraphBackend(updates_in_store=True))
        run.load((case / "input.trig").read_text())
        run.run()
        assert quads(run.backend.dataset()) == quads(parse(case / "expected.trig")), case.name
        ran += 1
    assert ran == 5


def test_a_rewrite_deletes_a_triple_holding_a_triple_term(tmp_path):
    rb = rb_of(tmp_path, rule("Move", mode="rewrite", match="v:p ex:says <<( v:p ex:name \"?n\"^^spat:var )>> .",
                              construct="v:p ex:said <<( v:p ex:name \"?n\"^^spat:var )>> ."))
    data = f'<{EX}a> <{EX}says> <<( <{EX}a> <{EX}name> "A" )>> .\n'
    for in_store in (False, True):
        run = Runner(rb, OxigraphBackend(updates_in_store=in_store))
        run.load(data)
        run.run()
        term = TripleTerm(URIRef(EX + "a"), URIRef(EX + "name"), Literal("A"))
        assert set(run.backend.default_graph()) == {(URIRef(EX + "a"), URIRef(EX + "said"), term)}, in_store


# -- refusals and checks inside triple terms (TT-1.4, TT-1.3) ---------------------------------

@pytest.mark.parametrize("construct,error", [
    ("v:who ex:said <<( _:b ex:p v:org )>> .", "contains a blank node; declare a variable"),
    ('v:who ex:said <<( v:who ex:p "?undeclared"^^spat:var )>> .', "has no spat:LiteralVariable declaration"),
    ("v:who ex:said <<( v:who ex:p v:typo )>> .", "in the variables' namespace but not a declared"),
    ("v:who ex:said <<( v:who ex:p v:nobody )>> .", None),
])
def test_checks_walk_inside_triple_terms(tmp_path, construct, error):
    extra = "v:nobody a spat:SparqlVariable ; spat:variableText \"?nobody\" .\n"
    with pytest.raises(RuleError, match=error or "construct pattern reads \\?nobody, which nothing binds"):
        rb_of(tmp_path, rule("A", match=REIFIED, construct=construct), extra=extra)


def test_a_triple_term_is_not_a_oneof_member(tmp_path):
    extra = "v:org spat:oneOf ( <<( ex:a ex:b ex:c )>> ) .\n"
    with pytest.raises(RuleError, match="spat:oneOf member .* is not a constant IRI or literal"):
        rb_of(tmp_path, rule("A", match=REIFIED, construct="v:who ex:worksFor v:org ."), extra=extra)


def test_a_predicate_inside_a_triple_term_takes_no_literal_member(tmp_path):
    extra = 'v:rel a spat:SparqlVariable ; spat:variableText "?rel" ; spat:oneOf ( ex:worksFor "x" ) .\n'
    with pytest.raises(RuleError, match=r"\?rel stands for a property or a graph"):
        rb_of(tmp_path, rule("A", match="v:r rdf:reifies <<( v:who v:rel v:org )>> .",
                             construct="v:who ex:knows v:org ."), extra=extra)


def test_sparql11_refuses_a_triple_term_in_any_pattern(tmp_path):
    for i, (m, c, n) in enumerate([(REIFIED, "v:who ex:worksFor v:org .", None),
                                   ("v:who ex:worksFor v:org .", "v:who ex:said <<( v:who ex:worksFor v:org )>> .", None),
                                   ("v:who ex:worksFor v:org .", "v:who a ex:Staff .",
                                    "v:p ex:denies <<( v:who ex:worksFor v:org )>> .")]):
        with pytest.raises(RuleError, match="holds a triple term, which SPARQL 1.1 cannot express"):
            rb_of(tmp_path, rule("A", match=m, construct=c, negative=n), target="sparql11", name=f"{i}.trig")


def test_items_refuses_a_foreach_pattern_with_a_triple_term(tmp_path):
    extra = ('v:g a spat:SparqlVariable ; spat:variableText "?g" .\n'
             ":Set a srul:RuleSet ; srul:forEach :Items ; srul:orderBy ( v:who ) .\n"
             ":Items a spat:SparqlPattern . :Items { v:g rdf:reifies <<( v:who ex:worksFor ex:acme )>> . }\n"
             ":m a gist:Membership ; gist:isMemberOf :Set ; gist:providesOrderFor :A ; gist:sequence 1 .\n")
    rb = rb_of(tmp_path, rule("A", match="v:who ex:worksFor v:org .", construct="v:who a ex:Staff ."),
               extra="@prefix gist: <https://w3id.org/semanticarts/ns/ontology/gist/> .\n" + extra)
    assert 'VERSION "1.2"' in rb.item_query()
    with pytest.raises(RuleError, match="the srul:forEach pattern holds a triple term, which rdflib cannot query"):
        rb.items(Dataset())


def test_empty_interface_sees_variables_inside_triple_terms(tmp_path):
    rb = rb_of(tmp_path, rule("Shares", match=REIFIED, construct="v:who ex:worksFor v:org ."),
               rule("Nothing", match=REIFIED, construct="ex:a ex:b ex:c ."))
    flagged = empty_interface(rb.ds, locate(SUITE, "14.1.0"))
    assert flagged == [EX + "rules/Nothing"]


# -- run (TT-1.8, TT-1.6, BE-3.5) ---------------------------------------------------------------

def test_well_formed_holds_inside_triple_terms():
    a, p = URIRef(EX + "a"), URIRef(EX + "p")
    assert well_formed((a, p, TripleTerm(a, p, TripleTerm(BNode("b"), p, Literal("x")))), None)
    assert not well_formed((a, p, TripleTerm(Literal("x"), p, a)), None)
    assert not well_formed((a, p, TripleTerm(a, p, TripleTerm(a, Literal("q"), a))), None)


def test_dependencies_key_on_the_outer_predicate_only(tmp_path):
    """A rule writing ?who ex:said <<( ?who ex:worksFor ?org )>> writes ex:said, not ex:worksFor."""
    rb = rb_of(tmp_path,
               rule("Says", match="v:who a ex:Person .", construct="v:who ex:said <<( v:who a ex:Staff )>> ."),
               rule("ReadsSaid", match="v:who ex:said v:org .", construct="v:who a ex:Talker ."),
               rule("ReadsStaff", match="v:who a ex:Staff .", construct="v:who a ex:Employee ."))
    edges = {(a.label, b.label) for a, b in rb.dependency_edges()}
    assert ("Says", "ReadsSaid") in edges
    assert not any("ReadsStaff" in e for e in edges)


def test_fuseki_writes_and_reads_triple_terms():
    t = TripleTerm(URIRef(EX + "a"), URIRef(EX + "p"), TripleTerm(URIRef(EX + "b"), URIRef(EX + "q"), Literal('x"y')))
    assert term_text(t) == f'<<( <{EX}a> <{EX}p> <<( <{EX}b> <{EX}q> "x\\"y" )>> )>>'
    js = {"type": "triple", "value": {
        "subject": {"type": "uri", "value": EX + "a"}, "predicate": {"type": "uri", "value": EX + "p"},
        "object": {"type": "triple", "value": {"subject": {"type": "uri", "value": EX + "b"},
                                               "predicate": {"type": "uri", "value": EX + "q"},
                                               "object": {"type": "literal", "value": 'x"y'}}}}}
    assert from_json(js) == t


def test_a_history_records_triple_terms(tmp_path):
    case = SUITE / "tripleTerms" / "write"
    rb = RuleBase([case / "rules.trig"], target="sparql12")
    now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
    run = Runner(rb, "oxigraph", history=History("urn:example:history:", clock=lambda: now))
    run.load((case / "input.trig").read_text())
    run.run(now=now)
    ds = run.backend.dataset()
    said = {o for _, _, o, _ in ds.quads((None, URIRef("https://example.org/conformance/says"), None, None))}
    assert len(said) == 2 and all(isinstance(o, TripleTerm) for o in said)
    # each written quad is in the change graph the history keeps, triple term and all
    recorded = [q for q in quads(ds) if q[3] is not None and isinstance(q[2], TripleTerm)]
    assert len(recorded) == 2


def test_the_comparison_looks_inside_triple_terms_without_numeric_tolerance():
    """TT-1.10: triple terms that differ only inside differ; a number inside one is compared as a term,
    where a top-level number is compared by datatype and value (CONF-3.3)."""
    a, p = URIRef(EX + "a"), URIRef(EX + "p")
    XSD = "http://www.w3.org/2001/XMLSchema#"
    one_int, one_dec = Literal("1", datatype=URIRef(XSD + "integer")), Literal("1.0", datatype=URIRef(XSD + "decimal"))

    def ds(*objects):
        d = Dataset()
        for o in objects:
            d.add((a, p, o))
        return d

    assert quads(ds(one_dec)) == quads(ds(Literal("1.00", datatype=URIRef(XSD + "decimal"))))   # by value
    assert quads(ds(one_int)) != quads(ds(one_dec))                       # ... within its datatype
    assert quads(ds(TripleTerm(a, p, one_int))) != quads(ds(TripleTerm(a, p, one_dec)))
    assert quads(ds(TripleTerm(a, p, TripleTerm(a, p, a)))) != quads(ds(TripleTerm(a, p, TripleTerm(a, p, p))))
    assert quads(ds(TripleTerm(a, p, one_int))) == quads(ds(TripleTerm(a, p, Literal(1))))


def test_a_foreach_item_may_be_a_triple_term(tmp_path):
    """TT-1.7: an item variable bound to a triple term goes into the rule's VALUES row as <<( … )>>; the
    runner reads the items through its backend (RB-4.20). Expected by hand: each claim's reifier is
    marked once, in the order of the items."""
    extra = ("@prefix gist: <https://w3id.org/semanticarts/ns/ontology/gist/> .\n"
             'v:t a spat:SparqlVariable ; spat:variableText "?t" .\n'
             ":Set a srul:RuleSet ; srul:forEach :Items ; srul:orderBy ( v:r ) .\n"
             ":Items a spat:SparqlPattern . :Items { v:r rdf:reifies v:t . }\n"
             ":m a gist:Membership ; gist:isMemberOf :Set ; gist:providesOrderFor :Mark ; gist:sequence 1 .\n")
    rb = rb_of(tmp_path, rule("Mark", match="v:r rdf:reifies v:t .", construct="v:r ex:checked v:t ."), extra=extra)
    data = (f"<{EX}c1> <{RDF_REIFIES}> <<( <{EX}ann> <{EX}worksFor> <{EX}acme> )>> .\n"
            f"<{EX}c2> <{RDF_REIFIES}> <<( <{EX}bob> <{EX}worksFor> <{EX}acme> )>> .\n")
    run = Runner(rb, OxigraphBackend())
    run.load(data)
    items = run.items()
    assert [i["?r"] for i in items] == [URIRef(EX + "c1"), URIRef(EX + "c2")]
    assert all(isinstance(i["?t"], TripleTerm) for i in items)
    assert f'<<( <{EX}ann> <{EX}worksFor> <{EX}acme> )>>' in rb.compile(rb.rules[0], items[0])
    run.run()
    checked = set(run.backend.default_graph().triples((None, URIRef(EX + "checked"), None)))
    assert checked == {(URIRef(EX + "c1"), URIRef(EX + "checked"),
                        TripleTerm(URIRef(EX + "ann"), URIRef(EX + "worksFor"), URIRef(EX + "acme"))),
                       (URIRef(EX + "c2"), URIRef(EX + "checked"),
                        TripleTerm(URIRef(EX + "bob"), URIRef(EX + "worksFor"), URIRef(EX + "acme")))}


@pytest.mark.parametrize("target", ["sparql11", "sparql12"])
def test_a_text_writing_a_triple_term_item_announces_version_1_2(tmp_path, target):
    """TGT-1.6, F-33: the rules hold no triple term, but an item does. A text that writes the item
    starts with VERSION "1.2", under sparql11 too; one that does not write it is as before; the
    runner, which takes the item as bindings on rdflib, still runs (expected by hand: c1 checked)."""
    extra = ("@prefix gist: <https://w3id.org/semanticarts/ns/ontology/gist/> .\n"
             'v:t a spat:SparqlVariable ; spat:variableText "?t" .\n'
             ":Set a srul:RuleSet ; srul:forEach :Items ; srul:orderBy ( v:r ) .\n"
             ":Items a spat:SparqlPattern . :Items { v:r rdf:reifies v:t . }\n"
             ":m a gist:Membership ; gist:isMemberOf :Set ; gist:providesOrderFor :Mark ; gist:sequence 1 .\n")
    rb = rb_of(tmp_path, rule("Mark", match="v:r rdf:reifies v:t .", construct="v:r ex:checked v:t ."),
               extra=extra, target=target)
    tt = TripleTerm(URIRef(EX + "ann"), URIRef(EX + "worksFor"), URIRef(EX + "acme"))
    item = {"?r": URIRef(EX + "c1"), "?t": tt}
    r = rb.rules[0]
    for text in (rb.compile(r, item), rb.select(r, item)[0], rb.construct(r, item), rb.script(item)):
        assert '\nVERSION "1.2"\n' in "\n" + text and f"<<( <{EX}ann> <{EX}worksFor> <{EX}acme> )>>" in text
    plain = {"?r": URIRef(EX + "c1"), "?t": URIRef(EX + "x")}
    before = 'VERSION "1.2-basic"\n' if target == "sparql12" else ""
    assert rb.prologue(item=plain) == rb.prologue() and rb.prologue().startswith(before or "PREFIX")
    if target == "sparql11":
        run = Runner(rb, "rdflib")
        run.load(f"<{EX}c1> <{RDF_REIFIES}> <<( <{EX}ann> <{EX}worksFor> <{EX}acme> )>> .\n")
        run.run()
        assert set(run.backend.default_graph().triples((None, URIRef(EX + "checked"), None))) == \
            {(URIRef(EX + "c1"), URIRef(EX + "checked"), tt)}


def test_a_predicate_variable_beside_a_triple_term_could_be_any_property(tmp_path):
    """TT-1.6: the triple ?p ex:says <<( … )>> mentions ?p but holds a triple term, which the reference
    query cannot hold, so it narrows nothing; the rule still loads and orders (?p is ANY)."""
    extra = 'v:rel a spat:SparqlVariable ; spat:variableText "?rel" .\n'
    rb = rb_of(tmp_path,
               rule("Copy", match="v:rel ex:says <<( v:who ex:worksFor v:org )>> .",
                    construct="v:who v:rel v:org ."),
               rule("Reads", match="v:who ex:related v:org .", construct="v:who a ex:Linked ."), extra=extra)
    assert ("Copy", "Reads") in {(a.label, b.label) for a, b in rb.dependency_edges()}


ITEMS = ("@prefix gist: <https://w3id.org/semanticarts/ns/ontology/gist/> .\n"
         'v:t a spat:SparqlVariable ; spat:variableText "?t" .\n'
         ":Set a srul:RuleSet ; srul:forEach :Items ; srul:orderBy ( {key} ) .\n"
         ":Items a spat:SparqlPattern . :Items {{ v:r rdf:reifies v:t . }}\n"
         ":m a gist:Membership ; gist:isMemberOf :Set ; gist:providesOrderFor :{rule} ; gist:sequence 1 .\n")
CLAIMS = (f"<{EX}c1> <{RDF_REIFIES}> <<( <{EX}bob> <{EX}worksFor> <{EX}acme> )>> .\n"
          f"<{EX}c2> <{RDF_REIFIES}> <<( <{EX}ann> <{EX}worksFor> <{EX}acme> )>> .\n")


@pytest.mark.parametrize("backend", ["oxigraph", "rdflib"])
def test_a_triple_term_orderby_key_sorts_as_triple_terms_do(tmp_path, backend):
    """RB-4.20 (changed), TT-1.13; TT-1 suspected bug 2: an item key bound to a triple term sorts by its
    components. Expected by hand: <<( ann … )>> before <<( bob … )>>, so c2 before c1."""
    rb = rb_of(tmp_path, rule("Mark", match="v:r rdf:reifies v:t .", construct="v:r ex:checked v:t ."),
               extra=ITEMS.format(key="v:t", rule="Mark"), target="sparql11")
    run = Runner(rb, backend)
    run.load(CLAIMS)
    assert [i["?r"] for i in run.items()] == [URIRef(EX + "c2"), URIRef(EX + "c1")]


def test_rdflib_refuses_a_triple_term_item_written_into_an_aggregation(tmp_path):
    """TGT-1-E3; TT-1 suspected bug 3: rdflib would be sent the item in the text, which it cannot parse.
    oxigraph runs it; expected by hand: c1's statement is cited twice, c2's never."""
    count = (':Count a srul:Rule ; skos:prefLabel "Count" ; srul:rewriteMode srul:_RewriteMode_assert ;\n'
             "  srul:hasMatchPattern :Count_L ; srul:hasConstructPattern :Count_R ;\n"
             "  srul:hasAggregation [ a srul:Aggregation ; srul:aggregateFunction srul:_Aggregate_count ;\n"
             "     srul:aggregatesVariable v:s ; srul:bindsVariable v:k ] .\n"
             ":Count_L a spat:SparqlPattern . :Count_L { v:s ex:cites v:t . }\n"
             ':Count_R a spat:SparqlPattern . :Count_R { v:r ex:citations "?k"^^spat:var . }\n'
             'v:s a spat:SparqlVariable ; spat:variableText "?s" .\n'
             'v:k a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?k" .\n')
    rb = rb_of(tmp_path, count, extra=ITEMS.format(key="v:r", rule="Count"), target="sparql11")
    data = CLAIMS + "".join(f"<{EX}{p}> <{EX}cites> <<( <{EX}bob> <{EX}worksFor> <{EX}acme> )>> .\n"
                            for p in ("p1", "p2"))
    run = Runner(rb, "rdflib")
    run.load(data)
    with pytest.raises(RuleError) as e:
        run.run()
    assert str(e.value) == ("Count: the item binds ?t to a triple term, which the rdflib backend cannot read in a "
                            "query; run it on oxigraph or fuseki")
    run = Runner(rb, "oxigraph")
    run.load(data)
    run.run()
    got = {(s, o.toPython()) for s, _, o in run.backend.default_graph().triples((None, URIRef(EX + "citations"), None))}
    assert got == {(URIRef(EX + "c1"), 2)}


def test_only_a_written_triple_term_item_announces_version_1_2(tmp_path):
    """TGT-1.6, F-33 (review N-1): the item holds a triple term (?t) that this rule does not use, so its VALUES
    row writes only ?r and its texts stay SPARQL 1.1; rdflib then runs the aggregating rule. Expected by hand:
    c1 is cited twice, c2 never."""
    count = (':Count a srul:Rule ; skos:prefLabel "Count" ; srul:rewriteMode srul:_RewriteMode_assert ;\n'
             "  srul:hasMatchPattern :Count_L ; srul:hasConstructPattern :Count_R ;\n"
             "  srul:hasAggregation [ a srul:Aggregation ; srul:aggregateFunction srul:_Aggregate_count ;\n"
             "     srul:aggregatesVariable v:s ; srul:bindsVariable v:k ] .\n"
             ":Count_L a spat:SparqlPattern . :Count_L { v:s ex:cites v:r . }\n"
             ':Count_R a spat:SparqlPattern . :Count_R { v:r ex:citations "?k"^^spat:var . }\n'
             'v:s a spat:SparqlVariable ; spat:variableText "?s" .\n'
             'v:k a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?k" .\n')
    rb = rb_of(tmp_path, count, extra=ITEMS.format(key="v:r", rule="Count"), target="sparql11")
    item = {"?r": URIRef(EX + "c1"), "?t": TripleTerm(URIRef(EX + "bob"), URIRef(EX + "worksFor"), URIRef(EX + "acme"))}
    r = rb.rules[0]
    for text in (rb.compile(r, item), rb.select(r, item)[0], rb.construct(r, item), rb.script(item)):
        assert "VERSION" not in text and "<<(" not in text
    data = CLAIMS + "".join(f"<{EX}{p}> <{EX}cites> <{EX}c1> .\n" for p in ("p1", "p2"))
    run = Runner(rb, "rdflib")
    run.load(data)
    run.run()
    got = {(s, o.toPython()) for s, _, o in run.backend.default_graph().triples((None, URIRef(EX + "citations"), None))}
    assert got == {(URIRef(EX + "c1"), 2)}
