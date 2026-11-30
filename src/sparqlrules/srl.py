"""Compile a rule base to SPARQL 1.2 RL (the srl target, SRL-1), W3C Working Draft 12 November 2026.

A SPARQL-RL rule is RULE <iri> { head } WHERE { body }; the engine stratifies the rules by their
dependencies, applies each stratum until nothing new is inferred, and returns the new triples
only. So a srul: rule base compiles when every step adds triples to the default graph, and when
the order the steps run in under sparqlrules agrees with SPARQL-RL's strata (SRL-1.10). Anything
else is refused, the whole rule base at once, with every reason (SRL-1.11, SRL-1.12).

The body is the planner's (emit.Emitter.elements, srl=True): the same elements, in the order the
SPARQL text has them, which SPARQL-RL needs, since a FILTER or SET reads only what an earlier
element binds. No SPARQL-RL engine is known, so nothing here is run: the text is compared with
text written by hand (SRL-1.14).
"""

from __future__ import annotations

import re

from rdflib.namespace import RDF

from . import rdfio
from .emit import Assign, Block, Not, Test, Values
from .expr import RuleError
from .ns import AGGREGATES, SRUL

DRAFT = "W3C Working Draft 12 November 2026"


# -- what is refused (SRL-1.11, SRL-1.12) ------------------------------------------------------

def reasons(rb) -> list:
    """Every reason the rule base cannot be SPARQL-RL, in steps order (SRL-1.12)."""
    from .rulebase import Archive
    out = []
    if rb.for_each is not None:                                         # RB-6.129
        out.append(f"{rb.label}: a srul:forEach set runs its members once per item, and SPARQL-RL has no items")
    own = {}
    for s in rb.steps:
        if isinstance(s, Archive):                                      # RB-6.128
            own[id(s)] = [f"{s.label}: an archiving rule copies a graph, and SPARQL-RL has one graph"]
        else:
            own[id(s)] = step_reasons(rb, s)
    rules = [s for s in rb.steps if not own[id(s)]]                     # SRL-1.10: which rules
    order = order_reasons(rb, rules)
    for s in rb.steps:
        out += own[id(s)] + order.get(id(s), [])
    return out


def check(rb):
    """Refuse the rule base with every reason (RB-6.122), or do nothing."""
    found = reasons(rb)
    if found:
        raise RuleError(f"{rb.label}: cannot be compiled to SPARQL-RL:" + "".join(f"\n  - {x}" for x in found))


def _scope(rb, scope) -> str:
    return rb.term(scope) if rb.is_var(scope) else f"<{scope}>"


def step_reasons(rb, r) -> list:
    """A rule's own reasons, in SRL-1.11's order (the order check apart)."""
    out = []
    if r.rewrite:                                                       # RB-6.125
        out.append(f"{r.label}: a Rewrite deletes what it matched, and SPARQL-RL only adds")
    if r.constructs:                                                    # RB-6.126
        out.append(f"{r.label}: a Construct rule writes a graph of its own, and SPARQL-RL has one graph")
    for part in (*r.match, *r.negatives, *r.construct_patterns):        # RB-6.127
        if part.scope is not None:
            out.append(f"{r.label}: pattern {part.iri} is in a named graph ({_scope(rb, part.scope)}), "
                       "and SPARQL-RL has one graph")
    for v in sorted(r.enum_generators):                                 # RB-6.130
        out.append(f"{r.label}: {v} takes its values from spat:oneOf alone, and SPARQL-RL has no VALUES")
    texts = [("srul:bindText", b.text) for b in r.bindings if b.text is not None] + \
        [("srul:filterText", f.text) for f in r.filters if f.text is not None]
    for kind, text in texts:                                            # RB-6.131
        out.append(f"{r.label}: {kind} {text!r} is SPARQL text, which may not be SPARQL-RL; "
                   "write it as an expression tree")
    if r.aggregations and rb.grouping(r)[1]:                            # RB-6.132
        out.append(f"{r.label}: aggregates over a match with a negative condition, and a SPARQL-RL GROUP "
                   "holds no NOT")
    return out


