"""sparqlrules compile on the command line (CLI-1.13 to 1.17)."""

import textwrap

import pytest

from sparqlrules.cli import main

FOREACH = """
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix gist: <https://w3id.org/semanticarts/ns/ontology/gist/> .
@prefix ex:   <https://example.org/t/> .
@prefix v:    <https://example.org/t/var/> .
@prefix :     <https://example.org/t/rules/> .
v:t a spat:SparqlVariable ; spat:variableText "?t" .
:Tasks a srul:RuleSet ; srul:forEach :Tasks_Items ; srul:orderBy ( v:t ) ; srul:strategy srul:Once .
:Tasks_Items a spat:SparqlPattern .
:Tasks_Items { v:t a ex:Task . }
:Tasks_1 a gist:OrderedMember ; gist:isMemberOf :Tasks ; gist:providesOrderFor :Close ; gist:sequence 1 .
:Close a srul:Rule ; srul:rewriteMode srul:_RewriteMode_rewrite ; srul:strategy srul:Once ;
    srul:hasMatchPattern :Close_L ; srul:hasConstructPattern :Close_R .
:Close_L a spat:SparqlPattern .
:Close_R a spat:SparqlPattern .
:Close_L { v:t a ex:Task ; ex:status ex:Open . }
:Close_R { v:t a ex:Task ; ex:status ex:Closed . }
"""

PLAIN = """
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix ex:   <https://example.org/t/> .
@prefix v:    <https://example.org/t/var/> .
@prefix :     <https://example.org/t/rules/> .
v:t a spat:SparqlVariable ; spat:variableText "?t" .
:Close a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
    srul:hasMatchPattern :Close_L ; srul:hasConstructPattern :Close_R .
:Close_L a spat:SparqlPattern .
:Close_R a spat:SparqlPattern .
:Close_L { v:t a ex:Task . }
:Close_R { v:t ex:seen ex:Yes . }
"""

REFUSAL = ("sparqlrules: --script on a srul:forEach rule set needs --item: without one, the script would "
           "process every item at once, not one at a time in order\n")


def app(tmp_path, rules):
    (tmp_path / "rules.trig").write_text(textwrap.dedent(rules))
    (tmp_path / "sparqlrules.toml").write_text('[[ruleset]]\nname = "r"\nrules = ["rules.trig"]\n')
    return str(tmp_path / "sparqlrules.toml")


def run(argv, capsys):
    code = main(argv)
    out, err = capsys.readouterr()
    return code, out, err


def test_script_on_a_for_each_set_needs_an_item(tmp_path, capsys):
    """CLI-1.16 (F-4): without --item, refused, nothing written."""
    assert run(["-C", app(tmp_path, FOREACH), "compile", "--script"], capsys) == (2, "", REFUSAL)


def test_script_on_a_for_each_set_with_an_item(tmp_path, capsys):
    """CLI-1.16: with --item, the script is that item's."""
    code, out, err = run(["-C", app(tmp_path, FOREACH), "compile", "--script", "--item", "t=https://example.org/t/a"],
                         capsys)
    assert (code, err) == (0, "") and "<https://example.org/t/a>" in out


@pytest.mark.parametrize("argv", [["compile", "--script"], ["compile"]])
def test_a_rule_base_without_for_each_needs_no_item(tmp_path, capsys, argv):
    """CLI-1.16: only a forEach set needs one; the listing of a forEach set needs none either."""
    assert run(["-C", app(tmp_path, PLAIN), *argv], capsys)[0] == 0
    assert run(["-C", app(tmp_path, FOREACH), "compile"], capsys)[0] == 0
