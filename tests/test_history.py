"""RUN-4: a run's history -- reading it, numbering, revert and rollback, what turns it on and what it refuses --
on every runnable backend (fuseki too with $SPARQLRULES_FUSEKI_TEST). What a recorded run writes
is checked against hand-worked references by the history/* conformance cases; these tests check
the rest, with expected values worked out by hand from the rules and data below."""

import tomllib
from datetime import datetime, timezone
from pathlib import Path

import pyshacl
import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import RDF

from sparqlrules import History, RuleBase, RuleError, Runner
from sparqlrules import validate
from sparqlrules.backends import runnable
from sparqlrules.backends.oxigraph import OxigraphBackend
from sparqlrules.conformance import parse, quads
from sparqlrules.vocab import locate

SUITE = Path(__file__).resolve().parent.parent / "validation" / "conformance"
EX = "https://example.org/conformance/"
D = EX + "data/"
NOW = datetime(2026, 11, 5, 12, 0, 0, tzinfo=timezone.utc)
CLOCK = lambda: NOW  # noqa: E731

PREFIXES = f"""@prefix rdf:   <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix xsd:   <http://www.w3.org/2001/XMLSchema#> .
@prefix skos:  <http://www.w3.org/2004/02/skos/core#> .
@prefix gist:  <https://w3id.org/semanticarts/ns/ontology/gist/> .
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix ex:    <{EX}> .
@prefix d:     <{D}> .
@prefix v:     <{EX}var/> .
@prefix :      <{EX}rules/> .
"""

# A rewrite in a one-rule set: every pending transaction in the ledger is closed.
CLOSE = PREFIXES + """
:Ledger a srul:RuleSet ; srul:strategy srul:Once .
:Ledger_1 a gist:OrderedMember ; gist:isMemberOf :Ledger ; gist:providesOrderFor :Close ; gist:sequence 1 .
:Close a srul:Rule ; skos:prefLabel "Close pending transactions" ;
    srul:rewriteMode srul:_RewriteMode_rewrite ; srul:strategy srul:Once ;
    srul:hasMatchPattern :Close_L ; srul:hasConstructPattern :Close_R .
:Close_L a spat:SparqlPattern ; srul:inGraph d:ledger .
:Close_L { v:t ex:status ex:Pending . }
:Close_R a spat:SparqlPattern ; srul:inGraph d:ledger .
:Close_R { v:t ex:status ex:Done . }
v:t a spat:SparqlVariable ; spat:variableText "?t" .
"""
LEDGER = f"""<{D}ledger> {{ <{D}t1> <{EX}status> <{EX}Pending> . <{D}t2> <{EX}status> <{EX}Done> . }}"""

# An assert in the default graph: every item is tagged.
TAG = PREFIXES + """
:Tag a srul:Rule ; skos:prefLabel "Tag every item" ;
    srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasMatchPattern :Tag_L ; srul:hasConstructPattern :Tag_R .
:Tag_L a spat:SparqlPattern .
:Tag_L { v:x a ex:Item . }
:Tag_R a spat:SparqlPattern .
:Tag_R { v:x ex:status ex:Tagged . }
v:x a spat:SparqlVariable ; spat:variableText "?x" .
"""


def rules(tmp_path, text, name="rules.trig") -> RuleBase:
    f = tmp_path / name
    f.write_text(text)
    return RuleBase([f])


def snapshot(be) -> set:
    return quads(be.dataset())


def iri(local: str) -> URIRef:
    return URIRef(D + local)


def T(s, p, o):
    return (URIRef(D + s), URIRef(EX + p), URIRef(EX + o))


# -- turning it on ------------------------------------------------------------------------

@pytest.mark.parametrize("base", ["urn:h", "relative/", "urn:h:with space:", "http://x.org/h"])
def test_a_base_that_is_not_an_absolute_iri_ending_in_a_separator_is_refused(base):
    """RUN-4.1, RUN-4-E1."""
    with pytest.raises(RuleError, match="must be an absolute IRI ending in"):
        History(base)


@pytest.mark.parametrize("backend", runnable())
def test_a_clock_with_no_time_zone_is_refused(tmp_path, backend):
    """RUN-4.1: the record's times say their zone."""
    run = Runner(rules(tmp_path, TAG), backend, history=History("urn:h:", clock=lambda: datetime(2026, 11, 5)))
    run.load(f"<{D}a> a <{EX}Item> .")
    with pytest.raises(RuleError, match="time zone"):
        run.run()


