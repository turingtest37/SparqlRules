"""Load and check a rule base: srul:Rules over spat:SparqlPattern named graphs.

Everything a rule refers to is resolved here, and anything that would make it quietly match
nothing, or mean something other than it says, is refused with a RuleError naming the rule:
an undeclared or misspelt variable, a binding that reads what nothing binds, a filter text that
could change the query around it, a declared order that runs a rule before one it reads from.

What loads:
  * srul:_RewriteMode_assert and srul:_RewriteMode_rewrite rules, srul:Once or srul:ToFixpoint;
  * match patterns, negative conditions and construct patterns, each a named graph, each
    optionally in a srul:inGraph (a constant graph or a variable); without one, the default graph;
  * srul:Binding (srul:bindText or a srul:bindExpression tree), srul:FilterCondition (srul:filterText
    or a srul:filterExpression tree), srul:Aggregation;
  * minting through spat:iriTemplate or spat:isMintedBy, where R or a negative condition uses
    the variable (in a triple, or as the pattern's graph); where a match pattern reads it, it is
    matched and each match checked against the template, so one rule can read what another
    minted, and a graph variable with a template is known to name only graphs it could mint;
  * at most one srul:RuleSet, whose gist:sequence order runs (checked against what each rule reads
    and writes), optionally srul:forEach / srul:orderBy: run the members once per item, in order.
    With no rule set, the order is derived from the dependencies.
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from rdflib import BNode, Dataset, Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF, RDFS, SKOS, XSD
from rdflib.util import guess_format

from . import rdfio
from .emit import Emitter
from .expr import Expressions, RuleError, check_text, text_vars
from .ns import AGGREGATES, ANNOTATIONS, GIST, SPAT, SRUL, REFUSED, RULE_ONLY, STORE_NORMALIZED, TERMS, accepted_datatypes

SLOT_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
#  What ENCODE_FOR_URI leaves alone (RFC 3986 unreserved), plus the '%' it writes: text made
#  only of these can occur inside an encoded slot value.
ENCODED = re.compile(r"[A-Za-z0-9._~%-]*")
ABSOLUTE = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:[^\x00-\x20<>\"{}|^`\\]*")
LOCAL_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
DISPLAY_LOCAL = re.compile(r"[A-Za-z0-9_](?:[A-Za-z0-9_:.-]*[A-Za-z0-9_:-])?")   # RB-2.26
ANY = "*"          # a dependency key: writes (or reads) a property nothing could pin down
DEFAULT_OUTPUT_PREFIXES = ("rdf", "rdfs", "owl", "xsd")
#  A character an encoded slot value can contain (ENCODED, one character at a time).
_SLOT_CHAR = re.compile(r"[A-Za-z0-9._~%-]")


@dataclass(frozen=True)
class Minted:
    """For the dependencies: a graph named by a variable with a template. Every value it takes
    has the template's shape, because the rule mints it or checks it against the template."""
    template: str

    def tokens(self) -> list:
        """The template as characters and slots: a slot is None, and stands for any run of
        the characters an encoded value can contain."""
        out = []
        for k, piece in enumerate(re.split(r"\{[^{}]*\}", self.template)):
            if k:
                out.append(None)
            out += list(piece)
        return out

    def could_be(self, iri) -> bool:
        """Could the template mint this IRI?"""
        regex = "".join(r"[A-Za-z0-9._~%-]*" if t is None else re.escape(t) for t in self.tokens())
        return re.fullmatch(regex, str(iri)) is not None

    def overlaps(self, other: "Minted") -> bool:
        """Could the two templates mint the same IRI? A walk over both at once: each step reads
        one character that both can take there, or lets a slot end."""
        a, b = self.tokens(), other.tokens()
        seen, todo = set(), [(0, 0)]
        while todo:
            i, j = todo.pop()
            if (i, j) in seen:
                continue
            seen.add((i, j))
            if i == len(a) and j == len(b):
                return True
            if i < len(a) and a[i] is None:
                todo.append((i + 1, j))                      # the slot ends
            if j < len(b) and b[j] is None:
                todo.append((i, j + 1))
            if i < len(a) and j < len(b):
                x, y = a[i], b[j]
                if x is not None and y is not None:
                    if x == y:
                        todo.append((i + 1, j + 1))
                elif x is None and y is not None:
                    if _SLOT_CHAR.fullmatch(y):
                        todo.append((i, j + 1))              # the slot takes y and goes on
                elif y is None and x is not None:
                    if _SLOT_CHAR.fullmatch(x):
                        todo.append((i + 1, j))
        return False


def graphs_meet(x, y) -> bool:
    """Could two patterns' graphs be the same graph? Each is a constant IRI, None (the default
    graph), ANY (a graph variable, which ranges over the named graphs), or Minted."""
    if x == y:
        return True
    if None in (x, y):
        return False
    if ANY in (x, y):
        return True
    if isinstance(x, Minted) and isinstance(y, Minted):
        return x.overlaps(y)
    if isinstance(x, Minted):
        return x.could_be(y)
    if isinstance(y, Minted):
        return y.could_be(x)
    return False


@dataclass
class Part:
    iri: URIRef
    scope: object            # the srul:inGraph: a variable, a constant graph, or None (default graph)
    triples: list


@dataclass
class Binding:
    iri: object              # the srul:Binding node
    var: URIRef              # its srul:bindsVariable
    tree: object = None      # its srul:bindExpression, or
    text: str | None = None  # its srul:bindText


@dataclass
class Filter:
    iri: object
    tree: object = None
    text: str | None = None

    def __str__(self):
        return self.text if self.text is not None else str(self.iri)


@dataclass(eq=False)
class Rule:
    iri: URIRef
    label: str
    match: list              # [Part]
    negatives: list          # [Part]
    construct_patterns: list  # [Part], R: one or more, sorted by IRI (VOC-1.21)
    bindings: list           # [Binding], in dependency order once checked
    filters: list            # [Filter]
    aggregations: list       # [(function, folded variable IRI, bound variable IRI)]
    mode: URIRef = SRUL._RewriteMode_assert
    strategy: URIRef = SRUL.Once
    max_iterations: int | None = None
    minted: list = field(default_factory=list)     # variable IRIs, in a stable order
    # variables with a template that L matches instead: each row is kept only if the matched
    # IRI is the one the template mints from the slot values L found (variable IRIs, sorted)
    verified: list = field(default_factory=list)
    # spat:oneOf variables, by the role the rest of the rule gives them (variable texts):
    # bound by L (a constraint), only in R, slots, bindings or filters (a generator), or only
    # inside negative conditions (enumerated within each one).
    enum_constraints: set = field(default_factory=set)
    enum_generators: set = field(default_factory=set)
    enum_nac_only: set = field(default_factory=set)
    # variables the rule computes (bindings, aggregations) that require a datatype: checked
    # when the rule runs, since nothing in SPARQL can refuse a value
    typed_outputs: dict = field(default_factory=dict)
    graph_reads: set = field(default_factory=set)   # constant graphs its patterns read, ANY, or Minted
    clears: set = field(default_factory=set)        # the graphs a Construct rule clears and fills
    # variables that take a pattern's gist:idText (VOC-1.22): text -> the identifier, a plain
    # Literal; the identifier triples themselves are gone from match
    pattern_ids: dict = field(default_factory=dict)
    pattern_id_sources: dict = field(default_factory=dict)   # text -> the pattern whose identifier it takes
    reads: set = field(default_factory=set)
    writes: set = field(default_factory=set)

    @property
    def construct(self) -> Part:
        """The rule's one construct pattern (RB-1.21): for code written before a rule could have
        several. The package reads construct_patterns."""
        if len(self.construct_patterns) != 1:
            raise RuleError(f"{self.label}: has {len(self.construct_patterns)} construct patterns; "
                            "read Rule.construct_patterns")
        return self.construct_patterns[0]

    @property
    def rewrite(self) -> bool:
        return self.mode == SRUL._RewriteMode_rewrite

    @property
    def constructs(self) -> bool:
        """Construct mode: R's graphs hold f(G) alone, cleared and refilled on each run."""
        return self.mode == SRUL._RewriteMode_construct

    @property
    def mode_name(self) -> str:
        return str(self.mode).rsplit("_", 1)[-1]


@dataclass(eq=False)
class Archive:
    """A srul:ArchivingRule: copy `source` into a new graph named from `template` and the run's
    time. A step of a rule set, not a srul:Rule."""
    iri: URIRef
    label: str
    source: URIRef
    template: str

    def target(self, now: datetime) -> URIRef:
        return URIRef(self.template.replace("{timestamp}", archive_stamp(now)))


def archive_stamp(now: datetime) -> str:
    """The run's time as {timestamp} writes it: UTC, to the second, YYYYMMDDTHHMMSSZ."""
    if now.tzinfo is None:
        raise RuleError("the run's time must say its time zone (a naive datetime is ambiguous)")
    return now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def default_graph(ds: Dataset) -> Graph:
    # rdflib >= 7.2 names it default_graph; earlier releases only have default_context.
    g = getattr(ds, "default_graph", None)
    return ds.default_context if g is None else g


