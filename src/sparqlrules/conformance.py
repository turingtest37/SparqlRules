"""sparqlrules conformance: run the srul: conformance suite (validation/conformance).

Each case is a directory with rules.trig, input.trig, case.toml, and either expected.trig (the
whole dataset after the rules have run) or, in case.toml, expect_error (text the refusal must
contain). A case passes when the result equals expected.trig triple for triple, in every graph,
with numbers compared by datatype and value: stores may write 2.50 as 2.5, but a decimal is never
an integer (CONF-3.3). A case an engine is known to get
wrong is listed under [known_failures] with the reason, and reported as XFAIL; if it passes,
XPASS says the entry can go.

Every case that expects a result must also conform to the shapes, so the suite exercises them
as well as the engines.

A case lists the features it needs (the table in the suite's README). A name that is not in
the table fails the case, so a misspelling cannot hide one; a case needing a feature the engine
does not declare is reported SKIP, which is not a pass.
"""

from __future__ import annotations

import json
import sys
import tomllib
from datetime import datetime
from pathlib import Path

from rdflib import Dataset, Literal

from . import validate
from .backends import StoreError
from .expr import RuleError
from .history import History
from .ns import AGGREGATES, ARITY
from .rulebase import RuleBase, check_target, default_graph
from .run import Runner
from .vocab import locate, repo_dirs
from . import rdfio

NUMERIC = ("#decimal", "#integer", "#double", "#float", "#int", "#long")

#  The feature names of the suite's README; fn/<name> and agg/<name> name one srul:Function
#  or srul:AggregateFunction each.
FEATURES = {"assert", "rewrite", "bindText", "bindExpression", "filterText", "filterExpression",
            "aggregation", "mint/iriTemplate", "mint/isMintedBy", "mint/read", "mint/graph", "nac", "inGraph", "forEach",
            "ToFixpoint", "ruleSet/sequence", "refuse", "order/derived", "check/sequence-dependencies",
            "check/variable-namespace", "oneOf", "requiresDatatype", "construct", "archive", "history",
            "multiConstruct", "patternId", "tripleTerms"}
FEATURES |= {"fn/" + str(f).split("_Function_")[-1] for f in ARITY}
FEATURES |= {"agg/" + str(f).split("_Aggregate_")[-1] for f in AGGREGATES}
SUPPORTED = frozenset(FEATURES)      # what the sparqlrules compiler declares: all of them


def quads(ds: Dataset) -> set:
    out = set()
    dflt = default_graph(ds).identifier
    for s, p, o, c in ds.quads():
        g = c.identifier if hasattr(c, "identifier") else c
        g = None if g in (None, dflt) else g
        if isinstance(o, Literal) and o.datatype is not None and str(o.datatype).endswith(NUMERIC):
            o = ("number", str(o.datatype), o.toPython())      # CONF-3.3: datatype and value
        out.add((s, p, o, g))
    return out


def parse(path: Path) -> Dataset:
    ds = Dataset()
    rdfio.parse(ds, str(path), format="trig")
    return ds


def find_suite(arg: str | None) -> Path:
    if arg:
        return Path(arg)
    cand = repo_dirs()["SparqlRules"][0] / "validation" / "conformance"
    if (cand / "README.md").is_file():
        return cand
    raise SystemExit(f"no conformance suite at {cand}: give its directory, or set SPARQLRULES_DIR")


#  Every outcome run_case reports in this process, one row each (CONF-3.13); see write_report.
REPORT: list = []


def run_case(d: Path, backend: str, dialect: str = "generic", supported=SUPPORTED,
             target: str = "sparql11") -> tuple:
    """(status, detail): PASS, FAIL, XFAIL, XPASS or SKIP. dialect: the SPARQL the rules compile
    to, which a backend that runs rules as updates in the store (fuseki) executes. target: the
    language they compile to (CONF-3.16). Each call adds a row to REPORT."""
    status, detail, reference, missing, unexpected = _run_case(d, backend, dialect, supported, target)
    REPORT.append({"case": _case_name(d), "backend": backend, "dialect": dialect, "target": target,
                   "reference": reference, "status": status, "detail": detail, "missing": missing,
                   "unexpected": unexpected})
    return status, detail


def _case_name(d: Path) -> str:
    """The case directory relative to the suite (the nearest folder named conformance)."""
    d = Path(d).resolve()
    for parent in d.parents:
        if parent.name == "conformance":
            return d.relative_to(parent).as_posix()
    return str(d)


