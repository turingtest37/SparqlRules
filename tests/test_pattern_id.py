"""VOC-1.22: a pattern's identifier, gist:idText, read in a match pattern. What the rules mean is
checked against hand-worked references by the patternId/* conformance cases. These tests check
the rest:
- the Python API (RB-1.22, RB-3.24);
- the compiled text (EMIT-1.22);
- the refusal in a srul:forEach pattern (RB-6.118);
- that an identifier triple reads no graph for rule order (RB-4);
- the result cases run as updates in the store, in both dialects.

Expected values are worked out by hand from the rules and data below."""

from pathlib import Path

import pytest
from rdflib import Literal

from sparqlrules import RuleBase, RuleError, Runner
from sparqlrules.backends.oxigraph import OxigraphBackend
from sparqlrules.conformance import parse, quads

SUITE = Path(__file__).resolve().parent.parent / "validation" / "conformance" / "patternId"
EX = "https://example.org/conformance/"

HEAD = f"""@prefix xsd:   <http://www.w3.org/2001/XMLSchema#> .
@prefix gist:  <https://w3id.org/semanticarts/ns/ontology/gist/> .
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix ex:    <{EX}> .
@prefix v:     <{EX}var/> .
@prefix :      <{EX}rules/> .
v:p a spat:SparqlVariable ; spat:variableText "?p" .
v:by a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?by" ;
    spat:requiresDatatype xsd:string .
"""

TAG = """
:Tag a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ; srul:hasMatchPattern :Tag_L ;
    srul:hasConstructPattern :Tag_R .
:Tag_L a spat:SparqlPattern ; gist:idText "tagger" ; srul:inGraph ex:people .
:Tag_R a spat:SparqlPattern .
:Tag_L { :Tag_L gist:idText "?by"^^spat:var . v:p a ex:Person . }
:Tag_R { v:p ex:taggedBy "?by"^^spat:var . }
"""


def rules(tmp_path, body, dialect="generic", name="r.trig"):
    f = tmp_path / name
    f.write_text(HEAD + body)
    return RuleBase([f], dialect=dialect)


def test_pattern_id_python_api(tmp_path):
    """RB-1.22: pattern_ids holds each pattern's identifier; RB-3.24: Rule.pattern_ids maps the
    variable to it, and the identifier triple is gone from the match pattern."""
    rb = rules(tmp_path, TAG)
    assert rb.pattern_ids == {rb.rules[0].match[0].iri: Literal("tagger")}
    r = rb.rules[0]
    assert r.pattern_ids == {"?by": Literal("tagger")}
    assert [str(p) for _, p, _ in r.match[0].triples] == ["http://www.w3.org/1999/02/22-rdf-syntax-ns#type"]
    assert "?by" in rb.rule_vars(r)


@pytest.mark.parametrize("dialect", ["generic", "jena", "allegrograph"])
def test_pattern_id_text(tmp_path, dialect):
    """EMIT-1.22: one VALUES line holding the identifier, no datatype FILTER for it, and the
    identifier triple written nowhere in the WHERE body."""
    rb = rules(tmp_path, TAG, dialect=dialect)
    text = rb.compile(rb.rules[0])
    where = text.split("WHERE", 1)[1]
    assert where.count('VALUES ?by { "tagger" }') == 1
    assert "idText" not in where
    assert "DATATYPE(?by)" not in text


def test_pattern_id_in_for_each_is_refused(tmp_path):
    """RB-6.118: the srul:forEach pattern cannot read a pattern's identifier."""
    with pytest.raises(RuleError, match="the srul:forEach pattern reads the gist:idText of .*Item; "
                                         "a pattern's identifier is read only in a match pattern"):
        rules(tmp_path, TAG + """
:Set a srul:RuleSet ; srul:forEach :Item ; srul:orderBy ( v:by ) .
:Item a spat:SparqlPattern ; gist:idText "items" .
:Item { :Item gist:idText "?by"^^spat:var . }
:M a gist:OrderedMember ; gist:isMemberOf :Set ; gist:providesOrderFor :Tag ; gist:sequence 1 .
""")


def test_identifier_triple_reads_no_graph(tmp_path):
    """RB-3.24, RB-4: an identifier triple reads no graph. :Tag reads its identifier through a
    pattern scoped to ex:log, which :Log, later in the set, writes gist:idText into. Matched in
    the data, that would be a read of a later rule's output and refused; answered from the rule
    base, it reads nothing there, and the pattern holding only it is dropped."""
    rb = rules(tmp_path, """
:Set a srul:RuleSet .
:M1 a gist:OrderedMember ; gist:isMemberOf :Set ; gist:providesOrderFor :Tag ; gist:sequence 1 .
:M2 a gist:OrderedMember ; gist:isMemberOf :Set ; gist:providesOrderFor :Log ; gist:sequence 2 .
:Tag a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ; srul:hasMatchPattern :Tag_Id , :Tag_L ;
    srul:hasConstructPattern :Tag_R .
:Tag_Id a spat:SparqlPattern ; gist:idText "tagger" ; srul:inGraph ex:log .
:Tag_L a spat:SparqlPattern ; srul:inGraph ex:people .
:Tag_R a spat:SparqlPattern .
:Tag_Id { :Tag_Id gist:idText "?by"^^spat:var . }
:Tag_L { v:p a ex:Person . }
:Tag_R { v:p ex:taggedBy "?by"^^spat:var . }
:Log a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ; srul:hasMatchPattern :Log_L ;
    srul:hasConstructPattern :Log_R .
:Log_L a spat:SparqlPattern ; srul:inGraph ex:people .
:Log_R a spat:SparqlPattern ; srul:inGraph ex:log .
:Log_L { v:p a ex:Person . }
:Log_R { v:p gist:idText "logged" . }
""")
    tag = rb.rules[0]
    assert [str(p.iri) for p in tag.match] == [EX + "rules/Tag_L"]
    assert not any(str(g) == EX + "log" for g, _ in tag.reads)


@pytest.mark.parametrize("dialect", ["generic", "jena"])
def test_pattern_id_update_in_store(dialect):
    """The result cases, run as updates in the store, give each case's hand-worked expected.trig
    (the conformance runner reaches the update text only on Fuseki)."""
    ran = 0
    for case in sorted(SUITE.iterdir()):
        if not (case / "expected.trig").exists():
            continue
        rb = RuleBase([case / "rules.trig"], dialect=dialect)
        run = Runner(rb, OxigraphBackend(updates_in_store=True))
        run.load((case / "input.trig").read_text())
        run.run()
        assert quads(run.backend.dataset()) == quads(parse(case / "expected.trig")), case.name
        ran += 1
    assert ran == 7
