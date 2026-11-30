"""The srl target (SRL-1, TGT-1.10 to 1.12): SPARQL-RL text, the refusals RB-6.122 to RB-6.135, and the
order check. Expected texts and messages are written by hand from the requirements; the conformance
suite's [srl] tables (CONF-2.14) check the cases' documents."""

import pytest

from sparqlrules import RuleBase, RuleError, Runner
from sparqlrules import srl
from sparqlrules.rdfio import TripleTerm
from rdflib import Literal, URIRef

PREFIXES = """@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix gist: <https://w3id.org/semanticarts/ns/ontology/gist/> .
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix ex:   <https://example.org/> .
@prefix v:    <https://example.org/var/> .
@prefix :     <https://example.org/rules/> .
"""
VARS = "".join(f'v:{n} a spat:SparqlVariable ; spat:variableText "?{n}" .\n'
               for n in ("x", "y", "z", "c", "o", "g", "e", "a", "b", "t"))
E = "https://example.org/"


def rule(name, label, L, R, *, mode="assert", strategy="Once", N=(), extra="", scopes=None):
    """A rule as TriG: L and R are pattern bodies; N negative condition bodies."""
    scopes = scopes or {}
    nacs = [f":{name}_N{i}" for i in range(1, len(N) + 1)]
    text = (f':{name} a srul:Rule ; skos:prefLabel "{label}" ; srul:rewriteMode srul:_RewriteMode_{mode} ;\n'
            f"    srul:strategy srul:{strategy} ;"
            + (" srul:maxIterations 5 ;" if strategy == "ToFixpoint" else "")
            + f" srul:hasMatchPattern :{name}_L ; srul:hasConstructPattern :{name}_R"
            + "".join(f" ; srul:hasNegativeCondition {n}" for n in nacs) + extra + " .\n")
    for p, body in [(f":{name}_L", L), (f":{name}_R", R), *zip(nacs, N)]:
        scope = scopes.get(p[len(name) + 2:])
        text += f"{p} a spat:SparqlPattern" + (f" ; srul:inGraph {scope}" if scope else "") + f" .\n{p} {{ {body} }}\n"
    return text


def rb(tmp_path, *texts, target="srl", **kw):
    f = tmp_path / "rules.trig"
    f.write_text(PREFIXES + VARS + "".join(texts))
    return RuleBase([f], target=target, **kw)


def refusal(tmp_path, *texts) -> str:
    with pytest.raises(RuleError) as e:
        rb(tmp_path, *texts)
    return str(e.value)


TAG = rule("Tag", "Tag items", "v:x a ex:Item .", "v:x ex:status ex:Tagged .")


# -- the document (SRL-1.3, 1.4, 1.13) -----------------------------------------------------------

def test_the_listing_of_one_rule(tmp_path):
    """SRL-1.3, SRL-1.4: the header, VERSION "1.2", the PREFIX lines, then the rule; one final newline."""
    text = rb(tmp_path, TAG).listing()
    assert text == (
        "# SPARQL 1.2 RL (W3C Working Draft 26 November 2026), compiled from rules.\n"
        "# The result is the inference graph: the new triples only. Evaluate it on the\n"
        "# default graph of the data with the reference data added, and add it to that graph.\n"
        "# Order the rules run in under sparqlrules, which SPARQL-RL's strata agree with:\n"
        "#   1. Tag items\n"
        'VERSION "1.2"\n'
        "PREFIX owl: <http://www.w3.org/2002/07/owl#>\n"
        "PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>\n"
        "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
        "PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>\n"
        "\n"
        "# Tag items\n"
        f"# <{E}rules/Tag>  (assert, once)\n"
        f"RULE <{E}rules/Tag> {{\n"
        f"  ?x <{E}status> <{E}Tagged> .\n"
        "}\n"
        "WHERE {\n"
        f"  ?x a <{E}Item> .\n"
        "}\n")


