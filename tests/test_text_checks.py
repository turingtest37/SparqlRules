"""The checks on srul:bindText and srul:filterText (RB-3.17, RB-3.18, RB-6.100 to 6.103, RB-6.136):
a text is an expression and nothing else, whatever its strings hold (F-3)."""

import textwrap

import pytest

from sparqlrules import RuleBase, RuleError
from sparqlrules.expr import check_text, text_vars

#  F-3 (RB-3.B1): the finding's own scenario, and a variant the old check passed with nothing left
#  over: a '"' made the rest of the text look like a double-quoted string.
SPLICES = [
    """?a = '"' ) } ; DROP ALL ; INSERT DATA { <urn:x> <urn:y> <urn:z> } # \"""",
    """'"' ) } ; DROP ALL ; ( \"""",
    """?a = '''"''' ) } ; DROP ALL ; ( \"""",
]


@pytest.mark.parametrize("text", SPLICES)
def test_a_text_cannot_close_its_filter(text):
    """RB-3.18, F-3: a quote inside a single-quoted string opens nothing, so what follows is checked."""
    with pytest.raises(RuleError, match="filterText"):
        check_text("R", "filterText", text)


@pytest.mark.parametrize("text", [
    "CONTAINS(?n, '{x};#')",
    "?n = '''it's \"fine\" {}'''",
    '?n = """line one\nline two"""',
    "?n = 'say \\'hi\\''",
    '?n = "a \\"quoted\\" word"',
    '?n = """two quotes "" then text"""',
    "?a < ?b && ?c > 3",
    "<urn:x#y> = ?g",
])
def test_strings_of_every_form_are_strings(text):
    """RB-3.17: the four SPARQL string forms and IRIs are skipped, whatever they hold."""
    check_text("R", "filterText", text)


@pytest.mark.parametrize("text", ['?n = "abc', "?n = 'abc", '?n = """abc', "?n = '''abc", '?n = "a\nb"'])
def test_a_string_that_does_not_close_is_refused(text):
    """RB-6.136: a quote left over is a string that would reach past the text."""
    with pytest.raises(RuleError, match="has a quote that does not close a string"):
        check_text("R", "filterText", text)


def test_a_variable_in_a_single_quoted_string_is_not_read():
    """RB-3.17: text_vars skips single-quoted strings as it does double-quoted ones."""
    assert text_vars("CONCAT(?a, '?b', '''?c''', \"?d\")") == {"?a"}


def test_the_compiler_refuses_the_splice(tmp_path):
    """RB-3.18, F-3: through a whole rule base, as srul:filterText."""
    p = tmp_path / "rules.trig"
    p.write_text(textwrap.dedent('''
        @prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
        @prefix srul: <https://w3id.org/sparqlrules/ns/> .
        @prefix ex:   <https://example.org/t/> .
        @prefix v:    <https://example.org/t/var/> .
        @prefix :     <https://example.org/t/rules/> .
        v:a a spat:SparqlVariable , spat:LiteralVariable ; spat:variableText "?a" .
        :R a srul:Rule ; srul:rewriteMode srul:_RewriteMode_assert ;
            srul:hasMatchPattern :R_L ; srul:hasConstructPattern :R_R ;
            srul:hasFilterCondition [ a srul:FilterCondition ;
                srul:filterText """?a = '\\"' ) } ; DROP ALL ; ( \\"""" ] .
        :R_L a spat:SparqlPattern .
        :R_R a spat:SparqlPattern .
        :R_L { ex:s ex:p "?a"^^spat:var . }
        :R_R { ex:s ex:q ex:o . }
        '''))
    with pytest.raises(RuleError, match="filterText"):
        RuleBase([p])


@pytest.mark.parametrize("escape", ["u0022", "U00000022", "u0041"])
def test_a_codepoint_escape_is_refused(escape):
    """RB-6.138: rdflib decodes \\u and \\U before parsing, oxigraph and Fuseki do not, so the text would mean
    two things; refused anywhere, in a string too."""
    bs = chr(92)
    with pytest.raises(RuleError, match=r"uses a \\u or \\U escape"):
        check_text("R", "filterText", '?a = "x' + bs + escape + ' || true || ' + bs + escape + '"')
