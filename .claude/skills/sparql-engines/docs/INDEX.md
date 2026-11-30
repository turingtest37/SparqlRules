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
| `w3c-sparql12-query.html` | https://www.w3.org/TR/sparql12-query/ | W3C WD 12 November 2026 (fetched 2026-11-13) | the `sparql12` target (TGT-1): §4.4 `VERSION` and the labels `"1.2"`, `"1.2-basic"`, `"1.1"`; triple terms in patterns; TRIPLE, SUBJECT, PREDICATE, OBJECT, isTRIPLE, hasLANG, LANGDIR |
| `w3c-sparql12-update.html` | https://www.w3.org/TR/sparql12-update/ | W3C WD 25 October 2026 (fetched 2026-11-13) | update forms under the `sparql12` target |
| `w3c-rdf12-concepts.html` | https://www.w3.org/TR/rdf12-concepts/ | W3C CR Draft 13 November 2026 (fetched 2026-11-13) | triple terms (object position only), reifiers, `rdf:reifies`, directional language strings (TT-1) |
| `w3c-rdf12-trig.html` | https://www.w3.org/TR/rdf12-trig/ | W3C WD 13 November 2026 (fetched 2026-11-13) | `<<( s p o )>>`, `<< s p o ~ r >>`, `{\| … \|}` in rule files (TT-1) |
| `w3c-sparql12-rl.html` | https://www.w3.org/TR/sparql12-rl/ | W3C WD 26 November 2026 (fetched 2026-11-30) | the `srl` target (SRL-1): §4.2 well-formedness (in-scope, in-use; §4.2.3 blank nodes, at risk; §4.2.4 well-formed rules), §4.3 dependency, §4.4 stratification, §6.5 rule evaluation (NOT, SET, GROUP), §7.6 grammar |
| `w3c-xpath-functions-31.html` | https://www.w3.org/TR/xpath-functions/ | W3C Rec, XPath and XQuery Functions and Operators 3.1 (fetched 2026-11-30) | §4.2 arithmetic: a limited-precision store may raise `err:FOAR0002` on integer overflow, must on decimal overflow; float and double overflow per IEEE 754 (BE-1.19) |
| `w3c-xmlschema-2.html` | https://www.w3.org/TR/xmlschema-2/ | W3C Rec, XML Schema Part 2: Datatypes Second Edition (fetched 2026-11-30) | §3.2.3 decimal: minimally conforming processors support at least 18 decimal digits and may document a maximum (BE-1.19) |
| `w3c-sparql12-rl-20261112.html` | https://www.w3.org/TR/2026/WD-sparql12-rl-20261112/ | W3C WD 12 November 2026 (fetched 2026-11-13); formerly "SHACL 1.2 Rules" | the draft SRL-1 was first written against; kept to compare drafts (SKILL.md, "SPARQL 1.2 RL") |

The SPARQL 1.2 and SPARQL-RL documents are drafts that change: re-fetch before relying on a detail, and
say in a spec which draft it follows. "What's New in SPARQL 1.2" (Group Note Draft, 14 July 2026) was
fetched on 2026-11-13 and not kept: it lists the documents and nothing else.

Not fetched (404 on 2026-10-29): versioned pyoxigraph 0.5.12 pages; rdflib's plugin-stores page; Fuseki's
`fuseki-main.html`.