def test_compile_one_rule_with_and_without_the_prologue(tmp_path):
    """SRL-1.13: the VERSION and PREFIX lines first, with prologue; an item is refused (RB-6.123)."""
    base = rb(tmp_path, TAG)
    r = base.rules[0]
    bare = base.compile(r, prologue=False)
    assert bare.startswith("# Tag items\n") and bare.endswith("}\n") and "VERSION" not in bare
    assert base.compile(r) == base.prologue() + bare
    assert base.prologue().startswith('VERSION "1.2"\nPREFIX owl:')
    with pytest.raises(RuleError, match=r"^compile\(\) takes no item under the srl target, which has no "
                                        r"srul:forEach$"):
        base.compile(r, {"x": E + "a"})


def test_a_rule_set_is_named_and_its_order_listed(tmp_path):
    """SRL-1.3: the set's IRI in angle brackets, one numbered line per step, in steps order."""
    text = rb(tmp_path, TAG, rule("Mark", "Mark tagged items", "v:x ex:status ex:Tagged .", "v:x a ex:Marked ."),
              ':S a srul:RuleSet ; skos:prefLabel "S" ; srul:strategy srul:Once .\n'
              ":S1 a gist:OrderedMember ; gist:isMemberOf :S ; gist:providesOrderFor :Tag ; gist:sequence 1 .\n"
              ":S2 a gist:OrderedMember ; gist:isMemberOf :S ; gist:providesOrderFor :Mark ; gist:sequence 2 .\n"
              ).listing()
    assert f"compiled from <{E}rules/S>.\n" in text
    assert "#   1. Tag items\n#   2. Mark tagged items\n" in text
    assert text.index(f"RULE <{E}rules/Tag>") < text.index(f"RULE <{E}rules/Mark>")
    assert "\n\n# Mark tagged items\n" in text and text.endswith("}\n") and not text.endswith("}\n\n")


@pytest.mark.parametrize("method,args", [("select", 1), ("construct", 1), ("script", 2), ("request", 3),
                                         ("archive_text", 4), ("item_query", 0)])
def test_a_method_that_writes_sparql_is_refused(tmp_path, method, args):
    """TGT-1.10, RB-6.123."""
    base = rb(tmp_path, TAG)
    call = {0: (), 1: (base.rules[0],), 2: ({},), 3: ([],), 4: (None,)}[args]
    with pytest.raises(RuleError) as e:
        getattr(base, method)(*call)
    assert str(e.value) == f"{method}() writes SPARQL, and this rule base's target is srl"


def test_the_runner_refuses_srl(tmp_path):
    """TGT-1.12, TGT-1-E1."""
    with pytest.raises(RuleError) as e:
        Runner(rb(tmp_path, TAG), "oxigraph")
    assert str(e.value) == ("the srl target writes SPARQL-RL, which this runner cannot run; build the rule base "
                            "with target sparql11 or sparql12")


# -- elements (SRL-1.5 to 1.9, 1.15, 1.16) ----------------------------------------------------------

def body(base, k=0) -> list:
    text = base.compile(base.rules[k], prologue=False)
    return text.split("WHERE {\n", 1)[1].rsplit("\n}", 1)[0].splitlines()


def test_a_binding_and_a_mint_are_sets_and_a_filter_is_a_filter(tmp_path):
    """SRL-1.7: SET ( ?v := expr ) for a binding and a mint; FILTER for a filter, once its inputs are bound."""
    base = rb(tmp_path, rule(
        "Sum", "Sum", 'v:x ex:a "?p"^^spat:var ; ex:b "?q"^^spat:var .', 'v:m ex:of v:x ; ex:sum "?s"^^spat:var .',
        extra=" ; srul:hasBinding [ a srul:Binding ; srul:bindsVariable v:s ; srul:bindExpression "
              "[ srul:function srul:_Function_add ; srul:args ( v:p v:q ) ] ] ; srul:hasFilterCondition "
              "[ a srul:FilterCondition ; srul:filterExpression [ srul:function srul:_Function_lessThan ; "
              "srul:args ( v:s 10 ) ] ]"),
        'v:p a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?p" .\n'
        'v:q a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?q" .\n'
        'v:s a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?s" .\n'
        'v:m a spat:SparqlVariable ; spat:variableText "?m" ; spat:iriTemplate "https://example.org/m/{p}" ;\n'
        '    spat:hasSlot [ a spat:TemplateSlot ; spat:slotName "p" ; spat:hasSlotValue v:p ] .\n')
    assert body(base) == [
        f"  ?x <{E}a> ?p .",
        f'  SET ( ?m := IRI(CONCAT("{E}m/", ENCODE_FOR_URI(STR(?p)))) )',
        f"  ?x <{E}b> ?q .",
        "  SET ( ?s := (?p + ?q) )",
        "  FILTER(?s < 10)"]


