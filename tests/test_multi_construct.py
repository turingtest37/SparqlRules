"""VOC-1.21: several construct patterns, one R written into several graphs. What the rules mean is
checked against hand-worked references by the multiConstruct/* conformance cases; these tests check
the rest: the Python API (RB-1.21, EMIT-2.14), that two construct patterns in one graph compile as
one (EMIT-2.16), the generic multi-graph INSERT run in a store (EMIT-2.17, RUN-2.8), and a Construct
rule's two graphs refreshed under a history (RUN-4.13). Expected values are worked out by hand from
the rules and data below."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from rdflib import URIRef

from sparqlrules import History, RuleBase, RuleError, Runner
from sparqlrules.backends.oxigraph import OxigraphBackend
from sparqlrules.conformance import parse, quads

SUITE = Path(__file__).resolve().parent.parent / "validation" / "conformance" / "multiConstruct"
EX = "https://example.org/conformance/"
D = EX + "data/"
NOW = datetime(2026, 11, 26, 12, 0, 0, tzinfo=timezone.utc)

HEAD = f"""@prefix xsd:   <http://www.w3.org/2001/XMLSchema#> .
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix ex:    <{EX}> .
@prefix v:     <{EX}var/> .
@prefix :      <{EX}rules/> .
v:p a spat:SparqlVariable ; spat:variableText "?p" .
v:n a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?n" ;
    spat:requiresDatatype xsd:string .
:Hire a srul:Rule ; srul:rewriteMode srul:_RewriteMode_{{mode}} ; srul:hasMatchPattern :L ;
    srul:hasConstructPattern {{constructs}} .
:L a spat:SparqlPattern ; srul:inGraph ex:people .
:L {{{{ v:p a ex:Person ; ex:name "?n"^^spat:var . }}}}
"""
PEOPLE = f"""@prefix ex: <{EX}> . @prefix d: <{D}> .
ex:people {{ d:ann a ex:Person ; ex:name "Ann" . d:bob a ex:Person ; ex:name "Bob" . }}
"""


def rules(tmp_path, body, mode="assert", constructs=":Staff , :Badge", dialect="generic", name="r.trig"):
    f = tmp_path / name
    f.write_text(HEAD.format(mode=mode, constructs=constructs) + body)
    return RuleBase([f], dialect=dialect)


TWO_GRAPHS = """
:Staff a spat:SparqlPattern ; srul:inGraph ex:staff .
:Badge a spat:SparqlPattern ; srul:inGraph ex:badges .
:Staff { v:p a ex:Employee . }
:Badge { v:p ex:badge "?n"^^spat:var . }
"""


def test_multi_construct_python_api(tmp_path):
    """RB-1.18, RB-1.21: construct_patterns in IRI order; Rule.construct for one pattern, refused for
    several; EMIT-2.14: destination() names one graph or refuses."""
    rb = rules(tmp_path, TWO_GRAPHS)
    r = rb.rules[0]
    assert [str(p.iri) for p in r.construct_patterns] == [EX + "rules/Badge", EX + "rules/Staff"]
    with pytest.raises(RuleError, match="has 2 construct patterns; read Rule.construct_patterns"):
        r.construct
    with pytest.raises(RuleError, match="writes 2 graphs; destination\\(\\) names one"):
        rb.destination(r, {})
    assert [str(s) for s, _ in rb.construct_groups(r)] == [EX + "badges", EX + "staff"]
    one = rules(tmp_path, TWO_GRAPHS, constructs=":Staff", name="one.trig").rules[0]
    assert one.construct is one.construct_patterns[0]


def test_no_construct_pattern_is_refused(tmp_path):
    """RB-6.56: at least one construct pattern."""
    f = tmp_path / "none.trig"
    f.write_text(HEAD.format(mode="assert", constructs=":Staff").replace(
        "    srul:hasConstructPattern :Staff .", "    srul:strategy srul:Once ."))
    with pytest.raises(RuleError, match="needs at least one srul:hasConstructPattern"):
        RuleBase([f])


@pytest.mark.parametrize("dialect", ["generic", "jena", "allegrograph"])
@pytest.mark.parametrize("mode", ["assert", "construct"])
def test_two_construct_patterns_in_one_graph_compile_as_one(tmp_path, dialect, mode):
    """EMIT-2.16: two construct patterns naming one graph are one group, so the rule compiles to the
    text of one pattern holding both triples. The triples are chosen so that a pattern's own order
    (RB-1.16: by subject, rdf:type first, then predicate) is also the patterns' IRI order."""
    split = rules(tmp_path, """
:Staff a spat:SparqlPattern ; srul:inGraph ex:staff .
:Badge a spat:SparqlPattern ; srul:inGraph ex:staff .
:Badge { v:p ex:badge "?n"^^spat:var . }
:Staff { v:p ex:role ex:Employee . }
""", mode=mode, dialect=dialect, name="split.trig")
    whole = rules(tmp_path, """
:Staff a spat:SparqlPattern ; srul:inGraph ex:staff .
:Staff { v:p ex:role ex:Employee . v:p ex:badge "?n"^^spat:var . }
""", mode=mode, constructs=":Staff", dialect=dialect, name="whole.trig")
    a, b = split.rules[0], whole.rules[0]
    assert split.compile(a) == whole.compile(b)
    assert split.select(a) == whole.select(b)


