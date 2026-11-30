"""Compile rules to SPARQL 1.1.

A rule compiles to one update that stands alone:
  * assert:  INSERT { R } WHERE { ... }, from DISTINCT solutions and only triples not already
    there, so a store that keeps duplicate triples (AllegroGraph) gets none; a construct of
    several triples is unpivoted to one (s, p, o) row per triple, each checked on its own.
    The jena dialect writes the plain INSERT { R } WHERE { ... } instead (see _insert);
  * rewrite: DELETE { L minus I } INSERT { R minus I } WHERE { ... }, where I, the interface,
    is the triples written identically, in the same graph, in L and R.
A pattern with a srul:inGraph is written inside GRAPH; one without, in the default graph.

The WHERE body is planned, not just listed (see _plan): the triples in join order, with each
filter, binding, mint and negative condition written as soon as what it reads is bound. That
changes where things are written, not what the rule means, and it matters to engines that keep
the written order. A srul:forEach item is a VALUES row at the start; a runner that passes the
item's values as bindings instead compiles with them assumed bound.

The runner does not run the update for every rule (see run.py): it may run the same WHERE as a
SELECT (select()) and apply the solutions itself.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from rdflib import Literal
from rdflib.namespace import RDF

from . import rdfio
from .expr import RuleError
from .ns import AGGREGATES, SRUL

SLOT = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
IRI_REF = re.compile(r'<[^<>"{}|^`\\\s]*>')


def _long_string_at_end(line: str, inside: str | None) -> str | None:
    """The long-string delimiter (three double or three single quotes) still open at the end of a line of
    SPARQL, given the one open at its start, else None. Short strings, IRIs and # comments are skipped,
    so a quote in them opens nothing."""
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if inside:
            if c == "\\":
                i += 2
            elif line.startswith(inside, i):       # the first delimiter closes it (§19.8)
                i, inside = i + 3, None
            else:
                i += 1
        elif c == "#":
            break
        elif c == "<":
            m = IRI_REF.match(line, i)
            i = m.end() if m else i + 1
        elif c in "\"'":
            if line.startswith(c * 3, i):
                inside, i = c * 3, i + 3
            else:                                  # a short string ends on its own line
                i += 1
                while i < n and line[i] != c:
                    i += 2 if line[i] == "\\" else 1
                i += 1
        else:
            i += 1
    return inside


def indent_sparql(text: str, prefix: str) -> str:
    """textwrap.indent for SPARQL text, except that a line which begins inside a long string is left as
    it is, so the string means the same (EMIT-2.19, F-2)."""
    out, inside = [], None
    for line in text.split("\n"):
        out.append(line if inside or not line.strip() else prefix + line)
        inside = _long_string_at_end(line, inside)
    return "\n".join(out)


# -- the planned elements of a WHERE body (SRL-1.6): what the planner places, before it is text --

@dataclass
class Values:
    """A VALUES line, written as it is: SPARQL only."""
    text: str


@dataclass
class Block:
    """Match triples of one pattern, in join order, in that pattern's graph."""
    scope: object
    triples: list


@dataclass
class Assign:
    """A binding, a mint or a pattern's identifier: BIND(expr AS var), SET ( var := expr )."""
    var: str
    expr: str


@dataclass
class Test:
    """A filter, a datatype test or a check of a minted IRI: FILTER followed by expr, which
    carries its own parentheses."""
    expr: str


@dataclass
class Not:
    """A negative condition, tried once `bound` is bound; `enums`: the oneOf variables only the
    negative conditions read, enumerated inside the one that reads them; `scope`: what is in scope
    where it stands, if not `bound` (after an aggregation, SRL-1.8): its other variables are its own."""
    part: object
    bound: set
    enums: frozenset
    scope: set | None = None


