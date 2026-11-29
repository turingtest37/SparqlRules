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


# -- examples/triple-terms (TT-1, Q-16) --------------------------------------------------------------

TT = EXAMPLES / "triple-terms"
TT_RULES = sorted(TT.glob("0*.trig"))
#  Worked out by hand from data.trig and the three rule files (see examples/triple-terms/README.md).
TT_EXPECTED = {
    "accepted": ["d:ann ex:worksFor d:acme .",          # example 1: HR, not retracted (Dee's is)
                 "d:cy ex:worksFor d:globex .",         # example 2: the crawler at 0.91
                 "d:eve ex:knows d:ann ."],             # example 2: the crawler at 0.95
    "review": ["d:c2 ex:about <<( d:bob ex:worksFor d:acme )>> .",   # example 2: 0.62
               "d:c2 rdf:type ex:NeedsReview ."],
    "derived": ["d:_Derivation_E1 prov:wasDerivedFrom d:c1 .",       # example 3, from each accepted
                "d:_Derivation_E1 rdf:reifies <<( d:ann ex:worksInSector d:energy )>> .",
                "d:_Derivation_E3 prov:wasDerivedFrom d:c3 .",
                "d:_Derivation_E3 rdf:reifies <<( d:cy ex:worksInSector d:retail )>> .",
                "d:ann ex:worksInSector d:energy .",
                "d:cy ex:worksInSector d:retail ."],
}


def _tt_run():
    import importlib.util
    spec = importlib.util.spec_from_file_location("tt_run", TT / "run.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("backend", [b for b in runnable() if b != "rdflib"])
def test_triple_term_examples_do_what_their_readme_says(backend):
    assert _tt_run().run(backend) == TT_EXPECTED


def test_triple_term_examples_order_and_refuse_sparql11():
    rb = _tt_run().rule_base()
    assert [s.label for s in rb.steps][-1] == "Derive a person's sector, and record the claim it came from"
    for f in TT_RULES:
        with pytest.raises(RuleError, match="holds a triple term, which SPARQL 1.1 cannot express"):
            RuleBase([f])


def test_triple_term_examples_listing_is_sparql12():
    """The listing the README shows: VERSION "1.2", triple terms in the patterns, TRIPLE(...) in the
    unpivot; and a SPARQL 1.2 store (oxigraph) takes it as one update request."""
    import pyoxigraph as ox
    text = _tt_run().rule_base().listing()
    assert '\nVERSION "1.2"\n' in text and "?claim rdf:reifies <<( ?who ?rel ?what )>> ." in text
    assert "TRIPLE(?who, ex:worksInSector, ?sector)" in text
    ox.Store().update(text)