def _paths(x) -> list:
    if x is None:
        return []
    if isinstance(x, (str, Path)):
        return [Path(x)]
    return [Path(p) for p in x]


def load_reference(paths) -> Dataset:
    """The reference data, named graphs and all. Turtle and TriG files are both read as TriG
    (Turtle is a subset of it), so a .ttl file may hold named graphs; other formats go by their
    extension. Queries against the result see every graph at once."""
    ds = Dataset(default_union=True)
    for p in _paths(paths):
        fmt = guess_format(str(p))
        try:
            if fmt in (None, "turtle", "trig"):
                rdfio.parse(ds, str(p), format="trig")  # TT-1.9: rdflib, or pyoxigraph for RDF 1.2
            else:
                ds.parse(str(p), format=fmt)
        except Exception as e:
            raise RuleError(f"{p}: not valid reference data: {e}") from e
    return ds


DIALECTS = ("generic", "allegrograph", "jena")
#  TGT-1.1: the languages a rule base compiles to.
TARGETS = ("sparql11", "sparql12", "srl")


def check_target(target, dialect="generic") -> None:
    """Refuse a target RuleBase does not take (RB-1.23: RB-6.120, RB-6.121)."""
    if target not in TARGETS:
        raise RuleError(f"unknown target {target!r}: use one of {', '.join(TARGETS)}")
    if target == "srl" and dialect != "generic":
        raise RuleError(f"the srl target has no dialects: dialect must be generic, not {dialect!r}")


def _same_key(x, y) -> bool:
    """RB-5.5: keys meet when equal, when either is ANY, or (F-1) when one is rdf:type, a class read or
    written through a variable, and the other (rdf:type, C)."""
    return x == y or ANY in (x, y) or (RDF.type in (x, y) and isinstance(x if y == RDF.type else y, tuple))


def _meet(writes, reads) -> bool:
    """Does some (graph, key) written meet some (graph, key) read (RB-5.5)?"""
    return any(graphs_meet(gw, gr) and _same_key(kw, kr) for gw, kw in writes for gr, kr in reads)