@pytest.mark.parametrize("backend", runnable())
def test_without_a_history_nothing_is_recorded(tmp_path, backend):
    """RUN-4.2: history=None is the runner as it was."""
    run = Runner(rules(tmp_path, CLOSE), backend)
    run.load(LEDGER)
    run.run()
    assert History("urn:h:").latest(run.backend) == 0
    assert {str(g) for *_, g in snapshot(run.backend)} == {D + "ledger"}


def test_recording_never_runs_a_rule_in_the_store(tmp_path):
    """RUN-4.11: a backend that would run the rewrite as an update in the store runs it as a SELECT
    while recording, so the change is seen and recorded."""
    h = History("urn:h:", clock=CLOCK)
    run = Runner(rules(tmp_path, CLOSE), OxigraphBackend(updates_in_store=True), history=h)
    run.load(LEDGER)
    assert run.run()[0][1] == 2         # exact, not None (RUN-4.12)
    assert h.records(run.backend)[0].removed == {iri("ledger"): {T("t1", "status", "Pending")}}


# -- reading ------------------------------------------------------------------------------

@pytest.mark.parametrize("backend", runnable())
def test_records_say_what_changed_where_by_which_rule(tmp_path, backend):
    """RUN-4.9, RUN-4.17: the rewrite closed t1 (t2 was done already) in the ledger graph."""
    h = History("urn:h:", clock=CLOCK, actor="urn:example:nightly")
    run = Runner(rules(tmp_path, CLOSE), backend, history=h)
    run.load(LEDGER)
    run.run()
    [rec] = h.records(run.backend)
    assert rec.sequence == 1 and rec.iri == URIRef("urn:h:1")
    assert rec.rule == URIRef(EX + "rules/Close") and rec.rule_set == URIRef(EX + "rules/Ledger")
    assert rec.started == NOW and rec.ended == NOW
    assert rec.actor == URIRef("urn:example:nightly")
    assert rec.added == {iri("ledger"): {T("t1", "status", "Done")}}
    assert rec.removed == {iri("ledger"): {T("t1", "status", "Pending")}}
    assert h.latest(run.backend) == 1


@pytest.mark.parametrize("backend", runnable())
def test_the_default_graph_is_reported_as_none(tmp_path, backend):
    """RUN-4.17: srul:_Graph_default in the record, None to a caller."""
    h = History("urn:h:", clock=CLOCK)
    run = Runner(rules(tmp_path, TAG), backend, history=h)
    run.load(f"<{D}a> a <{EX}Item> .")
    run.run()
    assert h.records(run.backend)[0].added == {None: {T("a", "status", "Tagged")}}


@pytest.mark.parametrize("backend", runnable())
def test_numbers_continue_across_runs_and_runners_sharing_a_store(tmp_path, backend):
    """RUN-4.10: a second Runner on the same store numbers on from the first's last record, and a
    run that changes nothing takes no number."""
    h = History("urn:h:", clock=CLOCK)
    first = Runner(rules(tmp_path, TAG, "tag.trig"), backend, history=h)
    first.load(f"<{D}a> a <{EX}Item> .")
    first.run()
    first.run()                                    # nothing new: no record
    first.load(f"<{D}b> a <{EX}Item> .")
    second = Runner(rules(tmp_path, TAG, "tag2.trig"), first.backend, history=History("urn:h:", clock=CLOCK))
    second.run()
    assert [r.sequence for r in h.records(first.backend)] == [1, 2]
    assert h.records(first.backend)[1].added == {None: {T("b", "status", "Tagged")}}


@pytest.mark.parametrize("backend", runnable())
def test_each_for_each_item_is_a_record_of_its_own(backend):
    """RUN-4.4: forEach/order runs its member once per transaction, in order; each changing
    application is a record, numbered in the order the items ran (t1, t2, t3)."""
    d = SUITE / "forEach" / "order"
    h = History("urn:h:", clock=CLOCK)
    run = Runner(RuleBase([d / "rules.trig"]), backend, history=h)
    run.load((d / "input.trig").read_text())
    run.run()
    recs = h.records(run.backend)
    assert len(recs) == 3
    # each also moves the account's balance; the transaction it ran for is the other subject
    subjects = [{str(s).rsplit("/", 1)[-1] for triples in r.added.values() for s, _, _ in triples} for r in recs]
    assert [sorted(s - {"acct"}) for s in subjects] == [["t1"], ["t2"], ["t3"]]
    want = quads(parse(d / "expected.trig"))
    assert {q for q in snapshot(run.backend) if not str(q[3] or "").startswith("urn:h:")} == want


