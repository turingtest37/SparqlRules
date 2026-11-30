"""sparqlrules check on an application whose imports do not resolve, or whose rule file is not
TriG (F-20): CLI-2.4, CLI-2.9, CLI-2.10, CLI-2.11, CLI-2.16, CLI-2.22, CLI-2.23, VAL-5.5, VAL-5.6.

Reference: none to compare with (`check.py` is a missing reference in specs/testing/coverage-matrix.md,
R-3); the expected lines are the ones CLI-2.7, CLI-2.9, CLI-2.22 and CLI-2.23 specify."""

import io
import textwrap

import pytest

from sparqlrules import check, validate
from sparqlrules.manifest import load
from sparqlrules.vocab import locate

DEFS = "https://w3id.org/sparqlrules/ontology/SparqlRuleDefinitionsX.x.x"
OLD_DEFS = "https://w3id.org/sparqlrules/ontology/SparqlRulesDefinitionsX.x.x"   # the name before Q-11

RULES = """\
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix ex: <https://example.org/app/> .
@prefix v: <https://example.org/app/var/> .

<https://example.org/app/ontology> a owl:Ontology ; owl:imports <{imports}> .

ex:_Rule:Copy a srul:Rule ;
    srul:hasMatchPattern ex:_SparqlPattern:L ;
    srul:hasConstructPattern ex:_SparqlPattern:R ;
    srul:rewriteMode srul:_RewriteMode_assert .
ex:_SparqlPattern:L a spat:SparqlPattern .
ex:_SparqlPattern:L {{ v:_x a ex:A . }}
ex:_SparqlPattern:R a spat:SparqlPattern .
ex:_SparqlPattern:R {{ v:_x a ex:B . }}
v:_x a spat:SparqlVariable ; spat:variableText "?x" .
"""


def app(tmp_path, imports=DEFS, negative=""):
    (tmp_path / "rules.trig").write_text(RULES.format(imports=imports))
    (tmp_path / "sparqlrules.toml").write_text(textwrap.dedent("""\
        [[ruleset]]
        name = "first"
        rules = ["rules.trig"]
        """) + negative)
    return load(tmp_path)


def run(m, only=None):
    out = io.StringIO()
    ok = check.run(m, only=only, out=out)
    return ok, out.getvalue()


def lines(text, word):
    return [l for l in text.splitlines() if l.startswith(f"  {word}  ")]


def test_imports_that_resolve_pass(tmp_path):
    """The fixture itself is sound: with the right import every stage passes."""
    ok, text = run(app(tmp_path))
    assert ok, text
    assert not lines(text, "FAIL")
    assert any(l.startswith(f"  PASS  {DEFS}") for l in lines(text, "PASS"))


def test_unresolved_import_is_a_fail_line_not_a_crash(tmp_path):
    """CLI-2.4, CLI-2.9, CLI-2.23: the import fails with what imports it and the close match the
    vocabularies have; no traceback; compile still runs."""
    ok, text = run(app(tmp_path, imports=OLD_DEFS))
    assert not ok
    fail = [l for l in lines(text, "FAIL") if l.startswith(f"  FAIL  {OLD_DEFS}  ")]
    assert fail == [f"  FAIL  {OLD_DEFS}  does not resolve to a local file "
                    f"(imported by https://example.org/app/ontology); the vocabularies have <{DEFS}>"]
    assert any(l.startswith("  PASS  1 rules compile") for l in lines(text, "PASS"))


def test_stages_that_read_the_vocabulary_fail_as_not_checked(tmp_path):
    """CLI-2.10, CLI-2.11, CLI-2.23: terms (one per prefix) and shacl fail with the not-checked
    detail instead of listing every term the missing ontology would have declared."""
    ok, text = run(app(tmp_path, imports=OLD_DEFS), only=["terms", "shacl"])
    assert not ok
    failed = lines(text, "FAIL")
    assert len(failed) == 4
    assert all(l.endswith(check.NOT_CHECKED) for l in failed)
    assert [l.split("  ")[2].split(":")[0] for l in failed[:3]] == ["srul", "spat", "gist"]
    assert "undeclared" not in text


def test_stages_that_do_not_need_the_imports_still_pass(tmp_path):
    """CLI-2.23: with --only compile an unresolved import is not reported and does not fail the run."""
    ok, text = run(app(tmp_path, imports=OLD_DEFS), only=["compile"])
    assert ok, text


def test_no_suggestion_without_a_close_match(tmp_path):
    """CLI-2.9: the hint appears only when a vocabulary IRI is a close match."""
    ok, text = run(app(tmp_path, imports="http://nowhere.example/x"), only=["imports"])
    assert not ok
    assert lines(text, "FAIL") == ["  FAIL  http://nowhere.example/x  does not resolve to a local file "
                                   "(imported by https://example.org/app/ontology)"]