# -- the order check (SRL-1.10) ------------------------------------------------------------------

class _Var(tuple):
    """A variable of one side of a match, renamed apart: (side, name)."""


class _Triple(tuple):
    """A triple term's components, for unification."""


def _tag(rb, t, side):
    if isinstance(t, rdfio.TripleTerm):
        return _Triple(_tag(rb, x, side) for x in t)
    if rb.is_var(t):
        return _Var((side, rb.term(t)))
    return t


def _walk(x, s):
    while isinstance(x, _Var) and x in s:
        x = s[x]
    return x


def _occurs(v, x, s) -> bool:
    x = _walk(x, s)
    return x == v or (isinstance(x, _Triple) and any(_occurs(v, y, s) for y in x))


def _unify(x, y, s):
    """A substitution extending s that makes x and y equal, or None."""
    x, y = _walk(x, s), _walk(y, s)
    if isinstance(x, _Var) and isinstance(y, _Var) and x == y:
        return s
    if isinstance(x, _Var):
        return None if _occurs(x, y, s) else {**s, x: y}
    if isinstance(y, _Var):
        return None if _occurs(y, x, s) else {**s, y: x}
    if isinstance(x, _Triple) and isinstance(y, _Triple):
        for a, b in zip(x, y):
            s = _unify(a, b, s)
            if s is None:
                return None
        return s
    if isinstance(x, _Triple) or isinstance(y, _Triple):
        return None
    return s if x == y else None


def matches(rb, pattern, template) -> bool:
    """Can the head's triple template make a triple the body's triple pattern matches (SRL §4.3)?
    The two rules' variables are renamed apart; a repeated variable takes one value."""
    return _unify(_Triple(_tag(rb, x, 0) for x in pattern), _Triple(_tag(rb, x, 1) for x in template), {}) is not None


def run_once(rb, r) -> bool:
    """A SET (a binding, a mint, a pattern's identifier, an AVG) or a GROUP in the body, or a triple
    term with a variable in the head (SRL §4.1)."""
    if r.bindings or r.minted or r.pattern_ids or r.aggregations:
        return True
    return any(isinstance(x, rdfio.TripleTerm) and any(rb.is_var(a) for a in rdfio.atoms(x))
               for part in r.construct_patterns for t in part.triples for x in t)


def body_patterns(rb, r) -> list:
    """[(triple pattern, where)]: where is None at the top level, "nac" inside NOT, "group" inside GROUP."""
    top = "group" if r.aggregations else None
    return [(t, top) for part in r.match for t in part.triples] + \
        [(t, "nac") for part in r.negatives for t in part.triples]


def order_reasons(rb, rules: list) -> dict:
    """{id(step): [reason]}: RB-6.133 to 6.135 for each rule R1, over the given rules."""
    pos = {id(s): i for i, s in enumerate(rb.steps)}
    out = {}
    for r1 in rules:
        once = run_once(rb, r1)
        found = []
        for r2 in rules:
            heads = [t for part in r2.construct_patterns for t in part.triples]
            hits = [where for t, where in body_patterns(rb, r1) if any(matches(rb, t, h) for h in heads)]
            if not hits:
                continue
            if r1 is not r2:
                if pos[id(r2)] >= pos[id(r1)]:                          # RB-6.133
                    found.append(f"{r1.label} reads what {r2.label} writes but runs before it, so SPARQL-RL "
                                 "would give it more to read")
                continue
            if "nac" in hits or "group" in hits or once:               # a closed self-dependency
                where = ("in a negative condition" if "nac" in hits else "in its aggregation" if "group" in hits
                         else "and is run-once in SPARQL-RL, since it computes a value")
                found.append(f"{r1.label}: reads its own output {where}, which no SPARQL-RL stratification "
                             "allows")                                  # RB-6.134
            elif r1.strategy != SRUL.ToFixpoint and rb.set_strategy != SRUL.ToFixpoint:
                found.append(f"{r1.label}: reads its own output but is applied once; SPARQL-RL would apply it "
                             "until nothing new is added (make it srul:ToFixpoint)")   # RB-6.135
        out[id(r1)] = found
    return out