@pytest.mark.parametrize("backend", runnable())
def test_a_construct_refresh_counts_what_it_produced(tmp_path, backend):
    """RUN-4.13: the report still counts the output produced (2), not the net change (z out, b in)."""
    d = SUITE / "history" / "construct-refresh"
    run = Runner(RuleBase([d / "rules.trig"]), backend, history=History("urn:h:", clock=CLOCK))
    run.load((d / "input.trig").read_text())
    assert run.run() == [("Every item, seen", 2, pytest.approx(0, abs=60))]


@pytest.mark.parametrize("backend", runnable())
def test_two_construct_writers_rerun_record_nothing(backend):
    """RUN-4.13: the second run over the same input changes nothing, so writes no record; the
    report counts what each writer produced that the one before had not (2, then 1)."""
    d = SUITE / "history" / "construct-two-writers"
    h = History("urn:h:", clock=CLOCK)
    run = Runner(RuleBase([d / "rules.trig"]), backend, history=h)
    run.load((d / "input.trig").read_text())
    assert [n for _, n, _ in run.run()] == [2, 1]
    after = snapshot(run.backend)
    assert [n for _, n, _ in run.run()] == [2, 1]
    assert snapshot(run.backend) == after
    assert h.latest(run.backend) == 2


# -- rollback ---------------------------------------------------------------------------------

@pytest.mark.parametrize("backend", runnable())
def test_rollback_restores_the_store_exactly_and_drops_the_record(tmp_path, backend):
    """RUN-4.18: after a rollback the dataset is the input, quad for quad; numbering starts again at 1."""
    h = History("urn:h:", clock=CLOCK)
    run = Runner(rules(tmp_path, CLOSE), backend, history=h)
    run.load(LEDGER)
    before = snapshot(run.backend)
    run.run()
    assert snapshot(run.backend) != before
    assert h.rollback(run.backend) == [1]
    assert snapshot(run.backend) == before
    assert h.latest(run.backend) == 0
    run.run()
    assert [r.sequence for r in h.records(run.backend)] == [1]


@pytest.mark.parametrize("backend", runnable())
def test_rollback_takes_the_latest_first(tmp_path, backend):
    """RUN-4.18: two records rolled back newest first, back to the input; one leaves the first."""
    h = History("urn:h:", clock=CLOCK)
    tag = Runner(rules(tmp_path, TAG, "tag.trig"), backend, history=h)
    tag.load(f"<{D}a> a <{EX}Item> .")
    before = snapshot(tag.backend)
    tag.run()
    middle = snapshot(tag.backend)
    tag.load(f"<{D}b> a <{EX}Item> .")
    tag.run()
    assert h.rollback(tag.backend) == [2]
    assert snapshot(tag.backend) == middle | {(iri("b"), RDF.type, URIRef(EX + "Item"), None)}
    assert h.rollback(tag.backend) == [1]
    assert snapshot(tag.backend) == before | {(iri("b"), RDF.type, URIRef(EX + "Item"), None)}


@pytest.mark.parametrize("backend", runnable())
def test_rolling_back_more_than_is_recorded_is_refused_before_anything_changes(tmp_path, backend):
    """RUN-4-E4."""
    h = History("urn:h:", clock=CLOCK)
    run = Runner(rules(tmp_path, CLOSE), backend, history=h)
    run.load(LEDGER)
    run.run()
    after = snapshot(run.backend)
    with pytest.raises(RuleError, match="cannot roll back 2 records: the history holds 1"):
        h.rollback(run.backend, count=2)
    assert snapshot(run.backend) == after


@pytest.mark.parametrize("backend", runnable())
def test_rollback_refuses_when_the_store_changed_since(tmp_path, backend):
    """RUN-4-E5: t1's done status, which record 1 added, was taken out by hand since."""
    h = History("urn:h:", clock=CLOCK)
    run = Runner(rules(tmp_path, CLOSE), backend, history=h)
    run.load(LEDGER)
    run.run()
    run.backend.write({(*T("t1", "status", "Done"), iri("ledger"))}, set())
    with pytest.raises(RuleError, match="cannot roll back record 1: the store changed since it was made"):
        h.rollback(run.backend)