def test_a_oneof_constraint_is_a_filter_in_placed_when_bound(tmp_path):
    """SRL-1.6, SRL-1.7: no VALUES; the member list sorted, the FILTER right after the triple binding it."""
    base = rb(tmp_path, rule("EU", "EU", "v:x a ex:Person ; ex:country v:c .", "v:x ex:inEU ex:Yes ."),
              "v:c spat:oneOf ( ex:FR ex:DE ) .\n")
    assert body(base) == [f"  ?x a <{E}Person> .", f"  ?x <{E}country> ?c .", f"  FILTER(?c IN (<{E}DE>, <{E}FR>))"]
    assert "VALUES" not in base.listing()


def test_a_pattern_identifier_is_a_set_at_the_start(tmp_path):
    """SRL-1.6, SRL-1.7 (EMIT-1.22): SET ( ?x := "id" ) first, which makes the rule run-once (SRL-1.10)."""
    base = rb(tmp_path,
              ':Chk a srul:Rule ; skos:prefLabel "Chk" ; srul:rewriteMode srul:_RewriteMode_assert ;\n'
              "    srul:hasMatchPattern :Chk_L ; srul:hasConstructPattern :Chk_R .\n"
              ':Chk_L a spat:SparqlPattern ; gist:idText "checker" .\n'
              ':Chk_L { :Chk_L gist:idText "?by"^^spat:var . v:x a ex:Person . }\n'
              ":Chk_R a spat:SparqlPattern .\n"
              ':Chk_R { v:x ex:checkedBy "?by"^^spat:var . }\n'
              'v:by a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?by" ;\n'
              "    spat:requiresDatatype xsd:string .\n")
    assert body(base) == ['  SET ( ?by := "checker" )', f"  ?x a <{E}Person> ."]
    assert srl.run_once(base, base.rules[0])


def test_negative_conditions_rename_their_locals_apart(tmp_path):
    """SRL-1.7, SRL-1.8: ?__n<k>_<name> in the triples and FILTERs of the k-th condition; a shared variable
    keeps its name."""
    base = rb(tmp_path, rule("Ok", "Ok", "v:x a ex:Member .", "v:x a ex:Ok .",
                             N=["v:c ex:against v:x .", 'v:c ex:billedTo v:x ; ex:amount "?a"^^spat:var .']),
              'v:a a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?a" ; '
              "spat:requiresDatatype xsd:boolean .\n")
    assert body(base) == [
        f"  ?x a <{E}Member> .",
        "  # not Ok_N1", "  NOT {", f"    ?__n1_c <{E}against> ?x .", "  }",
        "  # not Ok_N2", "  NOT {", f"    ?__n2_c <{E}billedTo> ?x .", f"    ?__n2_c <{E}amount> ?__n2_a .",
        "    FILTER(DATATYPE(?__n2_a) IN (xsd:boolean))", "  }"]


AGG = ' ; srul:hasAggregation [ a srul:Aggregation ; srul:aggregateFunction srul:_Aggregate_{f} ; ' \
      'srul:aggregatesVariable v:{o} ; srul:bindsVariable v:{v} ]'
LITS = "".join(f'v:{n} a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?{n}" .\n'
               for n in ("amt", "mean", "twice", "n"))


