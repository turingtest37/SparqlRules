"""The numeric model per backend (BE-1.19): what each store computes at the edges, as measured on
2026-11-30. A store upgrade that changes a cell fails here; then remeasure and update BE-1.19,
documentation/numeric-model.md and this table together."""

import math

import pytest

from sparqlrules.backends import make_backend, runnable

XSD = "http://www.w3.org/2001/XMLSchema#"
UNBOUND = None
NOT_MEASURED = "not measured"

#  expression -> {backend: (lexical form, datatype local name) or UNBOUND or NOT_MEASURED}
CELLS = {
    "1 / 3": {"oxigraph": ("0.333333333333333333", "decimal"),
              "rdflib": ("0.3333333333333333333333333333", "decimal"), "fuseki": NOT_MEASURED},
    "2 / 3": {"oxigraph": ("0.666666666666666666", "decimal"),
              "rdflib": ("0.6666666666666666666666666667", "decimal"), "fuseki": NOT_MEASURED},
    "4 / 2": {"oxigraph": ("2", "decimal"), "rdflib": ("2", "decimal"), "fuseki": NOT_MEASURED},
    "0.1 + 0.2": {"oxigraph": ("0.3", "decimal"), "rdflib": ("0.3", "decimal"), "fuseki": NOT_MEASURED},
    "1 / 0": {"oxigraph": UNBOUND, "rdflib": UNBOUND, "fuseki": NOT_MEASURED},
    "1.0 / 0.0": {"oxigraph": UNBOUND, "rdflib": UNBOUND, "fuseki": NOT_MEASURED},
    "1e0 / 0": {"oxigraph": ("INF", "double"), "rdflib": UNBOUND, "fuseki": NOT_MEASURED},          # F-36
    "9223372036854775807 + 1": {"oxigraph": UNBOUND, "rdflib": ("9223372036854775808", "integer"),
                                "fuseki": NOT_MEASURED},
    "10000000000000000000 * 10": {"oxigraph": UNBOUND, "rdflib": ("100000000000000000000", "decimal"),  # F-36
                                  "fuseki": NOT_MEASURED},
    "0.12345678901234567890 + 0": {"oxigraph": UNBOUND, "rdflib": ("0.12345678901234567890", "decimal"),
                                   "fuseki": NOT_MEASURED},
    '"1.5"^^<http://www.w3.org/2001/XMLSchema#float> * 2': {"oxigraph": ("3", "float"),
                                                           "rdflib": ("3.0", "decimal"),        # F-36
                                                           "fuseki": NOT_MEASURED},
    "ROUND(2.5)": {"oxigraph": ("3", "decimal"), "rdflib": ("3", "decimal"), "fuseki": ("3", "decimal")},
    "ROUND(-2.5)": {"oxigraph": ("-2", "decimal"), "rdflib": ("-2", "decimal"), "fuseki": ("-2", "decimal")},
    "-ROUND(2.5)": {"oxigraph": ("-3", "decimal"), "rdflib": ("-3", "integer"),                  # F-5
                    "fuseki": ("-3", "decimal")},
    "ROUND(-0.5e0)": {"oxigraph": ("-0", "double"), "rdflib": ("0", "double"), "fuseki": NOT_MEASURED},
    '"01"^^<http://www.w3.org/2001/XMLSchema#integer> = 1': {"oxigraph": ("true", "boolean"),
                                                            "rdflib": ("true", "boolean"), "fuseki": NOT_MEASURED},
    "1 = 1.0": {"oxigraph": ("true", "boolean"), "rdflib": ("true", "boolean"), "fuseki": NOT_MEASURED},
    "1 = 1e0": {"oxigraph": ("true", "boolean"), "rdflib": ("true", "boolean"), "fuseki": NOT_MEASURED},
}


def _value(backend, expression):
    """The value and datatype, compared as values: the backends write lexical forms their own way
    (oxigraph's INF comes back as inf). ?x is projected too: rdflib returns no row at all when every
    projected variable is unbound."""
    b = make_backend(backend)
    rows = b.select(f"SELECT ?x ?v WHERE {{ VALUES ?x {{ 1 }} BIND({expression} AS ?v) }}", ["?x", "?v"], {})
    assert len(rows) == 1                     # an error leaves ?v unbound and keeps the row (§18.5, Extend)
    v = rows[0].get("?v")
    return None if v is None else _pair(v)


def _pair(literal):
    """Value and datatype; for a float or double also the sign, since -0.0 == 0.0 in Python."""
    value, datatype = literal.toPython(), str(literal.datatype).removeprefix(XSD)
    sign = math.copysign(1, float(value)) if datatype in ("float", "double") else None
    return value, sign, datatype


def _want(cell):
    from rdflib import Literal, URIRef
    return None if cell is None else _pair(Literal(cell[0], datatype=URIRef(XSD + cell[1])))


@pytest.mark.parametrize("backend", runnable())
@pytest.mark.parametrize("expression", list(CELLS))
def test_the_numeric_model(backend, expression):
    """BE-1.19: each measured cell, on each backend that runs here."""
    want = CELLS[expression][backend]
    if want == NOT_MEASURED:
        pytest.skip(f"BE-1.19: {expression} not measured on {backend}")
    assert _value(backend, expression) == _want(want)
