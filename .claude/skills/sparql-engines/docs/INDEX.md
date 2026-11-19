# Offline documentation index

Copies fetched 2026-10-29 with `curl`. Read the page before changing the code that depends on it (rule R-12).
To add a page, fetch it into this folder, check its `<title>` is not a 404 page, and add a row here.

| File | Source | Version | Read it for |
|---|---|---|---|
| `w3c-sparql11-query.html` | https://www.w3.org/TR/sparql11-query/ | W3C Rec 2013 | algebra, FILTER NOT EXISTS vs MINUS, OPTIONAL, BIND scope, VALUES, aggregates, IRI()/CONCAT/DATATYPE, effective boolean value, errors in expressions |
| `w3c-sparql11-update.html` | https://www.w3.org/TR/sparql11-update/ | W3C Rec 2013 | DELETE/INSERT WHERE, WITH/USING, CLEAR/DROP/COPY, blank nodes in templates, one request with several operations |
| `w3c-sparql11-protocol.html` | https://www.w3.org/TR/sparql11-protocol/ | W3C Rec 2013 | HTTP query and update requests (Fuseki backend) |
| `w3c-sparql11-graph-store.html` | https://www.w3.org/TR/sparql11-http-rdf-update/ | W3C Rec 2013 | Graph Store Protocol (loading and reading graphs over HTTP) |
| `w3c-rdf11-concepts.html` | https://www.w3.org/TR/rdf11-concepts/ | W3C Rec 2014 | datasets, default graph, literals, datatypes, lexical forms, language tags |
| `w3c-trig.html` | https://www.w3.org/TR/trig/ | W3C Rec 2014 | rule files and conformance cases are TriG |
| `w3c-shacl.html` | https://www.w3.org/TR/shacl/ | W3C Rec 2017 | `SparqlRulesShapes.ttl`, `validate.py` |
| `pyoxigraph-store.html` | https://pyoxigraph.readthedocs.io/en/stable/store.html | 0.5.13 docs (installed: 0.5.12) | `Store.query`, `Store.update`, named graphs, `default_graph` behaviour, `use_default_graph_as_union` |
| `pyoxigraph-model.html` | https://pyoxigraph.readthedocs.io/en/stable/model.html | 0.5.13 docs (installed: 0.5.12) | `NamedNode`, `Literal`, `Quad`, `DefaultGraph` |
| `rdflib-sparql.html` | https://rdflib.readthedocs.io/en/7.6.0/intro_to_sparql/ | 7.6.0 (installed) | `Dataset.query`/`update`, `initBindings`, its SPARQL engine's limits |
| `rdflib-graphs.html` | https://rdflib.readthedocs.io/en/7.6.0/intro_to_graphs/ | 7.6.0 (installed) | `Dataset`, `Graph`, contexts and the default graph |
| `pyshacl-readme.md` | https://raw.githubusercontent.com/RDFLib/pySHACL/v0.40.1/README.md | 0.40.1 (installed) | `pyshacl.validate` options (inference, ont graph, advanced) |
| `jena-fuseki-index.html` | https://jena.apache.org/documentation/fuseki2/ | Jena 5.x site | Fuseki endpoints and datasets |
| `jena-fuseki-protocol.html` | https://jena.apache.org/documentation/fuseki2/fuseki-server-protocol.html | Jena 5.x site | Fuseki admin protocol |
| `jena-tdb-datasets.html` | https://jena.apache.org/documentation/tdb/datasets.html | Jena 5.x site | TDB default graph and `unionDefaultGraph` |
| `jena-arq-extensions.html` | https://jena.apache.org/documentation/query/library-function.html | Jena 5.x site | ARQ functions (the `jena` dialect) |

Not fetched (404 on 2026-10-29): versioned pyoxigraph 0.5.12 pages; rdflib's plugin-stores page; Fuseki's
`fuseki-main.html`.