@pytest.mark.parametrize("count", [0, -1])
def test_rolling_back_fewer_than_one_record_is_refused(tmp_path, count):
    """RUN-4-E4: a count below 1 rolls back nothing (-1 would otherwise roll back all but the oldest)."""
    h = History("urn:h:", clock=CLOCK)
    run = Runner(rules(tmp_path, CLOSE), "oxigraph", history=h)
    run.load(LEDGER)
    run.run()
    with pytest.raises(RuleError, match=f"cannot roll back {count} records"):
        h.rollback(run.backend, count=count)
    assert h.latest(run.backend) == 1


# -- revert -------------------------------------------------------------------------

# A second rule, which changes what TAG asserted: every tagged item becomes untagged.
UNTAG = PREFIXES + """
:Untag a srul:Rule ; skos:prefLabel "Untag every tagged item" ;
    srul:rewriteMode srul:_RewriteMode_rewrite ; srul:strategy srul:Once ;
    srul:hasMatchPattern :Untag_L ; srul:hasConstructPattern :Untag_R .
:Untag_L a spat:SparqlPattern .
:Untag_L { v:x ex:status ex:Tagged . }
:Untag_R a spat:SparqlPattern .
:Untag_R { v:x ex:status ex:Untagged . }
v:x a spat:SparqlVariable ; spat:variableText "?x" .
"""
TAGGED, UNTAGGED = (*T("a", "status", "Tagged"), None), (*T("a", "status", "Untagged"), None)


@pytest.mark.parametrize("backend", runnable())
def test_revert_records_the_inverse_and_the_history_only_grows(tmp_path, backend):
    """RUN-4.19, RUN-4.20: record 1 closed t1; reverting it writes record 2, a reversion naming
    record 1, whose change is record 1's swapped. The ledger is back as it was; both records stay."""
    h = History("urn:h:", clock=CLOCK, actor="urn:example:steward")
    run = Runner(rules(tmp_path, CLOSE), backend, history=h)
    run.load(LEDGER)
    before = {q for q in snapshot(run.backend) if q[3] == iri("ledger")}
    run.run()
    assert h.revert(run.backend, 1) == 2
    assert {q for q in snapshot(run.backend) if q[3] == iri("ledger")} == before
    first, second = h.records(run.backend)
    assert (second.sequence, second.reverts, second.rule, second.rule_set) == (2, 1, None, None)
    assert second.added == first.removed and second.removed == first.added
    assert second.actor == URIRef("urn:example:steward") and second.started == NOW
    assert h.latest(run.backend) == 2
    run.run()                                   # the rule still applies, and numbers go on
    assert [r.sequence for r in h.records(run.backend)] == [1, 2, 3]


@pytest.mark.parametrize("backend", runnable())
def test_revert_refuses_under_a_later_change_until_that_one_is_reverted(tmp_path, backend):
    """RUN-4-E9 and what "stands" means: record 1 tagged a, record 2 untagged it. Reverting 1
    under 2 is refused; once record 3 reverts 2, the pair changes nothing net, and 1 can be
    reverted (record 4), leaving a neither tagged nor untagged."""
    h = History("urn:h:", clock=CLOCK)
    tag = Runner(rules(tmp_path, TAG, "tag.trig"), backend, history=h)
    tag.load(f"<{D}a> a <{EX}Item> .")
    tag.run()
    Runner(rules(tmp_path, UNTAG, "untag.trig"), tag.backend, history=h).run()
    with pytest.raises(RuleError, match="cannot revert record 1: record 2, made later, also changed .*revert record 2 first"):
        h.revert(tag.backend, 1)
    assert h.revert(tag.backend, 2) == 3
    assert TAGGED in snapshot(tag.backend) and UNTAGGED not in snapshot(tag.backend)
    assert h.revert(tag.backend, 1) == 4
    assert TAGGED not in snapshot(tag.backend) and UNTAGGED not in snapshot(tag.backend)
    assert [(r.sequence, r.reverts) for r in h.records(tag.backend)] == [(1, None), (2, None), (3, 2), (4, 1)]