def test_after_a_group_each_element_waits_for_what_it_reads(tmp_path):
    """SRL-1.9: the AVG's SET first; then a binding of the mean, and a filter reading that binding, in
    planned order; the keys sorted."""
    base = rb(tmp_path, rule(
        "Avg", "Avg", 'v:o ex:customer v:c ; ex:shop v:x ; ex:amount "?amt"^^spat:var .',
        'v:c ex:mean "?mean"^^spat:var ; ex:twice "?twice"^^spat:var ; ex:at v:x .',
        extra=AGG.format(f="avg", o="amt", v="mean")
        + " ; srul:hasFilterCondition [ a srul:FilterCondition ; srul:filterExpression [ srul:function "
          "srul:_Function_lessThan ; srul:args ( 10 v:twice ) ] ] ; srul:hasBinding [ a srul:Binding ; "
          "srul:bindsVariable v:twice ; srul:bindExpression [ srul:function srul:_Function_multiply ; "
          "srul:args ( v:mean 2 ) ] ]"), LITS)
    lines = body(base)
    assert lines[0] == "  GROUP BY ?c ?x {"
    assert lines[-4:] == ["  } [ ?__avg1_sum := SUM(?amt), ?__avg1_count := COUNT(?amt) ]",
                          "  SET ( ?mean := (?__avg1_sum / ?__avg1_count) )",
                          "  SET ( ?twice := (?mean * 2) )",
                          "  FILTER(10 < ?twice)"]


def test_without_keys_the_group_counts_its_matches(tmp_path):
    """SRL-1.9: GROUP { } [ ..., ?__matches := COUNT(*) ] and FILTER(?__matches > 0) at once."""
    base = rb(tmp_path, rule("Count", "Count", "v:o a ex:Order .", 'ex:shop ex:orders "?n"^^spat:var .',
                             extra=AGG.format(f="count", o="o", v="n")), LITS)
    assert body(base) == ["  GROUP {", f"    ?o a <{E}Order> .", "  } [ ?n := COUNT(?o), ?__matches := COUNT(*) ]",
                          "  FILTER(?__matches > 0)"]


def test_the_header_says_what_sparql_rl_does_not_check(tmp_path):
    """SRL-1.15 (a computed variable's datatype) and SRL-1.16 (the iteration limit, the rule's and the set's)."""
    text = rb(tmp_path, rule("Count", "Count", "v:o a ex:Order .", 'ex:shop ex:orders "?n"^^spat:var .',
                             extra=AGG.format(f="count", o="o", v="n")),
              'v:n a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?n" ; '
              "spat:requiresDatatype xsd:integer .\n").listing()
    assert ("# sparqlrules refuses a computed ?n that is not a xsd:integer; a SPARQL-RL engine does not check it\n"
            in text)
    closure = rule("Up", "Up", "v:x ex:sub v:y . v:y ex:sub v:z .", "v:x ex:sub v:z .", strategy="ToFixpoint")
    text = rb(tmp_path, closure).listing()
    assert (f"# <{E}rules/Up>  (assert, to a fixpoint, at most 5 times)\n# srul:maxIterations 5 is not "
            "enforced: SPARQL-RL applies the rule until nothing new is added\n") in text
    once = rule("Up", "Up", "v:x ex:sub v:y . v:y ex:sub v:z .", "v:x ex:sub v:z .")
    text = rb(tmp_path, once, ':S a srul:RuleSet ; skos:prefLabel "S" ; srul:strategy srul:ToFixpoint ; '
                              "srul:maxIterations 7 .\n:S1 a gist:OrderedMember ; gist:isMemberOf :S ; "
                              "gist:providesOrderFor :Up ; gist:sequence 1 .\n").listing()
    assert "(assert, once)\n# srul:maxIterations 7 is not enforced" in text


def test_a_triple_term_in_head_and_body(tmp_path):
    """SRL-1.5, TT-1.7: <<( s a o )>> in both; a variable inside one in the head makes the rule run-once."""
    base = rb(tmp_path, rule("Say", "Say", "v:x rdf:reifies <<( v:y a ex:C )>> .", "v:y ex:said <<( v:y a ex:C )>> ."))
    text = base.compile(base.rules[0], prologue=False)
    assert f"  ?y <{E}said> <<( ?y a <{E}C> )>> .\n" in text and f"  ?x rdf:reifies <<( ?y a <{E}C> )>> .\n" in text
    assert srl.run_once(base, base.rules[0])


# -- refusals (SRL-1.11, SRL-1.12; RB-6.122, RB-6.125 to 6.132) -----------------------------------

