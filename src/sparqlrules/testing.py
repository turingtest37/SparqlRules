"""Helpers for an app's own checks (tools/app_checks.py): build a ruleset's rules with an edit
applied to them as a graph, and see what each check makes of the result.

    from sparqlrules import testing
    t = testing.Checks("billing")               # the ruleset, from sparqlrules.toml
    t.compile_refuses("a cycle", edit, "nothing binds before it")
    t.shacl_refuses("a rule with no srul:rewriteMode", edit)
    sys.exit(t.done())

An edit is a function (meta, ds): meta is the rules' default graph, ds the whole dataset.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import BNode, Dataset, Graph
from rdflib.collection import Collection

from . import validate
from .check import Report
from .expr import RuleError
from .manifest import load
from .rulebase import default_graph
from .vocab import locate


def rdf_list(g: Graph, items) -> BNode:
    head = BNode()
    Collection(g, head, list(items))
    return head


class Checks(Report):
    def __init__(self, ruleset: str, manifest=None):
        super().__init__(sys.stdout)
        self.manifest = load(manifest)
        self.rs = self.manifest.ruleset(ruleset)
        self.vocab = locate(self.manifest.root, self.manifest.gist_core)
        self.vocabulary, _ = validate.vocabulary(self.rs.rules, self.vocab)
        self.shapes = validate.shapes_graph(self.vocab)

    def dataset(self, edit=None) -> Dataset:
        ds = validate.load_rules(self.rs.rules)
        if edit is not None:
            edit(default_graph(ds), ds)
        return ds

    def build(self, edit=None, **overrides):
        """(RuleBase, None) for the edited rules, or (None, the refusal)."""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "rules.trig"
            path.write_text(self.dataset(edit).serialize(format="trig"))
            try:
                return self.rs.rulebase([path], **overrides), None
            except RuleError as e:
                return None, str(e)

    def compile_refuses(self, label: str, edit, expect: str):
        _, err = self.build(edit)
        self.check(f"compiler refuses {label}", err is not None and expect in err, err or "compiled")

    def shacl_refuses(self, label: str, edit):
        g = Graph() + default_graph(self.dataset())
        edit(g, None)
        conforms, _ = validate.shacl(g, self.shapes, self.vocabulary)
        self.check(f"SHACL refuses {label}", not conforms)

    def empty_interface(self, edit=None) -> list:
        return validate.empty_interface(self.dataset(edit), self.vocab)

    def done(self) -> int:
        print(f"\n{self.count} checks: " + ("ALL PASS" if self.ok else "FAILURES"))
        return 0 if self.ok else 1
