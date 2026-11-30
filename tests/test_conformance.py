"""The srul: conformance suite (validation/conformance), on every backend runnable here."""

from pathlib import Path

import pytest

from sparqlrules.backends import runnable
from sparqlrules.conformance import run_case

ROOT = Path(__file__).resolve().parent.parent
SUITE = ROOT / "validation" / "conformance"
CASES = sorted(p.parent for p in SUITE.rglob("case.toml")) if SUITE.is_dir() else []


# fuseki runs each rule's compiled update, so it runs the suite in both dialects that apply to it;
# sparql12 runs on the backends that read SPARQL 1.2 (CONF-3.17), with the same expected results;
# srl is compiled and compared as text, once per case (CONF-3.18)
RUNS = [(b, "generic", "sparql11") for b in runnable()] + \
    [(b, "jena", "sparql11") for b in runnable() if b == "fuseki"] + \
    [(b, "generic", "sparql12") for b in runnable() if b in ("oxigraph", "fuseki")] + \
    [("srl", "generic", "srl")]


def run_id(backend, dialect, target) -> str:
    if target == "srl":
        return "srl"
    return backend + ("" if dialect == "generic" else f"-{dialect}") + ("" if target == "sparql11" else f"-{target}")


@pytest.mark.skipif(not CASES, reason=f"no conformance suite at {SUITE}")
@pytest.mark.parametrize("backend,dialect,target", RUNS, ids=[run_id(*r) for r in RUNS])
@pytest.mark.parametrize("case", CASES, ids=[str(c.relative_to(SUITE)) for c in CASES])
def test_case(case, backend, dialect, target):
    status, detail = run_case(case, backend, dialect, target=target)
    if status == "XFAIL":
        pytest.xfail(detail)
    if status == "SKIP":
        pytest.skip(detail)
    assert status == "PASS", detail


def test_a_sparql11_table_needs_expect_error(tmp_path):
    """CONF-2.15: a [sparql11] table without expect_error is a FAIL, not a KeyError."""
    case = tmp_path / "conformance" / "c"
    case.mkdir(parents=True)
    (case / "case.toml").write_text('description = "x"\nfeatures = ["assert"]\n[sparql11]\nother = 1\n')
    assert run_case(case, "oxigraph") == ("FAIL", "[sparql11] must hold expect_error")