@pytest.mark.parametrize("dialect", ["generic", "jena"])
def test_multi_construct_generic_update_in_store(dialect):
    """EMIT-2.17 (generic) and EMIT-2.6 (jena), run as updates in the store, give each result case's
    hand-worked expected.trig (the conformance runner reaches the update text only on Fuseki)."""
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


def test_multi_graph_generic_text_shape(tmp_path):
    """EMIT-2.17: one INSERT, one unpivot over both graphs' triples, each graph with its own columns
    and its own guard; the jena form is one GRAPH block per graph."""
    rb = rules(tmp_path, TWO_GRAPHS)
    text = rb.compile(rb.rules[0])
    assert text.count("INSERT {") == 1 and text.count("VALUES ?__t { 1 2 }") == 1
    assert f"GRAPH <{EX}badges> {{\n    ?__s1 ?__p1 ?__o1 .\n  }}" in text
    assert f"GRAPH <{EX}staff> {{\n    ?__s2 ?__p2 ?__o2 .\n  }}" in text
    assert "BIND(IF(?__t = 1, ?p, ?__unbound) AS ?__s1)" in text
    assert "BIND(IF(?__t = 2, ?p, ?__unbound) AS ?__s2)" in text
    assert "FILTER(!BOUND(?__s1) || NOT EXISTS {" in text and "FILTER(!BOUND(?__s2) || NOT EXISTS {" in text
    jena = rules(tmp_path, TWO_GRAPHS, dialect="jena", name="j.trig")
    insert = jena.compile(jena.rules[0]).split("WHERE")[0]
    assert (f"GRAPH <{EX}badges> {{\n    ?p <{EX}badge> ?n .\n  }}\n"
            f"  GRAPH <{EX}staff> {{\n    ?p a <{EX}Employee> .\n  }}") in insert


@pytest.mark.parametrize("dialect", ["generic", "jena"])
def test_in_store_count_sums_every_graph(tmp_path, dialect):
    """RUN-2.8: counted in the store, an assert writing two graphs reports what it added to both.
    Ann is already on the staff: 1 staff triple (Bob) and 2 badges are new."""
    rb = rules(tmp_path, TWO_GRAPHS, dialect=dialect)
    run = Runner(rb, OxigraphBackend(updates_in_store=True))
    run.load(PEOPLE + f"@prefix ex: <{EX}> . @prefix d: <{D}> . ex:staff {{ d:ann a ex:Employee . }}")
    assert run.run(count=True)[0][1] == 3
    assert run.run(count=True)[0][1] == 0


def test_construct_two_graphs_under_a_history(tmp_path):
    """RUN-4.13: a Construct rule's two graphs are refreshed as one net change. The first run
    removes the stale d:old entries from both graphs and adds both people's (count 4, one record);
    an identical second run changes and records nothing; dropping Bob removes his two entries."""
    rb = rules(tmp_path, TWO_GRAPHS, mode="construct")
    h = History("urn:example:history:", clock=lambda: NOW)
    run = Runner(rb, OxigraphBackend(), history=h)
    run.load(PEOPLE + f"""@prefix ex: <{EX}> . @prefix d: <{D}> .
        ex:staff {{ d:old a ex:Employee . }} ex:badges {{ d:old ex:badge "Old" . }}""")
    assert run.run(count=True)[0][1] == 4
    assert len(h.records(run.backend)) == 1
    assert run.run(count=True)[0][1] == 4                     # RUN-3.2: what it produced, not the net change
    assert len(h.records(run.backend)) == 1                   # nothing changed, nothing recorded
    run.backend.update(f'DELETE DATA {{ GRAPH <{EX}people> {{ <{D}bob> a <{EX}Person> ; <{EX}name> "Bob" }} }}')
    run.run()
    ds = run.backend.dataset()
    staff, badges = ds.graph(URIRef(EX + "staff")), ds.graph(URIRef(EX + "badges"))
    assert set(staff.subjects()) == {URIRef(D + "ann")} and set(badges.subjects()) == {URIRef(D + "ann")}
    assert len(h.records(run.backend)) == 2


def test_listing_orders_a_rules_construct_graphs():
    """EMIT-2.11 item 3, F-32: a rule that writes several Construct graphs lists them in IRI order,
    the same in every process. The graphs are a set, so their order followed string hashing; under
    PYTHONHASHSEED 0 to 7 the case below printed `staff` first twice (measured 2026-11-28)."""
    import os
    import subprocess
    import sys

    code = (
        "import sys; from sparqlrules import RuleBase; "
        "print(RuleBase([sys.argv[1]]).listing())"
    )
    rules = str(SUITE / "construct-two-graphs" / "rules.trig")
    label = "The staff list and the badge list, from the people"
    expected = [f"# <{EX}{g}> holds Construct output only: cleared before {label}, its first writer, runs."
                for g in ("badges", "staff")]
    for seed in range(8):
        env = {**os.environ, "PYTHONHASHSEED": str(seed)}
        out = subprocess.run([sys.executable, "-c", code, rules], env=env, check=True,
                             capture_output=True, text=True).stdout
        lines = [line for line in out.splitlines() if "holds Construct output only" in line]
        assert lines == expected, f"PYTHONHASHSEED={seed}"
