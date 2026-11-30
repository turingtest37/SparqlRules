"""sparqlrules check: every check an app's rules get, driven by its sparqlrules.toml.

For each ruleset, in stages:
  imports    the rules' owl:imports closure resolves entirely to local files
  terms      every srul:, spat: and gist: term the rules use is declared in it
  shacl      the rules conform to SparqlPatternsShapes and SparqlRulesShapes
  interface  no rule has an empty derived interface (queries/empty_interface.rq)
  compile    the compiler accepts the rules: every reference resolved, the order sound
  golden     the generated files (compiled listing, ...) are current
  negatives  each stage refuses a rule base broken on purpose: a check that can only pass
             proves nothing
then the app's own [[check]] commands, and a comparison of the vocabulary versions with the
ones in sparqlrules.lock (a warning, not a failure: re-pin once the checks pass).
"""

from __future__ import annotations

import difflib
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from rdflib import Dataset, Graph
from rdflib.compare import isomorphic
from rdflib.namespace import RDF

from . import validate
from .expr import RuleError
from .manifest import Manifest, read_lock
from .ns import SRUL
from .rulebase import default_graph
from .vocab import compare_pins, locate
from . import rdfio

STAGES = ("imports", "terms", "shacl", "interface", "compile", "golden", "negatives", "extra")


class Report:
    def __init__(self, out=sys.stdout):
        self.ok, self.out, self.count = True, out, 0

    def section(self, title: str):
        print(f"\n{title}", file=self.out)

    def check(self, label: str, condition: bool, detail: str = ""):
        print(f"  {'PASS' if condition else 'FAIL'}  {label}{'  ' + detail if detail else ''}", file=self.out)
        self.ok = self.ok and bool(condition)
        self.count += 1

    def note(self, text: str):
        print(f"  note  {text}", file=self.out)


def command(text: str, root: Path) -> list:
    return [sys.executable if a == "{python}" else a for a in shlex.split(text)]


def run_golden(rs, report: Report, write: bool = False):
    """The generated files are what the tools produce today. With write, regenerate them."""
    rb = rs.rulebase()
    wanted = []
    if rs.listing is not None:
        wanted.append((rs.listing, rb.listing()))
    for g in rs.golden:
        out = subprocess.run(command(g["run"], rs.root), cwd=rs.root, capture_output=True, text=True)
        if out.returncode:
            report.check(f"{g['file']}: {g['run']} runs", False, out.stderr.strip()[-400:])
            continue
        wanted.append((rs.root / g["file"], out.stdout))
    for path, text in wanted:
        current = path.read_text() if path.is_file() else None
        same = current == text
        if write and not same:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            report.note(f"wrote {path.relative_to(rs.root)}")
            same = True
        report.check(f"{path.relative_to(rs.root)} is up to date", same,
                     "" if same else "regenerate: sparqlrules golden --write")


def _copy_with(paths, old: str, new: str, file: str | None, tmp: Path) -> tuple:
    out, changed = [], False
    for p in paths:
        text = Path(p).read_text()
        if file is None or Path(p).name == Path(file).name:
            edited = text.replace(old, new, 1)
            changed |= edited != text
            text = edited
        q = tmp / Path(p).name
        q.write_text(text)
        out.append(q)
    return out, changed


def run_negatives(rs, report: Report, vocab, vocabulary: Graph, shapes: Graph, complete: bool = True):
    for neg in rs.negative:
        label, stage, expect = neg["label"], neg.get("stage", "compile"), neg.get("expect")
        old, new = neg["replace"]
        with tempfile.TemporaryDirectory() as d:
            paths, changed = _copy_with(rs.rules, old, new, neg.get("file"), Path(d))
            if not changed:
                report.check(f"{stage} refuses {label}", False, "(the rules no longer contain the text this case breaks)")
                continue
            if stage == "compile":
                try:
                    rs.rulebase(paths)
                    refused, why = False, "compiled"
                except RuleError as e:
                    refused, why = expect is None or expect in str(e), str(e)
                report.check(f"compiler refuses {label}", refused, "" if refused else why)
            elif stage in ("shacl", "terms") and not complete:  # CLI-2.23
                report.check(f"{'SHACL' if stage == 'shacl' else 'term check'} refuses {label}", False, NOT_CHECKED)
            elif stage == "shacl":
                ds = validate.load_rules(paths)
                conforms, _ = validate.shacl(default_graph(ds), shapes, vocabulary)
                report.check(f"SHACL refuses {label}", not conforms)
            elif stage == "terms":
                missing = validate.undeclared(validate.used_terms(validate.load_rules(paths)), vocabulary)
                report.check(f"term check refuses {label}", bool(missing) and (expect is None or any(
                    str(t).endswith(expect) for t in missing)), ", ".join(map(str, missing)))
            else:
                report.check(f"{label}: unknown stage {stage!r}", False)