def test_negatives_that_read_the_vocabulary_are_not_checked(tmp_path):
    """CLI-2.16, CLI-2.23: a terms or shacl negative case would pass for the wrong reason against an
    incomplete vocabulary, so it fails as not checked; a compile case runs as usual."""
    negative = textwrap.dedent("""
        [[ruleset.negative]]
        label = "a misspelt term"
        stage = "terms"
        replace = ["srul:rewriteMode", "srul:rewriteMood"]

        [[ruleset.negative]]
        label = "an untyped variable"
        stage = "shacl"
        replace = ['v:_x a spat:SparqlVariable ;', 'v:_x']

        [[ruleset.negative]]
        label = "no construct pattern"
        stage = "compile"
        replace = ["srul:hasConstructPattern ex:_SparqlPattern:R ;", ""]
        """)
    ok, text = run(app(tmp_path, imports=OLD_DEFS, negative=negative), only=["negatives"])
    assert not ok
    assert lines(text, "FAIL") == [f"  FAIL  term check refuses a misspelt term  {check.NOT_CHECKED}",
                                   f"  FAIL  SHACL refuses an untyped variable  {check.NOT_CHECKED}"]
    assert lines(text, "PASS") == ["  PASS  compiler refuses no construct pattern"]


def test_unparsable_rule_file_fails_its_ruleset_only(tmp_path):
    """CLI-2.22: a file that is not TriG fails its ruleset, with the compiler's message, and the
    next ruleset is still checked."""
    (tmp_path / "rules.trig").write_text("this is { not TriG")
    (tmp_path / "second.trig").write_text(RULES.format(imports=DEFS))
    (tmp_path / "sparqlrules.toml").write_text(
        '[[ruleset]]\nname = "first"\nrules = ["rules.trig"]\n\n'
        '[[ruleset]]\nname = "second"\nrules = ["second.trig"]\n')
    ok, text = run(load(tmp_path))
    assert not ok
    failed = lines(text, "FAIL")
    assert len(failed) == 1
    assert failed[0].startswith(f"  FAIL  the rule files are valid TriG  {tmp_path / 'rules.trig'}: not valid TriG: ")
    assert "  note  the other stages need the rules: not run" in text
    assert "== second: second.trig" in text
    assert any(l.startswith("  PASS  1 rules compile") for l in lines(text, "PASS"))


def test_closure_raises_without_missing_and_records_with_it(tmp_path):
    """VAL-5.5, VAL-5.6: the API callers other than check use is unchanged; with `missing` the walk
    records the import and goes on."""
    m = app(tmp_path, imports=OLD_DEFS)
    vocab = locate(m.root, m.gist_core)
    paths = m.rulesets[0].rules
    with pytest.raises(FileNotFoundError, match="does not resolve to a local file"):
        validate.closure(paths, vocab)
    missing = []
    graph, found = validate.vocabulary(paths, vocab, missing)
    assert [(str(a), str(b)) for a, b in missing] == [(OLD_DEFS, "https://example.org/app/ontology")]
    assert list(map(str, found)) == ["https://example.org/app/ontology"]
    assert len(graph) == 0


def test_missing_imports_come_after_the_substitution_notes(tmp_path):
    """CLI-2.9: closure checks, then the gist core substitution notes, then the missing imports."""
    app(tmp_path, imports=OLD_DEFS)
    rules = tmp_path / "rules.trig"
    rules.write_text(rules.read_text().replace(
        f"owl:imports <{OLD_DEFS}> .",
        f"owl:imports <{OLD_DEFS}>, <https://w3id.org/semanticarts/ontology/gistCore13.0.0> ."))
    ok, text = run(load(tmp_path), only=["imports"])
    assert not ok
    section = text.split("\nimports\n", 1)[1].split("\n== vocabulary versions", 1)[0]
    body = [l for l in section.splitlines() if l.startswith("  ")]
    kinds = [l.split()[0] for l in body]
    assert kinds == ["PASS", "PASS", "note", "FAIL"], body
    assert body[3].startswith(f"  FAIL  {OLD_DEFS}  ")


def test_the_round_note_says_what_every_store_does():
    """CLI-2.17 (F-29): the ROUND note gives the SPARQL rule, which every backend follows (BE-1.12), and
    does not say rdflib rounds halves away from zero."""
    note = check.PORTABILITY["ROUND"]
    assert note == ("uses ROUND, which rounds halves toward positive infinity per the SPARQL spec "
                    "(ROUND(-2.5) is -2, ROUND(2.5) is 3); srul:_Function_roundHalfAwayFromZero rounds them "
                    "away from zero")
    assert "rdflib" not in note
