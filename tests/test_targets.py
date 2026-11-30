"""Compile targets: TGT-1 (specs/compiler/targets.md), RB-1.23, RB-4.20, RB-6.120, RB-6.121, APP-3.18,
EMIT-2.18, BE-1.18, CLI-1.25, CLI-1.26, CONF-3.16, CONF-3.17.

What srl writes and refuses is tests/test_srl.py's; here, its CLI and conformance paths (CLI-1.25, CLI-1.26,
CONF-3.18). The reference for TGT-1.5 is the text the same rule base gives with no target; for TGT-1.6 and
1.7, the sparql11 text.
"""
from datetime import datetime, timezone
from pathlib import Path

import pytest

from pyoxigraph import Store
from rdflib import Dataset

from sparqlrules import RuleBase, RuleError, Runner
from sparqlrules.backends.oxigraph import OxigraphBackend
from sparqlrules.backends.rdflib_ import RdflibBackend
from sparqlrules.cli import main
from sparqlrules.manifest import load
from sparqlrules.rulebase import DIALECTS, TARGETS

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
COMPILES = sorted(p.name for p in EXAMPLES.glob("example_*.trig")
                  if "invalid" not in p.name and "history" not in p.name)
NOW = datetime(2026, 10, 24, 22, 15, 30, tzinfo=timezone.utc)
RULE = EXAMPLES / "example_rule.trig"


def test_targets():
    """TGT-1.1: exactly these, in this order."""
    assert TARGETS == ("sparql11", "sparql12", "srl")


@pytest.mark.parametrize("target", ["sparql13", "SPARQL11", "Srl", ""])
def test_an_unknown_target_is_refused(target):
    """TGT-1.1, RB-1.23, RB-6.120: exact and case-sensitive."""
    with pytest.raises(RuleError) as e:
        RuleBase([RULE], target=target)
    assert str(e.value) == f"unknown target {target!r}: use one of sparql11, sparql12, srl"


@pytest.mark.parametrize("dialect", ["jena", "allegrograph"])
def test_srl_takes_only_the_generic_dialect(dialect):
    """TGT-1.2, RB-6.121."""
    with pytest.raises(RuleError) as e:
        RuleBase([RULE], dialect=dialect, target="srl")
    assert str(e.value) == f"the srl target has no dialects: dialect must be generic, not {dialect!r}"


def test_the_dialect_is_checked_before_the_target():
    """RB-1.10, stage 3: the dialect, then the target."""
    with pytest.raises(RuleError, match="^unknown dialect 'x'"):
        RuleBase([RULE], dialect="x", target="y")


def test_srl_is_implemented():
    """TGT-1.1: srl builds a rule base SPARQL-RL can express, and refuses one it cannot (example_rule.trig
    is a Construct rule); what it writes and refuses is tests/test_srl.py's."""
    basic = EXAMPLES.parent / "validation" / "conformance" / "assert" / "basic" / "rules.trig"
    assert RuleBase([basic], target="srl").listing().startswith("# SPARQL 1.2 RL")
    with pytest.raises(RuleError, match="cannot be compiled to SPARQL-RL:\n  - Person to Employee: a Construct"):
        RuleBase([RULE], target="srl")


def texts(rb) -> list:
    """Every text the rule base writes (TGT-1.5)."""
    out = [rb.listing(), rb.prologue()]
    for r in rb.rules:
        query, projection = rb.select(r)
        out += [rb.compile(r), rb.compile(r, prologue=False), query, " ".join(projection)]
        try:
            out.append(rb.construct(r))
        except RuleError as e:          # a rule CONSTRUCT cannot express: the refusal is the text
            out.append(str(e))
    out += [rb.archive_text(a, now=NOW) for a in rb.archives]
    if rb.for_each is None:
        out.append(rb.script({}, unroll=2, now=NOW))
    else:
        out.append(rb.item_query())
    return out


@pytest.mark.parametrize("dialect", DIALECTS)
@pytest.mark.parametrize("name", COMPILES)
def test_sparql11_writes_what_no_target_writes(name, dialect):
    """TGT-1.5: the default is sparql11, and its every text is the text with no target; no VERSION line."""
    before = RuleBase([EXAMPLES / name], dialect=dialect)
    after = RuleBase([EXAMPLES / name], dialect=dialect, target="sparql11")
    assert before.target == after.target == "sparql11"
    assert texts(after) == texts(before)
    assert not any("VERSION" in t for t in texts(after))