def _run_case(d: Path, backend: str, dialect: str, supported, target: str = "sparql11") -> tuple:
    """(status, detail, reference, missing, unexpected), as CONF-3.13 defines them."""
    case = tomllib.loads((d / "case.toml").read_text())
    features = case.get("features", [])
    unknown = sorted(set(features) - FEATURES)
    if not features or unknown:
        return ("FAIL", f"case.toml names unknown features {unknown}" if unknown else "case.toml lists no features",
                None, None, None)
    missing = sorted(set(features) - set(supported))
    if missing:
        return "SKIP", f"needs {', '.join(missing)}", None, None, None
    if target == "sparql12" and backend == "rdflib":    # CONF-3.17, TGT-1.9
        return "SKIP", "the rdflib backend reads SPARQL 1.1 only", None, None, None
    known = case.get("known_failures", {}).get(backend)
    if target == "srl":                                 # CONF-3.18: compiled and compared as text
        return _srl_case(d, case, known)
    if target == "sparql11" and "sparql11" in case:     # CONF-2.15: SPARQL 1.1 cannot express it
        if "expect_error" not in case["sparql11"]:
            return "FAIL", "[sparql11] must hold expect_error", None, None, None
        case = {**case, "expect_error": case["sparql11"]["expect_error"]}
    # run_time: the run's time, which names an archive's copy, so expected.trig can name it
    now = datetime.fromisoformat(case["run_time"].replace("Z", "+00:00")) if "run_time" in case else None
    if "history" in case and now is None:
        return "FAIL", "a [history] case needs a run_time", None, None, None
    try:
        # CONF-2.13: a [history] case records, every record stamped with the run time
        history = History(case["history"]["base"], clock=lambda: now) if "history" in case else None
        rb = RuleBase([d / "rules.trig"], dialect=dialect, target=target)
        if backend == "fuseki":         # a server: start each case from an empty scratch dataset
            from .backends.fuseki import scratch
            runner = Runner(rb, scratch(), history=history)
        else:
            runner = Runner(rb, backend, history=history)
        runner.load((d / "input.trig").read_text())
        runner.run(now=now)
        got = runner.backend.dataset()
        err = None
    except RuleError as e:
        err = str(e)
    except StoreError as e:
        return (("XFAIL", known) if known else ("FAIL", f"store error: {e}")) + (None, None, None)
    reference = "expect_error" if "expect_error" in case else "expected.trig"
    n_missing = n_extra = None
    if "expect_error" in case:
        ok = err is not None and case["expect_error"] in err
        detail = "" if ok else (f"ran, expected a refusal mentioning {case['expect_error']!r}" if err is None
                                else f"refused for another reason: {err}")
    elif err is not None:
        ok, detail = False, f"refused: {err}"
    else:
        want, have = quads(parse(d / "expected.trig")), quads(got)
        ok = want == have
        missing, extra = sorted(want - have, key=str), sorted(have - want, key=str)
        n_missing, n_extra = len(missing), len(extra)
        detail = "" if ok else "; ".join(
            [f"missing {_show(q)}" for q in missing[:3]] + [f"unexpected {_show(q)}" for q in extra[:3]])
    if known:
        result = ("XPASS", f"passes, though listed as a known failure ({known})") if ok else ("XFAIL", known)
    else:
        result = ("PASS", "") if ok else ("FAIL", detail)
    return result + (reference, n_missing, n_extra)


def normalized(text: str) -> list:
    """SPARQL-RL text as CONF-3.18 compares it: comment lines dropped, whitespace runs made one
    space, split into tokens."""
    return " ".join(line for line in text.splitlines() if not line.lstrip().startswith("#")).split()


def _srl_case(d: Path, case: dict, known) -> tuple:
    """One case under the srl target (CONF-3.18): no store; the listing, or the refusal."""
    try:
        text, err = RuleBase([d / "rules.trig"], target="srl").listing(), None
    except RuleError as e:
        text, err = None, str(e)
    if "expect_error" in case and "srl" not in case:     # an [srl] table wins: the error is a run's (CONF-2.14)
        reference = "expect_error"
        ok = err is not None and case["expect_error"] in err
        detail = "" if ok else (f"compiled, expected a refusal mentioning {case['expect_error']!r}" if err is None
                                else f"refused for another reason: {err}")
    else:
        want = case.get("srl")
        keys = sorted(set(want or {}) & {"expected", "refuses", "compiles"})
        if want is None or len(keys) != 1 or set(want) - set(keys):
            return ("FAIL", "no [srl] expectation in case.toml" if want is None else
                    f"[srl] must hold exactly one of expected, refuses, compiles, not {sorted(want)}", None, None, None)
        if "refuses" in want:
            reference = "srl refuses"
            ok = err is not None and "cannot be compiled to SPARQL-RL:" in err and want["refuses"] in err
            detail = "" if ok else ("compiled, expected a refusal mentioning " + repr(want["refuses"]) if err is None
                                    else f"refused for another reason: {err}")
        elif err is not None:
            reference, ok, detail = ("expected.srl" if "expected" in want else "compiles"), False, f"refused: {err}"
        elif "expected" in want:
            reference = "expected.srl"
            have, wanted = normalized(text), normalized((d / want["expected"]).read_text())
            ok = have == wanted
            detail = ""
            if not ok:
                i = next((k for k, (a, b) in enumerate(zip(wanted, have)) if a != b), min(len(wanted), len(have)))
                detail = (f"token {i + 1}: expected {wanted[i] if i < len(wanted) else '(end)'!r}, "
                          f"got {have[i] if i < len(have) else '(end)'!r}")
        else:
            reference, ok, detail = "compiles", want["compiles"] is True, "" if want["compiles"] is True else \
                "[srl] compiles must be true"
    if known:
        result = ("XPASS", f"passes, though listed as a known failure ({known})") if ok else ("XFAIL", known)
    else:
        result = ("PASS", "") if ok else ("FAIL", detail)
    return result + (reference, None, None)


