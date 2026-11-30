"""Expressions: srul:bindText / srul:filterText strings, and srul:bindExpression /
srul:filterExpression trees of srul:Function applications."""

from __future__ import annotations

import re

from rdflib import BNode, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import XSD

from .ns import ARITY, SPAT, SRUL

TEXT_VAR = re.compile(r"[?$][A-Za-z_][A-Za-z0-9_]*")
#  A string literal in any of SPARQL's four forms (§19.8: STRING_LITERAL_LONG2, _LONG1, 2, 1; long
#  ones first), or an IRI in angle brackets. An IRI holds no whitespace, so "?a < ?b" is a
#  comparison, not an IRI (RB-3.17, F-3).
TEXT_SKIP = re.compile(r'''"""(?:(?:"|"")?(?:[^"\\]|\\.))*"""'''
                       r"""|'''(?:(?:'|'')?(?:[^'\\]|\\.))*'''"""
                       r'''|"(?:[^"\\\n\r]|\\.)*"'''
                       r"""|'(?:[^'\\\n\r]|\\.)*'"""
                       r'''|<[^<>"{}|^`\\\s]*>''')
PREFIXED_NAME = re.compile(r"(?<![\w?$])[A-Za-z][\w.-]*:[A-Za-z_]")


class RuleError(ValueError):
    """A rule base the compiler refuses. A ValueError, so callers that catch that still work."""


def text_vars(text: str) -> set:
    """The ?variables an expression string reads, ignoring strings and IRIs."""
    return set(TEXT_VAR.findall(TEXT_SKIP.sub('""', text)))


def check_text(label: str, kind: str, text: str):
    """The restrictions srul:bindText and srul:filterText carry: an expression only, with no
    braces, semicolon, comment or prefixed name outside a string or IRI, and balanced
    parentheses. Each would let the text change the query around it."""
    bare = TEXT_SKIP.sub('""', text)
    if re.search("[\"']", TEXT_SKIP.sub(" ", text)):                    # RB-6.136: a string left open
        raise RuleError(f"{label}: {kind} {text!r} has a quote that does not close a string")
    if re.search(r"\\[uU]", text):                                       # RB-6.138: decoded before parsing
        raise RuleError(f"{label}: {kind} {text!r} uses a \\u or \\U escape, which some stores decode before "
                        "they parse the text; write the character itself")
    for ch in "{};#":
        if ch in bare:
            raise RuleError(f"{label}: {kind} {text!r} contains {ch!r} outside a string or IRI")
    if PREFIXED_NAME.search(bare):
        raise RuleError(f"{label}: {kind} {text!r} uses a prefixed name; write the full <IRI>")
    depth = 0
    for ch in bare:
        depth += {"(": 1, ")": -1}.get(ch, 0)
        if depth < 0:
            break
    if depth != 0:
        raise RuleError(f"{label}: {kind} {text!r} has unbalanced parentheses")
    if re.match(r"\s*(FILTER|BIND)\b", bare, re.I):
        raise RuleError(f"{label}: {kind} {text!r} is a clause; write the expression only")


def bare(t) -> str:
    """A constant as SPARQL with no prefixed name, as srul:bindText requires."""
    if isinstance(t, Literal):
        if t.datatype in (XSD.integer, XSD.decimal, XSD.boolean):
            return str(t)
        if t.datatype in (None, XSD.string) and t.language is None:
            return '"' + str(t).replace("\\", "\\\\").replace('"', '\\"') + '"'
    return t.n3()


class Expressions:
    """Expression trees over a rule base's default graph; `rb` supplies is_var and term."""

    def __init__(self, rb):
        self.rb = rb

    def args(self, node) -> list:
        return list(Collection(self.rb.meta, self.rb.meta.value(node, SRUL.args)))

    def check(self, label: str, node):
        rb = self.rb
        if isinstance(node, Literal) and node.datatype == SPAT.var:
            raise RuleError(f"{label}: expression argument {node} names a variable by its text; "
                            "outside a pattern, name the declared variable by its IRI")
        if isinstance(node, URIRef) and node not in rb.var_text:
            raise RuleError(f"{label}: expression names {node}, which is not a declared variable")
        if isinstance(node, BNode):
            fns, args = list(rb.meta.objects(node, SRUL.function)), list(rb.meta.objects(node, SRUL.args))
            if len(fns) != 1 or len(args) != 1:
                raise RuleError(f"{label}: an expression needs exactly one srul:function and one srul:args")
            if fns[0] not in ARITY:
                raise RuleError(f"{label}: unknown srul:function {fns[0]}")
            items = self.args(node)
            low, high = ARITY[fns[0]]
            if len(items) < low or (high is not None and len(items) > high):
                raise RuleError(f"{label}: {fns[0].split('_Function_')[-1]} takes "
                                f"{low if low == high else f'at least {low}'} argument(s), not {len(items)}")
            for a in items:
                self.check(label, a)

    def vars(self, node) -> set:
        rb = self.rb
        if rb.is_var(node):
            return {rb.term(node)}
        if not isinstance(node, BNode):
            return set()
        out = set()
        for a in self.args(node):
            out |= self.vars(a)
        return out

    def sparql(self, node, as_text: bool = False) -> str:
        """SPARQL for a tree. With as_text, constants carry no prefixed names, as a
        srul:bindText must not."""
        rb = self.rb
        if rb.is_var(node):
            return rb.term(node)
        if not isinstance(node, BNode):
            return bare(node) if as_text or isinstance(node, Literal) else rb.term(node)
        fn = rb.meta.value(node, SRUL.function)
        a = [self.sparql(x, as_text) for x in self.args(node)]
        name = fn.split("_Function_")[-1]
        if name == "add":
            return "(" + " + ".join(a) + ")"
        if name == "subtract":
            return f"({a[0]} - {a[1]})"
        if name == "multiply":
            return "(" + " * ".join(a) + ")"
        if name == "divide":
            return f"({a[0]} / {a[1]})"
        if name == "lessThan":
            return f"({a[0]} < {a[1]})"
        if name == "lessThanOrEqual":
            return f"({a[0]} <= {a[1]})"
        if name == "substring":
            return f"SUBSTR({a[0]}, {a[1]}, {a[2]})"
        if name == "and":
            return "(" + " && ".join(a) + ")"
        if name == "if":
            return f"IF({a[0]}, {a[1]}, {a[2]})"
        if name == "roundHalfAwayFromZero":
            # SPARQL's ROUND rounds halves toward positive infinity, on every backend (BE-1.12);
            # this rounds them away from zero. The value agrees everywhere; rdflib 7.6.0 types
            # -ROUND(x) as xsd:integer where SPARQL gives xsd:decimal (F-5, a [known_failures] entry).
            x = a[0]
            return f"IF({x} < 0, -ROUND(-{x}), ROUND({x}))"
        raise RuleError(f"unknown function {fn}")