def test_the_spec_example_refusal(tmp_path):
    """SRL-1.12, the Specifications' example: one message, every reason, in SRL-1.11's order."""
    msg = refusal(tmp_path, rule("Close", "Close a matched order", "v:x ex:open true .", "v:x ex:closed true .",
                                 mode="rewrite", scopes={"L": "<https://example.org/data>"}))
    assert msg == ("rules: cannot be compiled to SPARQL-RL:\n"
                   "  - Close a matched order: a Rewrite deletes what it matched, and SPARQL-RL only adds\n"
                   f"  - Close a matched order: pattern {E}rules/Close_L is in a named graph "
                   "(<https://example.org/data>), and SPARQL-RL has one graph")


def test_construct_mode_and_a_graph_variable(tmp_path):
    """RB-6.126, RB-6.127 (one reason per pattern; a variable graph by its text)."""
    msg = refusal(tmp_path, rule("Copy", "Copy", "v:x a ex:Item .", "v:x a ex:Copy .", mode="construct",
                                 scopes={"L": "v:g", "R": "ex:out"}))
    assert msg.splitlines()[1:] == [
        "  - Copy: a Construct rule writes a graph of its own, and SPARQL-RL has one graph",
        f"  - Copy: pattern {E}rules/Copy_L is in a named graph (?g), and SPARQL-RL has one graph",
        f"  - Copy: pattern {E}rules/Copy_R is in a named graph (<{E}out>), and SPARQL-RL has one graph"]


def test_an_archiving_rule(tmp_path):
    """RB-6.128."""
    msg = refusal(tmp_path, TAG, ':Keep a srul:ArchivingRule ; skos:prefLabel "Keep the log" ; '
                                 "srul:archivesGraph ex:log ; srul:archiveIriTemplate "
                                 '"https://example.org/log/{timestamp}" .\n')
    assert msg == "rules: cannot be compiled to SPARQL-RL:\n  - Keep the log: an archiving rule copies a graph, and SPARQL-RL has one graph"


def test_a_for_each_set_comes_first(tmp_path):
    """RB-6.129: once for the set, before any step's reason."""
    msg = refusal(tmp_path, rule("Post", "Post", "v:x ex:batch v:e .", "v:x ex:posted ex:Yes .", mode="rewrite"),
                  ':S a srul:RuleSet ; skos:prefLabel "Batches" ; srul:strategy srul:Once ; '
                  "srul:forEach :S_F ; srul:orderBy ( v:e ) .\n:S_F a spat:SparqlPattern .\n:S_F { v:e a ex:Batch . }\n"
                  ":S1 a gist:OrderedMember ; gist:isMemberOf :S ; gist:providesOrderFor :Post ; gist:sequence 1 .\n")
    assert msg.splitlines() == ["Batches: cannot be compiled to SPARQL-RL:",
                                "  - Batches: a srul:forEach set runs its members once per item, and SPARQL-RL has no items",
                                "  - Post: a Rewrite deletes what it matched, and SPARQL-RL only adds"]


def test_a_oneof_generator_and_sparql_text(tmp_path):
    """RB-6.130 (one per variable, sorted), RB-6.131 (bindText, then filterText)."""
    msg = refusal(tmp_path, rule(
        "Gen", "Gen", 'v:x a ex:W ; ex:n "?a"^^spat:var .', 'v:x ex:under v:z , v:y ; ex:m "?b"^^spat:var .',
        extra=' ; srul:hasBinding [ a srul:Binding ; srul:bindsVariable v:b ; srul:bindText "?a + 1" ] ; '
              'srul:hasFilterCondition [ a srul:FilterCondition ; srul:filterText "?a > 0" ]'),
        "v:z spat:oneOf ( ex:EU ) .\nv:y spat:oneOf ( ex:US ) .\n",
        'v:a a spat:LiteralVariable ; spat:variableText "?a" .\nv:b a spat:LiteralVariable ; spat:variableText "?b" .\n')
    assert msg.splitlines()[1:] == [
        "  - Gen: ?y takes its values from spat:oneOf alone, and SPARQL-RL has no VALUES",
        "  - Gen: ?z takes its values from spat:oneOf alone, and SPARQL-RL has no VALUES",
        "  - Gen: srul:bindText '?a + 1' is SPARQL text, which may not be SPARQL-RL; write it as an expression tree",
        "  - Gen: srul:filterText '?a > 0' is SPARQL text, which may not be SPARQL-RL; write it as an expression tree"]


