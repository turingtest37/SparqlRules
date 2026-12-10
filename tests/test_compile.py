"""What the compiler writes, for rule shapes the conformance suite does not pin down as text."""

import textwrap
from pathlib import Path

import pytest
from rdflib import Literal, URIRef

from sparqlrules.backends import runnable
from sparqlrules import RuleBase, RuleError, Runner

ROOT_SUITE = Path(__file__).resolve().parent.parent / "validation" / "conformance"

HEAD = """
@prefix rdf:   <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix xsd:   <http://www.w3.org/2001/XMLSchema#> .
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix ex:    <https://example.org/t/> .
@prefix v:     <https://example.org/t/var/> .
@prefix :      <https://example.org/t/rules/> .
v:t a spat:SparqlVariable ; spat:variableText "?t" .
v:g a spat:SparqlVariable ; spat:variableText "?g" .
"""

REWRITE_IN_GRAPH = HEAD + """
:Close a srul:Rule ; srul:rewriteMode srul:_RewriteMode_rewrite ;
    srul:hasMatchPattern :Close_L ; srul:hasConstructPattern :Close_R .
:Close_L a spat:SparqlPattern ; srul:inGraph ex:work .
:Close_R a spat:SparqlPattern ; srul:inGraph ex:work .
:Close_L { v:t ex:status ex:Open ; a ex:Task . }
:Close_R { v:t ex:status ex:Closed ; a ex:Task . }
"""


def rules(tmp_path, text, **kw):
    p = tmp_path / "rules.trig"
    p.write_text(textwrap.dedent(text))
    return RuleBase([p], output_prefixes=["rdf", "ex"], **kw)


def test_rewrite_keeps_the_interface_and_its_graph(tmp_path):
    rb = rules(tmp_path, REWRITE_IN_GRAPH)
    text = rb.compile(rb.rules[0])
    delete, insert = text.split("INSERT {")[0], text.split("INSERT {")[1].split("WHERE")[0]
    assert "GRAPH ex:work" in delete and "?t ex:status ex:Open ." in delete
    assert "a ex:Task" not in delete and "a ex:Task" not in insert      # the interface stays
    assert "?t ex:status ex:Closed ." in insert


@pytest.mark.parametrize("backend", runnable())
def test_rewrite_runs_in_its_graph(tmp_path, backend):
    rb = rules(tmp_path, REWRITE_IN_GRAPH)
    run = Runner(rb, backend)
    run.load("""@prefix ex: <https://example.org/t/> .
        ex:work { ex:a a ex:Task ; ex:status ex:Open . }
        ex:other { ex:b a ex:Task ; ex:status ex:Open . }""")
    report = run.run(count=True)
    ds = run.backend.dataset()
    work = {(str(s), str(o)) for s, p, o in ds.graph(URIRef("https://example.org/t/work")) if str(p).endswith("status")}
    other = {(str(s), str(o)) for s, p, o in ds.graph(URIRef("https://example.org/t/other")) if str(p).endswith("status")}
    assert work == {("https://example.org/t/a", "https://example.org/t/Closed")}
    assert other == {("https://example.org/t/b", "https://example.org/t/Open")}
    assert report[0][1] == 2          # one triple deleted, one inserted


def test_require_in_graph(tmp_path):
    text = REWRITE_IN_GRAPH.replace(":Close_R a spat:SparqlPattern ; srul:inGraph ex:work .",
                                    ":Close_R a spat:SparqlPattern .")
    rules(tmp_path, text)                                    # fine by default
    with pytest.raises(RuleError, match="no srul:inGraph"):
        rules(tmp_path, text, require_in_graph=True)


def test_allegrograph_pragma_only_in_its_dialect(tmp_path):
    assert "franzOption" not in rules(tmp_path, REWRITE_IN_GRAPH).prologue()
    assert "franzOption_clauseReorderer" in rules(tmp_path, REWRITE_IN_GRAPH, dialect="allegrograph").prologue()


def test_misspelt_variable_is_refused(tmp_path):
    with pytest.raises(RuleError, match="not a declared variable"):
        rules(tmp_path, REWRITE_IN_GRAPH.replace(":Close_R { v:t ex:status", ":Close_R { v:tt ex:status"))


ASSERT_TWO = HEAD + """
:Copy a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :Copy_L ; srul:hasConstructPattern :Copy_R .
:Copy_L a spat:SparqlPattern ; srul:inGraph ex:work .
:Copy_R a spat:SparqlPattern ; srul:inGraph ex:done .
:Copy_L { v:t a ex:Task ; ex:status ex:Open . }
:Copy_R { v:t a ex:Task ; ex:status ex:Closed . }
"""