PORTABILITY = {
    "ROUND": "uses ROUND, which rounds halves toward positive infinity per the SPARQL spec "
             "(ROUND(-2.5) is -2, ROUND(2.5) is 3); srul:_Function_roundHalfAwayFromZero rounds them "
             "away from zero",          # every backend follows the spec (BE-1.12, F-29)
    "division": "divides; stores keep different numbers of decimal digits (pyoxigraph 18, truncating; "
                "Jena 24, rounding), so a result rounded afterwards can differ between them",
}


def portability(rb) -> list:
    """(rule label, what, text) for each srul:bindText or srul:filterText whose meaning depends on
    the store. A warning: the text may be right for the store it runs on."""
    from .expr import TEXT_SKIP
    out = []
    for r in rb.rules:
        texts = [b.text for b in r.bindings if b.text is not None] + [f.text for f in r.filters if f.text is not None]
        for text in texts:
            bare = TEXT_SKIP.sub('""', text)
            if re.search(r"\bROUND\s*\(", bare, re.I):
                out.append((r.label, "ROUND", text))
            if "/" in bare:
                out.append((r.label, "division", text))
    return out


NOT_CHECKED = "not checked: an owl:imports does not resolve (see imports)"


def close_match(iri, vocab) -> str:
    """'; the vocabularies have <x>' when one IRI they provide is close to `iri` (CLI-2.9)."""
    near = difflib.get_close_matches(str(iri), sorted(map(str, vocab.files)), n=1, cutoff=0.9)
    return f"; the vocabularies have <{near[0]}>" if near else ""