def test_an_aggregation_over_a_negative_condition(tmp_path):
    """RB-6.132: a GROUP holds no NOT."""
    msg = refusal(tmp_path, rule("Count", "Count", "v:o a ex:Order .", 'ex:shop ex:orders "?n"^^spat:var .',
                                 N=["v:o ex:cancelled true ."], extra=AGG.format(f="count", o="o", v="n")), LITS)
    assert msg.splitlines()[1:] == ["  - Count: aggregates over a match with a negative condition, and a SPARQL-RL "
                                    "GROUP holds no NOT"]


# -- the order check (SRL-1.10; RB-6.133 to 6.135) -------------------------------------------------

def test_matching_a_template(tmp_path):
    """SRL-1.10: variables renamed apart, a repeated variable one value, constants as RDF terms, triple terms
    component by component."""
    base = rb(tmp_path, TAG)
    x, y = URIRef(E + "var/x"), URIRef(E + "var/y")
    p, q, a = URIRef(E + "p"), URIRef(E + "q"), URIRef(E + "a")
    assert srl.matches(base, (x, p, y), (y, p, x))                   # renamed apart
    assert not srl.matches(base, (x, p, x), (a, p, Literal(1)))      # ?x cannot be both
    assert srl.matches(base, (x, p, x), (a, p, y))
    assert not srl.matches(base, (x, p, Literal(1)), (x, p, Literal("1")))
    assert srl.matches(base, (x, p, TripleTerm(x, q, a)), (a, p, y))
    assert srl.matches(base, (x, p, TripleTerm(x, q, a)), (a, p, TripleTerm(a, q, y)))
    assert not srl.matches(base, (x, p, TripleTerm(x, q, a)), (a, p, TripleTerm(a, p, y)))
    assert not srl.matches(base, (x, p, TripleTerm(x, q, a)), (a, p, a))


def test_a_reader_of_any_type_after_a_writer_of_one(tmp_path):
    """SRL-1.10 on F-1: before its fix, srul's order ran the reader of ?x a ?c first (its key was rdf:type
    alone) and the order check refused (RB-6.133). Now RB-5.5 orders the writer first, as SPARQL-RL does,
    and the rule base compiles."""
    reader = rule("A_Read", "Record each type", "v:x a v:c .", "v:x ex:typed v:c .")
    writer = rule("B_Write", "Type each item", "v:x ex:kind ex:k .", "v:x a ex:Item .")
    base = rb(tmp_path, reader, writer)
    assert [s.label for s in base.steps] == ["Type each item", "Record each type"]
    assert base.listing().index("RULE <https://example.org/rules/B_Write>") < \
        base.listing().index("RULE <https://example.org/rules/A_Read>")


def test_a_closed_dependency_on_itself(tmp_path):
    """RB-6.134: through a negative condition, through its aggregation, and as a run-once rule."""
    nac = rule("First", "First", "v:x a ex:Item .", "v:x ex:has ex:First .", N=["v:y ex:has ex:First ."])
    assert refusal(tmp_path, nac).splitlines()[1:] == [
        "  - First: reads its own output in a negative condition, which no SPARQL-RL stratification allows"]
    agg = rule("Count", "Count", "v:o ex:n v:x .", 'v:o ex:n "?n"^^spat:var .', extra=AGG.format(f="count", o="x", v="n"))
    assert refusal(tmp_path, agg, LITS).splitlines()[1:] == [
        "  - Count: reads its own output in its aggregation, which no SPARQL-RL stratification allows"]
    bind = rule("Next", "Next", 'v:x ex:v "?a"^^spat:var .', 'v:x ex:v "?b"^^spat:var .', strategy="ToFixpoint",
                extra=" ; srul:hasBinding [ a srul:Binding ; srul:bindsVariable v:b ; srul:bindExpression "
                      "[ srul:function srul:_Function_add ; srul:args ( v:a 1 ) ] ]")
    assert refusal(tmp_path, bind, 'v:a a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?a" .\n'
                                   'v:b a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?b" .\n'
                   ).splitlines()[1:] == [
        "  - Next: reads its own output and is run-once in SPARQL-RL, since it computes a value, which no "
        "SPARQL-RL stratification allows"]


