"""Reference data in named graphs, and the app's own ontologies/ in the import lookup."""

import textwrap

import pytest
from rdflib import URIRef

from sparqlrules.backends import runnable
from sparqlrules import RuleBase, Runner
from sparqlrules.vocab import locate

RULES = """
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix ex:    <https://example.org/t/> .
@prefix v:     <https://example.org/t/var/> .
@prefix :      <https://example.org/t/rules/> .
v:t a spat:SparqlVariable ; spat:variableText "?t" .
:Open a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :Open_L ; srul:hasConstructPattern :Open_R .
:Open_L a spat:SparqlPattern ; srul:inGraph ex:ref .
:Open_R a spat:SparqlPattern ; srul:inGraph ex:work .
:Open_L { v:t a ex:Task . }
:Open_R { v:t ex:status ex:Open . }
"""

WORK = URIRef("https://example.org/t/work")


def rule_base(tmp_path, reference_text, name="reference.ttl"):
    (tmp_path / "rules.trig").write_text(textwrap.dedent(RULES))
    (tmp_path / name).write_text(textwrap.dedent(reference_text))
    return RuleBase([tmp_path / "rules.trig"], [tmp_path / name], output_prefixes=["ex"])


@pytest.mark.parametrize("backend", runnable())
@pytest.mark.parametrize("name", ["reference.ttl", "reference.trig"])
def test_reference_keeps_its_named_graphs(tmp_path, backend, name):
    rb = rule_base(tmp_path, """
        @prefix ex: <https://example.org/t/> .
        ex:ref { ex:a a ex:Task . }
        ex:b a ex:Task .
        """, name)
    run = Runner(rb, backend)
    run.load(rb.reference)
    run.run()
    work = {str(s) for s, _, _ in run.backend.dataset().graph(WORK)}
    assert work == {"https://example.org/t/a"}          # ex:b is in the default graph, not ex:ref


def test_dependency_check_reads_every_reference_graph(tmp_path):
    rb = rule_base(tmp_path, """
        @prefix ex: <https://example.org/t/> .
        ex:ref { ex:a a ex:Task . }
        ex:b a ex:Task .
        """)
    found = {str(r[0]) for r in rb.reference.query("SELECT ?s WHERE { ?s a <https://example.org/t/Task> }")}
    assert found == {"https://example.org/t/a", "https://example.org/t/b"}


def test_plain_turtle_reference_still_loads(tmp_path):
    rb = rule_base(tmp_path, """
        @prefix ex: <https://example.org/t/> .
        ex:b a ex:Task .
        """)
    assert len(rb.reference) == 1


def ontology(path, iri, version):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"""@prefix owl: <http://www.w3.org/2002/07/owl#> .
<{iri}> a owl:Ontology ; owl:versionIRI <{version}> .
""")


def test_locate_finds_the_apps_own_ontologies(tmp_path, monkeypatch):
    for name, env in (("SparqlPatterns", "SPARQLPATTERNS_DIR"), ("SparqlRules", "SPARQLRULES_DIR")):
        ontology(tmp_path / name / "ontologies" / f"{name}.ttl", f"https://example.org/{name}",
                 f"https://example.org/{name}1.0")
        monkeypatch.setenv(env, str(tmp_path / name))
    (tmp_path / "gistCore.ttl").write_text("")
    monkeypatch.setenv("GIST_CORE", str(tmp_path / "gistCore.ttl"))
    app = tmp_path / "app"
    ontology(app / "ontologies" / "domain.ttl", "https://example.org/domain", "https://example.org/domain1.0")
    # A stale copy of a vocabulary in the app: the repository's file still wins.
    ontology(app / "ontologies" / "copy.ttl", "https://example.org/SparqlPatterns", "https://example.org/SparqlPatterns0.9")

    v = locate(app, "14.1.0")
    assert v.resolve("https://example.org/domain1.0") == (app / "ontologies" / "domain.ttl").resolve()
    assert v.resolve("https://example.org/domain") == (app / "ontologies" / "domain.ttl").resolve()
    assert v.resolve("https://example.org/SparqlPatterns") == \
        (tmp_path / "SparqlPatterns" / "ontologies" / "SparqlPatterns.ttl").resolve()