@pytest.mark.parametrize("backend", runnable())
def test_chains_of_reversions_cancel_newest_first(tmp_path, backend):
    """RUN-4.19's "stands": record 1 tags a; 2 reverts 1, 3 reverts 2, 4 reverts 3, so a is untagged.
    Record 3 is cancelled by 4, so 2 stands and still reverts 1 (E8); 2 can be reverted (record 5,
    a tagged again); then 3 is refused (4 reverts it) and 4 is refused under 5 (E9)."""
    h = History("urn:h:", clock=CLOCK)
    run = Runner(rules(tmp_path, TAG), backend, history=h)
    run.load(f"<{D}a> a <{EX}Item> .")
    run.run()
    assert [h.revert(run.backend, n) for n in (1, 2, 3)] == [2, 3, 4]
    assert TAGGED not in snapshot(run.backend)
    with pytest.raises(RuleError, match="cannot revert record 1: record 2 already reverts it"):
        h.revert(run.backend, 1)
    assert h.revert(run.backend, 2) == 5 and TAGGED in snapshot(run.backend)
    with pytest.raises(RuleError, match="cannot revert record 3: record 4 already reverts it"):
        h.revert(run.backend, 3)
    with pytest.raises(RuleError, match="cannot revert record 4: record 5, made later"):
        h.revert(run.backend, 4)


@pytest.mark.parametrize("backend", runnable())
def test_a_reversion_of_an_older_record_stands(tmp_path, backend):
    """RUN-4.19: 1 tags a, 2 untags it; reverting 2 (record 3) and then 1 (record 4) leaves neither.
    Reverting 3 now is refused under 4: record 4 reverts a record older than 3, so it cancels
    nothing and stands. Once 4 is reverted (record 5), 3 can be (record 6), and a ends untagged."""
    h = History("urn:h:", clock=CLOCK)
    tag = Runner(rules(tmp_path, TAG, "tag.trig"), backend, history=h)
    tag.load(f"<{D}a> a <{EX}Item> .")
    tag.run()
    Runner(rules(tmp_path, UNTAG, "untag.trig"), tag.backend, history=h).run()
    assert [h.revert(tag.backend, n) for n in (2, 1)] == [3, 4]
    with pytest.raises(RuleError, match="cannot revert record 3: record 4, made later"):
        h.revert(tag.backend, 3)
    assert h.revert(tag.backend, 4) == 5 and h.revert(tag.backend, 3) == 6
    assert TAGGED not in snapshot(tag.backend) and UNTAGGED in snapshot(tag.backend)


@pytest.mark.parametrize("backend", runnable())
def test_a_record_is_reverted_once_and_a_rolled_back_reversion_frees_it(tmp_path, backend):
    """RUN-4-E8, RUN-4.18: a second revert of record 1 is refused while record 2 reverts it;
    rolling record 2 back puts record 1's change in force again, and it can be reverted again."""
    h = History("urn:h:", clock=CLOCK)
    run = Runner(rules(tmp_path, TAG), backend, history=h)
    run.load(f"<{D}a> a <{EX}Item> .")
    run.run()
    h.revert(run.backend, 1)
    with pytest.raises(RuleError, match="cannot revert record 1: record 2 already reverts it"):
        h.revert(run.backend, 1)
    assert h.rollback(run.backend) == [2]
    assert TAGGED in snapshot(run.backend)
    assert h.revert(run.backend, 1) == 2


@pytest.mark.parametrize("backend", runnable())
def test_revert_refuses_a_missing_record_and_a_store_changed_outside_any_record(tmp_path, backend):
    """RUN-4-E7, RUN-4-E10."""
    h = History("urn:h:", clock=CLOCK)
    run = Runner(rules(tmp_path, TAG), backend, history=h)
    run.load(f"<{D}a> a <{EX}Item> .")
    run.run()
    with pytest.raises(RuleError, match="cannot revert record 9: the history has no record 9"):
        h.revert(run.backend, 9)
    run.backend.write({TAGGED}, set())          # taken out by hand, recorded nowhere
    with pytest.raises(RuleError, match="cannot revert record 1: the store changed since it was made .*outside any record"):
        h.revert(run.backend, 1)
    assert h.latest(run.backend) == 1


# -- refusals -----------------------------------------------------------------------------

MINTED_GRAPH = PREFIXES + """
:Tag a srul:Rule ; skos:prefLabel "Tag into a graph per item" ;
    srul:rewriteMode srul:_RewriteMode_assert ; srul:strategy srul:Once ;
    srul:hasMatchPattern :Tag_L ; srul:hasConstructPattern :Tag_R .
:Tag_L a spat:SparqlPattern .
:Tag_L { v:x a ex:Item ; ex:id "?id"^^spat:var . }
:Tag_R a spat:SparqlPattern ; srul:inGraph v:g .
:Tag_R { v:x ex:status ex:Tagged . }
v:x a spat:SparqlVariable ; spat:variableText "?x" .
v:id a spat:LiteralVariable , spat:SparqlVariable ; spat:variableText "?id" ; spat:requiresDatatype xsd:string .
v:g a spat:SparqlVariable ; spat:variableText "?g" ;
    spat:iriTemplate "TEMPLATE" ;
    spat:hasSlot [ a spat:TemplateSlot ; spat:slotName "id" ; spat:hasSlotValue v:id ] .
"""