class Emitter:
    """Mixed into RuleBase, whose terms, rules and variables it compiles."""

    # -- text pieces ----------------------------------------------------------------

    def prologue(self, version: bool = True, item: dict | None = None) -> str:
        """The PREFIX lines (EMIT-2.2), after a VERSION line under the sparql12 target (EMIT-2.18)
        unless version=False: "1.2" when a pattern of the rule base holds a triple term, else
        "1.2-basic", SPARQL 1.2 without triple terms (TGT-1.6). A text that writes an item holding a
        triple term announces "1.2" under every target, sparql11 too (F-33). Under srl the line is
        always VERSION "1.2" (SRL-1.3)."""
        item_tt = any(isinstance(v, rdfio.TripleTerm) for v in (item or {}).values())
        srl = self.target == "srl"
        label = "1.2" if srl or self.uses_triple_terms or item_tt else "1.2-basic"
        text = f'VERSION "{label}"\n' if version and (self.target == "sparql12" or srl or item_tt) else ""
        text += "".join(f"PREFIX {p}: <{ns}>\n" for p, ns in sorted(self.prefixes.items()))
        if self.dialect == "allegrograph":
            text += ("# AllegroGraph: join the patterns in the order written, which the compiler chose (see\n"
                     "# _join_order). Its own order can start from a pattern with no link to the rest. To\n"
                     "# another store this is an unused prefix.\n"
                     "PREFIX franzOption_clauseReorderer: <franz:identity>\n")
        return text

    def written(self, item: dict | None, rules) -> dict:
        """The part of a (normalised) item the texts of these rules write in their VALUES row: the item
        variables one of them mentions (EMIT-1.6). Only that part decides the VERSION label (TGT-1.6)."""
        if not item:
            return {}
        used = set().union(*(self.rule_vars(r) for r in rules)) if rules else set()
        return {k: v for k, v in item.items() if k in used}

    def expr_term(self, t) -> str:
        """A term as an expression: a triple term as TRIPLE(s, p, o), which Jena 5.6.0 evaluates where
        it leaves <<( ... )>> unbound (a subquery that does not project its variables, TT-1.7)."""
        if isinstance(t, rdfio.TripleTerm):
            return f"TRIPLE({self.expr_term(t.s)}, {self.term(t.p)}, {self.expr_term(t.o)})"
        return self.term(t)

    def triple_text(self, t) -> str:
        s, p, o = t
        return f"{self.term(s)} {'a' if p == RDF.type else self.term(p)} {self.term(o)} ."

    def _wrap(self, scope, lines: list, indent: str) -> str:
        """Triples in their graph: inside GRAPH, or as they are for the default graph."""
        if scope is None:
            return "\n".join(f"{indent}{line}" for line in lines)
        body = "\n".join(f"{indent}  {line}" for line in lines)
        return f"{indent}GRAPH {self.term(scope)} {{\n{body}\n{indent}}}"

    def group(self, part, indent: str, bound: set | None = None, fanout: dict | None = None) -> str:
        triples = part.triples if bound is None else self._join_order(part.triples, bound, fanout)
        return self._wrap(part.scope, [self.triple_text(t) for t in triples], indent)

    def mint_expr(self, v) -> str:
        """The IRI v's template makes from its slots' values, as a SPARQL expression."""
        tpl, slots = self.templates[v]
        pieces, pos = [], 0
        for m in SLOT.finditer(tpl):
            if m.start() > pos:
                pieces.append(Literal(tpl[pos:m.start()]).n3())
            pieces.append(f"ENCODE_FOR_URI(STR({slots[m.group(1)]}))")
            pos = m.end()
        if pos < len(tpl):
            pieces.append(Literal(tpl[pos:]).n3())
        return f"IRI(CONCAT({', '.join(pieces)}))"

    def mint(self, v) -> str:
        return f"BIND({self.mint_expr(v)} AS {self.var_text[v]})"

    def verify(self, v) -> str:
        """A variable with a template that L matched: keep the row only if the IRI is the one
        the template mints from the slot values L found."""
        return f"FILTER({self.var_text[v]} = {self.mint_expr(v)})"

    def enum_members(self, name) -> list:
        """A spat:oneOf variable's members as text, sorted: they are a set of values, so authored
        order means nothing, and sorting keeps the output stable."""
        return sorted(self.term(m) for m in self.enum_text[name])

    def enum_values(self, names, indent: str) -> list:
        """A VALUES clause per spat:oneOf variable, members sorted."""
        return [f"{indent}VALUES {n} {{ {' '.join(self.enum_members(n))} }}" for n in sorted(names)]

    def not_exists(self, part, indent: str, why: str | None = None, bound: set | None = None,
                   enums=frozenset(), local: bool = False) -> str:
        # bound: what the rule has bound by the time the NOT EXISTS is tried; enums: oneOf
        # variables only this condition reads, enumerated inside it ("none of these such that");
        # local: also test the datatypes of the variables only this condition binds, inside it
        inner = self.enum_values(set(enums) & self.part_vars(part), indent + "  ")
        if local:
            own = self.part_vars(part) - (bound or set()) - set(enums)
            inner += [f"{indent}  FILTER({self.datatype_test(v)})" for v in sorted(own & set(self.datatypes))]
        return (f"{indent}# {why or 'not ' + re.split(r'[/#]', str(part.iri))[-1]}\n{indent}FILTER NOT EXISTS {{\n"
                + "".join(line + "\n" for line in inner)
                + f"{self.group(part, indent + '  ', bound)}\n{indent}}}")

    # -- join order -------------------------------------------------------------------

    def _join_order(self, triples: list, bound: set, fanout: dict | None = None) -> list:
        """Triples in an order an engine can join them in as written: each next one the triple
        with the most terms already known (constants, or variables bound before it), ties
        kept in order."""
        bound, rest, out = set(bound), list(triples), []
        shared = self._shared_values(triples)
        while rest:
            best = max(rest, key=lambda t: (self._selectivity(t, bound, shared),
                                            *self._fanout_key(t, bound, fanout), -rest.index(t)))
            rest.remove(best)
            out.append(best)
            bound |= {self.term(x) for x in rdfio.atoms(best) if self.is_var(x)}
        return out

    def _shared_values(self, triples: list) -> set:
        """The variables that are only ever objects, never subjects: values such as a type, a
        kind or a text, which many nodes can share, unlike a node variable."""
        subjects = {self.term(s) for s, _, _ in triples if self.is_var(s)}
        return {self.term(o) for _, _, o in triples if self.is_var(o)} - subjects

    def _selectivity(self, t, bound: set, shared: set = frozenset()) -> int:
        """How well a triple is pinned down once `bound` is: a known subject most, then a known
        object -- less when it is only the class of an rdf:type triple or a shared value, which
        many nodes have -- then a known predicate. Joining two triples on a shared value alone
        pairs every node that has it with every other."""
        def known(x):
            if isinstance(x, rdfio.TripleTerm):     # known once every variable inside it is
                return all(known(a) for a in rdfio.atoms(x))
            return not self.is_var(x) or self.term(x) in bound
        s, p, o = t
        weak = p == RDF.type or (self.is_var(o) and self.term(o) in shared)
        return 4 * known(s) + (1 if weak else 3) * known(o) + known(p)

    def _fanout_key(self, t, bound: set, fanout: dict | None) -> tuple:
        """Given the data's fan-out (per property, how many subjects share a value), break ties
        toward a triple linked to what is bound, then the one expected to match fewest."""
        linked = any(self.is_var(x) and self.term(x) in bound for x in rdfio.atoms(t))
        if fanout is None:
            return (linked,)
        known_s = not self.is_var(t[0]) or self.term(t[0]) in bound
        return (linked, -(1 if known_s else fanout.get(t[1], 1)))

    # -- the WHERE body ---------------------------------------------------------------

    def _values(self, r, item: dict, indent: str) -> str:
        if not item:
            return ""
        used = self.rule_vars(r)
        names = [v for v in self.item_vars if v in used]
        if not names:
            return ""
        row = " ".join(item[v].n3() for v in names)
        return f"{indent}VALUES ({' '.join(names)}) {{ ({row}) }}\n"

    def _bound(self, r) -> set:
        """Every variable the rule binds before its negative conditions are tried."""
        out = set(self.item_vars) | set(r.pattern_ids)
        for part in r.match:
            out |= self.part_vars(part)
        out |= {self.term(b.var) for b in r.bindings} | {self.term(v) for _, _, v in r.aggregations}
        return out | {self.var_text[v] for v in r.minted} | r.enum_generators

    def _plan(self, r, item: dict, indent: str, nacs: list, extras: bool = True,
              assume: set = frozenset(), fanout: dict | None = None, enums: set | None = None) -> list:
        """The WHERE body's lines: the planned elements (see elements) written as SPARQL."""
        return self.sparql_lines(self.elements(r, item, nacs, extras, assume, fanout, enums), indent)

    def sparql_lines(self, elements: list, indent: str) -> list:
        """Planned elements as SPARQL, one string per element."""
        out = []
        for e in elements:
            if isinstance(e, Values):
                out.append(f"{indent}{e.text}")
            elif isinstance(e, Block):
                out.append(self._wrap(e.scope, [self.triple_text(x) for x in e.triples], indent))
            elif isinstance(e, Assign):
                out.append(f"{indent}BIND({e.expr} AS {e.var})")
            elif isinstance(e, Test):
                out.append(f"{indent}FILTER{e.expr}")
            else:
                out.append(self.not_exists(e.part, indent, bound=e.bound, enums=e.enums, local=True))
        return out

    def elements(self, r, item: dict, nacs: list, extras: bool = True, assume: set = frozenset(),
                 fanout: dict | None = None, enums: set | None = None, srl: bool = False) -> list:
        """The job's VALUES row, then the match triples in join order, with each filter,
        binding, mint and negative condition placed as soon as what it reads is bound (EMIT-1.5,
        EMIT-1.10), as typed elements that a SPARQL and a SPARQL-RL writer each render (SRL-1.6).

        A FILTER, a NOT EXISTS among them, means the same wherever it stands in its group, and
        a BIND only needs its inputs bound before it, so this changes where things are
        written, not what the rule means. Written early, a negative condition prunes before
        the next join instead of after all of them.

        srl: SPARQL-RL has no VALUES (SRL-1.6). A oneOf constraint is then a FILTER IN, placed
        when its variable is bound, and a pattern's identifier a SET at the start."""
        out, bound = [], set(assume)
        values = self._values(r, item, "")
        if values:
            out.append(Values(values.rstrip("\n")))
            bound |= set(re.findall(r"\?\w+", values.split("{")[0]))
        enums = (r.enum_constraints | r.enum_generators) if enums is None else enums
        if srl:
            ins = [[{n}, set(), Test(f"({n} IN ({', '.join(self.enum_members(n))}))")] for n in sorted(enums - bound)]
            out += [Assign(x, r.pattern_ids[x].n3()) for x in sorted(r.pattern_ids)]
        else:
            ins = []
            out += [Values(line) for line in self.enum_values(enums - bound, "")]
            bound |= enums
            # EMIT-1.22: a pattern's identifier, known when the rule is compiled
            out += [Values(f"VALUES {x} {{ {r.pattern_ids[x].n3()} }}") for x in sorted(r.pattern_ids)]
        bound |= set(r.pattern_ids)
        rule_bound = self._bound(r)
        pending = []                     # [needs, provides, element], in the order they may run
        if extras:
            pending += [[self.binding_reads(b), {self.term(b.var)}, Assign(self.term(b.var), self.binding_sparql(b))]
                        for b in r.bindings]
            pending += [[self.filter_reads(f), set(), Test(self.filter_sparql(f))] for f in r.filters]
            pending += [[set(self.templates[v][1].values()), {self.var_text[v]},
                         Assign(self.var_text[v], self.mint_expr(v))] for v in r.minted]
        pending += [[self.part_vars(n) & rule_bound, set(), Not(n, rule_bound, frozenset(r.enum_nac_only))]
                    for n in nacs]
        # what L binds has its datatype tested where L binds it, even inside an aggregation's
        # subquery, where a folded variable is out of scope afterwards
        matched = set().union(*(self.part_vars(p) for p in r.match))
        checks = ins + [[{v}, set(), Test(f"({self.datatype_test(v)})")] for v in sorted(matched & set(self.datatypes))]
        # a minted variable L reads is checked against its template, as soon as L has bound it
        # and its slots (what the slots read is L's, so this too is placed inside a subquery)
        checks += [[{self.var_text[v], *self.templates[v][1].values()}, set(),
                    Test(f"({self.var_text[v]} = {self.mint_expr(v)})")] for v in r.verified]
        pending[:0] = checks             # first: they prune

        triples = [(k, part, t) for k, part in enumerate(r.match) for t in part.triples]
        shared = self._shared_values([t for _, _, t in triples])
        self.flush(pending, bound, out)
        block, block_part = [], None
        while triples:
            k, part, t = max(triples, key=lambda e: (self._selectivity(e[2], bound, shared),
                                                     *self._fanout_key(e[2], bound, fanout),
                                                     e[1] is block_part, -triples.index(e)))
            triples.remove((k, part, t))
            if part is not block_part:
                if block:
                    out.append(Block(block_part.scope, block))
                block, block_part = [], part
            block.append(t)
            bound |= {self.term(x) for x in rdfio.atoms(t) if self.is_var(x)}
            if self.is_var(part.scope):          # GRAPH ?g binds ?g too
                bound.add(self.term(part.scope))
            if any(p_[0] <= bound for p_ in pending):
                out.append(Block(block_part.scope, block))
                block, block_part = [], None
                self.flush(pending, bound, out)
        if block:
            out.append(Block(block_part.scope, block))
        out += [p_[2] for p_ in pending]   # anything still waiting (an aggregate's output)
        return out

    @staticmethod
    def flush(pending: list, bound: set, out: list):
        """Move every pending [needs, provides, element] whose needs are bound to out, the first
        ready one first, again and again: what one provides may make the next ready."""
        moved = True
        while moved:
            moved = False
            for p_ in list(pending):
                if p_[0] <= bound:
                    pending.remove(p_)
                    out.append(p_[2])
                    bound.update(p_[1])
                    moved = True
                    break                # keep the order: bindings feed what follows

    def _where(self, r, item: dict, assume: set, fanout: dict | None) -> list:
        """The WHERE body's lines, indented four spaces."""
        if not r.aggregations:
            return self._plan(r, item, "    ", r.negatives, assume=assume, fanout=fanout)
        group, inner_nacs, outer_nacs = self.grouping(r)
        aggs = " ".join(f"({AGGREGATES[f]}({self.term(o)}) AS {self.term(v)})" for f, o, v in r.aggregations)
        # count matches, not stored copies of them: the distinct bindings of the match
        matched = set(r.pattern_ids)
        for part in r.match:
            matched |= self.part_vars(part)
        matched |= {v for v in self.item_vars if v in self.rule_vars(r)}
        inner = "\n".join(self._plan(r, item, "          ", inner_nacs, extras=False, assume=assume,
                                     fanout=fanout, enums=r.enum_constraints))
        # With nothing to group by, SPARQL still answers one row (a COUNT of 0) for no match at
        # all; the HAVING keeps "no match" meaning "no total".
        tail = f"GROUP BY {' '.join(group)}" if group else "HAVING (COUNT(*) > 0)"
        lines = [f"    {{ SELECT {' '.join([*group, aggs])}\n"
                 f"      WHERE {{ {{ SELECT DISTINCT {' '.join(sorted(matched))}\n        WHERE {{\n{inner}\n        }} }} }}\n"
                 f"      {tail}\n    }}"]
        lines += self.enum_values(r.enum_generators, "    ")     # generators multiply the totals
        lines += [f"    BIND({self.binding_sparql(b)} AS {self.term(b.var)})" for b in r.bindings]
        lines += [f"    FILTER{self.filter_sparql(f)}" for f in r.filters]
        lines += [f"    {self.mint(v)}" for v in r.minted]
        lines += [self.not_exists(n, "    ", bound=self._bound(r), enums=r.enum_nac_only, local=True)
                  for n in outer_nacs]
        return lines

    def grouping(self, r) -> tuple:
        """An aggregation's (group keys, inner negative conditions, outer negative conditions): a
        negative condition reading only what the match binds is tried inside the aggregation, any
        other after it; the keys are what the rest of the rule reads of the match (EMIT-1.17)."""
        inner_vars = set(self.item_vars) | set(r.pattern_ids)
        for part in r.match:
            inner_vars |= self.part_vars(part)
        inner_nacs = [n for n in r.negatives if self.part_vars(n) <= inner_vars]
        outer_nacs = [n for n in r.negatives if n not in inner_nacs]
        used = set().union(*(self.part_vars(p) for p in r.construct_patterns))
        for b in r.bindings:
            used |= self.binding_reads(b)
        for f in r.filters:
            used |= self.filter_reads(f)
        for v in r.minted:
            used |= set(self.templates[v][1].values())
        for n in outer_nacs:
            used |= self.part_vars(n)
        folded = {self.term(o) for _, o, _ in r.aggregations}
        produced = {self.term(v) for _, _, v in r.aggregations} | {self.var_text[v] for v in r.minted}
        return sorted((used - produced - folded) & inner_vars), inner_nacs, outer_nacs

    def _assume(self, item, assume):
        if assume is not None:
            return set(assume)
        return set(self.item_vars) if (not item and self.for_each is not None) else set()

    # -- rules ------------------------------------------------------------------------

    def rewrite_templates(self, r):
        """L minus I and R minus I, as [(scope, [triples])]. I, the interface, is never
        declared: it is the triples written identically in L and R, variables included, in
        the same graph."""
        def keyed(parts):
            return [(p.scope, t) for p in parts for t in p.triples]
        left, right = keyed(r.match), keyed(r.construct_patterns)
        interface = set(left) & set(right)

        def grouped(rows):
            out = {}
            for scope, t in rows:
                if (scope, t) not in interface:
                    out.setdefault(scope, []).append(t)
            return list(out.items())
        return grouped(left), grouped(right)

    def construct_groups(self, r) -> list:
        """R as [(scope, [triples])]: the construct patterns in IRI order, grouped by graph in
        first-seen order (EMIT-2.16). One construct pattern is one group."""
        out = {}
        for part in r.construct_patterns:
            out.setdefault(part.scope, []).extend(part.triples)
        return list(out.items())

    def _sparql_only(self, method: str):
        """Under srl, a method that writes SPARQL is refused (TGT-1.10, RB-6.123)."""
        if self.target == "srl":
            raise RuleError(f"{method}() writes SPARQL, and this rule base's target is srl")

    def compile(self, r, item: dict | None = None, prologue: bool = True,
                assume: set | None = None, fanout: dict | None = None) -> str:
        """The rule as one SPARQL update (see the module's docstring); under srl, as one SPARQL-RL
        rule (SRL-1.13)."""
        if self.target == "srl":
            from . import srl
            return srl.compile(self, r, item, prologue, assume, fanout)
        item = self.normalize_item(item) if item else {}
        lines = self._where(r, item, self._assume(item, assume), fanout)
        strategy = "once" if r.strategy == SRUL.Once else f"to a fixpoint, at most {r.max_iterations} times"
        head = f"# {r.label}\n# <{r.iri}>  ({r.mode_name.lower()}, {strategy})\n"
        if r.constructs and len(r.clears) == 1:
            head += (f"# Construct: <{next(iter(r.clears))}> holds this output alone; a runner clears it once per "
                     "run, before its first writer (see the listing)\n")
        elif r.constructs:
            head += (f"# Construct: {', '.join(f'<{g}>' for g in sorted(r.clears))} hold this output alone; a runner "
                     "clears each once per run, before its first writer (see the listing)\n")
        for v, dt in sorted(r.typed_outputs.items()):
            head += (f"# The runner refuses a computed {v} that is not a {self._q_any(dt)}; a store running "
                     "this text alone does not check it\n")
        body = self._rewrite(r, lines) if r.rewrite else self._insert(self.construct_groups(r), lines)
        return head + (self.prologue(item=self.written(item, [r])) if prologue else "") + body

    def select(self, r, item: dict | None = None, assume: set | None = None,
               fanout: dict | None = None) -> tuple:
        """The rule's WHERE as a SELECT DISTINCT of what its templates need, for a runner that
        applies the solutions itself. Returns (query, projected variable names)."""
        self._sparql_only("select")
        item = self.normalize_item(item) if item else {}
        assume = self._assume(item, assume)
        lines = self._where(r, item, assume, fanout)
        if r.rewrite:
            delete, insert = self.rewrite_templates(r)
            parts = [(s, ts) for s, ts in (*delete, *insert)]
        else:
            parts = self.construct_groups(r)
        proj = set()
        for scope, ts in parts:
            proj |= {self.term(x) for t in ts for x in rdfio.atoms(t) if self.is_var(x)}
            if scope is not None and self.is_var(scope):
                proj.add(self.term(scope))
        # a variable bound from outside is projected too: oxigraph substitutes only those; and
        # a computed value with a required datatype, for the runner to check
        proj = sorted(proj | (assume & self.rule_vars(r)) | set(r.typed_outputs))
        head = " ".join(proj) if proj else "(1 AS ?__one)"
        body = "\n".join(lines)
        return f"{self.prologue(item=self.written(item, [r]))}SELECT DISTINCT {head}\nWHERE {{\n{body}\n}}\n", proj

    def construct(self, r, item: dict | None = None) -> str:
        """What the rule adds, as a CONSTRUCT query: R, or R minus I for a rewrite. For reading
        a rule's effect off a graph, e.g. to split a result into what each rule produced."""
        self._sparql_only("construct")
        item = self.normalize_item(item) if item else {}
        lines = self._where(r, item, self._assume(item, None), None)
        groups = self.rewrite_templates(r)[1] if r.rewrite else self.construct_groups(r)
        tmpl = "\n".join(self._wrap(s, [self.triple_text(t) for t in ts], "  ") for s, ts in groups)
        body = "\n".join(lines)
        return f"{self.prologue(item=self.written(item, [r]))}CONSTRUCT {{\n{tmpl}\n}}\nWHERE {{\n{body}\n}}\n"

    def _rewrite(self, r, lines: list) -> str:
        delete, insert = self.rewrite_templates(r)

        def block(groups):
            return "\n".join(self._wrap(scope, [self.triple_text(t) for t in ts], "  ") for scope, ts in groups)
        body = "\n".join(lines)
        return (f"DELETE {{\n{block(delete)}\n}}\nINSERT {{\n{block(insert)}\n}}\n"
                f"WHERE {{\n{body}\n}}")

    def _insert(self, groups: list, lines: list) -> str:
        """INSERT R, as its groups [(scope, [triples])], from the distinct solutions of lines,
        skipping triples already there.

        Jena keeps a set of quads, so inserting a triple that is there changes nothing, and the
        jena dialect writes the plain INSERT { R } WHERE { ... }. The general form costs Jena
        more than the guard is worth: it materializes the DISTINCT subquery, probes NOT EXISTS
        once per row, and moves the unpivot's VALUES to the front of the join, which runs the
        whole match once per construct triple."""
        if self.dialect == "jena":
            body = "\n".join(lines)
            tmpl = "\n".join(self._wrap(s, [self.triple_text(tr) for tr in ts], "  ") for s, ts in groups)
            return f"INSERT {{\n{tmpl}\n}}\nWHERE {{\n{body}\n}}"
        if len(groups) > 1:
            return self._insert_groups(groups, lines)
        [(scope, triples)] = groups
        graph_var = [self.term(scope)] if scope is not None and self.is_var(scope) else []
        if len(triples) == 1:
            tmpl = self._wrap(scope, [self.triple_text(triples[0])], "  ")
            proj = sorted({self.term(x) for x in rdfio.atoms(triples[0]) if self.is_var(x)} | set(graph_var))
            body = indent_sparql("\n".join(lines), "  ")
            return (f"INSERT {{\n{tmpl}\n}}\nWHERE {{\n"
                    f"  {{ SELECT DISTINCT {' '.join(proj) or '*'}\n    WHERE {{\n{body}\n    }} }}\n"
                    f"  # not already there\n  FILTER NOT EXISTS {{\n{self._wrap(scope, [self.triple_text(triples[0])], '    ')}\n  }}\n}}")
        # several triples: one row per (s, p, o), so that each is distinct and checked alone
        n = len(triples)
        pick = []
        for pos, name in enumerate(("?__s", "?__p", "?__o")):
            terms = [self.expr_term(tr[pos]) for tr in triples]
            expr = terms[-1]
            for k in range(n - 2, -1, -1):
                expr = f"IF(?__t = {k + 1}, {terms[k]}, {expr})"
            pick.append(f"    BIND({expr} AS {name})")
        body = indent_sparql("\n".join(lines + [f"    VALUES ?__t {{ {' '.join(str(k + 1) for k in range(n))} }}"]
                                         + pick), "  ")
        proj = " ".join(graph_var + ["?__s", "?__p", "?__o"])
        spo = ["?__s ?__p ?__o ."]
        return (f"INSERT {{\n{self._wrap(scope, spo, '  ')}\n}}\nWHERE {{\n"
                f"  # the construct's {n} triples, one row each\n"
                f"  {{ SELECT DISTINCT {proj}\n    WHERE {{\n{body}\n    }} }}\n"
                f"  # not already there\n  FILTER NOT EXISTS {{\n{self._wrap(scope, spo, '    ')}\n  }}\n}}")

    def _insert_groups(self, groups: list, lines: list) -> str:
        """R in several graphs, generic dialect (EMIT-2.17): one unpivot over all of R's triples,
        each group with columns of its own, so that L is evaluated once. On a row of another
        group a column's pick is ?__unbound, which leaves it unbound: the template triple is
        then not inserted, and !BOUND keeps the row from its NOT EXISTS."""
        n = sum(len(ts) for _, ts in groups)
        picks, templates, guards, cols, graph_vars, first = [], [], [], [], set(), 1
        for j, (scope, triples) in enumerate(groups, 1):
            names = [f"?__s{j}", f"?__p{j}", f"?__o{j}"]
            cols += names
            if scope is not None and self.is_var(scope):
                graph_vars.add(self.term(scope))
            for pos, name in enumerate(names):
                expr = "?__unbound"
                for k in range(len(triples) - 1, -1, -1):
                    expr = f"IF(?__t = {first + k}, {self.expr_term(triples[k][pos])}, {expr})"
                picks.append(f"    BIND({expr} AS {name})")
            spo = [" ".join(names) + " ."]
            templates.append(self._wrap(scope, spo, "  "))
            guards.append(f"  FILTER(!BOUND({names[0]}) || NOT EXISTS {{\n{self._wrap(scope, spo, '    ')}\n  }})")
            first += len(triples)
        body = indent_sparql("\n".join(lines + [f"    VALUES ?__t {{ {' '.join(str(k + 1) for k in range(n))} }}"]
                                         + picks), "  ")
        proj = " ".join(sorted(graph_vars) + cols)
        return (f"INSERT {{\n" + "\n".join(templates) + "\n}\nWHERE {\n"
                f"  # the construct's {n} triples in {len(groups)} graphs, one row each\n"
                f"  {{ SELECT DISTINCT {proj}\n    WHERE {{\n{body}\n    }} }}\n"
                f"  # not already there, each in its own graph\n" + "\n".join(guards) + "\n}")

    # -- whole rule bases -------------------------------------------------------------

    def archive_text(self, a, now=None) -> str:
        """An archiving rule as SPARQL Update: ADD the graph to its dated copy, and say what the
        copy is. Without the run's time, the target is shown as its template."""
        self._sparql_only("archive_text")
        from .rulebase import archive_stamp
        from datetime import timezone
        head = f"# {a.label}\n# <{a.iri}>  (archive)\n"
        if now is None:
            return (head + f"# ADD SILENT GRAPH <{a.source}> TO GRAPH <{a.template}>, with {{timestamp}} the run's\n"
                    "# start, UTC, YYYYMMDDTHHMMSSZ; then <copy> prov:wasDerivedFrom and prov:generatedAtTime.")
        archive_stamp(now)                      # refuses a time with no zone
        target = a.target(now)
        when = now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return (head + f"ADD SILENT GRAPH <{a.source}> TO GRAPH <{target}> ;\n"
                f"INSERT DATA {{ <{target}> <http://www.w3.org/ns/prov#wasDerivedFrom> <{a.source}> ;\n"
                f"    <http://www.w3.org/ns/prov#generatedAtTime> \"{when}\"^^<http://www.w3.org/2001/XMLSchema#dateTime> }}")

    def script(self, item: dict, unroll: int = 1, now=None) -> str:
        """Every member as one SPARQL Update request, in order. A ToFixpoint rule is repeated
        `unroll` times: a static script cannot say 'until nothing changes'. An archiving rule
        needs the run's time, `now`, to name its copy."""
        self._sparql_only("script")
        if getattr(self, "cascades", None):         # EMIT-2.12 (F-16)
            raise RuleError(f"{self.label}: holds a cascade (a later rule feeds an earlier one), which only "
                            "repeating the whole pass until nothing changes computes; a script cannot, so run it "
                            "with the runner")
        from .rulebase import Archive
        ops, cleared = [], set()
        for i, r in enumerate(self.steps, 1):
            if isinstance(r, Archive):
                if now is None:
                    raise RuleError(f"{r.label}: an archiving rule names its copy from the run's time; "
                                    "pass script(..., now=)")
                ops.append(f"#@op {i:02d}\n{self.archive_text(r, now)}")
                continue
            for g in sorted(r.clears - cleared):
                ops.append(f"#@op {i:02d} (clear the Construct output)\nCLEAR SILENT GRAPH <{g}>")
                cleared.add(g)
            text = self.compile(r, item, prologue=False)
            n = 1 if r.strategy == SRUL.Once else unroll
            for k in range(n):
                head = f"#@op {i:02d}" + (f" (repeat {k + 1} of {n})" if n > 1 else "")
                ops.append(f"{head}\n{text}")
        return self.request(ops, item=self.written(self.normalize_item(item) if item else None, self.rules))

    def request(self, ops: list, item: dict | None = None) -> str:
        """Operations as one SPARQL Update request: the PREFIX declarations once, at the top,
        then the operations joined by ';'. A piece that is only comments (an archiving rule
        shown without the run's time) goes with the operation after it, since a request cannot
        hold an empty operation between two ';'."""
        self._sparql_only("request")
        joined, comments = [], ""
        for op in ops:
            if all(not line.strip() or line.lstrip().startswith("#") for line in op.splitlines()):
                comments += op.rstrip("\n") + "\n"
            else:
                joined.append(comments + op)
                comments = ""
        text = " ;\n\n".join(joined)
        if comments:
            text += ("\n\n" if text else "") + comments.rstrip("\n")
        return self.prologue(item=item) + "\n" + text + "\n"

    def destination(self, r, item: dict) -> str | None:
        """The IRI of the graph the rule writes, or None for the default graph."""
        groups = self.construct_groups(r)
        if len(groups) != 1:
            raise RuleError(f"{r.label}: writes {len(groups)} graphs; destination() names one")
        s = groups[0][0]
        if s is None:
            return None
        if self.is_var(s):
            return str(self.normalize_item(item)[self.term(s)])
        return str(s)

    def listing(self) -> str:
        """Every rule's update, after a header that says how the rules run: the order, and
        either the dependencies that order respects or the items it runs once per. The updates
        form one request, with one set of PREFIX declarations. Unlike script(), it does not
        clear Construct output, repeat ToFixpoint rules, or archive: the header and each
        rule's comments say what a runner does there. Under srl: one SPARQL-RL document (SRL-1.3)."""
        if self.target == "srl":
            from . import srl
            return srl.listing(self)
        out = []
        if self.rule_set is None:
            out.append("# Execution order, derived from what each rule reads and writes:")
        elif self.for_each is not None:
            out.append(f"# Execution order, declared by srul:RuleSet <{self.rule_set}>,")
            out.append(f"# run once per item of its srul:forEach pattern, in order of {', '.join(self.order_by)}:")
        else:
            out.append(f"# Execution order, declared by srul:RuleSet <{self.rule_set}>")
            out.append("# and checked against what each rule reads and writes:")
        out += [f"#   {i}. {r.label}" for i, r in enumerate(self.steps, 1)]
        first = {}
        for r in self.rules:
            for g in sorted(r.clears):  # a set: sorted, or the order changes between processes (F-32)
                first.setdefault(g, r)
        for g, r in first.items():
            out.append(f"# <{g}> holds Construct output only: cleared before {r.label}, its first writer, runs.")
        if self.for_each is None:
            out.append("# Dependencies:")
            out += [f"#   {a.label} -> {b.label}" for a, b in self.dependency_edges()]
        else:
            out.append("# Items:")
            out += ["#  " + line for line in self.group(self.for_each, "  ").splitlines()]
            out.append("# Each rule below runs with the item's variables bound.")
        out.append("")
        from .rulebase import Archive
        body = [self.archive_text(s) if isinstance(s, Archive) else self.compile(s, prologue=False)
                for s in self.steps]
        return "\n".join(out) + "\n" + self.request(body)