def test_jena_dialect_writes_a_plain_insert(tmp_path):
    generic = rules(tmp_path, ASSERT_TWO)
    jena = rules(tmp_path, ASSERT_TWO, dialect="jena")
    assert "?__t" in generic.compile(generic.rules[0])          # unpivoted, one row per triple
    text = jena.compile(jena.rules[0])
    assert "?__" not in text and "NOT EXISTS" not in text and "DISTINCT" not in text
    insert = text.split("WHERE")[0]
    assert "GRAPH ex:done" in insert and "?t a ex:Task ." in insert and "?t ex:status ex:Closed ." in insert
    assert jena.select(jena.rules[0]) == generic.select(generic.rules[0])    # the runner's query is the same


def test_unknown_dialect_is_refused(tmp_path):
    with pytest.raises(RuleError, match="unknown dialect"):
        rules(tmp_path, ASSERT_TWO, dialect="Jena")


@pytest.mark.parametrize("dialect", ["generic", "jena"])
def test_assert_in_store_counts_only_new_triples(tmp_path, dialect):
    """Both INSERT forms, run as updates in a store, add each triple once."""
    from sparqlrules.backends.oxigraph import OxigraphBackend
    rb = rules(tmp_path, ASSERT_TWO, dialect=dialect)
    run = Runner(rb, OxigraphBackend(updates_in_store=True))
    run.load("""@prefix ex: <https://example.org/t/> .
        ex:work { ex:a a ex:Task ; ex:status ex:Open . ex:b a ex:Task ; ex:status ex:Open . }
        ex:done { ex:a a ex:Task . }""")
    assert run.run(count=True)[0][1] == 3                      # ex:a's type is there already
    assert run.run(count=True)[0][1] == 0
    done = run.backend.dataset().graph(URIRef("https://example.org/t/done"))
    assert len(done) == 4


MINT = HEAD + """
v:id a spat:SparqlVariable , spat:LiteralVariable ; spat:variableText "?id" ;
    spat:requiresDatatype xsd:string .
v:n a spat:SparqlVariable ; spat:variableText "?n" ;
    spat:iriTemplate "https://example.org/t/n/{id}" ;
    spat:hasSlot [ a spat:TemplateSlot ; spat:slotName "id" ; spat:hasSlotValue v:id ] .
:Mint a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :Mint_L ; srul:hasConstructPattern :Mint_R .
:Mint_L a spat:SparqlPattern .
:Mint_R a spat:SparqlPattern .
:Mint_L { v:t ex:id "?id"^^spat:var . }
:Mint_R { v:t ex:node v:n . }
"""


def test_slot_value_is_named_by_has_slot_value(tmp_path):
    rb = rules(tmp_path, MINT)
    assert 'CONCAT("https://example.org/t/n/", ENCODE_FOR_URI(STR(?id)))' in rb.compile(rb.rules[0])
    with pytest.raises(RuleError, match="spat:slotValue is not a property"):
        rules(tmp_path, MINT.replace("spat:hasSlotValue", "spat:slotValue"))   # the old name


def two_rules(write_scope: str, read_scope: str) -> str:
    """:W writes ex:status, and :R reads it, each in the given srul:inGraph ("" for none). A
    graph variable :W writes to is bound by its match."""
    def scoped(pattern, scope):
        return f"{pattern} a spat:SparqlPattern{' ; srul:inGraph ' + scope if scope else ''} ."
    return HEAD + f"""
:W a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :W_L ; srul:hasConstructPattern :W_R .
{scoped(":W_L", "v:g" if write_scope == "v:g" else "ex:in")}
{scoped(":W_R", write_scope)}
:W_L {{ v:t a ex:Task . }}
:W_R {{ v:t a ex:Task ; ex:status ex:Open . }}
:R a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :R_L ; srul:hasConstructPattern :R_R .
{scoped(":R_L", read_scope)}
{scoped(":R_R", "ex:out")}
:R_L {{ v:t ex:status ex:Open . }}
:R_R {{ v:t ex:flag ex:Open . }}
"""


@pytest.mark.parametrize("write_scope, read_scope, feeds", [
    ("ex:work", "ex:work", True),     # the same graph
    ("ex:work", "ex:other", False),   # another graph, though the property is the same
    ("", "", True),                   # both in the default graph
    ("", "ex:work", False),           # the default graph is not a named graph
    ("ex:work", "v:g", True),         # a graph variable can be any named graph
    ("v:g", "ex:work", True),
    ("", "v:g", False),               # but GRAPH ?g never matches the default graph
    ("v:g", "", False),
])
def test_dependencies_follow_the_graphs(tmp_path, write_scope, read_scope, feeds):
    rb = rules(tmp_path, two_rules(write_scope, read_scope))
    edges = {(a.iri.split("/")[-1], b.iri.split("/")[-1]) for a, b in rb.dependency_edges()}
    assert (("W", "R") in edges) == feeds
    assert ("R", "W") not in edges