def app(tmp_path, ruleset="", defaults="") -> Path:
    (tmp_path / "rules.trig").write_text(RULE.read_text())
    (tmp_path / "sparqlrules.toml").write_text(
        (f"[defaults]\n{defaults}\n" if defaults else "")
        + f'[[ruleset]]\nname = "r"\nrules = ["rules.trig"]\n{ruleset}\n')
    return tmp_path / "sparqlrules.toml"


def test_a_manifest_without_target_compiles_to_sparql11(tmp_path):
    """APP-3.18: default "sparql11", passed to the rule base."""
    rs = load(app(tmp_path)).ruleset()
    assert rs.target == "sparql11" and rs.rulebase().target == "sparql11"


def test_a_manifest_target_reaches_the_rule_base(tmp_path):
    """APP-3.18, TGT-1.3: from the ruleset or [defaults]; not checked until the rule base is built."""
    rs = load(app(tmp_path, ruleset='target = "bogus"')).ruleset()
    assert rs.target == "bogus"
    with pytest.raises(RuleError, match="^unknown target 'bogus'"):
        rs.rulebase()
    rs = load(app(tmp_path, defaults='target = "sparql12"')).ruleset()
    assert rs.target == "sparql12" and rs.rulebase().target == "sparql12"
    rs = load(app(tmp_path, defaults='target = "sparql12"', ruleset='target = "sparql11"')).ruleset()
    assert rs.target == "sparql11"


def test_an_override_wins_over_the_manifest(tmp_path):
    """APP-3.11, TGT-1.3."""
    rs = load(app(tmp_path, ruleset='target = "bogus"')).ruleset()
    assert rs.rulebase(target="sparql11").target == "sparql11"


def run(argv, capsys) -> tuple:
    code = main(argv)
    out, err = capsys.readouterr()
    return code, out, err


def test_compile_target_sparql11_is_compile(tmp_path, capsys):
    """CLI-1.25: --target sparql11 prints what compile prints with no option."""
    m = str(app(tmp_path))
    code, plain, _ = run(["-C", m, "compile"], capsys)
    assert code == 0 and plain
    assert run(["-C", m, "compile", "--target", "sparql11"], capsys) == (0, plain, "")


def test_compile_target_overrides_the_setting(tmp_path, capsys):
    """CLI-1.25: --target wins over the ruleset's target; an unknown one is refused by the rule base."""
    m = str(app(tmp_path, ruleset='target = "bogus"'))
    code, _, err = run(["-C", m, "compile"], capsys)
    assert (code, err) == (2, "sparqlrules: unknown target 'bogus': use one of sparql11, sparql12, srl\n")
    assert run(["-C", m, "compile", "--target", "sparql11"], capsys)[0] == 0
    code, _, err = run(["-C", m, "compile", "--target", "sparql13"], capsys)
    assert (code, err) == (2, "sparqlrules: unknown target 'sparql13': use one of sparql11, sparql12, srl\n")


@pytest.mark.parametrize("flags,message", [
    (["--script"], "--script writes SPARQL Update, and the srl target has none"),
    (["--item", "v:x=http://example.org/x"], "--item binds a srul:forEach item, and the srl target has none"),
])
@pytest.mark.parametrize("where", ["option", "setting"])
def test_compile_srl_refuses_script_and_item(tmp_path, capsys, flags, message, where):
    """CLI-1.25: refused before the rule base is built, whether srl comes from --target or the setting."""
    m = str(app(tmp_path, ruleset='target = "srl"' if where == "setting" else ""))
    argv = ["-C", m, "compile", *flags] + (["--target", "srl"] if where == "option" else [])
    assert run(argv, capsys) == (2, "", f"sparqlrules: {message}\n")


def test_conformance_refuses_an_unknown_target_before_any_case(tmp_path, capsys):
    """CLI-1.26: refused up front, nothing run."""
    code, out, err = run(["conformance", str(tmp_path), "--target", "sparql13"], capsys)
    assert (code, out, err) == (2, "", "sparqlrules: unknown target 'sparql13': use one of sparql11, sparql12, srl\n")


# -- sparql12 ------------------------------------------------------------------------------------

VERSION = 'VERSION "1.2-basic"\n'


