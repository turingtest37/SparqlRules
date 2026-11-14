"""Compile targets: TGT-1 (specs/compiler/targets.md), RB-1.23, RB-6.120, RB-6.121, APP-3.18, CLI-1.25,
CLI-1.26, CONF-3.16.

Only sparql11 is implemented so far; sparql12 and srl are refused as not implemented yet (TGT-1,
Implementation map). The reference for TGT-1.5 is the text the same rule base gives with no target.
"""
from datetime import datetime, timezone
from pathlib import Path

import pytest

from sparqlrules import RuleBase, RuleError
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


@pytest.mark.parametrize("target", ["sparql12", "srl"])
def test_the_other_targets_are_not_implemented_yet(target):
    """TGT-1, Implementation map: refused until their phases land."""
    with pytest.raises(RuleError) as e:
        RuleBase([RULE], target=target)
    assert str(e.value) == f"target {target!r} is not implemented yet: use target sparql11"


def texts(rb) -> list:
    """Every text the rule base writes (TGT-1.5)."""
    out = [rb.listing(), rb.prologue()]
    for r in rb.rules:
        out += [rb.compile(r), rb.compile(r, prologue=False), rb.select(r)]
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
    assert rs.target == "sparql12"
    with pytest.raises(RuleError, match="^target 'sparql12' is not implemented yet"):
        rs.rulebase()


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