@pytest.mark.parametrize("read_scope, feeds", [("ex:work", True), ("ex:other", False)])
def test_a_rewrite_deletes_only_in_its_graph(tmp_path, read_scope, feeds):
    """:Close deletes ex:status ex:Open in ex:work. A rule reading ex:status there must run after
    it; one reading ex:status in another graph need not."""
    text = REWRITE_IN_GRAPH + f"""
:Read a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :Read_L ; srul:hasConstructPattern :Read_R .
:Read_L a spat:SparqlPattern ; srul:inGraph {read_scope} .
:Read_R a spat:SparqlPattern ; srul:inGraph ex:out .
:Read_L {{ v:t ex:status ex:Open . }}
:Read_R {{ v:t ex:wasOpen ex:Open . }}
"""
    rb = rules(tmp_path, text)
    edges = {(a.iri.split("/")[-1], b.iri.split("/")[-1]) for a, b in rb.dependency_edges()}
    assert (("Close", "Read") in edges) == feeds


def test_what_a_template_could_mint():
    from sparqlrules.rulebase import Minted, graphs_meet
    base = Minted("https://x/_PlanBase:{id}")
    assert base.could_be("https://x/_PlanBase:PHX5577G")
    assert base.could_be("https://x/_PlanBase:PHX%20Gold")
    assert not base.could_be("https://x/__master__")
    assert not base.could_be("https://x/_PlanBase:clean:PHX")     # ENCODE_FOR_URI writes ':' as %3A
    clean = Minted("https://x/_PlanBase:clean:{id}")
    assert not base.overlaps(clean) and not clean.overlaps(base)
    assert base.overlaps(Minted("https://x/_PlanBase:{other}"))
    assert Minted("https://x/{a}-{b}").overlaps(Minted("https://x/{c}"))   # '-' can be in a slot
    assert Minted("https://x/{a}").overlaps(Minted("https://x/{b}-{c}"))
    assert not Minted("https://x/a/{s}").overlaps(Minted("https://x/b/{s}"))
    assert graphs_meet(base, "*") and not graphs_meet(base, None)


MINTED_GRAPHS = HEAD + """
v:m a spat:SparqlVariable ; spat:variableText "?m" ;
    spat:iriTemplate "https://example.org/t/m/{t}" ;
    spat:hasSlot [ a spat:TemplateSlot ; spat:slotName "t" ; spat:hasSlotValue v:t ] .
:W a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :W_L ; srul:hasConstructPattern :W_R .
:W_L a spat:SparqlPattern ; srul:inGraph ex:in .
:W_R a spat:SparqlPattern ; srul:inGraph v:m .
:W_L { v:t a ex:Task . }
:W_R { v:t a ex:Task ; ex:status ex:Open . }
:R a srul:Rule ; srul:rewriteMode srul:{mode} ;
    srul:hasMatchPattern :R_L ; srul:hasConstructPattern :R_R .
:R_L a spat:SparqlPattern ; srul:inGraph {read} .
:R_R a spat:SparqlPattern ; srul:inGraph ex:out .
:R_L { v:t ex:status ex:Open . }
:R_R { v:t ex:flag ex:Open . }
"""


@pytest.mark.parametrize("read, feeds", [
    ("v:m", True),                                  # the graphs :W mints
    ("v:g", True),                                  # any named graph
    ("ex:work", False),                             # a constant the template cannot mint
    ("<https://example.org/t/m/x>", True),          # one it can
    ("ex:in", False),
])
def test_a_minted_graph_feeds_only_graphs_its_template_could_mint(tmp_path, read, feeds):
    rb = rules(tmp_path, MINTED_GRAPHS.replace("{read}", read).replace("{mode}", "_RewriteMode_assert"))
    edges = {(a.iri.split("/")[-1], b.iri.split("/")[-1]) for a, b in rb.dependency_edges()}
    assert (("W", "R") in edges) == feeds
    # :W writes ex:Task, which it reads, but only into graphs its template mints, never ex:in
    assert ("R", "W") not in edges


def test_a_minted_graph_is_read_with_a_check_and_written_without_one(tmp_path):
    rb = rules(tmp_path, MINTED_GRAPHS.replace("{read}", "v:m").replace("{mode}", "_RewriteMode_assert"))
    w, r = rb.rules
    assert w.minted and not w.verified
    assert r.verified and not r.minted
    text = rb.compile(r)
    assert 'FILTER(?m = IRI(CONCAT("https://example.org/t/m/", ENCODE_FOR_URI(STR(?t)))))' in text
    assert "BIND(" not in text


