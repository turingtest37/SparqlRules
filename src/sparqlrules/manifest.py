"""sparqlrules.toml: what an app's rules are, and how to check them.

    [vocab]
    gist_core = "14.1.0"          # the gist core version the app's rules are checked against

    [defaults]                    # any ruleset setting, for every ruleset
    backend = "oxigraph"

    [[ruleset]]
    name = "billing"
    rules = ["examples/billing/rules/billing-rules.trig"]       # globs allowed
    reference = ["examples/billing/rules/billing-reference.ttl"]
    output_prefixes = ["rdf", "xsd", "bill"]   # prefixes the compiled SPARQL may use
    require_in_graph = false                    # refuse a pattern with no srul:inGraph
    dialect = "generic"                         # or "allegrograph", or "jena" (Apache Jena / Fuseki)
    target = "sparql11"                         # or "sparql12" (SPARQL 1.2), or "srl" (SPARQL 1.2 RL)
    backend = "rdflib"                          # which store runs it: oxigraph, rdflib, or
                                                # fuseki:<dataset URL> (fuseki alone: $SPARQLRULES_FUSEKI)
    listing = "examples/billing/golden/billing-compiled.rq"     # `sparqlrules compile` output, kept current
    declared_order_is_derived = true            # the rule set's order is the one derived from dependencies
    empty_interface_ok = ["MarkCrowds"]         # rules (IRI or local name) allowed an empty interface, e.g.
                                                # an R that is only a node minted from L's variables

    [[ruleset.golden]]            # any other generated file: a command's output, kept current
    file = "golden/merge_compiled.rq"
    run = "{python} tools/merge.py compile --parsed ..."

    [[ruleset.negative]]          # a rule base broken on purpose, which a stage must refuse
    label = "a filter with a prefixed name"
    stage = "compile"             # compile | shacl | terms
    replace = ['srul:filterText "isLiteral(?object)"', 'srul:filterText "?object != rdf:nil"']
    expect = "prefixed name"      # optional: text the refusal must contain

    [[check]]                     # app-specific checks: commands that must exit 0
    label = "graph-edit negative cases"
    run = "{python} tools/app_checks.py"
"""

from __future__ import annotations

import glob
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .rulebase import RuleBase

NAME = "sparqlrules.toml"
LOCK = "sparqlrules.lock"
SETTINGS = ("output_prefixes", "require_in_graph", "dialect", "target", "backend")


class ManifestError(RuntimeError):
    pass


@dataclass
class RuleSet:
    root: Path
    name: str
    rules: list
    reference: list = field(default_factory=list)
    output_prefixes: list | None = None
    require_in_graph: bool = False
    dialect: str = "generic"
    target: str = "sparql11"
    backend: str = "oxigraph"
    listing: Path | None = None
    declared_order_is_derived: bool = False
    empty_interface_ok: list = field(default_factory=list)
    golden: list = field(default_factory=list)
    negative: list = field(default_factory=list)

    def rulebase(self, paths=None, **overrides) -> RuleBase:
        kw = {k: getattr(self, k) for k in ("output_prefixes", "require_in_graph", "dialect", "target")}
        kw.update(overrides)
        return RuleBase(paths or self.rules, self.reference, **kw)


@dataclass
class Manifest:
    root: Path
    gist_core: str
    rulesets: list
    checks: list

    def ruleset(self, name: str | None = None) -> RuleSet:
        if name is None:
            if len(self.rulesets) != 1:
                raise ManifestError(f"{NAME} has {len(self.rulesets)} rulesets; name one: "
                                    + ", ".join(r.name for r in self.rulesets))
            return self.rulesets[0]
        for r in self.rulesets:
            if r.name == name:
                return r
        raise ManifestError(f"no ruleset {name!r} in {NAME}; there are: " + ", ".join(r.name for r in self.rulesets))

    @property
    def lock(self) -> Path:
        return self.root / LOCK


def find(start=None) -> Path:
    d = Path(start or Path.cwd()).resolve()
    for p in (d, *d.parents):
        if (p / NAME).is_file():
            return p / NAME
    raise ManifestError(f"no {NAME} in {d} or any directory above it")


def _expand(root: Path, patterns) -> list:
    out = []
    for pat in patterns or []:
        hits = sorted(glob.glob(str(root / pat)))
        if not hits:
            raise ManifestError(f"{pat}: matches no file")
        out += [Path(h) for h in hits]
    return out


def load(path=None) -> Manifest:
    path = find() if path is None else Path(path)
    if path.is_dir():
        path = path / NAME
    root = path.parent.resolve()
    data = tomllib.loads(path.read_text())
    vocab = data.get("vocab", {})
    defaults = data.get("defaults", {})
    sets = []
    for rs in data.get("ruleset", []):
        merged = {**defaults, **rs}
        if "name" not in merged or "rules" not in merged:
            raise ManifestError(f"{path}: every [[ruleset]] needs a name and rules")
        unknown = set(merged) - {"name", "rules", "reference", "listing", "golden", "negative",
                                 "declared_order_is_derived",
                                 "empty_interface_ok", *SETTINGS}
        if unknown:
            raise ManifestError(f"{path}: ruleset {merged['name']}: unknown settings {sorted(unknown)}")
        sets.append(RuleSet(
            root=root, name=merged["name"], rules=_expand(root, merged["rules"]),
            reference=_expand(root, merged.get("reference")),
            output_prefixes=merged.get("output_prefixes"),
            require_in_graph=merged.get("require_in_graph", False),
            dialect=merged.get("dialect", "generic"), target=merged.get("target", "sparql11"),
            backend=merged.get("backend", "oxigraph"),
            listing=root / merged["listing"] if "listing" in merged else None,
            declared_order_is_derived=merged.get("declared_order_is_derived", False),
            empty_interface_ok=merged.get("empty_interface_ok", []),
            golden=merged.get("golden", []), negative=merged.get("negative", [])))
    if not sets:
        raise ManifestError(f"{path}: no [[ruleset]]")
    return Manifest(root=root, gist_core=vocab.get("gist_core", "14.1.0"),
                    rulesets=sets, checks=data.get("check", []))


def read_lock(path: Path) -> dict | None:
    if not path.is_file():
        return None
    return tomllib.loads(path.read_text())
