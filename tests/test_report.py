"""The reference comparison report: CONF-3.13, CONF-3.14 (specs/testing/03-conformance-runner.md).

The rows are checked against the conformance cases' own case.toml and expected.trig, which are the reference.
"""
import json
from pathlib import Path

import pytest

from sparqlrules import conformance
from sparqlrules.conformance import run_case, write_report

SUITE = Path(__file__).resolve().parent.parent / "validation" / "conformance"


@pytest.fixture
def rows(monkeypatch):
    """REPORT emptied for the test, without losing the session's rows."""
    fresh = []
    monkeypatch.setattr(conformance, "REPORT", fresh)
    return fresh


def test_a_result_case_records_its_comparison(rows):
    """CONF-3.13: a case with expected.trig records reference, status and zero differences."""
    case = next(p.parent for p in sorted(SUITE.rglob("expected.trig")))
    status, detail = run_case(case, "oxigraph")
    assert len(rows) == 1
    row = rows[0]
    assert set(row) == {"case", "backend", "dialect", "target", "reference", "status", "detail", "missing",
                        "unexpected"}
    assert row["case"] == case.relative_to(SUITE).as_posix()
    assert (row["backend"], row["dialect"], row["target"], row["reference"]) == \
        ("oxigraph", "generic", "sparql11", "expected.trig")
    assert (row["status"], row["detail"]) == (status, detail) == ("PASS", "")
    assert (row["missing"], row["unexpected"]) == (0, 0)


def test_a_refusal_case_records_no_quad_counts(rows):
    """CONF-3.13: a case expecting a refusal records reference expect_error and null counts."""
    case = next(p.parent for p in sorted(SUITE.rglob("case.toml")) if "expect_error" in p.read_text())
    run_case(case, "rdflib")
    assert rows[0]["reference"] == "expect_error" and rows[0]["status"] == "PASS"
    assert rows[0]["missing"] is None and rows[0]["unexpected"] is None


def test_a_wrong_result_counts_the_differences(rows, tmp_path):
    """CONF-3.13: a case whose expected.trig lacks one output quad records it as one unexpected quad."""
    src = SUITE / "assert"
    case = next(p.parent for p in sorted(src.rglob("expected.trig")))
    copy = tmp_path / "conformance" / "assert" / "copy"
    copy.mkdir(parents=True)
    for f in ("rules.trig", "input.trig", "case.toml"):
        (copy / f).write_text((case / f).read_text())
    (copy / "expected.trig").write_text((case / "input.trig").read_text())
    status, _ = run_case(copy, "oxigraph")
    assert status == "FAIL" and rows[0]["case"] == "assert/copy"
    assert rows[0]["missing"] == 0 and rows[0]["unexpected"] >= 1


def test_write_report_writes_sorted_json_and_markdown(tmp_path):
    """CONF-3.14, CONF-3.16: both files, rows sorted by case, backend, dialect, target; counts per backend,
    dialect, target, status."""
    data = [
        {"case": "b/x", "backend": "rdflib", "dialect": "generic", "target": "sparql11", "reference": "expected.trig",
         "status": "FAIL", "detail": "missing a | b", "missing": 1, "unexpected": 0},
        {"case": "a/y", "backend": "oxigraph", "dialect": "generic", "target": "sparql12", "reference": None,
         "status": "SKIP", "detail": "needs x", "missing": None, "unexpected": None},
        {"case": "a/y", "backend": "oxigraph", "dialect": "generic", "target": "sparql11", "reference": None,
         "status": "SKIP", "detail": "needs x", "missing": None, "unexpected": None},
    ]
    out = write_report(data, tmp_path / "r" / "s")
    assert out == tmp_path / "r" / "s" / "reference-comparisons.json"
    assert [(r["case"], r["target"]) for r in json.loads(out.read_text())] == \
        [("a/y", "sparql11"), ("a/y", "sparql12"), ("b/x", "sparql11")]
    md = (out.parent / "reference-comparisons.md").read_text().splitlines()
    assert md[:3] == ["# Reference comparisons", "", "3 comparisons"]
    assert "| backend | dialect | target | status | count |" in md
    assert "| oxigraph | generic | sparql11 | SKIP | 1 |" in md and "| oxigraph | generic | sparql12 | SKIP | 1 |" in md
    assert "| rdflib | generic | sparql11 | FAIL | 1 |" in md
    assert "| b/x | rdflib | generic | sparql11 | expected.trig | FAIL | 1 | 0 | missing a \\| b |" in md



def test_numbers_compare_by_datatype_and_value():
    """CONF-3.3 (F-5): a number equals another of its datatype and value, in any lexical form, and
    never one of another datatype."""
    from rdflib import Dataset, Literal, URIRef
    from rdflib.namespace import XSD
    from sparqlrules.conformance import quads
    s, p = URIRef("urn:s"), URIRef("urn:p")

    def q(lexical, dt):
        d = Dataset()
        d.add((s, p, Literal(lexical, datatype=dt)))
        return quads(d)

    assert q("2.50", XSD.decimal) == q("2.5", XSD.decimal)
    assert q("9.0E0", XSD.double) == q("9e0", XSD.double)
    assert q("01", XSD.integer) == q("1", XSD.integer)
    assert q("9", XSD.integer) != q("9.0", XSD.decimal)
    assert q("9.0", XSD.decimal) != q("9.0E0", XSD.double)
    assert q("1", XSD.int) != q("1", XSD.integer)