# -- the text (SRL-1.3 to SRL-1.9) ---------------------------------------------------------------

def _term(rb, t, rename: dict) -> str:
    if isinstance(t, rdfio.TripleTerm):
        s, p, o = t
        return f"<<( {_term(rb, s, rename)} {'a' if p == RDF.type else _term(rb, p, rename)} {_term(rb, o, rename)} )>>"
    if rb.is_var(t):
        name = rb.term(t)
        return rename.get(name, name)
    return rb.term(t)


def _triple(rb, t, rename: dict) -> str:
    s, p, o = t
    return f"{_term(rb, s, rename)} {'a' if p == RDF.type else _term(rb, p, rename)} {_term(rb, o, rename)} ."


def _lines(rb, r, elements: list, indent: str) -> list:
    """Planned elements as SPARQL-RL lines (SRL-1.7)."""
    out = []
    for e in elements:
        if isinstance(e, Block):
            out += [indent + _triple(rb, t, {}) for t in e.triples]
        elif isinstance(e, Assign):
            out.append(f"{indent}SET ( {e.var} := {e.expr} )")
        elif isinstance(e, Test):
            out.append(f"{indent}FILTER{e.expr}")
        elif isinstance(e, Not):
            out += _not(rb, r, e, indent)
        else:                       # Values: an item row, which no srl rule base has
            raise AssertionError(f"no VALUES under srl: {e}")
    return out


def _not(rb, r, e, indent: str) -> list:
    """# why, NOT { triples, FILTER IN, datatype FILTERs }, its local variables renamed (SRL-1.7, 1.8)."""
    k = next(i for i, n in enumerate(r.negatives, 1) if n is e.part)
    names = rb.part_vars(e.part)
    local = names - (e.bound if e.scope is None else e.scope)
    rename = {v: f"?__n{k}_{v[1:]}" for v in local}
    # in the join order the SPARQL text's NOT EXISTS has them (EMIT-1.9, keys 1, 2 and 5)
    inner = [f"{indent}  {_triple(rb, t, rename)}" for t in rb._join_order(e.part.triples, e.bound)]
    enums = set(e.enums) & names
    inner += [f"{indent}  FILTER({rename.get(n, n)} IN ({', '.join(rb.enum_members(n))}))" for n in sorted(enums)]
    own = (names - e.bound - enums) & set(rb.datatypes)       # the datatype tests EMIT writes
    inner += [f"{indent}  FILTER({rb.datatype_test(v, rename.get(v, v))})" for v in sorted(own)]
    why = "not " + re.split(r"[/#]", str(e.part.iri))[-1]
    return [f"{indent}# {why}", f"{indent}NOT {{", *inner, f"{indent}}}"]


def body(rb, r, assume: set = frozenset(), fanout: dict | None = None) -> list:
    """The WHERE body's lines, indented two spaces (SRL-1.6, SRL-1.9)."""
    if not r.aggregations:
        return _lines(rb, r, rb.elements(r, {}, r.negatives, assume=assume, fanout=fanout, srl=True), "  ")
    keys, _, outer_nacs = rb.grouping(r)
    inner = rb.elements(r, {}, [], extras=False, assume=assume, fanout=fanout, enums=r.enum_constraints, srl=True)
    assigns, avgs, bound = [], [], set(keys)
    for i, (f, o, v) in enumerate(r.aggregations, 1):
        o, v = rb.term(o), rb.term(v)
        if f == SRUL._Aggregate_avg:            # SPARQL-RL has no AVG: SUM / COUNT, as SPARQL defines it
            assigns += [f"?__avg{i}_sum := SUM({o})", f"?__avg{i}_count := COUNT({o})"]
            avgs.append(Assign(v, f"(?__avg{i}_sum / ?__avg{i}_count)"))
        else:
            assigns.append(f"{v} := {AGGREGATES[f]}({o})")
        bound.add(v)
    if not keys:
        assigns.append("?__matches := COUNT(*)")
    head = f"  GROUP BY {' '.join(keys)} {{" if keys else "  GROUP {"
    lines = [head, *_lines(rb, r, inner, "    "), f"  }} [ {', '.join(assigns)} ]"]
    if not keys:
        lines.append("  FILTER(?__matches > 0)")      # no match means no total, as in the SPARQL text
    # after the group: the AVG values, then each binding, filter, mint and negative condition as
    # soon as what it reads is bound (SRL-1.9)
    rule_bound = rb._bound(r)
    # what is in scope after the group (SRL-1.8): a matched variable that is not a key is in use
    scope = bound | {rb.term(b.var) for b in r.bindings} | {rb.var_text[v] for v in r.minted}
    pending = [[rb.binding_reads(b), {rb.term(b.var)}, Assign(rb.term(b.var), rb.binding_sparql(b))]
               for b in r.bindings]
    pending += [[rb.filter_reads(f), set(), Test(rb.filter_sparql(f))] for f in r.filters]
    pending += [[set(rb.templates[v][1].values()), {rb.var_text[v]}, Assign(rb.var_text[v], rb.mint_expr(v))]
                for v in r.minted]
    pending += [[rb.part_vars(n) & scope, set(), Not(n, rule_bound, frozenset(r.enum_nac_only), scope)]
                for n in outer_nacs]
    after = list(avgs)
    rb.flush(pending, bound, after)
    after += [p[2] for p in pending]
    return lines + _lines(rb, r, after, "  ")