@pytest.mark.parametrize("read, guarded", [("v:m", False), ("v:g", True)])
def test_the_runner_guards_a_construct_output_only_where_a_graph_could_reach_it(tmp_path, read, guarded):
    """:R is a Construct rule writing ex:out. :W writes graphs minted under /m/, which can never
    be ex:out, so it runs in the store; :R reads through ?g, which could be ex:out itself."""
    rb = rules(tmp_path, MINTED_GRAPHS.replace("{read}", read).replace("{mode}", "_RewriteMode_construct"))
    w, r = rb.rules
    assert not rb.guarded(w)
    assert rb.guarded(r) == guarded


#  EMIT-2.19 (F-2): a constant with a line break, matched and written, in R of one triple, of two
#  triples, and of two graphs; and a filter text holding a long string. Kept at column 0: rules()
#  dedents, and the literals' second lines must stay as they are.
MULTILINE = HEAD + '''
v:n a spat:SparqlVariable , spat:LiteralVariable ; spat:variableText "?n" ;
    spat:requiresDatatype xsd:string .
:Flag a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :Flag_L ; srul:hasConstructPattern {construct} {extra}.
:Flag_L a spat:SparqlPattern .
:Flag_L {{ {match} }}
:Flag_R1 a spat:SparqlPattern {r1_graph}.
:Flag_R1 {{ v:t ex:flag ex:Yes . }}
:Flag_R2 a spat:SparqlPattern {r2_graph}.
:Flag_R2 {{ v:t ex:copy """line one
line two""" . }}
'''
LINES = Literal("line one\nline two")
EXF = "https://example.org/t/"
SHAPES = {
    "one triple": dict(construct=":Flag_R1", r1_graph="", r2_graph="", extra="",
                       match='v:t ex:note """line one\nline two""" .'),
    "two triples": dict(construct=":Flag_R12", r1_graph="", r2_graph="", extra="",
                        match='v:t ex:note """line one\nline two""" .'),
    "two graphs": dict(construct=":Flag_R1 , :Flag_R2", r1_graph="; srul:inGraph ex:ga ",
                       r2_graph="; srul:inGraph ex:gb ", extra="", match='v:t ex:note """line one\nline two""" .'),
    "filter text": dict(construct=":Flag_R1", r1_graph="", r2_graph="", match='v:t ex:note "?n"^^spat:var .',
                        extra=';\n    srul:hasFilterCondition [ a srul:FilterCondition ; srul:filterText \'\'\'?n = """line one\nline two"""\'\'\' ] '),
}
TWO_TRIPLES = '''
:Flag_R12 a spat:SparqlPattern .
:Flag_R12 { v:t ex:flag ex:Yes . v:t ex:copy """line one
line two""" . }
'''


def _multiline_rules(tmp_path, shape, **kw):
    text = MULTILINE.format(**SHAPES[shape]) + (TWO_TRIPLES if shape == "two triples" else "")
    p = tmp_path / "rules.trig"
    p.write_text(text)
    return RuleBase([p], output_prefixes=["rdf", "ex"], **kw)


def _multiline_expected(shape):
    a = URIRef(EXF + "a")
    flag, copy = (a, URIRef(EXF + "flag"), URIRef(EXF + "Yes")), (a, URIRef(EXF + "copy"), LINES)
    if shape == "two graphs":
        return {flag + (URIRef(EXF + "ga"),), copy + (URIRef(EXF + "gb"),)}
    return {flag + (None,)} | ({copy + (None,)} if shape == "two triples" else set())


def _derived(run):
    ds = run.backend.dataset()
    dflt = ds.default_context.identifier if hasattr(ds, "default_context") else None
    out = set()
    for s, p, o, c in ds.quads():
        g = getattr(c, "identifier", c)
        if str(p) in (EXF + "flag", EXF + "copy"):
            out.add((s, p, o, None if g in (None, dflt) or str(g).startswith("urn:x-rdflib") else g))
    return out


MULTILINE_DATA = '''@prefix ex: <https://example.org/t/> .
ex:a ex:note """line one
line two""" .
ex:b ex:note "line one" .
'''


def _run_multiline(tmp_path, shape, backend):
    run = Runner(_multiline_rules(tmp_path, shape), backend)
    run.load(MULTILINE_DATA)
    run.run()
    return _derived(run)


@pytest.mark.parametrize("shape", list(SHAPES))
def test_a_multiline_literal_means_the_same_in_the_update(tmp_path, shape):
    """EMIT-2.19 (F-2): the generic update, run in the store, reads and writes a literal with a line
    break as the query the runner sends does."""
    from sparqlrules.backends.oxigraph import OxigraphBackend
    assert _run_multiline(tmp_path, shape, OxigraphBackend(updates_in_store=True)) == _multiline_expected(shape)