def write_report(rows: list, directory) -> Path:
    """Write reference-comparisons.json and reference-comparisons.md into directory (CONF-3.14).
    Returns the JSON file's path."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=lambda r: (r["case"], r["backend"], r["dialect"], r["target"]))
    out = directory / "reference-comparisons.json"
    out.write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n")
    counts = {}
    for r in rows:
        key = (r["backend"], r["dialect"], r["target"], r["status"])
        counts[key] = counts.get(key, 0) + 1

    def cell(v) -> str:
        return "" if v is None else str(v).replace("|", "\\|").replace("\n", " ")

    columns = ("case", "backend", "dialect", "target", "reference", "status", "missing", "unexpected", "detail")
    lines = ["# Reference comparisons", "", f"{len(rows)} comparisons", "",
             "| backend | dialect | target | status | count |", "|---|---|---|---|---|"]
    lines += [f"| {b} | {d} | {t} | {s} | {n} |" for (b, d, t, s), n in sorted(counts.items())]
    lines += ["", "| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines += ["| " + " | ".join(cell(r[k]) for k in columns) + " |" for r in rows]
    (directory / "reference-comparisons.md").write_text("\n".join(lines) + "\n")
    return out


def _show(q) -> str:
    s, p, o, g = q
    o = f"{o[2]}^^<{o[1]}>" if isinstance(o, tuple) else o.n3() if hasattr(o, "n3") else o
    return f"{s.n3()} {p.n3()} {o}" + (f" in {g.n3()}" if g is not None else "")


def check_shapes(suite: Path, cases: list) -> list:
    """Cases whose rules do not conform to the shapes (only cases that expect a result)."""
    vocab = locate(suite.parent, "14.1.0")
    shapes = validate.shapes_graph(vocab)
    vocabulary = Dataset()
    g = vocabulary.default_context if not hasattr(vocabulary, "default_graph") else vocabulary.default_graph
    for f in vocab.definitions:
        rdfio.parse(g, f, format="turtle")
    bad = []
    for d in cases:
        case = tomllib.loads((d / "case.toml").read_text())
        if "expect_error" in case:
            continue
        conforms, text = validate.shacl(default_graph(parse(d / "rules.trig")), shapes, g)
        if not conforms:
            bad.append((d, text))
    return bad


def main(suite_arg: str | None, backends: list, dialect: str = "generic", target: str = "sparql11") -> int:
    check_target(target, dialect)       # CLI-1.26: an unknown target is refused before any case runs
    if target == "srl":                 # CONF-3.18: no store; every case once, as the backend "srl"
        backends = ["srl"]
    suite = find_suite(suite_arg)
    cases = sorted(p.parent for p in suite.rglob("case.toml"))
    print(f"{len(cases)} cases in {suite}\n")
    failed = False
    counts = {}
    for backend in backends:
        print(f"== {backend}" + ("" if dialect == "generic" else f", {dialect} dialect")
              + ("" if target == "sparql11" else f", {target} target"))
        for d in cases:
            status, detail = run_case(d, backend, dialect, target=target)
            counts[(backend, status)] = counts.get((backend, status), 0) + 1
            failed |= status in ("FAIL", "XPASS")
            print(f"  {status:5}  {d.relative_to(suite)}{'  ' + detail if detail else ''}")
        print()
    bad = check_shapes(suite, cases)
    print("== shapes")
    for d, text in bad:
        print(f"  FAIL   {d.relative_to(suite)} does not conform\n{text}")
    if not bad:
        print("  PASS   every case that expects a result conforms to both shape files")
    failed |= bool(bad)
    print()
    for backend in backends:
        print(f"{backend}: " + ", ".join(f"{counts.get((backend, s), 0)} {s}"
                                         for s in ("PASS", "FAIL", "XFAIL", "XPASS", "SKIP") if counts.get((backend, s))))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None, ["oxigraph", "rdflib"]))