def prologued(rb) -> list:
    """The texts that carry the prologue (TGT-1.6), each once."""
    out = [rb.listing(), rb.prologue()]
    for r in rb.rules:
        out += [rb.compile(r), rb.select(r)[0]]
    if rb.for_each is None:
        out.append(rb.script({}, unroll=2, now=NOW))
    else:
        out.append(rb.item_query())
    out.append(rb.request([rb.compile(r, prologue=False) for r in rb.rules]))
    return out


@pytest.mark.parametrize("dialect", DIALECTS)
@pytest.mark.parametrize("name", COMPILES)
def test_sparql12_is_sparql11_announced_as_1_2_basic(name, dialect):
    """TGT-1.6, TGT-1.7, EMIT-2.18: every text with a prologue has one VERSION "1.2-basic" line, before
    every PREFIX line (and the allegrograph lines); with it removed, the text is the sparql11 text.
    Texts without a prologue are the same in both."""
    old = RuleBase([EXAMPLES / name], dialect=dialect)
    new = RuleBase([EXAMPLES / name], dialect=dialect, target="sparql12")
    for text in prologued(new):
        assert text.count(VERSION) == 1 and text.count("VERSION") == 1
        assert text.index(VERSION) < text.index("PREFIX ")
        lines = text.splitlines()
        assert all(not line.strip() or line.startswith("#") for line in lines[:lines.index(VERSION.strip())])
    assert [t.replace(VERSION, "", 1) for t in texts(new)] == texts(old)
    assert new.prologue(version=False) == old.prologue()
    assert [new.compile(r, prologue=False) for r in new.rules] == [old.compile(r, prologue=False) for r in old.rules]


@pytest.mark.parametrize("name", COMPILES)
def test_oxigraph_parses_every_sparql12_request(name):
    """TGT-1.9: oxigraph runs sparql12 text; here each listing and script as one update request."""
    rb = RuleBase([EXAMPLES / name], target="sparql12")
    Store().update(rb.listing())
    if rb.for_each is None:
        Store().update(rb.script({}, unroll=2, now=NOW))
    else:
        list(Store().query(rb.item_query()))


def test_items_under_sparql12_run_on_rdflib():
    """RB-4.20: items(g) leaves the VERSION line out, so rdflib can run it, and finds what sparql11 finds."""
    name = EXAMPLES / "example_for_each_rule_set.trig"
    old, new = RuleBase([name]), RuleBase([name], target="sparql12")
    assert new.item_query().startswith(VERSION) and new.item_query(version=False) == old.item_query()
    g = Dataset()
    g.parse(str(name), format="trig")
    assert new.items(g) == old.items(g)


def test_the_runner_refuses_rdflib_under_sparql12():
    """TGT-1.9, TGT-1-E2, BE-1.18: by name or instance, when the Runner is built; oxigraph is accepted,
    and rdflib under sparql11."""
    rb = RuleBase([RULE], target="sparql12")
    message = "the rdflib backend reads SPARQL 1.1 only; run target sparql12 on oxigraph or fuseki"
    for backend in ("rdflib", RdflibBackend(None)):
        with pytest.raises(RuleError) as e:
            Runner(rb, backend)
        assert str(e.value) == message
    Runner(rb, "oxigraph")
    Runner(rb, OxigraphBackend(None))
    Runner(RuleBase([RULE]), "rdflib")


def test_compile_target_sparql12(tmp_path, capsys):
    """CLI-1.25: compile --target sparql12 prints the listing announced as 1.2-basic."""
    m = str(app(tmp_path))
    _, plain, _ = run(["-C", m, "compile"], capsys)
    code, out, err = run(["-C", m, "compile", "--target", "sparql12"], capsys)
    assert (code, err) == (0, "") and out.count(VERSION) == 1 and out.replace(VERSION, "", 1) == plain


def test_conformance_target_sparql12(tmp_path, capsys, monkeypatch):
    """CLI-1.26, CONF-3.17: the heading names the target, and rdflib is SKIP for every case."""
    from sparqlrules import conformance
    suite = Path(__file__).resolve().parent.parent / "validation" / "conformance"
    case = tmp_path / "conformance" / "assert" / "basic"
    case.mkdir(parents=True)
    for f in (suite / "assert" / "basic").iterdir():
        (case / f.name).write_bytes(f.read_bytes())
    monkeypatch.setattr(conformance, "check_shapes", lambda suite, cases: [])
    code, out, err = run(["conformance", str(tmp_path / "conformance"), "--target", "sparql12",
                          "--backend", "oxigraph", "--backend", "rdflib"], capsys)
    assert code == 0 and err == ""
    assert "== oxigraph, sparql12 target\n  PASS   assert/basic\n" in out
    assert "== rdflib, sparql12 target\n  SKIP   assert/basic  the rdflib backend reads SPARQL 1.1 only\n" in out