@pytest.mark.parametrize("shape", list(SHAPES))
@pytest.mark.parametrize("backend", runnable())
def test_a_multiline_literal_on_every_backend(tmp_path, shape, backend):
    """EMIT-2.19 (F-2): the same on each backend; Fuseki runs the compiled update (BE-3)."""
    assert _run_multiline(tmp_path, shape, backend) == _multiline_expected(shape)


@pytest.mark.parametrize("shape", list(SHAPES))
def test_the_update_writes_a_long_string_unindented(tmp_path, shape):
    """EMIT-2.19 (F-2): the second line of the long string is written as it is, in every generic form."""
    rb = _multiline_rules(tmp_path, shape)
    text = rb.compile(rb.rules[0])
    assert '\nline two"""' in text and '\n  line two"""' not in text


@pytest.mark.parametrize("text, want", [
    ('?a ?b "x" .\n?c ?d ?e .', '  ?a ?b "x" .\n  ?c ?d ?e .'),                     # no long string
    ('?a ?b """one\ntwo""" .\n?c ?d ?e .', '  ?a ?b """one\ntwo""" .\n  ?c ?d ?e .'),
    ("FILTER(?n = '''one\n  two''')\n?c ?d ?e .", "  FILTER(?n = '''one\n  two''')\n  ?c ?d ?e ."),
    ('?a ?b """say "hi" \nthere"""\n?c ?d ?e .', '  ?a ?b """say "hi" \nthere"""\n  ?c ?d ?e .'),   # a quote inside
    ('?a <http://x/it\'s#"""> ?b .\n?c ?d ?e .', '  ?a <http://x/it\'s#"""> ?b .\n  ?c ?d ?e .'),
    ('?a ?b "\\"""" .\n?c ?d ?e .', '  ?a ?b "\\"""" .\n  ?c ?d ?e .'),             # escaped, then a short ""
    ('# a """ in a comment\n?c ?d ?e .', '  # a """ in a comment\n  ?c ?d ?e .'),
    ('FILTER(?x < 3 && ?y = """a\nb""")\n?c ?d ?e .', '  FILTER(?x < 3 && ?y = """a\nb""")\n  ?c ?d ?e .'),
    ('?a ?b "x" .\n\n?c ?d ?e .', '  ?a ?b "x" .\n\n  ?c ?d ?e .'),                 # blank lines as textwrap
])
def test_indent_sparql_leaves_long_strings_alone(text, want):
    """EMIT-2.19 (F-2): only a line that begins inside a long string is left unindented."""
    from sparqlrules.emit import indent_sparql
    assert indent_sparql(text, "  ") == want


#  RB-5.5 (F-1): a class read or written through a variable meets a class written or read as a constant.
CLASS_RULES = HEAD + """
v:c a spat:SparqlVariable ; spat:variableText "?c" .
:A_Read a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :A_Read_L ; srul:hasConstructPattern :A_Read_R .
:A_Read_L a spat:SparqlPattern .
:A_Read_R a spat:SparqlPattern .
:A_Read_L {{ {read} }}
:A_Read_R {{ v:t ex:hadClass {read_class} . }}
:B_Write a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :B_Write_L ; srul:hasConstructPattern :B_Write_R .
:B_Write_L a spat:SparqlPattern .
:B_Write_R a spat:SparqlPattern .
:B_Write_L {{ v:t ex:flagged true . {write_match} }}
:B_Write_R {{ {write} }}
"""


@pytest.mark.parametrize("read, read_class, write, write_match, feeds", [
    ("v:t a v:c .", "v:c", "v:t a ex:Flagged .", "", True),               # RB-5.B1's scenario
    ("v:t a ex:Flagged .", "ex:Flagged", "v:t a v:c .", "v:t ex:kind v:c .", True),   # the other way
    ("v:t a ex:Flagged .", "ex:Flagged", "v:t a ex:Other .", "", False),  # two constant classes
    ("v:t a v:c .", "v:c", "v:t a v:c .", "v:t ex:kind v:c .", True),     # both through variables
])
def test_a_class_through_a_variable_meets_a_constant_class(tmp_path, read, read_class, write, write_match, feeds):
    """RB-5.5 (F-1): the edge B_Write -> A_Read exists whenever the classes could be the same."""
    rb = rules(tmp_path, CLASS_RULES.format(read=read, read_class=read_class, write=write, write_match=write_match))
    edges = {(a.iri.split("/")[-1], b.iri.split("/")[-1]) for a, b in rb.dependency_edges()}
    assert (("B_Write", "A_Read") in edges) == feeds
    if feeds:
        assert [r.iri.split("/")[-1] for r in rb.rules] == ["B_Write", "A_Read"]       # derived order (RB-5.7)