def _strategy(r) -> str:
    return "once" if r.strategy == SRUL.Once else f"to a fixpoint, at most {r.max_iterations} times"


def rule_text(rb, r, assume: set = frozenset(), fanout: dict | None = None) -> str:
    """One rule (SRL-1.4): its header comments, then RULE <iri> { head } WHERE { body }."""
    head = [f"# {r.label}", f"# <{r.iri}>  ({r.mode_name.lower()}, {_strategy(r)})"]
    head += [f"# sparqlrules refuses a computed {v} that is not a {rb._q_any(dt)}; a SPARQL-RL engine does not "
             "check it" for v, dt in sorted(r.typed_outputs.items())]                      # SRL-1.15
    note = ("# srul:maxIterations {} is not enforced: SPARQL-RL applies the rule until nothing new is "
            "added")                                                                        # SRL-1.16
    if r.strategy == SRUL.ToFixpoint:
        head.append(note.format(r.max_iterations))
    if rb.set_strategy == SRUL.ToFixpoint:
        head.append(note.format(rb.set_max_iterations))
    templates = [f"  {_triple(rb, t, {})}" for _, ts in rb.construct_groups(r) for t in ts]
    return "\n".join([*head, f"RULE <{r.iri}> {{", *templates, "}", "WHERE {", *body(rb, r, assume, fanout), "}"])


def prologue(rb) -> str:
    """VERSION "1.2" and the PREFIX lines of EMIT-2.2 (SRL-1.3), as Emitter.prologue writes them under srl."""
    return rb.prologue()


def listing(rb) -> str:
    """The whole rule base as one SPARQL-RL document (SRL-1.3)."""
    source = f"<{rb.rule_set}>" if rb.rule_set is not None else "rules"
    head = [f"# SPARQL 1.2 RL ({DRAFT}), compiled from {source}.",
            "# The result is the inference graph: the new triples only. Evaluate it on the",
            "# default graph of the data with the reference data added, and add it to that graph.",
            "# Order the rules run in under sparqlrules, which SPARQL-RL's strata agree with:"]
    head += [f"#   {i}. {s.label}" for i, s in enumerate(rb.steps, 1)]
    rules = "\n\n".join(rule_text(rb, s) for s in rb.steps)
    return "\n".join(head) + "\n" + prologue(rb) + "\n" + rules + "\n"


def compile(rb, r, item=None, prologue_=True, assume=None, fanout=None) -> str:
    """One rule's text (SRL-1.13); with prologue_, after the VERSION and PREFIX lines."""
    if item:
        raise RuleError("compile() takes no item under the srl target, which has no srul:forEach")   # RB-6.123
    text = rule_text(rb, r, set(assume or ()), fanout) + "\n"
    return (prologue(rb) if prologue_ else "") + text
