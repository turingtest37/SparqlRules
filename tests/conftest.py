"""With $SPARQLRULES_FUSEKI_TEST set, every test parametrized by backend also runs on Fuseki,
against that dataset, which is emptied before each test."""

import pytest


@pytest.fixture(autouse=True)
def _fresh_fuseki(request, monkeypatch):
    callspec = getattr(request.node, "callspec", None)
    # a conformance case starts from an empty dataset of its own (conformance.run_case)
    if callspec is not None and callspec.params.get("backend") == "fuseki" and "case" not in callspec.params:
        from sparqlrules.backends.fuseki import ENV, TEST_ENV, scratch
        import os
        monkeypatch.setenv(ENV, os.environ[TEST_ENV])      # backend="fuseki" means the scratch dataset
        scratch()


def pytest_sessionfinish(session, exitstatus):
    """CONF-3.15: write the reference comparisons this session made to build/reports/ (git-ignored)."""
    from pathlib import Path
    from sparqlrules.conformance import REPORT, write_report
    if REPORT:
        write_report(REPORT, Path(__file__).resolve().parent.parent / "build" / "reports")