@pytest.mark.parametrize("template,refused", [("urn:h:{id}", True), ("urn:{id}", True),
                                              ("urn:other:{id}", False)])
def test_a_minted_graph_that_could_be_the_historys_is_refused(tmp_path, template, refused):
    """RUN-4.15, RUN-4-E2: a template whose fixed start is inside the base, or a prefix of it."""
    rb = rules(tmp_path, MINTED_GRAPH.replace("TEMPLATE", template))
    if refused:
        with pytest.raises(RuleError, match="which is inside the history <urn:h:>"):
            Runner(rb, "oxigraph", history=History("urn:h:"))
    else:
        Runner(rb, "oxigraph", history=History("urn:h:"))


def test_an_archive_into_the_history_is_refused(tmp_path):
    """RUN-4.15, RUN-4-E2: an archiving rule's copy template."""
    text = (SUITE / "history" / "archive" / "rules.trig").read_text().replace(
        "https://example.org/conformance/archive/staff/{timestamp}", "urn:h:snap/{timestamp}")
    with pytest.raises(RuleError, match="inside the history"):
        Runner(rules(tmp_path, text), "oxigraph", history=History("urn:h:"))


def test_an_rdflib_store_without_named_graphs_is_refused(tmp_path):
    """RUN-4.2, RUN-4-E6: the history needs named graphs; a plain Graph cannot hold them."""
    with pytest.raises(RuleError, match="give the rdflib backend a Dataset"):
        Runner(rules(tmp_path, TAG), "rdflib", store=Graph(), history=History("urn:h:"))


def test_record_times_are_utc_to_the_millisecond_in_rdflibs_form():
    """RUN-4.9: truncated (not rounded) to the millisecond, +00:00, a fraction only when non-zero."""
    from datetime import timedelta
    from sparqlrules.history import stamp
    ms = datetime(2026, 11, 5, 12, 0, 0, 250999, tzinfo=timezone.utc)
    assert str(stamp(ms)) == "2026-11-05T12:00:00.250000+00:00"
    assert str(stamp(NOW)) == "2026-11-05T12:00:00+00:00"
    est = datetime(2026, 11, 5, 7, 0, 0, tzinfo=timezone(timedelta(hours=-5)))
    assert str(stamp(est)) == "2026-11-05T12:00:00+00:00"


def test_the_same_rules_run_without_a_history(tmp_path):
    """RUN-4.15 applies only with a history: the refused graph-variable case runs without one."""
    d = SUITE / "history" / "refuse-graph-variable"
    run = Runner(RuleBase([d / "rules.trig"]), "oxigraph")
    run.load((d / "input.trig").read_text())
    assert run.run()[0][1] == 1


# -- the shape ----------------------------------------------------------------------------

def shapes() -> Graph:
    return validate.shapes_graph(locate(SUITE.parent, "14.1.0"))


HISTORY_CASES = sorted(p.parent for p in (SUITE / "history").rglob("expected.trig"))


@pytest.mark.parametrize("case", HISTORY_CASES, ids=lambda p: p.name)
def test_every_expected_log_conforms_to_the_shape(case):
    """VOC-6.7, SHP-4.23: what the history cases say a run writes is a valid record."""
    ds = parse(case / "expected.trig")
    log = ds.graph(URIRef("urn:h:log"))
    if not len(log):
        assert tomllib.loads((case / "case.toml").read_text())["history"]   # history/no-change
        return
    conforms, _, text = pyshacl.validate(log, shacl_graph=shapes(), allow_warnings=True)
    assert conforms, text


@pytest.mark.parametrize("backend", runnable())
def test_a_recorded_runs_log_conforms_to_the_shape(tmp_path, backend):
    """VOC-6.7: with the wall clock and an actor, too."""
    h = History("urn:h:", actor="urn:example:nightly")
    run = Runner(rules(tmp_path, CLOSE), backend, history=h)
    run.load(LEDGER)
    run.run()
    ds = run.backend.dataset()
    log = Graph()
    for t in ds.graph(URIRef("urn:h:log")):
        log.add(t)
    conforms, _, text = pyshacl.validate(log, shacl_graph=shapes(), allow_warnings=True)
    assert conforms and len(log) > 5, text