def check_ruleset(rs, m: Manifest, vocab, report: Report, stages: set, write: bool = False):
    report.section(f"== {rs.name}: {', '.join(str(p.relative_to(m.root)) for p in rs.rules)}")
    for p in rs.rules:  # CLI-2.22: a file that is not TriG fails this ruleset, not the command
        try:
            rdfio.parse(Dataset(), str(p), format="trig")
        except Exception as e:
            report.check("the rule files are valid TriG", False, f"{p}: not valid TriG: {e}")
            report.note("the other stages need the rules: not run")
            return
    missing = []
    vocabulary, found = validate.vocabulary(rs.rules, vocab, missing)
    if "imports" in stages:
        report.section("imports")
        if found is None:
            report.note("the rules import nothing; checked against the srul:, spat: and gist core definitions")
        else:
            for iri, (path, g) in found.items():
                report.check(str(iri), len(g) > 0, f"{len(g)} triples from {path}")
            for imp, f in sorted(set(vocab.substitutions)):
                report.note(f"<{imp}> read as {f.name}, the gist core version sparqlrules.toml names")
            for imp, by in missing:  # CLI-2.9: after the substitution notes
                report.check(str(imp), False,
                             f"does not resolve to a local file (imported by {by}){close_match(imp, vocab)}")
    ds = validate.load_rules(rs.rules)
    if "terms" in stages:
        report.section("terms")
        used = validate.used_terms(ds)
        for prefix, ns in validate.CHECKED.items():
            mine = sorted(t for t in used if str(t).startswith(ns))
            label = f"{prefix}: {len(mine)} terms used, all declared"
            if missing:
                report.check(label, False, NOT_CHECKED)
                continue
            absent = validate.undeclared(mine, vocabulary)
            report.check(label, not absent,
                         "undeclared: " + ", ".join(str(t)[len(ns):] for t in absent) if absent else "")
    shapes = validate.shapes_graph(vocab)
    if "shacl" in stages:
        report.section("shacl")
        label = "the rules conform to SparqlPatternsShapes and SparqlRulesShapes"
        if missing:
            report.check(label, False, NOT_CHECKED)
        else:
            conforms, text = validate.shacl(default_graph(ds), shapes, vocabulary)
            report.check(label, conforms, "" if conforms else "\n" + text)
    if "interface" in stages:
        report.section("interface")
        empty = validate.empty_interface(ds, vocab)
        ok = set(rs.empty_interface_ok)
        allowed = [r for r in empty if r in ok or re.split(r"[/#]", r)[-1] in ok]
        flagged = [r for r in empty if r not in allowed]
        report.check("empty_interface.rq finds no rule" + (" sparqlrules.toml does not allow" if allowed else ""),
                     not flagged, ", ".join(flagged))
        for r in allowed:
            report.note(f"empty interface allowed by sparqlrules.toml: {r}")
        for name in sorted(ok - {x for r in empty for x in (r, re.split(r"[/#]", r)[-1])}):
            report.check(f"empty_interface_ok names {name}, which has an interface", False,
                         "(take it out of sparqlrules.toml)")
    rb = None
    if stages & {"compile", "golden"}:
        report.section("compile")
        try:
            rb = rs.rulebase()
            how = (f"once per srul:forEach item, in order of {', '.join(rb.order_by)}" if rb.for_each is not None
                   else "in srul:RuleSet order" if rb.rule_set is not None else "in dependency order")
            report.check(f"{len(rb.rules)} rules compile, run {how}", True)
            for label, kind, text in portability(rb):
                report.note(f"{label}: {kind} {text!r} {PORTABILITY[kind]}")
            if rs.declared_order_is_derived:
                derived = rb.derived_order(sorted(rb.rules, key=lambda r: str(r.iri)))
                report.check("the srul:RuleSet's order is the one derived from the dependencies",
                             derived == rb.rules, " -> ".join(r.label for r in rb.rules) if derived != rb.rules else "")
        except RuleError as e:
            report.check("the rules compile", False, str(e))
    if rb is not None and "golden" in stages:
        report.section("golden")
        run_golden(rs, report, write=write)
    if "negatives" in stages and rs.negative:
        report.section("negatives")
        run_negatives(rs, report, vocab, vocabulary, shapes, complete=not missing)


def run(m: Manifest, only=None, write: bool = False, out=sys.stdout) -> bool:
    stages = set(only or STAGES)
    unknown = stages - set(STAGES)
    if unknown:
        raise SystemExit(f"unknown stages {sorted(unknown)}: choose from {', '.join(STAGES)}")
    report = Report(out)
    vocab = locate(m.root, m.gist_core)
    for rs in m.rulesets:
        check_ruleset(rs, m, vocab, report, stages, write=write)
    if "extra" in stages and m.checks:
        report.section("== app checks")
        for c in m.checks:
            res = subprocess.run(command(c["run"], m.root), cwd=m.root, capture_output=True, text=True)
            tail = (res.stdout + res.stderr).strip().splitlines()
            report.check(c.get("label", c["run"]), res.returncode == 0,
                         "" if res.returncode == 0 else "\n" + "\n".join(tail[-30:]))
            if res.returncode == 0 and c.get("show"):
                for line in tail:
                    print(f"        {line}", file=out)
    report.section("== vocabulary versions")
    pinned = read_lock(m.lock)
    now = vocab.pins()
    if pinned is None:
        report.note("no sparqlrules.lock yet: run `sparqlrules pin` once the checks pass")
    else:
        moved = compare_pins(pinned, now)
        if moved:
            for line in moved:
                report.note(f"since sparqlrules.lock: {line}")
            report.note("the checks above ran against these; `sparqlrules pin` records them")
        else:
            report.note("the vocabularies are the ones in sparqlrules.lock")
    print(f"\n{report.count} checks: " + ("ALL PASS" if report.ok else "FAILURES"), file=out)
    return report.ok