def test_locate_names_a_sparqlpatterns_checkout_from_before_the_move(tmp_path, monkeypatch):
    """LOC-4.17: a checkout that still has gistPatterningDefinitions.ttl gets a message, not a traceback."""
    from sparqlrules.vocab import VocabError
    old = tmp_path / "SparqlPatterns"
    ontology(old / "ontologies" / "gistPatterningDefinitions.ttl", "https://example.org/p", "https://example.org/p1")
    monkeypatch.setenv("SPARQLPATTERNS_DIR", str(old))
    monkeypatch.setenv("GIST_CORE", str(tmp_path / "gistCore.ttl"))
    with pytest.raises(VocabError, match="from before the move to spat: .*tools/migrate_namespaces.py"):
        locate(tmp_path / "app", "14.1.0")

# The same cases as SparqlPatterns' validation/verify.py section 4: the pattern vocabulary's
# shapes and the compiler must accept and refuse the same templates, so that a change to
# either side shows up here.
TEMPLATES = {
    "http://example.org/e/{a}/{b}": True,
    "https://example.org/e/{a}:{b}": True,
    "urn:example:{a}": True,
    "http://example.org/e/{a}_{b}": False,
    "http://example.org/e/{a}%{b}": False,
    "http://example.org/e/{a}{b}": False,
    "e/{a}/{b}": False,
}


def _shapes_accept(template: str) -> bool:
    import re

    import pyshacl
    from rdflib import Graph

    from sparqlrules.vocab import repo_dirs
    shapes = Graph().parse(repo_dirs()["SparqlPatterns"][0] / "ontologies" / "SparqlPatternsShapes.ttl")
    slots = re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", template)
    ttl = ("@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .\n"
           "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
           f'<urn:t:v> a spat:SparqlVariable ; spat:variableText "?v" ; spat:iriTemplate "{template}" ;\n'
           + " ;\n".join(f'spat:hasSlot [ a spat:TemplateSlot ; spat:slotName "{s}" ; spat:hasSlotValue <urn:t:{s}> ]'
                         for s in slots) + " .\n"
           + "".join(f'<urn:t:{s}> a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?{s}" ; '
                     'spat:requiresDatatype xsd:string .\n' for s in slots))
    return pyshacl.validate(Graph().parse(data=ttl, format="turtle"), shacl_graph=shapes, allow_warnings=True)[0]


def _compiler_accepts(template: str) -> bool:
    from sparqlrules import RuleError
    try:
        RuleBase.check_template(template)
        return True
    except RuleError:
        return False


@pytest.mark.parametrize("template", sorted(TEMPLATES))
def test_shapes_and_compiler_agree_on_templates(template):
    assert _shapes_accept(template) == _compiler_accepts(template) == TEMPLATES[template]


# The same declarations as SparqlPatterns' validation/verify.py section 5.
DECLARATIONS = {
    'spat:oneOf ( <urn:x:a> "b" 3 )': True,
    "spat:oneOf ()": False,
    "spat:oneOf ( [ a <urn:x:Thing> ] )": False,
    'spat:oneOf ( "?y"^^spat:var )': False,
    "spat:requiresDatatype xsd:string": False,
}
DECL_HEAD = ("@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .\n"
             "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n")


@pytest.mark.parametrize("decl", sorted(DECLARATIONS))
def test_shapes_and_compiler_agree_on_declarations(tmp_path, decl):
    import pyshacl
    from rdflib import Graph

    from sparqlrules import RuleError
    from sparqlrules.vocab import repo_dirs
    ttl = DECL_HEAD + f"<https://example.org/t/var/v> a spat:SparqlVariable ; spat:variableText \"?v\" ; {decl} .\n"
    shapes = Graph().parse(repo_dirs()["SparqlPatterns"][0] / "ontologies" / "SparqlPatternsShapes.ttl")
    by_shapes = pyshacl.validate(Graph().parse(data=ttl, format="turtle"), shacl_graph=shapes, allow_warnings=True)[0]
    (tmp_path / "rules.trig").write_text(ttl)
    try:
        RuleBase([tmp_path / "rules.trig"])
        by_compiler = True
    except RuleError:
        by_compiler = False
    assert by_shapes == by_compiler == DECLARATIONS[decl]