def test_a_declared_order_reading_a_class_first_is_refused(tmp_path):
    """RB-5.8 with RB-5.5 (F-1, D3): A_Read declared before B_Write, whose types it reads."""
    text = CLASS_RULES.format(read="v:t a v:c .", read_class="v:c", write="v:t a ex:Flagged .", write_match="") + """
@prefix gist: <https://w3id.org/semanticarts/ns/ontology/gist/> .
:Set a srul:RuleSet .
:Set_1 a gist:OrderedMember ; gist:isMemberOf :Set ; gist:providesOrderFor :A_Read ; gist:sequence 1 .
:Set_2 a gist:OrderedMember ; gist:isMemberOf :Set ; gist:providesOrderFor :B_Write ; gist:sequence 2 .
"""
    with pytest.raises(RuleError, match=r"runs .*A_Read.* \(sequence 1\) no later than .*B_Write.* \(sequence 2\), whose output it reads"):
        rules(tmp_path, text)


@pytest.mark.parametrize("backend", runnable())
def test_a_reader_of_classes_sees_the_written_class(tmp_path, backend):
    """RB-5.5 (F-1): run in the derived order, A_Read records the class B_Write adds."""
    rb = rules(tmp_path, CLASS_RULES.format(read="v:t a v:c .", read_class="v:c", write="v:t a ex:Flagged .",
                                            write_match=""))
    run = Runner(rb, backend)
    run.load("@prefix ex: <https://example.org/t/> .\nex:a ex:flagged true .")
    run.run()
    had = {str(o) for s, p, o in run.backend.dataset().triples((None, URIRef("https://example.org/t/hadClass"), None))}
    assert had == {"https://example.org/t/Flagged"}


@pytest.mark.parametrize("sep", [0x2028, 0x2029, 0x85, 0x0b, 0x0c, 0x1c])
def test_indent_sparql_splits_lines_at_newlines_only(sep):
    """EMIT-2.19: textwrap.indent also split at these, inside a short string; indent_sparql does not."""
    from sparqlrules.emit import indent_sparql
    text = '?a ?b "x' + chr(sep) + 'y" .\n?c ?d ?e .'
    assert indent_sparql(text, "  ") == '  ?a ?b "x' + chr(sep) + 'y" .\n  ?c ?d ?e .'


#  RB-2.26 (Q-31): RB-6.70 says where a minted variable's slots come from. Three rules: :A_Mint mints ?card
#  from ?name and :People's identifier; :B_Mint2 mints it from ?name and a binding; :C_Read reads ?card but
#  binds only ?name. The expected text is worked out by hand from RB-2.26.
SLOT_SOURCES = HEAD + """
@prefix gist: <https://w3id.org/semanticarts/ns/ontology/gist/> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
v:name a spat:SparqlVariable , spat:LiteralVariable ; spat:variableText "?name" ; spat:requiresDatatype xsd:string .
v:src a spat:SparqlVariable , spat:LiteralVariable ; spat:variableText "?src" ; spat:requiresDatatype xsd:string .
v:card a spat:SparqlVariable ; spat:variableText "?card" ;
    spat:iriTemplate "https://example.org/t/card/{name}/{src}" ;
    spat:hasSlot [ a spat:TemplateSlot ; spat:slotName "name" ; spat:hasSlotValue v:name ] ;
    spat:hasSlot [ a spat:TemplateSlot ; spat:slotName "src" ; spat:hasSlotValue v:src ] .
:A_Mint a srul:Rule ; skos:prefLabel "Mint" ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :People ; srul:hasConstructPattern :Cards .
:People a spat:SparqlPattern ; gist:idText "people" ; srul:inGraph ex:in .
:People { :People gist:idText "?src"^^spat:var . v:t ex:name "?name"^^spat:var . }
:Cards a spat:SparqlPattern ; srul:inGraph ex:cards .
:Cards { v:card ex:of v:t . }
:B_Mint2 a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :Staff ; srul:hasBinding :SrcBinding ; srul:hasConstructPattern :Cards2 .
:SrcBinding a srul:Binding ; srul:bindsVariable v:src ; srul:bindText "\\"staff\\"" .
:Staff a spat:SparqlPattern ; srul:inGraph ex:in .
:Staff { v:t ex:staffName "?name"^^spat:var . }
:Cards2 a spat:SparqlPattern ; srul:inGraph ex:cards .
:Cards2 { v:card ex:of v:t ; a ex:Card . }
:C_Read a srul:Rule ; skos:prefLabel "Reader" ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :Cards , :Names ; srul:hasConstructPattern :Out .
:Names a spat:SparqlPattern ; srul:inGraph ex:in .
:Names { v:t ex:name "?name"^^spat:var . }
:Out a spat:SparqlPattern ; srul:inGraph ex:out .
:Out { v:t ex:flag ex:Yes . }
"""


