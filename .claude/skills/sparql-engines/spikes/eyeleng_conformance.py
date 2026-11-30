"""Spike (R-12, Q-23): evaluate each conformance case whose [srl] table compiles on Eyeleng,
add the inference graph to the input, and compare with expected.trig as the suite does."""
import subprocess, sys, tomllib, json
from pathlib import Path

import pyoxigraph as ox
from rdflib import Dataset

from sparqlrules.conformance import quads, parse, _show  # _show is private: fine for a spike
from sparqlrules.rulebase import RuleBase
from sparqlrules import rdfio

def term(x):
    k = x["type"]
    if k == "iri":
        return ox.NamedNode(x["value"])
    if k in ("bnode", "blank", "blankNode"):
        return ox.BlankNode(x["value"])
    if k == "literal":
        v = x["value"]
        v = ("true" if v else "false") if isinstance(v, bool) else str(v)
        if x.get("lang"):
            return ox.Literal(v, language=x["lang"])
        return ox.Literal(v, datatype=ox.NamedNode(x["datatype"])) if x.get("datatype") else ox.Literal(v)
    if k in ("triple", "tripleTerm", "quoted"):
        return ox.Triple(term(x["s"]), term(x["p"]), term(x["o"]))
    raise SystemExit(f"unknown JSON term {x}")


SUITE = Path(sys.argv[1])
ENGINE = Path(sys.argv[2])
OUT = Path(sys.argv[3])
OUT.mkdir(exist_ok=True)
rows = []
for toml in sorted(SUITE.rglob("case.toml")):
    d = toml.parent
    case = tomllib.loads(toml.read_text())
    want = case.get("srl", {})
    if not ("expected" in want or want.get("compiles")):
        continue
    name = d.relative_to(SUITE).as_posix()
    tag = name.replace("/", "__")
    text = RuleBase([d / "rules.trig"], target="srl").listing()
    (OUT / f"{tag}.srl").write_text(text)
    triples = [q.triple for q in ox.parse(path=str(d / "input.trig"), format=ox.RdfFormat.TRIG)
               if q.graph_name == ox.DefaultGraph()]
    named = [q for q in ox.parse(path=str(d / "input.trig"), format=ox.RdfFormat.TRIG)
             if q.graph_name != ox.DefaultGraph()]
    (OUT / f"{tag}.nt").write_bytes(ox.serialize(triples, format=ox.RdfFormat.N_TRIPLES))
    chk = subprocess.run(["node", str(ENGINE), "--check", "--strict", str(OUT / f"{tag}.srl")],
                         capture_output=True, text=True)
    p = subprocess.run(["node", str(ENGINE), "--json", "--data", str(OUT / f"{tag}.nt"), str(OUT / f"{tag}.srl")],
                       capture_output=True, text=True)
    row = {"case": name, "expect_error": case.get("expect_error"), "named_graphs_in_input": len(named),
           "check": (chk.returncode, (chk.stdout + chk.stderr).strip()[:400])}
    if p.returncode != 0:
        row.update(status="ENGINE ERROR", detail=p.stderr.strip()[:600])
        rows.append(row); continue
    (OUT / f"{tag}.out.json").write_text(p.stdout)
    js = json.loads(p.stdout)
    inferred = [ox.Triple(term(x["s"]), term(x["p"]), term(x["o"])) for x in js["triples"]]
    row["diagnostics"] = js.get("diagnostics")
    row["inferred"] = len(inferred)
    if "expect_error" in case:          # a run-time error under sparqlrules (CONF-2.14)
        row.update(status="RUN-TIME ERROR CASE", detail=f"sparqlrules refuses at run time: {case['expect_error']!r}; "
                   f"eyeleng inferred {len(inferred)}: " + p.stdout.strip()[:400])
        rows.append(row); continue
    store = ox.Store()
    store.extend(ox.parse(path=str(d / "input.trig"), format=ox.RdfFormat.TRIG))
    store.extend(ox.Quad(t.subject, t.predicate, t.object, ox.DefaultGraph()) for t in inferred)
    merged = OUT / f"{tag}.merged.nq"
    merged.write_bytes(store.dump(format=ox.RdfFormat.N_QUADS))
    have_ds = Dataset(); rdfio.parse(have_ds, str(merged), format="nquads")
    want_q, have_q = quads(parse(d / "expected.trig")), quads(have_ds)
    missing, extra = sorted(want_q - have_q, key=str), sorted(have_q - want_q, key=str)
    row.update(status="PASS" if not missing and not extra else "FAIL",
               detail="; ".join([f"missing {_show(q)}" for q in missing[:4]] + [f"unexpected {_show(q)}" for q in extra[:4]]),
               missing=len(missing), unexpected=len(extra))
    exact_want = {(q.subject, q.predicate, q.object, q.graph_name) for q in ox.parse(path=str(d / "expected.trig"), format=ox.RdfFormat.TRIG)}
    exact_have = {(q.subject, q.predicate, q.object, q.graph_name) for q in store}
    row["exact_diff"] = [("missing", str(q[:3])) for q in exact_want - exact_have][:3] + [("unexpected", str(q[:3])) for q in exact_have - exact_want][:3]
    rows.append(row)

(OUT / "report.json").write_text(json.dumps(rows, indent=1, default=str))
for r in rows:
    print(f"{r['status']:20} {r['case']:40} {r.get('detail','')[:300]}")
    if r.get("exact_diff"):
        print(f"{'':20} exact terms differ: {r['exact_diff']}")
    if r.get("diagnostics"):
        print(f"{'':20} diagnostics: {str(r['diagnostics'])[:300]}")
    if r["check"][0] != 0 or r["check"][1] not in ("eyeleng: ok",):
        print(f"{'':20} check: {r['check']}")
print(len(rows), "cases;", {s: sum(r['status'] == s for r in rows) for s in {r['status'] for r in rows}})