def test_an_open_dependency_on_itself(tmp_path):
    """RB-6.135 when applied once; accepted applied to a fixpoint, by the rule or by its set."""
    closure = "v:x ex:sub v:y . v:y ex:sub v:z ."
    assert refusal(tmp_path, rule("Up", "Up", closure, "v:x ex:sub v:z .")).splitlines()[1:] == [
        "  - Up: reads its own output but is applied once; SPARQL-RL would apply it until nothing new is added "
        "(make it srul:ToFixpoint)"]
    rb(tmp_path, rule("Up", "Up", closure, "v:x ex:sub v:z .", strategy="ToFixpoint"))
    rb(tmp_path, rule("Up", "Up", closure, "v:x ex:sub v:z ."),
       ':S a srul:RuleSet ; skos:prefLabel "S" ; srul:strategy srul:ToFixpoint ; srul:maxIterations 3 .\n'
       ":S1 a gist:OrderedMember ; gist:isMemberOf :S ; gist:providesOrderFor :Up ; gist:sequence 1 .\n")


def test_a_refused_step_is_left_out_of_the_order_check(tmp_path):
    """SRL-1.10, Which rules: a Rewrite that would also break the order gives its own reason only."""
    reader = rule("A_Read", "Record each type", "v:x a v:c .", "v:x ex:typed v:c .")
    writer = rule("B_Write", "Type each item", "v:x ex:kind ex:k .", "v:x a ex:Item .", mode="rewrite")
    assert refusal(tmp_path, reader, writer).splitlines()[1:] == [
        "  - Type each item: a Rewrite deletes what it matched, and SPARQL-RL only adds"]


def test_other_targets_are_unchanged_by_the_srl_checks(tmp_path):
    """TGT-1.11: the SPARQL-RL checks run under srl only."""
    rb(tmp_path, rule("Up", "Up", "v:x ex:sub v:y . v:y ex:sub v:z .", "v:x ex:sub v:z ."), target="sparql11")


def test_every_expected_srl_is_the_whole_listing():
    """SRL-1.3, CONF-3.18: the suite's expected.srl files are whole documents, header comments included
    (CONF-3.18 compares them without comments); only the first line, which says they were written by hand,
    is not the compiler's."""
    from pathlib import Path
    suite = Path(__file__).resolve().parent.parent / "validation" / "conformance"
    files = sorted(suite.rglob("expected.srl"))
    assert len(files) == 14
    for f in files:
        first, rest = f.read_text().split("\n", 1)
        assert first.startswith("# Written by hand"), f
        assert rest == RuleBase([f.parent / "rules.trig"], target="srl").listing(), f


def test_a_predicate_known_from_the_reference_data_only(tmp_path):
    """RB-6.133 (SRL-1.10): srul: resolves ?p from the reference data (RB-5.4) to ex:likes alone, so it sees
    no dependency on a rule writing ex:knows and runs the reader first (IRI order); SPARQL-RL matches
    ?x ?p ?y against that head, so the order check refuses."""
    from rdflib import Graph
    ref = Graph().parse(data="@prefix ex: <https://example.org/> . ex:likes ex:kindOf ex:Rel .", format="turtle")
    reader = rule("A_Read", "Record each relation", "v:x v:p v:y . v:p ex:kindOf ex:Rel .", "v:x ex:related v:y .",
                  strategy="ToFixpoint")         # ?x ?p ?y also reads its own output
    writer = rule("B_Write", "Know each colleague", "v:x ex:colleague v:y .", "v:x ex:knows v:y .")
    with pytest.raises(RuleError) as e:
        rb(tmp_path, reader, writer, 'v:p a spat:SparqlVariable ; spat:variableText "?p" .\n', reference=ref)
    assert str(e.value).splitlines()[1:] == ["  - Record each relation reads what Know each colleague writes but runs "
                                             "before it, so SPARQL-RL would give it more to read"]