def test_an_unbound_slot_says_where_it_comes_from(tmp_path):
    """RB-2.26, RB-6.70: the first line unchanged, then the rule, the reading pattern, the template, each
    slot with what binds it, each minting rule with where it finds the missing slot, and a hint."""
    with pytest.raises(RuleError) as e:
        rules(tmp_path, SLOT_SOURCES)
    assert str(e.value) == (
        "Reader: the match reads ?card, which is minted from a template, so each match is checked against it; "
        "but slot src reads ?src, which the match does not bind\n"
        "  rule :C_Read\n"
        "  read by match pattern :Cards in ex:cards\n"
        "  template https://example.org/t/card/{name}/{src}\n"
        "  slot name ?name bound by :Names\n"
        "  slot src  ?src  NOT BOUND\n"
        "  minted by Mint (:A_Mint) in :Cards\n"
        '    where ?src comes from the gist:idText of :People ("people")\n'
        "  minted by https://example.org/t/rules/B_Mint2 (:B_Mint2) in :Cards2\n"
        "    where ?src comes from binding :SrcBinding\n"
        "  hint: add to the match a pattern that binds ?src; the rules that mint ?card use :People")


def test_an_unbound_slot_with_no_minting_rule(tmp_path):
    """RB-2.26: with no rule minting the variable, say it must come from the data; the hint names no
    pattern. The reading pattern's graph is the variable itself."""
    text = MINTED_GRAPHS.split(":W a srul:Rule")[0] + """
:R a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :R_L ; srul:hasConstructPattern :R_R .
:R_L a spat:SparqlPattern ; srul:inGraph v:m .
:R_R a spat:SparqlPattern ; srul:inGraph ex:out .
:R_L { ex:a ex:status ex:Open . }
:R_R { ex:a ex:flag ex:Open . }
"""
    with pytest.raises(RuleError) as e:
        rules(tmp_path, text)
    assert str(e.value).split("\n")[1:] == [
        "  rule :R",
        "  read by match pattern :R_L in ?m",
        "  template https://example.org/t/m/{t}",
        "  slot t ?t NOT BOUND",
        "  no rule here mints ?m, so it must already be in the data",
        "  hint: add to the match a pattern that binds ?t"]


