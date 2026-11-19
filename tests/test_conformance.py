"""The srul: conformance suite (validation/conformance), on every backend runnable here."""

from pathlib import Path

import pytest

from sparqlrules.backends import runnable
from sparqlrules.conformance import run_case

ROOT = Path(__file__).resolve().parent.parent
SUITE = ROOT / "validation" / "conformance"
CASES = sorted(p.parent for p in SUITE.rglob("case.toml")) if SUITE.is_dir() else []


# fuseki runs each rule's compiled update, so it runs the suite in both dialects that apply to it
RUNS = [(b, "generic") for b in runnable()] + [(b, "jena") for b in runnable() if b == "fuseki"]


@pytest.mark.skipif(not CASES, reason=f"no conformance suite at {SUITE}")
@pytest.mark.parametrize("backend,dialect", RUNS, ids=[b if d == "generic" else f"{b}-{d}" for b, d in RUNS])
@pytest.mark.parametrize("case", CASES, ids=[str(c.relative_to(SUITE)) for c in CASES])
def test_case(case, backend, dialect):
    status, detail = run_case(case, backend, dialect)
    if status == "XFAIL":
        pytest.xfail(detail)
    if status == "SKIP":
        pytest.skip(detail)
    assert status == "PASS", detail