def test_compile_target_srl(tmp_path, capsys):
    """CLI-1.25: compile --target srl prints the SPARQL-RL document, or the refusal and its reasons (exit 2)."""
    m = str(app(tmp_path))                  # example_rule.trig: a Construct rule in a named graph
    code, out, err = run(["-C", m, "compile", "--target", "srl"], capsys)
    assert (code, out) == (2, "")
    assert err.startswith("sparqlrules: rules: cannot be compiled to SPARQL-RL:\n  - Person to Employee: a Construct")
    basic = EXAMPLES.parent / "validation" / "conformance" / "assert" / "basic" / "rules.trig"
    (tmp_path / "rules.trig").write_text(basic.read_text())
    code, out, err = run(["-C", m, "compile", "--target", "srl"], capsys)
    assert (code, err) == (0, "") and out == RuleBase([basic], target="srl").listing()


def test_conformance_target_srl(tmp_path, capsys, monkeypatch):
    """CLI-1.26, CONF-3.18: every case once, as the backend srl; --backend is refused."""
    from sparqlrules import conformance
    suite = Path(__file__).resolve().parent.parent / "validation" / "conformance"
    for name in ("assert/basic", "rewrite"):
        case = tmp_path / "conformance" / name
        case.mkdir(parents=True)
        for f in (suite / name).iterdir():
            if f.is_file():
                (case / f.name).write_bytes(f.read_bytes())
    monkeypatch.setattr(conformance, "check_shapes", lambda suite, cases: [])
    code, out, err = run(["conformance", str(tmp_path / "conformance"), "--target", "srl"], capsys)
    assert code == 0 and err == ""
    assert "== srl, srl target\n  PASS   assert/basic\n  PASS   rewrite\n" in out and "srl: 2 PASS" in out
    code, out, err = run(["conformance", str(tmp_path / "conformance"), "--target", "srl", "--backend", "oxigraph"],
                         capsys)
    assert (code, out) == (2, "")
    assert err == "sparqlrules: --backend has no meaning for the srl target, which is not run\n"


def test_an_srl_case_is_checked_by_its_table(tmp_path):
    """CONF-3.18: expected (compared without comments, whitespace collapsed), refuses, compiles, a missing
    table, and a table that wins over a run-time expect_error (CONF-2.14)."""
    from sparqlrules.conformance import run_case
    suite = Path(__file__).resolve().parent.parent / "validation" / "conformance"
    case = tmp_path / "conformance" / "assert" / "basic"
    case.mkdir(parents=True)
    for f in ("rules.trig", "input.trig", "expected.trig", "expected.srl"):
        (case / f).write_bytes((suite / "assert" / "basic" / f).read_bytes())
    head = 'description = "x"\nfeatures = ["assert"]\n'
    for table, status in [('[srl]\nexpected = "expected.srl"\n', "PASS"), ("[srl]\ncompiles = true\n", "PASS"),
                          ('[srl]\nrefuses = "Rewrite"\n', "FAIL"), ("", "FAIL"),
                          ('expect_error = "at run time"\n[srl]\ncompiles = true\n', "PASS"),
                          ('[srl]\ncompiles = true\nrefuses = "x"\n', "FAIL")]:
        (case / "case.toml").write_text(head + table)
        assert run_case(case, "srl", target="srl")[0] == status, table
    (case / "case.toml").write_text(head + '[srl]\nexpected = "expected.srl"\n')
    (case / "expected.srl").write_text("# a comment\n" + "\n\n".join(
        "   ".join(line.split()) for line in (suite / "assert" / "basic" / "expected.srl").read_text().splitlines()))
    assert run_case(case, "srl", target="srl")[0] == "PASS"
    (case / "expected.srl").write_text((suite / "assert" / "basic" / "expected.srl").read_text().replace("?name .", "?nam ."))
    status, detail = run_case(case, "srl", target="srl")
    assert status == "FAIL" and "expected '?nam'" in detail and "got '?name'" in detail