class RuleBase(Emitter):
    """paths: the rule files (TriG). reference: data the rules read and never write, in the
    default graph or in named graphs -- the runner loads it with the data, and the dependency
    check reads it (every graph at once) to find out which properties a predicate variable can
    stand for.

    output_prefixes: the prefixes (declared in the rule files) the compiled SPARQL may use;
    anything else is written as a full IRI. require_in_graph: refuse a pattern with no
    srul:inGraph. dialect: "allegrograph" adds the pragma that keeps AllegroGraph to the
    compiler's join order; "jena" writes an assert as a plain INSERT, for Jena's set of quads.
    target: the language the rules compile to, one of TARGETS (TGT-1); under "srl" the rule base is
    refused unless SPARQL-RL can express all of it (SRL-1.11)."""

    def __init__(self, paths, reference=None, *, output_prefixes=None, require_in_graph=False,
                 dialect="generic", target="sparql11"):
        self.paths = _paths(paths)
        self.ds = Dataset()
        self.declared_prefixes = set()
        self.declared_namespaces = set()     # (prefix, namespace) as the files write them (RB-2.26)
        for p in self.paths:
            try:
                rdfio.parse(self.ds, str(p), format="trig")  # TT-1.9
            except Exception as e:
                raise RuleError(f"{p}: not valid TriG: {e}") from e
            text = p.read_text()
            self.declared_prefixes |= set(re.findall(r"(?mi)^\s*@?prefix\s+([\w.-]*):", text))
            self.declared_namespaces |= set(re.findall(r"(?mi)^\s*@?prefix\s+([\w.-]*):\s*<([^<>\s]*)>", text))
        self.meta = default_graph(self.ds)
        self.reference = reference if isinstance(reference, Graph) else load_reference(reference)
        self.require_in_graph = require_in_graph
        if dialect not in DIALECTS:
            raise RuleError(f"unknown dialect {dialect!r}: use one of {', '.join(DIALECTS)}")
        self.dialect = dialect
        check_target(target, dialect)
        self.target = target
        keep = DEFAULT_OUTPUT_PREFIXES if output_prefixes is None else tuple(output_prefixes)
        self.prefixes = {p: str(ns) for p, ns in self.meta.namespace_manager.namespaces() if p in keep}
        self.ns = {p: ns for p, ns in self.meta.namespace_manager.namespaces() if p}
        self.exprs = Expressions(self)
        self._load_variables()
        self._check_terms()
        self._load_pattern_ids()
        self.templates = self._templates()

        sets = sorted(self.meta.subjects(RDF.type, SRUL.RuleSet))
        if len(sets) > 1:
            raise RuleError(f"{len(sets)} srul:RuleSets declared; a rule base has at most one")
        self.rule_set = sets[0] if sets else None
        self.label = self._label(self.rule_set) if sets else "rules"
        self.for_each, self.order_by, self.item_vars = None, [], []
        if self.rule_set is not None:
            self._load_for_each()
        members = self._members() if self.rule_set is not None else None
        iris = members if members is not None else sorted(self.meta.subjects(RDF.type, SRUL.Rule))
        archives = [i for i in iris if (i, RDF.type, SRUL.ArchivingRule) in self.meta] if members is not None \
            else sorted(self.meta.subjects(RDF.type, SRUL.ArchivingRule))
        self.archives = [self._load_archive(a) for a in archives]
        iris = [i for i in iris if i not in set(archives)]
        self.rules = [self._load(r) for r in iris]
        for r in self.rules:
            self._check(r)
            r.reads, r.writes = self._dependencies(r)
        self._check_construct_outputs()
        if self.for_each is not None:
            self._check_for_each()
        self.set_strategy, self.set_max_iterations = SRUL.Once, None
        self.cascades = []          # (writer, reader) edges a ToFixpoint set accepts (RB-5.8)
        if self.rule_set is None:
            self.rules = self.derived_order()
        else:
            self._check_set()
        self._order_steps(members)
        if target == "srl":             # the last construction stage (RB-1.10, TGT-1.11)
            from . import srl
            srl.check(self)

    def _order_steps(self, members):
        """self.steps: what runs, in order -- the rules, and the archiving rules among them."""
        if members is None:
            for a in self.archives:
                writers = [r.label for r in self.rules if self._may_write(r, a.source)]
                if writers:
                    raise RuleError(f"{a.label}: archives <{a.source}>, which {', '.join(writers)} write(s); "
                                    "whether the copy is taken before or after them must be declared, in a "
                                    "srul:RuleSet")
            self.steps = [*self.archives, *self.rules]      # nothing writes what they copy
        else:
            by_iri = {s.iri: s for s in (*self.rules, *self.archives)}
            self.steps = [by_iri[i] for i in members]
        templates = [a.template for a in self.archives]
        for t in sorted({t for t in templates if templates.count(t) > 1}):
            raise RuleError(f"two archiving rules share the template {t}, so in one run they would "
                            "write the same graph")

    def _may_write(self, r: Rule, g) -> bool:
        scopes = [p.scope for p in r.construct_patterns]
        if r.rewrite:
            scopes += [s for s, _ in self.rewrite_templates(r)[0]]
        return any(s == g or (s is not None and self.is_var(s)) for s in scopes)

    def _load_archive(self, iri) -> Archive:
        label = self._label(iri)
        source = self._one(iri, SRUL.archivesGraph, label)
        template = self._one(iri, SRUL.archiveIriTemplate, label)
        if not isinstance(source, URIRef) or source in self.var_text:
            raise RuleError(f"{label}: srul:archivesGraph must name a constant graph by its IRI")
        if template is None:
            raise RuleError(f"{label}: an archiving rule needs a srul:archiveIriTemplate")
        template = str(template)
        parts = re.split(r"\{([^{}]*)\}", template)
        if parts[1::2] != ["timestamp"]:
            raise RuleError(f"{label}: srul:archiveIriTemplate {template} must have exactly one slot, "
                            "{timestamp}")
        self.check_template(template, parts)
        return Archive(iri, label, source, template)
    @property
    def ordered(self) -> list:
        """The rules in the order they run."""
        return self.rules

    @property
    def uses_graphs(self) -> bool:
        parts = [p for r in self.rules for p in (*r.match, *r.negatives, *r.construct_patterns)]
        return any(p.scope is not None for p in parts) or bool(self.archives) or (
            self.for_each is not None and self.for_each.scope is not None)

    # -- single values ----------------------------------------------------------------

    def _q(self, p) -> str:
        for prefix, ns in (("srul", SRUL), ("spat", SPAT), ("gist", GIST)):
            if str(p).startswith(str(ns)):
                return f"{prefix}:{str(p)[len(str(ns)):]}"
        return p.n3()

    def _one(self, s, p, label=None):
        """The value of a property that takes one, or None. Two values are refused: picking
        one would be arbitrary."""
        vals = sorted(self.meta.objects(s, p))
        if len(vals) > 1:
            raise RuleError(f"{label or s}: {len(vals)} values for {self._q(p)}, which takes one")
        return vals[0] if vals else None

    def _integer(self, v, label, what, least=None) -> int:
        """An xsd:integer literal (not 2.5, not true), at least `least`."""
        py = v.toPython() if isinstance(v, Literal) else None
        if not isinstance(py, int) or isinstance(py, bool) or v.datatype not in (XSD.integer, None):
            raise RuleError(f"{label}: {what} must be an xsd:integer, not {v.n3()}")
        if least is not None and py < least:
            raise RuleError(f"{label}: {what} must be at least {least}, not {py}")
        return py

    def _strategy(self, s, label):
        """srul:strategy and srul:maxIterations of a rule or a set."""
        strategy = self._one(s, SRUL.strategy, label) or SRUL.Once
        limit = self._one(s, SRUL.maxIterations, label)
        if strategy not in (SRUL.Once, SRUL.ToFixpoint):
            raise RuleError(f"{label}: unknown srul:strategy {strategy}")
        if strategy == SRUL.ToFixpoint and limit is None:
            raise RuleError(f"{label}: srul:ToFixpoint needs a srul:maxIterations")
        if strategy == SRUL.Once and limit is not None:
            raise RuleError(f"{label}: srul:maxIterations is only read under srul:ToFixpoint")
        return strategy, None if limit is None else self._integer(limit, label, "srul:maxIterations", 1)

    # -- terms --------------------------------------------------------------------------

    def _check_terms(self):
        """Refuse a vocabulary property the compiler does not implement, on any node a rule is
        built from, and rule parts on a subject that is not a srul:Rule."""
        m = self.meta
        rules = set(m.subjects(RDF.type, SRUL.Rule))
        archives = set(m.subjects(RDF.type, SRUL.ArchivingRule))
        for cls, typed, props in (("srul:Rule", rules, RULE_ONLY), ("srul:ArchivingRule", archives, TERMS["archiving rule"])):
            for p in sorted(props):
                for s in sorted(set(m.subjects(p, None)) - typed):
                    raise RuleError(f"{s} has {self._q(p)} but is not typed {cls}, so it would never run")
        kinds = {}

        def add(kind, nodes):
            for n in nodes:
                kinds.setdefault(n, set()).add(kind)
        add("rule", rules)
        add("rule set", m.subjects(RDF.type, SRUL.RuleSet))
        add("membership", m.subjects(GIST.isMemberOf, None))
        add("pattern", [o for r in rules for p in (SRUL.hasMatchPattern, SRUL.hasConstructPattern,
                                                   SRUL.hasNegativeCondition) for o in m.objects(r, p)])
        add("pattern", m.objects(None, SRUL.forEach))
        add("variable", self.var_text)
        add("binding", m.objects(None, SRUL.hasBinding))
        add("filter condition", m.objects(None, SRUL.hasFilterCondition))
        add("aggregation", m.objects(None, SRUL.hasAggregation))
        add("template slot", m.objects(None, SPAT.hasSlot))
        add("minting function", m.objects(None, SPAT.isMintedBy))
        add("archiving rule", m.subjects(RDF.type, SRUL.ArchivingRule))
        trees = [*m.objects(None, SRUL.bindExpression), *m.objects(None, SRUL.filterExpression)]
        while trees:
            node = trees.pop()
            if isinstance(node, BNode) and m.value(node, SRUL.function) is not None:
                add("expression", [node])
                args = m.value(node, SRUL.args)
                trees += list(Collection(m, args)) if args is not None else []
        vocab = (str(SRUL), str(SPAT), str(GIST))
        for node, ks in sorted(kinds.items(), key=lambda x: str(x[0])):
            allowed = set().union(ANNOTATIONS, *(TERMS[k] for k in ks))
            for p in sorted(set(m.predicates(node, None))):
                if not str(p).startswith(vocab) or p in allowed:
                    continue
                where = f"{node} (a {' and '.join(sorted(ks))})"
                if p in REFUSED:
                    raise RuleError(f"{where}: {self._q(p)} {REFUSED[p]}")
                raise RuleError(f"{where}: {self._q(p)} is not a property the compiler implements "
                                f"on a {' or '.join(sorted(ks))}; it would be ignored")

    # -- pattern identifiers (VOC-1.22) ------------------------------------------------

    def _load_pattern_ids(self):
        """RB-1.22: every pattern of the rule base, and the gist:idText of those that have one."""
        m = self.meta
        rules = set(m.subjects(RDF.type, SRUL.Rule))
        self.patterns = {o for r in rules for p in (SRUL.hasMatchPattern, SRUL.hasConstructPattern,
                                                   SRUL.hasNegativeCondition) for o in m.objects(r, p)}
        self.patterns |= set(m.objects(None, SRUL.forEach)) | set(m.subjects(RDF.type, SPAT.SparqlPattern))
        self.pattern_ids = {}
        for p in sorted(self.patterns, key=str):
            ids = sorted(m.objects(p, GIST.idText), key=str)
            if len(ids) > 1:
                raise RuleError(f"pattern {p} has {len(ids)} gist:idText values; a pattern has at most one identifier")
            if ids:
                v = ids[0]
                if not isinstance(v, Literal) or v.language or v.datatype not in (None, XSD.string):
                    raise RuleError(f"pattern {p}: gist:idText is {v.n3()}; a pattern's identifier is a plain string")
                self.pattern_ids[p] = Literal(str(v))

    def _id_triple(self, t) -> bool:
        """Does the triple read a pattern's identifier: <pattern> gist:idText ...?"""
        return t[1] == GIST.idText and t[0] in self.patterns

    def _resolve_pattern_ids(self, label, match: list, negatives: list) -> tuple:
        """RB-3.24: answer the identifier triples of L from the rule base. Returns L without
        them, {variable text: identifier} and {variable text: the pattern it names}."""
        for n in negatives:
            for t in n.triples:
                if self._id_triple(t):
                    raise RuleError(f"{label}: negative condition {n.iri} reads the gist:idText of {t[0]}; "
                                    "a pattern's identifier is read only in a match pattern")
        ids, source, kept = {}, {}, []
        for part in match:
            rest = []
            for t in part.triples:
                if not self._id_triple(t):
                    rest.append(t)
                    continue
                s, o = t[0], t[2]
                if s not in self.pattern_ids:
                    raise RuleError(f"{label}: pattern {part.iri} reads the gist:idText of {s}, which declares none")
                pid = self.pattern_ids[s]
                if not isinstance(o, Literal):
                    raise RuleError(f"{label}: pattern {part.iri} reads the gist:idText of {s} into {self.term(o)}; "
                                    'an identifier is a string: write "?x"^^spat:var or the string itself')
                if o.datatype != SPAT.var:
                    if o.language or o.datatype not in (None, XSD.string) or str(o) != str(pid):
                        raise RuleError(f"{label}: pattern {part.iri} requires the gist:idText of {s} to be "
                                        f"{o.n3()}, but it is {pid.n3()}, so the rule could never match")
                    continue
                x = str(o)
                if x not in self.literal_vars:
                    raise RuleError(f"{label}: {o} has no spat:LiteralVariable declaration")
                if x in self.datatypes and not self.has_datatype(x, pid):
                    raise RuleError(f"{label}: {x} would take the gist:idText of {s}, {pid.n3()}, which its "
                                    "spat:requiresDatatype refuses")
                if x in self.enum_text and not any(isinstance(e, Literal) and not e.language and
                                                   e.datatype in (None, XSD.string) and str(e) == str(pid)
                                                   for e in self.enum_text[x]):
                    raise RuleError(f"{label}: {x} would take the gist:idText of {s}, {pid.n3()}, which its "
                                    "spat:oneOf does not list")
                if x in ids and ids[x] != pid:
                    raise RuleError(f"{label}: {x} takes the gist:idText of {source[x]} ({ids[x].n3()}) and of "
                                    f"{s} ({pid.n3()}), so the rule could never match")
                ids[x], source[x] = pid, s
            if len(rest) == len(part.triples):
                kept.append(part)
            elif rest:
                kept.append(Part(part.iri, part.scope, rest))
        if not kept:
            raise RuleError(f"{label}: its match patterns read only pattern identifiers; L must also read the data")
        return kept, ids, source

    # -- variables and minting --------------------------------------------------------

    def _load_variables(self):
        self.var_text = {s: str(o) for s, o in self.meta.subject_objects(SPAT.variableText)}
        self.text_var = {}
        for iri, text in sorted(self.var_text.items()):
            if text in self.text_var:
                raise RuleError(f"two variables share the text {text}: {self.text_var[text]} and {iri}")
            self.text_var[text] = iri
        reserved = sorted(t for t in self.text_var if t.startswith("?__"))
        if reserved:
            raise RuleError(f"{reserved}: variable names starting ?__ are the compiler's")
        # Inside a pattern a literal-position variable is "?x"^^spat:var; this is the only
        # place the two are joined, so the join must be unambiguous.
        self.literal_vars = {}
        for v in self.meta.subjects(RDF.type, SPAT.LiteralVariable):
            if v not in self.var_text:
                raise RuleError(f"{v} is a spat:LiteralVariable with no spat:variableText")
            self.literal_vars[self.var_text[v]] = v
        # An IRI in the variables' namespace that is not a declared variable is a misspelling:
        # left alone it would match as a constant, and the rule would quietly find nothing.
        var_ns = {re.sub(r"[^/#]*$", "", str(v)) for v in self.var_text}
        stray = sorted({str(t) for q in self.ds.quads() for t in (*rdfio.atoms(q[:3]), q[3]) if isinstance(t, URIRef)
                        and t not in self.var_text and re.sub(r"[^/#]*$", "", str(t)) in var_ns})
        if stray:
            raise RuleError(f"{', '.join(stray)}: in the variables' namespace but not a declared "
                            "variable (misspelt, or missing its spat:variableText)")
        self._load_datatypes()
        self._load_enums()

    def _load_datatypes(self):
        """spat:requiresDatatype: each literal variable's text -> the datatype it requires."""
        self.datatypes = {}
        for v in sorted(set(self.meta.subjects(SPAT.requiresDatatype, None))):
            name = self.var_text.get(v, str(v))
            if (v, RDF.type, SPAT.LiteralVariable) not in self.meta:
                raise RuleError(f"{name}: only a spat:LiteralVariable carries spat:requiresDatatype; a "
                                "resource variable stands for a node, which has no datatype")
            dt = self._one(v, SPAT.requiresDatatype, name)
            if not isinstance(dt, URIRef):
                raise RuleError(f"{name}: spat:requiresDatatype must name a datatype IRI, not {dt.n3()}")
            if dt in STORE_NORMALIZED:
                raise RuleError(f"{name} requires {self._q_any(dt)}, which some stores report as its base type "
                                "(pyoxigraph says xsd:integer for an xsd:int), so it would match on one store "
                                "and not another; require the base type")
            self.datatypes[name] = dt

    def _q_any(self, t) -> str:
        s = str(t)
        for prefix, ns in (("xsd", XSD), ("rdf", RDF), ("rdfs", RDFS)):
            if s.startswith(str(ns)):
                return f"{prefix}:{s[len(str(ns)):]}"
        return t.n3()

    def datatype_test(self, name: str, as_name: str | None = None) -> str:
        """The SPARQL test that a variable's value has its required datatype; as_name: the name
        the variable is written as there (a renamed local of a negative condition, SRL-1.8)."""
        dt = self.datatypes[name]
        shown = as_name or name
        if dt == RDFS.Literal:
            return f"isLITERAL({shown})"
        types = ", ".join(sorted(self.term(t) for t in accepted_datatypes(dt)))
        return f"DATATYPE({shown}) IN ({types})"

    def has_datatype(self, name: str, value) -> bool:
        """Python's reading of datatype_test, for values the runner sees."""
        if not isinstance(value, Literal):
            return False
        dt = self.datatypes[name]
        if dt == RDFS.Literal:
            return True
        actual = value.datatype or (RDF.langString if value.language else XSD.string)
        return actual in accepted_datatypes(dt)

    def _load_enums(self):
        """spat:oneOf: each enumerated variable's text -> its members."""
        self.enum_text = {}
        for v in sorted(set(self.meta.subjects(SPAT.oneOf, None))):
            if v not in self.var_text:
                raise RuleError(f"{v} has spat:oneOf but is not a declared variable")
            name = self.var_text[v]
            head = self._one(v, SPAT.oneOf, name)
            if head != RDF.nil and not (isinstance(head, BNode) and self.meta.value(head, RDF.first) is not None):
                raise RuleError(f"{name}: spat:oneOf must be an rdf:List, not {head.n3()}")
            members = list(Collection(self.meta, head))
            if not members:
                raise RuleError(f"{name}: spat:oneOf is the empty list, so a rule that uses it could never fire")
            for x in members:
                if isinstance(x, (BNode, rdfio.TripleTerm)) or x in self.var_text or (
                        isinstance(x, Literal) and x.datatype == SPAT.var):
                    raise RuleError(f"{name}: spat:oneOf member {x.n3()} is not a constant IRI or literal")
                if name in self.datatypes and not self.has_datatype(name, x):
                    raise RuleError(f"{name}: spat:oneOf member {x.n3()} is not a "
                                    f"{self._q_any(self.datatypes[name])}, which {name} requires, so it could never match")
            if (v, SPAT.iriTemplate, None) in self.meta or (v, SPAT.isMintedBy, None) in self.meta:
                raise RuleError(f"{name} carries both spat:oneOf and a template: one says its value is "
                                "enumerated, the other that it is minted")
            self.enum_text[name] = members

    def _templates(self) -> dict:
        """Minted variable -> its RFC 6570 template, from either spelling: spat:iriTemplate on
        the variable, or spat:isMintedBy naming a spat:MintingFunction (namespace +
        localTemplate). The slots are checked here, once."""
        m, out = self.meta, {}
        for v in sorted(set(m.subjects(SPAT.isMintedBy, None)) | set(m.subjects(SPAT.iriTemplate, None))):
            fns, own = list(m.objects(v, SPAT.isMintedBy)), list(m.objects(v, SPAT.iriTemplate))
            if len(fns) + len(own) != 1:
                raise RuleError(f"{v} must carry exactly one spat:isMintedBy or spat:iriTemplate")
            if fns:
                ns = self._one(fns[0], SPAT.namespace, f"minting function {fns[0]}")
                local = self._one(fns[0], SPAT.localTemplate, f"minting function {fns[0]}")
                if ns is None or local is None:
                    raise RuleError(f"minting function {fns[0]} needs one spat:namespace and one "
                                    "spat:localTemplate")
                template = str(ns) + str(local)
            else:
                template = str(own[0])
            slots = self._slots(v)
            parts = re.split(r"\{([^{}]*)\}", template)
            names = parts[1::2]
            for n in names:
                if not SLOT_NAME.fullmatch(n):
                    raise RuleError(f"{{{n}}} in {template} is not a Level 1 expression")
            if any("{" in p or "}" in p for p in parts[::2]):
                raise RuleError(f"unbalanced braces in {template}")
            if set(names) != set(slots):
                raise RuleError(f"template {template} has slots {sorted(set(names))}, "
                                f"but {self.var_text.get(v, v)} binds {sorted(slots)}")
            self.check_template(template, parts)
            for name, val in slots.items():
                if self._one(val, SPAT.requiresDatatype, str(val)) == RDF.langString:
                    raise RuleError(f"slot {name} of {self.var_text.get(v, v)} reads {self.var_text[val]}, an "
                                    "rdf:langString: STR() drops the language tag, so \"chat\"@en and \"chat\"@fr "
                                    "would mint one IRI")
            out[v] = (template, {name: self.var_text[val] for name, val in slots.items()})
        return out

    @staticmethod
    def check_template(template: str, parts: list | None = None):
        """A template must expand to an absolute IRI, and to a different one for different
        values: the text between two slots needs a character ENCODE_FOR_URI always escapes, or
        "x_y" + "z" and "x" + "y_z" would mint the same IRI."""
        parts = re.split(r"\{([^{}]*)\}", template) if parts is None else parts
        if not ABSOLUTE.fullmatch("x".join(parts[::2])):
            raise RuleError(f"template {template} does not expand to an absolute IRI: it needs a scheme "
                            "(e.g. http:) and no spaces, quotes, angle brackets or braces")
        for between in parts[2:-1:2]:
            if ENCODED.fullmatch(between):
                raise RuleError(f"template {template} separates two slots with {between!r}, which can "
                                "also occur inside an encoded value; separate them with a character "
                                "ENCODE_FOR_URI escapes, such as '/' or ':'")

    def _slots(self, var) -> dict:
        slots = {}
        for s in self.meta.objects(var, SPAT.hasSlot):
            name = self._one(s, SPAT.slotName, f"a spat:TemplateSlot of {var}")
            value = self._one(s, SPAT.hasSlotValue, f"a spat:TemplateSlot of {var}")
            if name is None or value is None:
                raise RuleError(f"a spat:TemplateSlot of {var} needs a spat:slotName and a spat:hasSlotValue")
            if value not in self.var_text:
                raise RuleError(f"slot {name} of {self.var_text.get(var, var)} names {value}, "
                                "which is not a declared variable")
            if str(name) in slots:
                raise RuleError(f"{var} binds slot {name} twice")
            slots[str(name)] = value
        return slots

    # -- terms ------------------------------------------------------------------------

    @property
    def uses_triple_terms(self) -> bool:
        """Does some pattern of the rule base, the srul:forEach pattern included, hold a triple term
        (TGT-1.6)?"""
        parts = [p for r in self.rules for p in (*r.match, *r.negatives, *r.construct_patterns)]
        if self.for_each is not None:
            parts.append(self.for_each)
        return any(rdfio.has_triple_term(tr) for p in parts for tr in p.triples)

    def is_var(self, t) -> bool:
        return t in self.var_text or (isinstance(t, Literal) and t.datatype == SPAT.var)

    def term(self, t) -> str:
        if isinstance(t, rdfio.TripleTerm):      # TT-1.7
            s, p, o = t
            return f"<<( {self.term(s)} {'a' if p == RDF.type else self.term(p)} {self.term(o)} )>>"
        if t in self.var_text:
            return self.var_text[t]
        if isinstance(t, Literal) and t.datatype == SPAT.var:
            return str(t)
        if isinstance(t, URIRef):
            for prefix, ns in self.prefixes.items():
                if t.startswith(ns) and LOCAL_NAME.fullmatch(t[len(ns):]):
                    return f"{prefix}:{t[len(ns):]}"
        return t.n3()

    def part_vars(self, part: Part) -> set:
        out = {self.term(t) for tr in part.triples for t in rdfio.atoms(tr) if self.is_var(t)}  # TT-1.4
        if part.scope is not None and self.is_var(part.scope):
            out.add(self.term(part.scope))
        return out

    def binding_reads(self, b: Binding) -> set:
        return self.exprs.vars(b.tree) if b.tree is not None else text_vars(b.text)

    def filter_reads(self, f: Filter) -> set:
        return self.exprs.vars(f.tree) if f.tree is not None else text_vars(f.text)

    def binding_sparql(self, b: Binding) -> str:
        return self.exprs.sparql(b.tree) if b.tree is not None else f"({b.text})"

    def filter_sparql(self, f: Filter) -> str:
        test = self.exprs.sparql(f.tree) if f.tree is not None else f"({f.text})"
        return test if test.startswith("(") else f"({test})"

    def rule_vars(self, r: Rule) -> set:
        """Every variable the rule mentions."""
        used = set()
        for part in (*r.match, *r.negatives, *r.construct_patterns):
            used |= self.part_vars(part)
        for b in r.bindings:
            used |= self.binding_reads(b) | {self.term(b.var)}
        for f in r.filters:
            used |= self.filter_reads(f)
        return used | set(r.pattern_ids)

    # -- loading ----------------------------------------------------------------------

    def _label(self, iri) -> str:
        return str(self.meta.value(iri, SKOS.prefLabel) or iri)

    def _part(self, p) -> Part:
        triples = sorted(self.ds.graph(p), key=lambda t: (str(t[0]), t[1] != RDF.type, str(t[1]), str(t[2])))
        if not triples:
            raise RuleError(f"pattern {p} is empty (is its named graph spelled the same as its IRI?)")
        scope = self._one(p, SRUL.inGraph, f"pattern {p}")
        if isinstance(scope, Literal) and scope.datatype != SPAT.var:
            raise RuleError(f"pattern {p}: srul:inGraph is the literal {scope.n3()}; name the graph by its IRI")
        if scope is not None and (scope, RDF.type, SPAT.TabularDataSource) in self.meta:
            raise RuleError(f"pattern {p}: reading a spat:TabularDataSource needs SERVICE, which this "
                            "compiler does not implement")
        return Part(p, scope, triples)

    def _members(self) -> list:
        m, rs = self.meta, self.rule_set
        rows = []
        for mem in m.subjects(GIST.isMemberOf, rs):
            rules, seqs = list(m.objects(mem, GIST.providesOrderFor)), list(m.objects(mem, GIST.sequence))
            if len(rules) != 1 or len(seqs) != 1:
                raise RuleError(f"membership {mem} needs exactly one gist:providesOrderFor and one gist:sequence")
            if (rules[0], RDF.type, SRUL.Rule) not in m and (rules[0], RDF.type, SRUL.ArchivingRule) not in m:
                raise RuleError(f"{mem} orders {rules[0]}, which is not a srul:Rule or a srul:ArchivingRule")
            rows.append((self._integer(seqs[0], self.label, f"gist:sequence of {mem}"), rules[0], mem))
        if not rows:
            raise RuleError(f"{self.label}: a srul:RuleSet with no members runs nothing")
        rows.sort(key=lambda x: x[0])
        seqs, rules = [s for s, _, _ in rows], [r for _, r, _ in rows]
        if len(set(seqs)) != len(seqs):
            raise RuleError(f"{self.label}: two members share a gist:sequence")
        if len(set(rules)) != len(rules):
            raise RuleError(f"{self.label}: a rule is a member twice")
        stray = sorted(str(r) for c in (SRUL.Rule, SRUL.ArchivingRule) for r in set(m.subjects(RDF.type, c)) - set(rules))
        if stray:
            raise RuleError(f"{', '.join(stray)}: a srul:Rule or srul:ArchivingRule that is not a member of "
                            f"{self.label}, so it would never run; give it a gist:OrderedMember")
        first = set(m.subjects(GIST.isFirstMemberOf, rs))
        if first and rows and first != {rows[0][2]}:
            raise RuleError(f"{self.label}: gist:isFirstMemberOf contradicts gist:sequence")
        self.positions = {r: s for s, r, _ in rows}
        return rules

    def _load(self, iri) -> Rule:
        m, label = self.meta, self._label(iri)
        modes = list(m.objects(iri, SRUL.rewriteMode))
        known = (SRUL._RewriteMode_assert, SRUL._RewriteMode_rewrite, SRUL._RewriteMode_construct)
        if len(modes) != 1 or modes[0] not in known:
            raise RuleError(f"{label}: needs exactly one srul:rewriteMode, one of srul:_RewriteMode_assert, "
                            f"_RewriteMode_rewrite and _RewriteMode_construct (found {modes or 'none'})")
        constructs = sorted(m.objects(iri, SRUL.hasConstructPattern))
        if not constructs:
            raise RuleError(f"{label}: needs at least one srul:hasConstructPattern")
        match = [self._part(p) for p in sorted(m.objects(iri, SRUL.hasMatchPattern))]
        if not match:
            raise RuleError(f"{label}: needs at least one srul:hasMatchPattern")
        aggs = []
        for a in sorted(m.objects(iri, SRUL.hasAggregation)):
            parts = [list(m.objects(a, p)) for p in (SRUL.aggregateFunction, SRUL.aggregatesVariable,
                                                      SRUL.bindsVariable)]
            if any(len(x) != 1 for x in parts):
                raise RuleError(f"{label}: a srul:Aggregation needs exactly one aggregateFunction, "
                                "one aggregatesVariable and one bindsVariable")
            if parts[0][0] not in AGGREGATES:
                raise RuleError(f"{label}: unknown srul:aggregateFunction {parts[0][0]}")
            aggs.append(tuple(x[0] for x in parts))
        binds = []
        for b in sorted(m.objects(iri, SRUL.hasBinding)):
            var, trees, texts = (list(m.objects(b, SRUL.bindsVariable)), list(m.objects(b, SRUL.bindExpression)),
                                 list(m.objects(b, SRUL.bindText)))
            if len(var) != 1 or len(trees) + len(texts) != 1:
                raise RuleError(f"{label}: binding {b} needs one srul:bindsVariable and exactly one "
                                "of srul:bindExpression or srul:bindText")
            binds.append(Binding(b, var[0], trees[0] if trees else None, str(texts[0]) if texts else None))
        filters = []
        for f in sorted(m.objects(iri, SRUL.hasFilterCondition)):
            trees, texts = list(m.objects(f, SRUL.filterExpression)), list(m.objects(f, SRUL.filterText))
            if len(trees) + len(texts) != 1:
                raise RuleError(f"{label}: filter condition {f} needs exactly one of "
                                "srul:filterExpression or srul:filterText")
            filters.append(Filter(f, trees[0] if trees else None, str(texts[0]) if texts else None))
        strategy, limit = self._strategy(iri, label)
        if aggs and strategy != SRUL.Once:
            raise RuleError(f"{label}: a rule that aggregates must be applied srul:Once")
        negatives = [self._part(p) for p in sorted(m.objects(iri, SRUL.hasNegativeCondition))]
        match, ids, id_sources = self._resolve_pattern_ids(label, match, negatives)
        return Rule(iri, label, match, negatives,
                    [self._part(p) for p in constructs], binds, filters, aggs, modes[0], strategy, limit,
                    pattern_ids=ids, pattern_id_sources=id_sources)

    def _load_for_each(self):
        rs, m = self.rule_set, self.meta
        items, order = list(m.objects(rs, SRUL.forEach)), list(m.objects(rs, SRUL.orderBy))
        if not items and not order:
            return
        if len(items) != 1 or len(order) != 1:
            raise RuleError(f"{self.label}: a srul:forEach set needs exactly one srul:forEach and one srul:orderBy")
        self.for_each = self._part(items[0])
        self._refuse_triple_terms(self.for_each, self.label)
        for t in self.for_each.triples:
            if self._id_triple(t):
                raise RuleError(f"{self.label}: the srul:forEach pattern reads the gist:idText of {t[0]}; "
                                "a pattern's identifier is read only in a match pattern")
        names = self.part_vars(self.for_each)
        keys = list(Collection(m, order[0]))
        if not keys:
            raise RuleError(f"{self.label}: srul:orderBy is empty")
        for k in keys:
            if k not in self.var_text or self.var_text[k] not in names:
                raise RuleError(f"{self.label}: srul:orderBy names {k}, which the srul:forEach pattern does not bind")
        self.order_by = [self.var_text[k] for k in keys]
        self.item_vars = sorted(names)

    # -- checks -------------------------------------------------------------------------

    def _refuse_triple_terms(self, part, label):
        """RB-6.124: SPARQL 1.1 has no triple terms (TT-1.2)."""
        if self.target == "sparql11" and any(rdfio.has_triple_term(tr) for tr in part.triples):
            raise RuleError(f"{label}: pattern {part.iri} holds a triple term, which SPARQL 1.1 cannot "
                            "express; use target sparql12 or srl")

    def _check(self, r: Rule):
        parts = (*r.match, *r.negatives, *r.construct_patterns)
        for part in parts:
            for tr in part.triples:
                for t in rdfio.atoms(tr):              # TT-1.4: inside triple terms too
                    if isinstance(t, BNode):
                        raise RuleError(f"{r.label}: pattern {part.iri} contains a blank node; declare a variable")
                    if isinstance(t, Literal) and t.datatype == SPAT.var and str(t) not in self.literal_vars:
                        raise RuleError(f"{r.label}: {t} has no spat:LiteralVariable declaration")
                    if t in self.var_text and SPAT.LiteralVariable in self.meta.objects(t, RDF.type):
                        raise RuleError(f"{r.label}: {t} is a declaration; inside a pattern write "
                                        f"{self.var_text[t]}^^spat:var")
            if part.scope is None and self.require_in_graph:
                raise RuleError(f"{r.label}: pattern {part.iri} has no srul:inGraph; every pattern here "
                                "is read from or written to a named graph")
            if isinstance(part.scope, BNode):
                raise RuleError(f"{r.label}: pattern {part.iri} is in a blank-node graph")
        for part in parts:          # after RB-6.65: a reifier left out is refused as a blank node first
            self._refuse_triple_terms(part, r.label)
        matched = set(self.item_vars) | set(r.pattern_ids)
        for part in r.match:
            matched |= self.part_vars(part)
        # A variable with a template that L reads is matched here, not minted: the rule reads
        # what another rule minted. L must also bind its slots, so that each row can be checked
        # against the template (emit: the IRI must be the one the template mints from them).
        read_minted = set()
        for part in r.match:
            read_minted |= {x for tr in part.triples for x in rdfio.atoms(tr) if x in self.templates}
            if part.scope in self.templates:
                read_minted.add(part.scope)
        for v in sorted(read_minted, key=str):
            for name, value in sorted(self.templates[v][1].items()):
                if value not in matched:
                    raise RuleError(f"{r.label}: the match reads {self.var_text[v]}, which is minted from a "
                                    f"template, so each match is checked against it; but slot {name} reads "
                                    f"{value}, which the match does not bind\n" + self._unbound_slot(r, v, matched))
            r.verified.append(v)
        self._roles(r, matched)
        matched |= r.enum_generators
        produced = []
        for f, o, a in r.aggregations:
            for t in (o, a):
                if t not in self.var_text:
                    raise RuleError(f"{r.label}: aggregation names {t}, which is not a declared variable")
            if self.var_text[o] not in matched:
                raise RuleError(f"{r.label}: aggregation folds {self.var_text[o]}, which the match "
                                "pattern does not bind")
            produced.append(self.var_text[a])
        for b in r.bindings:
            if b.var not in self.var_text:
                raise RuleError(f"{r.label}: binding {b.iri} binds {b.var}, which is not a declared variable")
            if (b.var, RDF.type, SPAT.LiteralVariable) not in self.meta:
                raise RuleError(f"{r.label}: binding {b.iri} binds {self.var_text[b.var]}, which is not a "
                                "spat:LiteralVariable; a binding computes a value, and a computed IRI is "
                                "what spat:iriTemplate is for")
            if b.tree is not None:
                self.exprs.check(r.label, b.tree)
            else:
                check_text(r.label, "bindText", b.text)
            produced.append(self.var_text[b.var])
        r.typed_outputs = {v: self.datatypes[v] for v in produced if v in self.datatypes}
        for v in sorted(set(produced) & set(self.enum_text)):
            raise RuleError(f"{r.label}: {v} has a spat:oneOf, so its values are enumerated, and is "
                            "also computed by a binding or an aggregation")
        minted_vars = {self.var_text[v] for v in self._mint_candidates(r, matched)}
        # A computed variable is fresh: SPARQL cannot BIND one already in scope.
        for v in sorted(set(produced)):
            if produced.count(v) > 1 or v in matched or v in minted_vars:
                raise RuleError(f"{r.label}: {v} is computed by more than one binding or aggregation, "
                                "or is also matched or minted")
        if r.aggregations and r.rewrite:
            raise RuleError(f"{r.label}: a rule that aggregates cannot be a srul:_RewriteMode_rewrite")
        # After a fold the folded variables have no single value. Everything else a binding
        # reads is the match's, an aggregation's or another binding's, which fixes the order
        # the bindings run in.
        folded = {self.var_text[o] for _, o, _ in r.aggregations}
        visible = (matched - folded) | {self.var_text[a] for _, _, a in r.aggregations}
        r.bindings = self._order_bindings(r, visible)
        visible |= {self.var_text[b.var] for b in r.bindings}
        # Minted variables: in R or a negative condition, bound by nothing else. A negative
        # condition may name one ("only if it is not there yet"): it is tried after the mint.
        for v in self._mint_candidates(r, visible):
            for name, value in self.templates[v][1].items():
                if value not in visible:
                    raise RuleError(f"{r.label}: slot {name} of {self.var_text[v]} reads {value}, "
                                    "which nothing before the mint binds")
            r.minted.append(v)
        visible |= {self.var_text[v] for v in r.minted}
        for f in r.filters:
            if f.tree is not None:
                self.exprs.check(r.label, f.tree)
            else:
                check_text(r.label, "filterText", f.text)
            reads = self.filter_reads(f)
            if not reads <= visible:
                raise RuleError(f"{r.label}: filter {f.iri} reads {', '.join(sorted(reads - visible))}, "
                                "which nothing binds")
        for t in sorted(set().union(*(self.part_vars(p) for p in r.construct_patterns))):
            if t not in visible:
                raise RuleError(f"{r.label}: the construct pattern reads {t}, which nothing binds"
                                + (" after the aggregation folds it" if t in folded else ""))
        for n in r.negatives:
            if self.is_var(n.scope) and self.term(n.scope) not in visible:
                raise RuleError(f"{r.label}: negative condition {n.iri} is scoped to the unbound graph "
                                f"variable {self.term(n.scope)}")

    def _roles(self, r: Rule, matched: set):
        """Sort the rule's spat:oneOf variables into constraints, generators and those used only
        inside negative conditions; refuse literal members where only an IRI can stand."""
        if not self.enum_text:
            return
        nac = set().union(*(self.part_vars(n) for n in r.negatives)) if r.negatives else set()
        other = set().union(*(self.part_vars(p) for p in r.construct_patterns))
        for b in r.bindings:
            other |= self.binding_reads(b)
        for f in r.filters:
            other |= self.filter_reads(f)
        for v in self._mint_candidates(r, set()):
            other |= set(self.templates[v][1].values())
        enum = set(self.enum_text)
        r.enum_constraints = enum & matched
        r.enum_generators = (enum & other) - matched
        r.enum_nac_only = (enum & nac) - matched - r.enum_generators
        for part in (*r.match, *r.negatives, *r.construct_patterns):
            iri_only = {self.term(p) for tr in part.triples for _, p, _ in rdfio.inner_triples(tr)
                        if self.is_var(p)}
            if part.scope is not None and self.is_var(part.scope):
                iri_only.add(self.term(part.scope))
            for name in sorted(iri_only & enum):
                lits = [m.n3() for m in self.enum_text[name] if isinstance(m, Literal)]
                if lits:
                    raise RuleError(f"{r.label}: {name} stands for a property or a graph, so it can only "
                                    f"be an IRI, but its spat:oneOf lists {', '.join(lits)}")

    # -- diagnostics (RB-2.26) ---------------------------------------------------------

    def display(self, t) -> str:
        """A term as a person reads it: a variable's text, an IRI under the longest namespace the
        rule files declare (their own text, not rdflib's bindings, which add prefixes and rename
        colliding ones) that leaves a plain local part, else <iri>; a literal in N3."""
        if self.is_var(t):
            return self.term(t)
        if isinstance(t, URIRef):
            names = sorted((-len(ns), p, ns) for p, ns in self.declared_namespaces
                           if ns and t.startswith(ns) and DISPLAY_LOCAL.fullmatch(t[len(ns):]))
            return f"{names[0][1]}:{t[len(names[0][2]):]}" if names else f"<{t}>"
        return t.n3() if hasattr(t, "n3") else str(t)

    def _sources(self, r: Rule, text: str, visible: bool = False) -> list:
        """What binds the variable text in rule r: as matched (RB-2.20) or, with visible, as
        RB-2.21's visible (bindings, aggregations and spat:oneOf generators too)."""
        out = [self.display(p.iri) for p in r.match if text in self.part_vars(p)]
        if text in r.pattern_ids:
            out.append(f"the gist:idText of {self.display(r.pattern_id_sources[text])} ({r.pattern_ids[text].n3()})")
        if text in self.item_vars:
            out.append("the srul:forEach item")
        if visible:
            out += ["a binding" if isinstance(b.iri, BNode) else f"binding {self.display(b.iri)}"
                    for b in r.bindings if self.var_text.get(b.var) == text]
            if any(self.var_text.get(a) == text for _, _, a in r.aggregations):
                out.append("an aggregation")
            matched = set(self.item_vars) | set(r.pattern_ids) | {x for p in r.match for x in self.part_vars(p)}
            if text in self.enum_text and text not in matched:      # a generator, as _roles says (RB-2.13)
                out.append("its spat:oneOf")
        return out

    def _holds(self, part: Part, v) -> bool:
        return part.scope == v or any(v in rdfio.atoms(tr) for tr in part.triples)

    def _unbound_slot(self, r: Rule, v, matched: set) -> str:
        """RB-2.26: the lines after RB-6.70's message."""
        template, slots = self.templates[v]
        text = self.var_text[v]
        unbound = [x for _, x in sorted(slots.items()) if x not in matched]
        lines = [f"rule {self.display(r.iri)}"]
        for p in r.match:
            if self._holds(p, v):
                g = "the default graph" if p.scope is None else self.display(p.scope)
                lines.append(f"read by match pattern {self.display(p.iri)} in {g}")
        lines.append(f"template {template}")
        wn, wt = max(len(n) for n in slots), max(len(x) for x in slots.values())
        for name, x in sorted(slots.items()):
            src = self._sources(r, x)
            lines.append(f"slot {name:<{wn}} {x:<{wt}} " + (f"bound by {', '.join(src)}" if src else "NOT BOUND"))
        minters, used = [r2 for r2 in self.rules if r2 is not r and any(self._holds(p, v) for p in r2.construct_patterns)
                         and not any(self._holds(p, v) for p in r2.match)], set()
        for r2 in minters:
            writes = ", ".join(self.display(p.iri) for p in r2.construct_patterns if self._holds(p, v))
            lines.append(f"minted by {r2.label} ({self.display(r2.iri)}) in {writes}")
            for x in unbound:
                src = self._sources(r2, x, visible=True)
                lines.append(f"  where {x} comes from {', '.join(src)}" if src else f"  where nothing binds {x}")
                used |= {self.display(p.iri) for p in r2.match if x in self.part_vars(p)}
                if x in r2.pattern_ids:
                    used.add(self.display(r2.pattern_id_sources[x]))
        if not minters:
            lines.append(f"no rule here mints {text}, so it must already be in the data")
        hint = f"hint: add to the match a pattern that binds {', '.join(unbound)}"
        if used:
            hint += f"; the rules that mint {text} use {', '.join(sorted(used))}"
        lines.append(hint)
        return "\n".join("  " + line for line in lines)

    def _mint_candidates(self, r: Rule, bound: set) -> list:
        """The variables with a template that R or a negative condition use, in a triple or as
        their srul:inGraph, and nothing else binds: these the rule mints."""
        parts = (*r.construct_patterns, *r.negatives)
        out = {t for part in parts for tr in part.triples for t in rdfio.atoms(tr) if t in self.templates}
        out |= {part.scope for part in parts if part.scope in self.templates}
        return sorted((t for t in out if self.var_text[t] not in bound), key=str)

    def _order_bindings(self, r: Rule, visible: set) -> list:
        """Dependency order: a binding runs once everything it reads is bound. Ties keep IRI
        order, so the compiled query is stable. A binding that reads something nothing binds,
        or a cycle, is refused."""
        pending, ordered, bound = list(r.bindings), [], set(visible)
        while pending:
            ready = [b for b in pending if self.binding_reads(b) <= bound]
            if not ready:
                b = pending[0]
                missing = sorted(self.binding_reads(b) - bound)
                raise RuleError(f"{r.label}: binding {b.iri} reads {', '.join(missing)}, which nothing "
                                "binds before it" + (" (or the bindings form a cycle)" if len(pending) > 1 else ""))
            for b in ready:
                ordered.append(b)
                bound.add(self.var_text[b.var])
                pending.remove(b)
        return ordered

    def _check_construct_outputs(self):
        """A Construct rule's graph holds its output and nothing else: it must be a constant
        graph, no other kind of rule may write it, and the rule may not read it."""
        for r in self.rules:
            scopes = [p.scope for p in (*r.match, *r.negatives)]
            r.graph_reads = {self._graph(s) for s in scopes if s is not None}
            if not r.constructs:
                continue
            graphs = [p.scope for p in r.construct_patterns]
            if any(g is None or self.is_var(g) for g in graphs):
                raise RuleError(f"{r.label}: a Construct rule writes its own graph, which it clears and refills on "
                                "each run, so its construct pattern needs a srul:inGraph naming a constant graph")
            if r.strategy != SRUL.Once:
                raise RuleError(f"{r.label}: a Construct rule computes f(G) once; it cannot be srul:ToFixpoint")
            for g in graphs:
                if g in r.graph_reads:
                    raise RuleError(f"{r.label}: reads <{g}>, the graph it writes; f(G) is computed from its input")
            r.clears = set(graphs)
        self.construct_outputs = {g: r for r in self.rules for g in r.clears}
        for r in self.rules:
            if r.constructs:
                continue
            written = [p.scope for p in r.construct_patterns]
            if r.rewrite:
                written += [s for s, _ in self.rewrite_templates(r)[0]]
            for g in written:
                if g in self.construct_outputs:
                    raise RuleError(f"{r.label}: writes <{g}>, which holds only the output of Construct rule "
                                    f"{self.construct_outputs[g].label}")

    def _check_for_each(self):
        for a in self.archives:
            raise RuleError(f"{self.label}: {a.label} is an archiving rule, which copies a graph once per run; "
                            "it cannot be a member of a srul:forEach set")
        names = set(self.item_vars)
        for r in self.rules:
            if r.constructs:
                raise RuleError(f"{self.label}: {r.label} is a Construct rule, which clears and refills its graph "
                                "once per run; it cannot be a member of a srul:forEach set")
            if not names & self.rule_vars(r):
                raise RuleError(f"{self.label}: member {r.label} mentions none of the item's variables, "
                                "so it would run against the whole graph once per item")

    def _check_set(self):
        """The declared order runs. It is refused if it runs a rule before one whose output it
        reads -- except in a srul:forEach set, where a later member reading an earlier one's
        output is the next item reading this one's."""
        rs = self.rule_set
        strategy, limit = self._strategy(rs, self.label)
        if self.for_each is None:
            edges = self.dependency_edges()
            for a, b in edges:
                if self.positions[a.iri] < self.positions[b.iri]:
                    continue
                if not (strategy == SRUL.ToFixpoint and self._cascade(a, b)):        # RB-5.8, RB-6.91
                    raise RuleError(f"{self.label}: runs {b.label} (sequence {self.positions[b.iri]}) no "
                                    f"later than {a.label} (sequence {self.positions[a.iri]}), whose output it reads")
                self.cascades.append((a, b))
            for a, b in self.cascades:
                self._check_downstream(a, b, edges)
        if strategy == SRUL.ToFixpoint:
            for a in self.archives:
                raise RuleError(f"{self.label}: {a.label} is an archiving rule, which copies a graph once per run; "
                                "a srul:ToFixpoint set would copy it on every pass")
            for r in self.rules:
                if r.constructs:
                    raise RuleError(f"{self.label}: {r.label} is a Construct rule, which computes f(G) once; "
                                    "a srul:ToFixpoint set would union its output over several passes")
            folding = [r.label for r in self.rules if r.aggregations]
            if folding:
                raise RuleError(f"{self.label}: a srul:ToFixpoint set re-applies every member, so it cannot "
                                f"hold a rule that aggregates ({', '.join(folding)})")
        self.set_strategy, self.set_max_iterations = strategy, limit

    # -- dependencies -------------------------------------------------------------------

    def _resolve_predicate_var(self, var, context) -> set:
        """Which properties can a predicate variable take? Answered from the reference data,
        through the context triples that mention it (e.g. ?imposition tf:proprieteBase ?baseProp).
        Unanswerable, it could be any property."""
        if self.is_var(var) and self.term(var) in self.enum_text:
            return set(self.enum_text[self.term(var)])
        out = set()
        for s, p, o in context:
            # TT-1.6: rdflib cannot query a triple term, so a triple holding one narrows nothing
            if self.is_var(p) or var not in (s, o) or rdfio.has_triple_term((s, p, o)):
                continue
            fresh = itertools.count()

            def t(x):
                if x == var:
                    return "?target"
                return f"?x{next(fresh)}" if self.is_var(x) else x.n3()

            q = f"SELECT DISTINCT ?target WHERE {{ {t(s)} {p.n3()} {t(o)} . }}"
            out |= {row[0] for row in self.reference.query(q)}
        return out or {ANY}

    def _keys(self, triples, context) -> set:
        keys = set()
        for s, p, o in triples:
            if self.is_var(p):
                keys |= self._resolve_predicate_var(p, context)
            elif p == RDF.type and not self.is_var(o):
                keys.add((p, o))
            else:
                keys.add(p)
        return keys

    def _graph(self, scope):
        """A pattern's srul:inGraph, for the dependencies: the constant graph, None for the
        default graph, Minted for a variable with a template (it only ever names a graph the
        template could mint), or ANY for any other graph variable, which could be any named
        graph (GRAPH ?g never ranges over the default graph)."""
        if scope in self.templates:
            return Minted(self.templates[scope][0])
        return ANY if self.is_var(scope) else scope

    def could_name(self, scope, graphs) -> bool:
        """Could this srul:inGraph name one of these constant graphs?"""
        g = self._graph(scope)
        return any(graphs_meet(g, x) for x in graphs)

    def last_writer(self, graph):
        """The last step to write a Construct output graph: the step that, while a history is kept,
        removes the output no writer derived again (RUN-4.13)."""
        return [s for s in self.steps if isinstance(s, Rule) and graph in s.clears][-1]

    def guarded(self, r: Rule) -> bool:
        """Must the runner see this rule's rows to keep the Construct outputs whole? Only if a
        graph variable could land on one at run time: one the rule writes, when it is not a
        Construct rule, or one a Construct rule reads, which could be its own output."""
        outputs = set(self.construct_outputs)
        if not outputs:
            return False
        if not r.constructs and any(self.is_var(p.scope) and self.could_name(p.scope, outputs)
                                    for p in r.construct_patterns):
            return True
        return r.constructs and any(self.is_var(p.scope) and self.could_name(p.scope, r.clears)
                                    for p in r.match)

    def _dependencies(self, r: Rule):
        """What the rule reads and writes, as (graph, key) pairs: a key is a property, an
        (rdf:type, class) pair, or ANY."""
        ctx = [t for part in (*r.match, *r.negatives) for t in part.triples]
        reads = {(self._graph(p.scope), k) for p in (*r.match, *r.negatives) for k in self._keys(p.triples, ctx)}
        written = [(p.scope, p.triples) for p in r.construct_patterns]
        if r.rewrite:      # what a rewrite deletes is written too: a reader of it must not run first
            written += self.rewrite_templates(r)[0]
        writes = {(self._graph(scope), k) for scope, ts in written for k in self._keys(ts, ctx)}
        return reads, writes

    @staticmethod
    def _feeds(a: Rule, b: Rule) -> bool:
        """Does b read what a writes? Only if they meet in the same graph: a rule that writes one
        named graph does not feed a rule that reads another, even through the same properties."""
        # clearing a graph changes what every reader of that graph sees, whatever it reads there
        if any(graphs_meet(g, gr) for g in a.clears for gr in b.graph_reads):
            return True

        return _meet(a.writes, b.reads)

    def _closed(self, a: Rule, b: Rule) -> str | None:
        """How b reads a's output in a way a repeated pass cannot revise (RB-5.8): "negative" when what a
        adds meets b's negative conditions, "deletion" when what a rewrite deletes meets what b reads."""
        def keys(r, parts):
            ctx = [t for part in (*r.match, *r.negatives) for t in part.triples]
            return {(self._graph(scope), k) for scope, ts in parts for k in self._keys(ts, ctx)}
        if _meet(keys(a, [(p.scope, p.triples) for p in a.construct_patterns]),
                 keys(b, [(p.scope, p.triples) for p in b.negatives])):
            return "negative"
        if a.rewrite and _meet(keys(a, self.rewrite_templates(a)[0]), b.reads):
            return "deletion"
        return None

    def _cascade(self, a: Rule, b: Rule) -> bool:
        """RB-5.8 (F-16): may a srul:ToFixpoint set run b before a, which feeds it? Only if b reads a's
        output through its match patterns alone: a repeated pass then gives b what a added. What b reads
        in a negative condition, or what a rewrite a deletes, would leave b's first conclusion standing."""
        clears = any(graphs_meet(g, gr) for g in a.clears for gr in b.graph_reads)
        return not clears and self._closed(a, b) is None

    def _check_downstream(self, a: Rule, b: Rule, edges: list):
        """RB-5.8, RB-6.137: every rule fed by b, b included, keeps adding over the passes, so none of them
        may feed a closed read, which would see its output before the cascade is complete."""
        fed, todo = {b.iri}, [b]
        while todo:
            r = todo.pop()
            for x, y in edges:
                if x is r and y.iri not in fed:
                    fed.add(y.iri)
                    todo.append(y)
        for x, y in edges:
            how = self._closed(x, y) if x.iri in fed else None
            if how:
                what = f"adds what {y.label} reads in a negative condition" if how == "negative" \
                    else f"deletes what {y.label} reads"
                raise RuleError(f"{self.label}: runs {b.label} (sequence {self.positions[b.iri]}) before {a.label} "
                                f"(sequence {self.positions[a.iri]}), whose output it reads; a srul:ToFixpoint set "
                                f"allows that cascade, but {x.label} {what}, so a conclusion drawn on the first pass "
                                "would stay")

    def dependency_edges(self) -> list:
        return [(a, b) for a in self.rules for b in self.rules if a is not b and self._feeds(a, b)]

    def derived_order(self, base: list | None = None) -> list:
        """The rules in an order that runs each after every rule whose output it reads; ties
        keep the order of `base` (default: the current order). Refused if the dependencies
        form a cycle."""
        order, done, pending = [], set(), list(self.rules if base is None else base)
        while pending:
            ready = [r for r in pending
                     if not any(o is not r and o not in done and self._feeds(o, r) for o in pending)]
            if not ready:
                raise RuleError("cyclic rule dependencies: " + ", ".join(r.label for r in pending))
            for r in ready:
                order.append(r)
                done.add(r)
                pending.remove(r)
        return order

    # -- items --------------------------------------------------------------------------

    def item_query(self, version: bool = True) -> str:
        """The srul:forEach pattern as a SELECT; version=False leaves out the VERSION line (RB-4.20)."""
        self._sparql_only("item_query")
        names = " ".join(self.item_vars)
        lines = self.enum_values(set(self.item_vars) & set(self.enum_text), "  ") + [self.group(self.for_each, "  ")]
        lines += [f"  FILTER({self.datatype_test(v)})" for v in sorted(set(self.item_vars) & set(self.datatypes))]
        body = "\n".join(lines)
        return f"{self.prologue(version)}SELECT DISTINCT {names} WHERE {{\n{body}\n}}"

    def sort_items(self, rows: list) -> list:
        """Items ({"?var": term}) sorted by srul:orderBy. Refused if two tie, or a key mixes
        kinds: either would leave the order, and so the result, to chance."""
        def value(t):           # a triple term is its own key, ordered as TT-1.13 orders them (RB-4.20)
            return t if isinstance(t, rdfio.TripleTerm) else t.toPython()
        for k in self.order_by:
            kinds = {type(value(row[k])).__name__ for row in rows}
            if len(kinds) > 1 and not kinds <= {"int", "Decimal", "float"}:
                raise RuleError(f"srul:orderBy key {k} mixes {', '.join(sorted(kinds))}")
        key = lambda row: tuple(value(row[k]) for k in self.order_by)  # noqa: E731
        rows = sorted(rows, key=key)
        for a, b in zip(rows, rows[1:]):
            if key(a) == key(b):
                raise RuleError(f"two items tie on srul:orderBy {', '.join(self.order_by)} = {key(a)}")
        return rows

    def items(self, g) -> list:
        """The srul:forEach pattern's matches in an rdflib Graph or Dataset, sorted."""
        names = self.item_vars
        if any(rdfio.has_triple_term(tr) for tr in self.for_each.triples):     # TT-1.4
            raise RuleError(f"{self.label}: the srul:forEach pattern holds a triple term, which rdflib cannot "
                            "query; read the items with Runner.items")
        # rdflib parses no SPARQL 1.2, so no VERSION line (RB-4.20)
        rows = [dict(zip(names, row)) for row in g.query(self.item_query(version=False), initNs=self.ns)]
        return self.sort_items(rows)

    def normalize_item(self, item: dict | None) -> dict:
        """An item as {"?var": rdflib term}. Accepts {"var": "iri"} too, as a caller passing
        graph IRIs writes it."""
        if not item:
            return {}
        out = {}
        for k, v in item.items():
            name = k if k.startswith("?") else f"?{k}"
            out[name] = v if isinstance(v, (URIRef, Literal, BNode, rdfio.TripleTerm)) else URIRef(str(v))
        missing = [v for v in self.item_vars if v not in out]
        if missing:
            raise RuleError(f"the item does not bind {missing}")
        for v in sorted(set(self.item_vars) & set(self.datatypes)):
            if not self.has_datatype(v, out[v]):
                raise RuleError(f"the item binds {v} to {out[v].n3()}, but {v} requires "
                                f"{self._q_any(self.datatypes[v])}")
        return out
