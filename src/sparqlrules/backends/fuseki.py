"""Apache Jena Fuseki (5.x), over the SPARQL 1.1 protocol and the graph store protocol.

    make_backend("fuseki")                          the dataset at $SPARQLRULES_FUSEKI
    make_backend("fuseki:http://host:3330/ds")      that dataset
    scratch()                                       the dataset at $SPARQLRULES_FUSEKI_TEST, emptied

The URL is a Fuseki dataset whose own URL takes queries, updates and graph-store requests: what
`fuseki-server --update --mem /name` serves, or a config with unnamed fuseki:endpoints. The
runner adds to whatever the dataset holds; it never empties it. FusekiBackend.drop_all() does, for
tests that need a fresh store. clear(graph) empties one graph, as for any backend.

The data stays in the server. Each rule runs there as its compiled update (updates_in_store):
an assert always, and a rewrite whenever the runner need not count what it changed. A rewrite
the runner counts (ToFixpoint, or with a log) runs as a SELECT whose solutions come back here;
the runner works out the quads to delete and insert, and apply() checks which exist in one query
and sends the change as one DELETE DATA / INSERT DATA request. Nothing is sent quad by quad.

Updates are sent in batches. Every update request is a write transaction, and committing one
to TDB2 costs more than a small rule (160 ms measured on macOS, against 200 ms for 100
updates in one request). So update() holds each update back, and the next request of any other
kind, flush(), or `batch` held updates sends them first, as one request: its operations run
in order, each seeing the ones before, as they would have one by one. The runner flushes at the
end of a run. batch=0 sends each update on its own.

Fuseki takes no initial bindings with a query, so the runner writes a srul:forEach item into
the query as a VALUES row (takes_bindings = False). select() still accepts bindings, as a
trailing VALUES clause.

Blank nodes: a SELECT returns a blank node under a label of the result's own, which cannot name
the node in a later request. A counted rewrite whose change involves one is refused. Updates
that run in the store handle blank nodes as any SPARQL update does.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

from rdflib import BNode, Dataset, Graph, Literal, URIRef
from rdflib.namespace import XSD

from .base import ALL, Backend, StoreError
from .. import rdfio
from ..rdfio import TripleTerm

ENV = "SPARQLRULES_FUSEKI"              # the dataset backend = "fuseki" means
TEST_ENV = "SPARQLRULES_FUSEKI_TEST"    # a scratch dataset the tests and the conformance suite empty
CHUNK = 2000            # quads per existence check / DATA request


class FusekiError(StoreError):
    pass


def scratch() -> "FusekiBackend":
    """The dataset at $SPARQLRULES_FUSEKI_TEST, emptied: for a test that needs a fresh store."""
    url = os.environ.get(TEST_ENV)
    if not url:
        raise FusekiError(f"set ${TEST_ENV} to a Fuseki dataset the tests may empty "
                          "(e.g. bin/fuseki-test-server.sh in an app)")
    be = FusekiBackend(url)
    be.drop_all()
    return be


def term_text(t) -> str:
    """A term in N-Triples syntax, which SPARQL also reads."""
    if isinstance(t, URIRef):
        return f"<{t}>"
    if isinstance(t, Literal):
        body = (str(t).replace("\\", "\\\\").replace('"', '\\"')
                .replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t"))
        if t.language:
            return f'"{body}"@{t.language}'
        if t.datatype is not None and t.datatype != XSD.string:
            return f'"{body}"^^<{t.datatype}>'
        return f'"{body}"'
    if isinstance(t, BNode):
        return f"_:{t}"
    if isinstance(t, TripleTerm):           # TT-1.8, BE-3.5
        return f"<<( {term_text(t.s)} {term_text(t.p)} {term_text(t.o)} )>>"
    raise TypeError(f"not an RDF term: {t!r}")


def from_json(v: dict):
    kind = v["type"]
    if kind == "uri":
        return URIRef(v["value"])
    if kind == "bnode":
        return BNode(v["value"])
    if kind in ("literal", "typed-literal"):
        # normalize=False: the term as the store holds it. rdflib would rewrite "01"^^xsd:integer as
        # "1", and a later request naming "1" would not find the stored "01" (BE-3.5, F-30).
        if "xml:lang" in v:
            return Literal(v["value"], lang=v["xml:lang"], normalize=False)
        dt = v.get("datatype")
        if dt in (None, str(XSD.string)):
            return Literal(v["value"], normalize=False)
        return Literal(v["value"], datatype=URIRef(dt), normalize=False)
    if kind == "triple":                    # SPARQL 1.2 JSON results (BE-3.16), TT-1.8
        t = v["value"]
        return TripleTerm(from_json(t["subject"]), from_json(t["predicate"]), from_json(t["object"]))
    raise FusekiError(f"Fuseki returned a {kind!r} term, which the rules cannot use")


def quad_text(q) -> str:
    s, p, o, g = q
    return f"{term_text(s)} {term_text(p)} {term_text(o)}" + ("" if g is None else f" {term_text(g)}") + " ."


def _data_block(quads) -> str:
    """Quads as the body of INSERT DATA / DELETE DATA: default-graph triples, then GRAPH blocks."""
    by_graph = {}
    for s, p, o, g in quads:
        by_graph.setdefault(g, []).append(f"{term_text(s)} {term_text(p)} {term_text(o)} .")
    parts = []
    for g, lines in by_graph.items():
        body = "\n".join(lines)
        parts.append(body if g is None else f"GRAPH {term_text(g)} {{\n{body}\n}}")
    return "\n".join(parts)


def _no_blank_nodes(*quad_sets):
    if any(isinstance(x, BNode) for qs in quad_sets for q in qs for x in q):
        raise FusekiError("a change the runner applies itself (a counted rewrite, or any change while a "
                          "history is kept) involves a blank node, which a later request cannot name; run "
                          "the rule once (srul:Once), without a history, so that it runs in the store")


def _chunks(items, n=CHUNK):
    items = list(items)
    for k in range(0, len(items), n):
        yield items[k:k + n]


class FusekiBackend(Backend):
    updates_in_store = True     # the data never leaves the server unless a change must be counted
    takes_bindings = False      # bind a forEach item with VALUES in the query text

    def __init__(self, url: str | None = None, timeout: float = 600.0, batch: int = 500):
        url = url or os.environ.get(ENV)
        if not url:
            raise FusekiError(f"the fuseki backend needs a dataset URL: backend = 'fuseki:<url>' or ${ENV}")
        self.url = url.rstrip("/")
        self.timeout = timeout
        self.batch = batch
        self._pending = []

    # -- the protocol ---------------------------------------------------------------

    def _request(self, method: str, url: str, body: bytes | None = None, content_type: str | None = None,
                 accept: str | None = None) -> bytes:
        self.flush()                      # whatever comes next must see the updates held back
        return self._send(method, url, body, content_type, accept)

    def _send(self, method: str, url: str, body: bytes | None = None, content_type: str | None = None,
              accept: str | None = None) -> bytes:
        headers = {}
        if content_type:
            headers["Content-Type"] = content_type
        if accept:
            headers["Accept"] = accept
        req = urllib.request.Request(url, data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace").strip()
            raise FusekiError(f"Fuseki {method} {url}: HTTP {e.code}: {detail[:2000]}") from None
        except urllib.error.URLError as e:
            raise FusekiError(f"Fuseki at {self.url} is not reachable: {e.reason}") from None

    def query_json(self, text: str) -> dict:
        out = self._request("POST", self.url, text.encode(), "application/sparql-query; charset=utf-8",
                            "application/sparql-results+json")
        return json.loads(out)

    def update(self, text: str):
        self._pending.append(text)
        if len(self._pending) >= max(self.batch, 1):
            self.flush()

    def flush(self):
        """Send the updates held back, as one request."""
        if not self._pending:
            return
        ops, self._pending = self._pending, []
        try:
            self._send("POST", self.url, " ;\n".join(ops).encode(), "application/sparql-update; charset=utf-8")
        except FusekiError as e:
            if len(ops) == 1:
                raise
            # name the rules in the batch: each compiled update starts with a comment, its label
            first = [op.lstrip().splitlines()[0] if op.lstrip().startswith("#") else op.strip()[:60] for op in ops]
            raise FusekiError(f"{e}\n(in one request of {len(ops)} updates, none of which was applied: "
                              + "; ".join(first) + ")") from None

    def _gsp(self, params: str = "") -> str:
        return self.url + (f"?{params}" if params else "")

    # -- Backend --------------------------------------------------------------------

    def load(self, data):
        if isinstance(data, str):
            self._request("POST", self._gsp(), data.encode(), "application/trig; charset=utf-8")
            return
        if isinstance(data, Dataset):
            dflt = getattr(data, "default_graph", None) or data.default_context
            lines = []
            for s, p, o, c in data.quads():
                gid = c.identifier if isinstance(c, Graph) else c
                lines.append(quad_text((s, p, o, None if gid in (None, dflt.identifier) else gid)))
        elif isinstance(data, Graph):
            lines = [quad_text((s, p, o, None)) for s, p, o in data]
        else:
            raise TypeError(f"cannot load {type(data).__name__}")
        if lines:
            self._request("POST", self._gsp(), "\n".join(lines).encode(), "application/n-quads; charset=utf-8")

    def select(self, query: str, names: list, bindings: dict, key=None) -> list:
        if bindings:
            vars_ = list(bindings)
            row = " ".join(term_text(bindings[v]) for v in vars_)
            query = f"{query.rstrip()}\nVALUES ({' '.join(vars_)}) {{ ({row}) }}\n"
        res = self.query_json(query)
        out = []
        for sol in res["results"]["bindings"]:
            out.append({n: from_json(sol[n[1:]]) for n in names if n[1:] in sol})
        return out

    def count(self, graph) -> int:
        if graph is ALL:
            where = "{ ?s ?p ?o } UNION { GRAPH ?g { ?s ?p ?o } }"
        elif graph is None:
            where = "?s ?p ?o"
        else:
            where = f"GRAPH <{graph}> {{ ?s ?p ?o }}"
        res = self.query_json(f"SELECT (COUNT(*) AS ?n) WHERE {{ {where} }}")
        return int(res["results"]["bindings"][0]["n"]["value"])

    def existing(self, quads) -> set:
        """Which of these quads the dataset holds: one query per CHUNK quads. Each quad is sent
        with its row number and only the numbers come back, so a store that rewrites a term
        (TDB2 keeps 2.50 as 2.5) still answers for the quad as it was asked."""
        found = set()
        for part in _chunks(quads):
            dflt = [(k, q) for k, q in enumerate(part) if q[3] is None]
            named = [(k, q) for k, q in enumerate(part) if q[3] is not None]
            branches = []
            if dflt:
                rows = " ".join(f"({k} {term_text(s)} {term_text(p)} {term_text(o)})" for k, (s, p, o, _) in dflt)
                branches.append(f"{{ VALUES (?k ?s ?p ?o) {{ {rows} }} ?s ?p ?o }}")
            if named:
                rows = " ".join(f"({k} {term_text(s)} {term_text(p)} {term_text(o)} {term_text(g)})"
                                for k, (s, p, o, g) in named)
                branches.append(f"{{ VALUES (?k ?s ?p ?o ?g) {{ {rows} }} GRAPH ?g {{ ?s ?p ?o }} }}")
            res = self.query_json(f"SELECT DISTINCT ?k WHERE {{ {' UNION '.join(branches)} }}")
            found |= {part[int(sol["k"]["value"])] for sol in res["results"]["bindings"]}
        return found

    def contains(self, q) -> bool:
        return q in self.existing([q])

    def add(self, q):
        self.apply(set(), {q})

    def remove(self, q):
        self.apply({q}, set())

    def delta(self, gone: set, added: set) -> tuple:
        """As the base class, with one existence query per CHUNK quads (BE-1.16, BE-3.11)."""
        if not gone and not added:
            return set(), set()
        _no_blank_nodes(gone, added)
        there = self.existing(gone | added)
        gone = {q for q in gone if q in there}
        added = {q for q in added if q in gone or q not in there}
        return gone - added, added - gone

    def write(self, removed: set, inserted: set):
        """DELETE DATA then INSERT DATA, CHUNK quads per operation, queued as one update and so
        sent in one request (BE-1.17, BE-3.11)."""
        _no_blank_nodes(removed, inserted)
        ops = [f"DELETE DATA {{\n{_data_block(part)}\n}}" for part in _chunks(removed)]
        ops += [f"INSERT DATA {{\n{_data_block(part)}\n}}" for part in _chunks(inserted)]
        if ops:
            self.update(" ;\n".join(ops))

    def apply(self, gone: set, added: set) -> int:
        """As the base class: delete then insert, as one DELETE/INSERT would, counting only
        what changed. One existence query and one update request per CHUNK quads."""
        removed, inserted = self.delta(gone, added)
        self.write(removed, inserted)
        return len(removed) + len(inserted)

    def drop_all(self):
        """Empty the dataset, every graph and the default graph, now. Not clear(graph), which
        the runner calls to empty one Construct rule's output."""
        self.update("DROP ALL")
        self.flush()

    def default_graph(self) -> Graph:
        nt = self._request("GET", self._gsp("default"), accept="application/n-triples")
        return rdfio.parse(Graph(), data=nt.decode("utf-8"), format="nt")

    def dataset(self) -> Dataset:
        nq = self._request("GET", self._gsp(), accept="application/n-quads")
        ds = Dataset()
        rdfio.parse(ds, data=nq.decode("utf-8"), format="nquads")
        return ds
