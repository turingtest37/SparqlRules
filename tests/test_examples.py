"""The examples in examples/: those the compiler supports compile, the others are refused for
the reason examples/README.md gives, and the lab-safety job does what its README says."""

from pathlib import Path

import pytest
from rdflib import Namespace, RDF

from sparqlrules.backends import runnable
from sparqlrules import RuleBase, RuleError, Runner

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
LAB = EXAMPLES / "lab-safety"
LSX = Namespace("http://example.org/labsafety/ns/")
DERIVED = "urn:sparqlrules:example:labsafety:derived"

COMPILES = ["example_aggregation_rule.trig", "example_archiving_rule.trig", "example_binding_rule.trig",
            "example_for_each_rule_set.trig", "example_graph_rule.trig",
            "example_minting_function_rule.trig", "example_minting_rule.trig",
            "example_multi_construct_rule.trig", "example_multi_match_rule.trig", "example_pattern_id_rule.trig", "example_nac_rule.trig", "example_oneof_rule.trig",
            "example_rewrite_rule.trig", "example_rule.trig"]
REFUSED = {
    "example_rule_invalid.trig": "",
}
#  Not rules: a history's record and its negative (VOC-6), checked by validation/verify.py.
HISTORY = ["example_history.trig", "example_history_invalid.trig"]


def test_every_example_is_listed():
    assert {f.name for f in EXAMPLES.glob("*.trig")} == set(COMPILES) | set(REFUSED) | set(HISTORY)


@pytest.mark.parametrize("name", HISTORY)
def test_a_history_is_not_a_rule_base(name):
    """VOC-6: the history's terms never appear in rules; a file holding only a record has none."""
    rb = RuleBase([EXAMPLES / name])
    assert rb.rules == [] and rb.steps == []


@pytest.mark.parametrize("name", COMPILES)
def test_example_compiles(name):
    rb = RuleBase([EXAMPLES / name])
    assert rb.rules and all(rb.compile(r) for r in rb.rules)


def one_request(text: str) -> None:
    """text is one SPARQL Update request, with its PREFIX declarations once, before any operation."""
    from rdflib.plugins.sparql.parser import parseUpdate
    lines = [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    prefixes = [i for i, line in enumerate(lines) if line.startswith("PREFIX ")]
    assert prefixes == list(range(len(prefixes))), "PREFIX declarations after the first operation"
    assert len({lines[i] for i in prefixes}) == len(prefixes), "a PREFIX declared twice"
    parseUpdate(text)


@pytest.mark.parametrize("dialect", ["generic", "jena", "allegrograph"])
@pytest.mark.parametrize("name", COMPILES)
def test_listing_and_script_are_each_one_request(name, dialect):
    from datetime import datetime, timezone
    rb = RuleBase([EXAMPLES / name], dialect=dialect)
    one_request(rb.listing())
    item = {} if rb.for_each is None else None
    if item is not None:
        one_request(rb.script(item, unroll=2, now=datetime(2026, 10, 24, 22, 15, 30, tzinfo=timezone.utc)))


def test_a_comment_only_step_goes_with_the_next_update():
    rb = RuleBase([EXAMPLES / "example_archiving_rule.trig"])
    text = rb.listing()
    assert "(archive)" in text and "; ;" not in text.replace("\n", " ").replace("  ", " ")
    one_request(text)


@pytest.mark.parametrize("name", sorted(REFUSED))
def test_example_is_refused(name):
    with pytest.raises(RuleError, match=REFUSED[name]):
        RuleBase([EXAMPLES / name])


def lab_rules(*names):
    return RuleBase([LAB / n for n in names])


@pytest.mark.parametrize("backend", runnable())
def test_lab_safety(backend):
    rb = lab_rules("01-flag-elevated-alt.trig", "02-open-safety-review.trig", "lab-safety.trig")
    assert [r.iri.split("/")[-1] for r in rb.rules] == ["FlagElevatedALT", "OpenSafetyReview"]
    run = Runner(rb, backend)
    run.load((LAB / "data.trig").read_text())
    assert [n for _, n, _ in run.run(count=True)] == [3, 9]
    derived = run.backend.dataset().graph(DERIVED)
    flagged = {str(s).rsplit("_", 1)[-1] for s in derived.subjects(RDF.type, LSX.ElevatedLiverEnzyme)}
    assert flagged == {"1001", "1003", "1004"}
    reviews = {str(s).rsplit("/", 1)[-1] for s in derived.subjects(RDF.type, LSX.SafetyReview)}
    assert reviews == {"S001", "S003"}
    assert [n for _, n, _ in run.run(count=True)] == [0, 0]          # the second night adds nothing


@pytest.mark.parametrize("backend", runnable())
def test_lab_safety_review_alone_finds_nothing(backend):
    run = Runner(lab_rules("02-open-safety-review.trig"), backend)
    run.load((LAB / "data.trig").read_text())
    assert [n for _, n, _ in run.run(count=True)] == [0]