#  RB-2.26: the other sources. :A_Read binds ?id through a pattern identifier and leaves ?c, ?n and ?w
#  unbound. In :B_Mint and :C_Mint2, ?c is a slot nothing matches, so its spat:oneOf generates it (RB-2.13);
#  :B_Mint finds ?n through an aggregation, :C_Mint2 through a blank-node binding; neither binds ?w.
#  :D_Mint3 takes ?c from a pattern identifier, so its spat:oneOf only constrains it there and is not a
#  source. Worked out by hand from RB-2.26.
SLOT_VARIANTS = HEAD + """
@prefix gist: <https://w3id.org/semanticarts/ns/ontology/gist/> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
v:id a spat:SparqlVariable , spat:LiteralVariable ; spat:variableText "?id" ; spat:requiresDatatype xsd:string .
v:n a spat:SparqlVariable , spat:LiteralVariable ; spat:variableText "?n" .
v:amt a spat:SparqlVariable , spat:LiteralVariable ; spat:variableText "?amt" ; spat:requiresDatatype xsd:integer .
v:c a spat:SparqlVariable , spat:LiteralVariable ; spat:variableText "?c" ; spat:oneOf ( "x" "y" ) .
v:w a spat:SparqlVariable , spat:LiteralVariable ; spat:variableText "?w" .
v:card a spat:SparqlVariable ; spat:variableText "?card" ;
    spat:iriTemplate "https://example.org/t/card/{id}/{n}/{c}/{w}" ;
    spat:hasSlot [ a spat:TemplateSlot ; spat:slotName "id" ; spat:hasSlotValue v:id ] ;
    spat:hasSlot [ a spat:TemplateSlot ; spat:slotName "n" ; spat:hasSlotValue v:n ] ;
    spat:hasSlot [ a spat:TemplateSlot ; spat:slotName "c" ; spat:hasSlotValue v:c ] ;
    spat:hasSlot [ a spat:TemplateSlot ; spat:slotName "w" ; spat:hasSlotValue v:w ] .
:A_Read a srul:Rule ; skos:prefLabel "Reader" ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :Cards , :Ids ; srul:hasConstructPattern :Out .
:Cards a spat:SparqlPattern ; srul:inGraph ex:cards .
:Cards { v:card ex:of v:t . }
:Ids a spat:SparqlPattern ; gist:idText "ids" ; srul:inGraph ex:in .
:Ids { :Ids gist:idText "?id"^^spat:var . v:t ex:p ex:q . }
:Out a spat:SparqlPattern ; srul:inGraph ex:out .
:Out { v:t ex:flag ex:Yes . }
:B_Mint a srul:Rule ; skos:prefLabel "Totals" ; srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasMatchPattern :Items ;
    srul:hasAggregation [ a srul:Aggregation ; srul:aggregateFunction srul:_Aggregate_sum ;
                          srul:aggregatesVariable v:amt ; srul:bindsVariable v:n ] ;
    srul:hasConstructPattern :Cards1 .
:Items a spat:SparqlPattern ; srul:inGraph ex:in .
:Items { v:t ex:amount "?amt"^^spat:var . }
:Cards1 a spat:SparqlPattern ; srul:inGraph ex:cards .
:Cards1 { v:card ex:of v:t ; ex:kind ex:Total . }
:C_Mint2 a srul:Rule ; skos:prefLabel "Kinds" ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :Things ;
    srul:hasBinding [ a srul:Binding ; srul:bindsVariable v:n ; srul:bindText "\\"N\\"" ] ;
    srul:hasConstructPattern :Cards2 .
:Things a spat:SparqlPattern ; srul:inGraph ex:in .
:Things { v:t ex:kind ex:K . }
:Cards2 a spat:SparqlPattern ; srul:inGraph ex:cards .
:Cards2 { v:card ex:of v:t ; a ex:Card . }
:D_Mint3 a srul:Rule ; skos:prefLabel "Named" ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :Cs ; srul:hasConstructPattern :Cards3 .
:Cs a spat:SparqlPattern ; gist:idText "x" ; srul:inGraph ex:in .
:Cs { :Cs gist:idText "?c"^^spat:var . v:t ex:n "?n"^^spat:var ; ex:w "?w"^^spat:var . }
:Cards3 a spat:SparqlPattern ; srul:inGraph ex:cards .
:Cards3 { v:card ex:of v:t ; ex:named ex:Yes . }
"""


def test_an_unbound_slot_names_every_kind_of_source(tmp_path):
    """RB-2.26: several unbound slots; a slot the reader binds through a pattern identifier; a minting
    rule's aggregation, blank-node binding and spat:oneOf generator; nothing; and a spat:oneOf that only
    constrains a pattern identifier, which is not named as a source (RB-2.13)."""
    with pytest.raises(RuleError) as e:
        rules(tmp_path, SLOT_VARIANTS)
    assert str(e.value).split("\n")[1:] == [
        "  rule :A_Read",
        "  read by match pattern :Cards in ex:cards",
        "  template https://example.org/t/card/{id}/{n}/{c}/{w}",
        "  slot c  ?c  NOT BOUND",
        '  slot id ?id bound by the gist:idText of :Ids ("ids")',
        "  slot n  ?n  NOT BOUND",
        "  slot w  ?w  NOT BOUND",
        "  minted by Totals (:B_Mint) in :Cards1",
        "    where ?c comes from its spat:oneOf",
        "    where ?n comes from an aggregation",
        "    where nothing binds ?w",
        "  minted by Kinds (:C_Mint2) in :Cards2",
        "    where ?c comes from its spat:oneOf",
        "    where ?n comes from a binding",
        "    where nothing binds ?w",
        "  minted by Named (:D_Mint3) in :Cards3",
        '    where ?c comes from the gist:idText of :Cs ("x")',
        "    where ?n comes from :Cs",
        "    where ?w comes from :Cs",
        "  hint: add to the match a pattern that binds ?c, ?n, ?w; the rules that mint ?card use :Cs"]


def test_a_refusal_names_iris_by_the_prefixes_the_files_declare(tmp_path):
    """RB-2.26: a file's own org: is shown as org:, though rdflib binds org: to the W3C namespace and renames
    the file's; IRIs under prefixes only rdflib binds are written in full."""
    text = MINTED_GRAPHS.replace("{read}", "v:m").replace("{mode}", "_RewriteMode_assert")
    rb = rules(tmp_path, text + "@prefix org: <https://example.org/org/> .\n")
    assert rb.display(URIRef("https://example.org/org/X")) == "org:X"
    assert rb.display(URIRef("http://www.w3.org/ns/org#Y")) == "<http://www.w3.org/ns/org#Y>"
    assert rb.display(URIRef("http://schema.org/Z")) == "<http://schema.org/Z>"
    assert rb.display(URIRef("https://example.org/t/rules/W")) == ":W"
