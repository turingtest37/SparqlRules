"""The declared order of a rule set (RB-5.8): a srul:ToFixpoint set accepts a cascade, a later rule
feeding an earlier one through its match patterns (F-16), and refuses what a repeated pass would get wrong."""

import pytest
from rdflib import URIRef

from sparqlrules import RuleBase, RuleError, Runner
from sparqlrules.backends import runnable

HEAD = """
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix gist: <https://w3id.org/semanticarts/ns/ontology/gist/> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
@prefix ex:   <https://example.org/t/> .
@prefix v:    <https://example.org/t/var/> .
@prefix :     <https://example.org/t/rules/> .
v:s a spat:SparqlVariable ; spat:variableText "?s" .
v:o a spat:SparqlVariable ; spat:variableText "?o" .
:Set a srul:RuleSet ; srul:strategy srul:{strategy} {limit}.
:Set_1 a gist:OrderedMember ; gist:isMemberOf :Set ; gist:providesOrderFor :A ; gist:sequence 1 .
:Set_2 a gist:OrderedMember ; gist:isMemberOf :Set ; gist:providesOrderFor :B ; gist:sequence 2 .
"""

#  A (sequence 1) reads ex:b, which B (sequence 2) adds.
CASCADE = """
:A a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasMatchPattern :A_L ; srul:hasConstructPattern :A_R .
:A_L a spat:SparqlPattern . :A_R a spat:SparqlPattern .
:A_L { v:s ex:b v:o . }
:A_R { v:s ex:c v:o . }
:B a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasMatchPattern :B_L ; srul:hasConstructPattern :B_R .
:B_L a spat:SparqlPattern . :B_R a spat:SparqlPattern .
:B_L { v:s ex:a v:o . }
:B_R { v:s ex:b v:o . }
"""

#  A reads ex:b in a negative condition: its first conclusion, drawn before B ran, would stay.
THROUGH_A_NEGATIVE = """
:A a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasMatchPattern :A_L ; srul:hasNegativeCondition :A_N ; srul:hasConstructPattern :A_R .
:A_L a spat:SparqlPattern . :A_N a spat:SparqlPattern . :A_R a spat:SparqlPattern .
:A_L { v:s ex:a v:o . }
:A_N { v:s ex:b v:o . }
:A_R { v:s ex:lonely v:o . }
:B a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasMatchPattern :B_L ; srul:hasConstructPattern :B_R .
:B_L a spat:SparqlPattern . :B_R a spat:SparqlPattern .
:B_L { v:s ex:a v:o . }
:B_R { v:s ex:b v:o . }
"""

#  B, a rewrite, deletes the ex:status A reads: A's first conclusion would stay.
THROUGH_A_DELETION = """
:A a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasMatchPattern :A_L ; srul:hasConstructPattern :A_R .
:A_L a spat:SparqlPattern . :A_R a spat:SparqlPattern .
:A_L { v:s ex:status ex:Open . }
:A_R { v:s ex:wasOpen ex:Yes . }
:B a srul:Rule ; srul:rewriteMode srul:_RewriteMode_rewrite ; srul:strategy srul:Once ;
    srul:hasMatchPattern :B_L ; srul:hasConstructPattern :B_R .
:B_L a spat:SparqlPattern . :B_R a spat:SparqlPattern .
:B_L { v:s ex:status ex:Open . }
:B_R { v:s ex:status ex:Closed . }
"""

REFUSED = r"runs .*\(sequence 1\) no later than .*\(sequence 2\), whose output it reads"


def rules(tmp_path, body, strategy="ToFixpoint"):
    p = tmp_path / "rules.trig"
    limit = '; srul:maxIterations "5"^^xsd:integer ' if strategy == "ToFixpoint" else ""
    p.write_text(HEAD.replace("{strategy}", strategy).replace("{limit}", limit) + body)
    return RuleBase([p])


def test_a_to_fixpoint_set_accepts_a_cascade(tmp_path):
    """RB-5.8 (F-16): B feeds A, which runs first, through A's match pattern."""
    rb = rules(tmp_path, CASCADE)
    assert [r.iri.split("/")[-1] for r in rb.rules] == ["A", "B"]                      # as declared


@pytest.mark.parametrize("backend", runnable())
def test_the_cascade_reaches_the_fixpoint(tmp_path, backend):
    """RB-5.8, RUN-1.10: the second pass gives A what B added in the first."""
    run = Runner(rules(tmp_path, CASCADE), backend)
    run.load("@prefix ex: <https://example.org/t/> .\nex:s1 ex:a ex:o1 .")
    run.run()
    c = {(str(s), str(o)) for s, p, o in run.backend.dataset().triples((None, URIRef("https://example.org/t/c"), None))}
    assert c == {("https://example.org/t/s1", "https://example.org/t/o1")}


def test_a_once_set_still_refuses_it(tmp_path):
    """RB-5.8: only a srul:ToFixpoint set repeats its pass."""
    with pytest.raises(RuleError, match=REFUSED):
        rules(tmp_path, CASCADE, strategy="Once")


@pytest.mark.parametrize("body", [THROUGH_A_NEGATIVE, THROUGH_A_DELETION], ids=["negative condition", "deletion"])
def test_a_to_fixpoint_set_refuses_what_a_repeated_pass_gets_wrong(tmp_path, body):
    """RB-5.8: through a negative condition, or what a rewrite deletes, the edge is refused as before."""
    with pytest.raises(RuleError, match=REFUSED):
        rules(tmp_path, body)


def test_the_srl_target_still_refuses_a_cascade(tmp_path):
    """RB-5.8, SRL-1.10: the srl target's own order check is unchanged, and refuses the set (RB-6.133)."""
    p = tmp_path / "rules.trig"
    p.write_text(HEAD.replace("{strategy}", "ToFixpoint").replace("{limit}", '; srul:maxIterations "5"^^xsd:integer ')
                 + CASCADE)
    with pytest.raises(RuleError, match=r"rules/A reads what \S*rules/B writes but runs before it"):
        RuleBase([p], target="srl")


#  RB-5.8, RB-6.137 (the review of 2026-11-30): A feeds B, which runs first; downstream of B, C reads B's
#  output in a negative condition, or B deletes what C reads. Declared B, C, A.
DOWNSTREAM_NEGATIVE = """
:B a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasMatchPattern :B_L ; srul:hasConstructPattern :B_R .
:B_L a spat:SparqlPattern . :B_R a spat:SparqlPattern .
:B_L { v:s ex:x v:o . }
:B_R { v:s ex:z v:o . }
:C a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasMatchPattern :C_L ; srul:hasNegativeCondition :C_N ; srul:hasConstructPattern :C_R .
:C_L a spat:SparqlPattern . :C_N a spat:SparqlPattern . :C_R a spat:SparqlPattern .
:C_L { v:s ex:a v:o . }
:C_N { v:s ex:z v:o . }
:C_R { v:s ex:lonely v:o . }
:A a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasMatchPattern :A_L ; srul:hasConstructPattern :A_R .
:A_L a spat:SparqlPattern . :A_R a spat:SparqlPattern .
:A_L { v:s ex:a v:o . }
:A_R { v:s ex:x v:o . }
"""
DOWNSTREAM_DELETION = """
:B a srul:Rule ; srul:rewriteMode srul:_RewriteMode_rewrite ; srul:strategy srul:Once ;
    srul:hasMatchPattern :B_L ; srul:hasConstructPattern :B_R .
:B_L a spat:SparqlPattern . :B_R a spat:SparqlPattern .
:B_L { v:s ex:x v:o . v:s ex:y v:o . }
:B_R { v:s ex:x v:o . }
:C a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasMatchPattern :C_L ; srul:hasConstructPattern :C_R .
:C_L a spat:SparqlPattern . :C_R a spat:SparqlPattern .
:C_L { v:s ex:y v:o . }
:C_R { v:s ex:w v:o . }
:A a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasMatchPattern :A_L ; srul:hasConstructPattern :A_R .
:A_L a spat:SparqlPattern . :A_R a spat:SparqlPattern .
:A_L { v:s ex:a v:o . }
:A_R { v:s ex:x v:o . }
"""
BCA = """
:Set a srul:RuleSet ; srul:strategy srul:ToFixpoint ; srul:maxIterations "5"^^xsd:integer .
:Set_1 a gist:OrderedMember ; gist:isMemberOf :Set ; gist:providesOrderFor :B ; gist:sequence 1 .
:Set_2 a gist:OrderedMember ; gist:isMemberOf :Set ; gist:providesOrderFor :C ; gist:sequence 2 .
:Set_3 a gist:OrderedMember ; gist:isMemberOf :Set ; gist:providesOrderFor :A ; gist:sequence 3 .
"""
PLAIN_HEAD = HEAD.split(":Set a srul:RuleSet")[0]


@pytest.mark.parametrize("body, what", [(DOWNSTREAM_NEGATIVE, r"rules/B adds what \S*rules/C reads in a negative condition"),
                                        (DOWNSTREAM_DELETION, r"rules/B deletes what \S*rules/C reads,")],
                         ids=["negative condition", "deletion"])
def test_a_cascade_feeding_a_closed_read_downstream_is_refused(tmp_path, body, what):
    """RB-5.8, RB-6.137: B, fed by A after it, feeds C's closed read, so C's first conclusion would stay."""
    p = tmp_path / "rules.trig"
    p.write_text(PLAIN_HEAD + BCA + body)
    with pytest.raises(RuleError, match=r"runs \S*rules/B \(sequence 1\) before \S*rules/A \(sequence 3\), whose output "
                                        r"it reads; a srul:ToFixpoint set allows that cascade, but \S*" + what):
        RuleBase([p])


def test_a_script_refuses_a_cascade(tmp_path):
    """EMIT-2.12 (F-16): only repeating the whole pass computes a cascade."""
    with pytest.raises(RuleError, match="holds a cascade"):
        rules(tmp_path, CASCADE).script({})
