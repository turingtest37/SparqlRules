#!/usr/bin/env python3
"""Verify the SparqlRules (srul:) rule vocabulary, its shapes and its examples.

Run from anywhere: python3 validation/verify.py (needs rdflib, pyshacl and the sparqlrules package, whose
rdfio reads the RDF 1.2 examples).

Split out of SparqlPatterns' verify.py when the Rule / RuleSet / RewriteMode
vocabulary moved into this project. Three things are checked, and the negative case
matters as much as the positive one: a validation run that can only ever pass proves
nothing.

  1. every file parses
  2. the good example conforms; the bad example fails with the expected findings
  3. derived_interface.rq computes I, and flags the rule whose interface is empty
"""
import warnings; warnings.filterwarnings("ignore")
import sys, os, re
import rdflib, pyshacl
from sparqlrules import rdfio  # TT-1.9: rdflib's parser, and pyoxigraph for RDF 1.2

# The files under test live in sibling directories of validation/, not beside this script.
# Resolving by name keeps every call site below a bare filename, so a later reorganisation
# is one edit here rather than twenty; and an unknown name raises instead of handing rdflib
# a path that does not exist, which is how the whole suite came to report ten silent FAILs.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEARCH = ("ontologies", "examples", "examples/lab-safety", "queries")


def p(f):
    for sub in SEARCH:
        candidate = os.path.join(ROOT, sub, f)
        if os.path.isfile(candidate):
            return candidate
    raise FileNotFoundError(
        f"{f} is not in any of {', '.join(s + '/' for s in SEARCH)} under {ROOT}")


ok = True


short = lambda t: str(t).rsplit("/", 1)[-1]


def check(label, condition, detail=""):
    global ok
    print(f"  {'PASS' if condition else 'FAIL'}  {label}{'  ' + detail if detail else ''}")
    if not condition:
        ok = False


print("\n1. parsing")
for f, fmt, least in (("SparqlRuleDefinitions.ttl", "turtle", 40),
                      ("SparqlRulesShapes.ttl", "turtle", 15),
                      ("example_rule.trig", "trig", 20),
                      ("example_minting_rule.trig", "trig", 20),
                      ("example_rewrite_rule.trig", "trig", 20),
                      ("example_nac_rule.trig", "trig", 20),
                      ("example_oneof_rule.trig", "trig", 20),
                      ("example_graph_rule.trig", "trig", 20),
                      ("example_aggregation_rule.trig", "trig", 40),
                      ("example_for_each_rule_set.trig", "trig", 60),
                      ("example_archiving_rule.trig", "trig", 20),
                      ("example_rule_invalid.trig", "trig", 30),
                      ("example_history.trig", "trig", 20),
                      ("example_history_invalid.trig", "trig", 30),
                      ("data.trig", "trig", 40),
                      ("01-flag-elevated-alt.trig", "trig", 15),
                      ("02-open-safety-review.trig", "trig", 25),
                      ("lab-safety.trig", "trig", 10)):
    try:
        g = rdflib.Dataset() if fmt == "trig" else rdflib.Graph()
        rdfio.parse(g, p(f), format=fmt)
        n = sum(len(c) for c in g.contexts()) if fmt == "trig" else len(g)
        check(f, n >= least, f"{n} triples")
    except Exception as e:
        check(f, False, str(e)[:90])

print("\n1b. the vocabulary declares no instances of its own terms")
# A compiler resolves a rule's variables with `?v a spat:SparqlVariable`. If the vocabulary
# is loaded into the same dataset as the rules -- which it must be, to type-check them --
# then any Rule declared *in* the vocabulary is silently picked up as though it belonged to
# the rule set being compiled. This guards that regression.
SRUL = rdflib.Namespace("https://w3id.org/sparqlrules/ns/")
vocab = rdfio.parse(rdflib.Graph(), p("SparqlRuleDefinitions.ttl"), format="turtle")
for cls in ("Rule",):
    stray = list(vocab.subjects(rdflib.RDF.type, SRUL[cls]))
    check(f"no srul:{cls} instances in the vocabulary", not stray,
          "" if not stray else f"found {[short(s) for s in stray]}")

print("\n2. named graphs land where authored")
ds = rdflib.Dataset(); rdfio.parse(ds, p("example_rule.trig"), format="trig")
sizes = {str(c.identifier): len(c) for c in ds.contexts()}
check("L graph populated", sizes.get("http://example.org/rules/PersonToEmployee_L", 0) == 4,
      f"{sizes.get('http://example.org/rules/PersonToEmployee_L', 0)} triples")
check("R graph populated", sizes.get("http://example.org/rules/PersonToEmployee_R", 0) == 2,
      f"{sizes.get('http://example.org/rules/PersonToEmployee_R', 0)} triples")

# A real rule's example also declares SparqlVariable / TemplateSlot / LiteralVariable
# individuals, which are constrained by shapes that stayed in SparqlPatterns when the Rule
# vocabulary moved out. Load both shape sets so validation here has the same coverage the
# combined suite had before the split. SparqlPatterns is expected to be checked out as a
# sibling directory (or at SPARQLPATTERNS_DIR), as catalog-v001.xml also assumes.
shapes = rdfio.parse(rdflib.Graph(), p("SparqlRulesShapes.ttl"), format="turtle")
SPARQLPATTERNS_SHAPES = os.path.join(os.environ.get("SPARQLPATTERNS_DIR", os.path.join(ROOT, "..", "SparqlPatterns")),
                                   "ontologies", "SparqlPatternsShapes.ttl")
if os.path.isfile(SPARQLPATTERNS_SHAPES):
    rdfio.parse(shapes, SPARQLPATTERNS_SHAPES, format="turtle")
else:
    print(f"  NOTE  {SPARQLPATTERNS_SHAPES} not found -- SparqlVariable/TemplateSlot/"
          f"LiteralVariable shapes will not be checked; clone SparqlPatterns as a sibling "
          f"of this repo to get full coverage.")

print("\n3. SHACL -- good examples must conform")
for f in ("example_rule.trig", "example_minting_rule.trig", "example_rewrite_rule.trig",
          "example_nac_rule.trig", "example_oneof_rule.trig", "example_graph_rule.trig",
          "example_multi_match_rule.trig", "example_binding_rule.trig",
          "example_minting_function_rule.trig", "example_aggregation_rule.trig",
          "example_for_each_rule_set.trig", "example_archiving_rule.trig",
          "example_multi_construct_rule.trig", "example_pattern_id_rule.trig"):
    g = rdflib.Graph(); rdfio.parse(g, p(f), format="trig")
    conforms, _, text = pyshacl.validate(g, shacl_graph=shapes, allow_warnings=True)
    check(f"{f} conforms", conforms,
          "" if conforms else text.strip().splitlines()[0][:200])

print("\n4. SHACL -- bad example must FAIL, with the expected findings")
g2 = rdflib.Graph(); rdfio.parse(g2, p("example_rule_invalid.trig"), format="trig")
conforms2, results2, text2 = pyshacl.validate(g2, shacl_graph=shapes, allow_warnings=True)
check("example_rule_invalid.trig is rejected", not conforms2)
expected = {
    "missing rewriteMode":        "NoMode",
    "instructionText on R":       "InstructionOnR_R",
    "bad variableText":           "not a variable",
    "bad iriTemplate":            ":_D_<id>",
    "template with no slot":      "at least one slot",
    "slot with no name":          "naming the slot",
    "relative template":          "must expand to an absolute IRI",
    "ambiguous slot separator":   "merge two things into one node",
    "unknown strategy":           "must be srul:Once or srul:ToFixpoint",
    "zero maxIterations":         "cannot be satisfied by any run",
    "instructionText on a NAC":   "not expressible as a NAC",
    "empty oneOf list":           "could never fire",
    "oneOf plus iriTemplate":     "one says its value is enumerated",
    "literal slot value":         "no longer accepted",
    "literal graph scope":        "No literal can name a graph",
    "blank filterText":           "exactly one non-blank srul:filterText",
    "filterText is a clause":     "is an expression, not a clause",
    "blank bindText":             "exactly one non-blank srul:bindText",
    "bindText is a clause":       "the engine supplies BIND",
    "literal bindsVariable":      "names exactly one srul:bindsVariable, by IRI",
    "template spelled twice":     "not both: they are two spellings of one template",
    "function with no local part": "exactly one spat:localTemplate",
    "slot in a namespace":        "with no {slot} in it",
    "bindText and bindExpression": "one, not both and not neither",
    "unknown function":           "one of the srul:Function members",
    "aggregation with no function": "exactly one srul:aggregateFunction",
    "aggregation run to fixpoint": "must state srul:strategy srul:Once",
    "orderBy without forEach":    "A srul:orderBy with no srul:forEach orders nothing",
    "forEach without orderBy":    "states exactly one non-empty srul:orderBy list",
    "filterText and filterExpression": "srul:filterText or one srul:filterExpression",
    "Construct with no output graph": "needs a srul:inGraph naming that graph",
    "Construct run to a fixpoint": "computes f(G) once",
    "archive with no source":     "names exactly one graph to copy",
    "archive template slot":      "whose only slot is {timestamp}",
}
for label, needle in expected.items():
    check(f"caught: {label}", needle in text2)
# The three rule-set negatives share one message, so a needle cannot tell them apart. Check
# the focus nodes instead: each must be reported in its own right.
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
BAD = rdflib.Namespace("http://example.org/badrules/")
flagged = set(results2.objects(None, SH.focusNode))
for node in ("EmptyFilter_F", "FilterClause_F", "EmptySet", "UnplacedSet", "OrdersAPattern",
             "NoBindText_B", "BindClause_B", "LiteralBinding_B", "ResourceBinding_B",
             "ConstructNoGraph", "ConstructToFixpoint", "ArchiveNoSource", "ArchiveBadTemplate",
             "TwoConstructs", "TwoIds_P", "_P_1", "_MintingFunction_noLocal", "_MintingFunction_slotInNamespace",
             "BothValues_B", "UnknownFunction_E", "NoAggregateFunction_A", "AggregateToFixpoint",
             "OrderWithoutItems", "ItemsWithoutOrder", "BothFilters_F"):
    iri = BAD["var/" + node] if node == "_P_1" else BAD[node]   # a variable lives in var/
    check(f"caught by focus node: {node}", iri in flagged)
print(f"        ({text2.count('Constraint Violation')} violations reported)")

def dataset(f):
    d = rdflib.Dataset(); rdfio.parse(d, p(f), format="trig")
    d.default_union = True   # TriG default-graph triples land in a context named for the file
    return d


print("\n5. derived interface I -- members")
q_members = open(p("derived_interface.rq")).read()
for f, expected_members in (("example_rule.trig", {("PersonToEmployee", "_Person_1")}),
                            ("example_rule_invalid.trig", {("BadVariable", "_D_1")})):
    rows = {(short(r[0]), short(r[3])) for r in dataset(f).query(q_members)}
    print(f"    {f}")
    for rule, var in sorted(rows):
        print(f"       {rule:18} I contains {var}")
    check(f"interface members in {f}", rows == expected_members,
          "" if rows == expected_members else f"got {sorted(rows)}")

print("\n6. derived interface I -- empty, the modelling-error case")
q_empty = open(p("empty_interface.rq")).read()
for f, expected_empty in (("example_rule.trig", set()),
                          # a match pattern that only narrows (shares nothing with R)
                          # is not an empty interface: I is taken over the whole of L
                          ("example_multi_match_rule.trig", set()),
                          # the three control-layer negatives declare no pattern graphs at
                          # all, so they are empty-I too -- correctly, if incidentally
                          ("example_rule_invalid.trig",
                           {"NoMode", "InstructionOnR", "TwoConstructs", "EmptyInterface",
                            "BadStrategy", "BadBudget", "InstructionOnNac",
                            "EmptyFilter", "FilterClause",
                            "NoBindText", "BindClause", "LiteralBinding", "ResourceBinding", "ConstructNoGraph", "ConstructToFixpoint",
                            "BothValues", "UnknownFunction", "NoAggregateFunction",
                            "AggregateToFixpoint", "BothFilters"})):
    found = {short(r[0]) for r in dataset(f).query(q_empty)}
    print(f"    {f}")
    for rule in sorted(found):
        print(f"       {rule:18} <-- EMPTY I")
    if not found:
        print("       (none)")
    check(f"empty-I rules in {f}", found == expected_empty,
          "" if found == expected_empty else f"got {sorted(found)}, expected {sorted(expected_empty)}")

print("\n7. minting example -- the template is bound and self-consistent")
SPAT_N = rdflib.Namespace("https://w3id.org/sparqlpatterns/ns/")
SRUL_N = rdflib.Namespace("https://w3id.org/sparqlrules/ns/")
ds = dataset("example_minting_rule.trig")
minted = list(ds.subjects(SPAT_N.iriTemplate, None))
check("exactly one minted variable", len(minted) == 1, str([short(m) for m in minted]))
if len(minted) == 1:
    v = minted[0]
    tmpl = str(next(ds.objects(v, SPAT_N.iriTemplate)))
    check("template is an absolute IRI", re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", tmpl), tmpl)
    check("template mints into a data namespace, not the rules namespace",
          not tmpl.startswith("http://example.org/rules/"), tmpl)

    slots_in_template = set(re.findall(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}", tmpl))
    bound = {str(next(ds.objects(sl, SPAT_N.slotName)))
             for sl in ds.objects(v, SPAT_N.hasSlot)}
    # a separator built only from unreserved characters is indistinguishable from the same
    # characters inside a value, since that is the set ENCODE_FOR_URI leaves alone
    check("slots are not separated by unreserved characters only",
          re.search(r"\}[A-Za-z0-9._~-]*\{", tmpl) is None, tmpl)

    check("every {slot} in the template is bound", slots_in_template == bound,
          f"template has {sorted(slots_in_template)}, bound {sorted(bound)}")

    # a minted variable must NOT appear in the match pattern -- the check pySHACL cannot do,
    # because it has to reach inside a named graph
    rule = next(ds.subjects(SRUL_N.hasConstructPattern, None))
    L = next(ds.objects(rule, SRUL_N.hasMatchPattern))
    R = next(ds.objects(rule, SRUL_N.hasConstructPattern))
    in_L = {t for tr in ds.graph(L) for t in (tr[0], tr[2])}
    in_R = {t for tr in ds.graph(R) for t in (tr[0], tr[2])}
    check("minted variable does not appear in L", v not in in_L, short(v))
    check("minted variable does appear in R", v in in_R, short(v))

print("\n7c. the rewrite example preserves what it means to preserve")
# I is authored by repetition. Without :_P a gist:Person appearing in BOTH graphs it would
# fall into L \\ I and the rule would strip the person of their type on the way past.
rw = dataset("example_rewrite_rule.trig")
rule = rdflib.URIRef("http://example.org/rules/FlattenIdentifier")
L = next(rw.objects(rule, SRUL_N.hasMatchPattern))
Rg = next(rw.objects(rule, SRUL_N.hasConstructPattern))
Lt, Rt = set(rw.graph(L)), set(rw.graph(Rg))
I = Lt & Rt
check("I is non-empty", len(I) == 1, f"{len(I)} triple(s)")
person = rdflib.URIRef("http://example.org/rules/var/_P")
GIST = rdflib.Namespace("https://w3id.org/semanticarts/ns/ontology/gist/")
check("the person's type assertion is preserved", (person, rdflib.RDF.type, GIST.Person) in I)
check("L \\ I is what gets deleted", len(Lt - Rt) == 3, f"{len(Lt - Rt)} triple(s)")
check("R \\ I is what gets added", len(Rt - Lt) == 1, f"{len(Rt - Lt)} triple(s)")
# and the identifier node is stranded -- reported by the compiler, not forbidden here
ident = rdflib.URIRef("http://example.org/rules/var/_I")
check("the identifier node appears only in L",
      any(ident in (s_, o_) for s_, p_, o_ in Lt) and
      not any(ident in (s_, o_) for s_, p_, o_ in Rt))

print("\n7d. the NAC example guards its own mint")
nacds = dataset("example_nac_rule.trig")
arule = rdflib.URIRef("http://example.org/rules/AssignReview")
nacs = list(nacds.objects(arule, SRUL_N.hasNegativeCondition))
check("the rule declares one negative condition", len(nacs) == 1)
task = rdflib.URIRef("http://example.org/rules/var/_Task")
Lg = next(nacds.objects(arule, SRUL_N.hasMatchPattern))
Rg = next(nacds.objects(arule, SRUL_N.hasConstructPattern))
inL = any(task in (s_, o_) for s_, p_, o_ in nacds.graph(Lg))
inR = any(task in (s_, o_) for s_, p_, o_ in nacds.graph(Rg))
inN = any(task in (s_, o_) for s_, p_, o_ in nacds.graph(nacs[0]))
# minted: constructed in R, guarded in the NAC, and absent from L
check("the minted variable is absent from L", not inL)
check("the minted variable is constructed in R", inR)
check("the negative condition guards the minted variable", inN)
check("strategy is ToFixpoint",
      (arule, SRUL_N.strategy, SRUL_N.ToFixpoint) in nacds)
check("a fixpoint budget is stated",
      any(True for _ in nacds.objects(arule, SRUL_N.maxIterations)))

print("\n7e. oneOf generates rather than constrains, and the same VALUES does both")
oneof = dataset("example_oneof_rule.trig")
crule = rdflib.URIRef("http://example.org/rules/ComplianceChecks")
reg = rdflib.URIRef("http://example.org/rules/var/_Reg")
Lg = next(oneof.objects(crule, SRUL_N.hasMatchPattern))
Rg = next(oneof.objects(crule, SRUL_N.hasConstructPattern))
# the generating reading is exactly "enumerated, and absent from L"
inL = any(reg in (s_, o_) for s_, p_, o_ in oneof.graph(Lg))
inR = any(reg in (s_, o_) for s_, p_, o_ in oneof.graph(Rg))
check("the enumerated variable is absent from L (so it generates)", not inL)
check("the enumerated variable is used in R", inR)
lst = next(oneof.objects(reg, SPAT_N.oneOf))
members = list(rdflib.collection.Collection(oneof, lst))
check("the enumeration has three members", len(members) == 3,
      str(sorted(str(m) for m in members)))
check("the enumeration is not empty", lst != rdflib.RDF.nil)
# and it feeds a mint, which is only sound because VALUES precedes the BINDs
chk = rdflib.URIRef("http://example.org/rules/var/_Check")
slotvals = {o for sl in oneof.objects(chk, SPAT_N.hasSlot)
              for o in oneof.objects(sl, SPAT_N.hasSlotValue)}
check("a template slot is fed by the enumerated variable", reg in slotvals)

print("\n7f. the aggregation example folds, then computes from the fold")
agg = dataset("example_aggregation_rule.trig")
orule = rdflib.URIRef("http://example.org/orderrules/OrderTotals")
OV = rdflib.Namespace("http://example.org/orderrules/var/")
aggs = list(agg.objects(orule, SRUL_N.hasAggregation))
check("the rule declares two aggregations", len(aggs) == 2)
check("both fold the line amount",
      {agg.value(a, SRUL_N.aggregatesVariable) for a in aggs} == {OV._amount})
binding = agg.value(orule, SRUL_N.hasBinding)
tree = agg.value(binding, SRUL_N.bindExpression)
check("the mean is an expression tree, not bindText",
      tree is not None and agg.value(binding, SRUL_N.bindText) is None)
inner = rdflib.collection.Collection(agg, agg.value(tree, SRUL_N.args))[0]
check("the tree reads both totals",
      list(rdflib.collection.Collection(agg, agg.value(inner, SRUL_N.args))) == [OV._total, OV._lines])
Rg = next(agg.objects(orule, SRUL_N.hasConstructPattern))
r_terms = {t for tr in agg.graph(Rg) for t in tr}
# the folded variable has no single value after the fold, so R must not read it
check("R does not read the folded variable",
      rdflib.Literal("?amount", datatype=SPAT_N.var) not in r_terms)
check("a rule that aggregates is applied once", (orule, SRUL_N.strategy, SRUL_N.Once) in agg)

print("\n7g. the for-each example orders its items and decides each with trees")
fe = dataset("example_for_each_rule_set.trig")
BR = rdflib.Namespace("http://example.org/bookingrules/")
BV = rdflib.Namespace("http://example.org/bookingrules/var/")
items = fe.value(BR.Bookings, SRUL_N.forEach)
order = list(rdflib.collection.Collection(fe, fe.value(BR.Bookings, SRUL_N.orderBy)))
check("the set names its items and orders them by arrival", items == BR.Bookings_Items and order == [BV._arrival])
check("the order variable is bound by the item pattern",
      rdflib.Literal("?arrival", datatype=SPAT_N.var) in {o for _, _, o in fe.graph(items)})
check("the item variable is shared with both member rules",
      all(any(BV._Req in (s_, o_) for s_, p_, o_ in fe.graph(fe.value(r, SRUL_N.hasMatchPattern)))
          for r in (BR.Accept, BR.Reject)))
conds = [fe.value(c, SRUL_N.filterExpression) for r in (BR.Accept, BR.Reject)
         for c in fe.objects(r, SRUL_N.hasFilterCondition)]
check("both members filter with trees, not text",
      all(c is not None for c in conds) and not list(fe.subjects(SRUL_N.filterText, None)))
# Accept and Reject are complements on the same two values, so exactly one fires per item.
fns = sorted(short(fe.value(c, SRUL_N.function)) for c in conds)
check("accept and reject test complementary conditions",
      fns == ["_Function_lessThan", "_Function_lessThanOrEqual"], str(fns))

print("\n7b. the good non-minting example has no templates left")
# :_Person_1 carried ":_Employee_{person_id}", which was dead three times over: the slot was
# bound by nothing, the leading ':' minted into the rules namespace, and the variable is
# bound by L so R reuses the matched IRI and never mints.
plain = dataset("example_rule.trig")
stray = list(plain.subjects(SPAT_N.iriTemplate, None))
check("no iriTemplate on a matched variable", not stray, str([short(x) for x in stray]))

print("\n8. the lab-safety rule set -- a realistic, ordered, filtered job")
# examples/lab-safety/run.py runs this with the sparqlrules compiler; what is checked
# here is what can be checked from the files alone: the rules and the set conform, the set orders the
# rules the way the flag-then-review dependency needs, and the filter is where it should be.
LAB = ("data.trig", "01-flag-elevated-alt.trig", "02-open-safety-review.trig", "lab-safety.trig")
lab = rdflib.Graph()
for f in LAB:
    rdfio.parse(lab, p(f), format="trig")
conforms, _, text = pyshacl.validate(lab, shacl_graph=shapes, allow_warnings=True)
check("lab-safety rules and set conform", conforms,
      "" if conforms else text.strip().splitlines()[0][:200])
labds = rdflib.Dataset()
for f in LAB:
    rdfio.parse(labds, p(f), format="trig")
labds.default_union = True
order = [short(r[0]) for r in labds.query("""
    PREFIX gist: <https://w3id.org/semanticarts/ns/ontology/gist/>
    SELECT ?rule WHERE {
        ?m gist:isMemberOf <http://example.org/labsafety/rules/NightlyLabSafety> ;
           gist:providesOrderFor ?rule ; gist:sequence ?n .
    } ORDER BY ?n""")]
check("the set flags before it reviews", order == ["FlagElevatedALT", "OpenSafetyReview"], str(order))
LR = rdflib.Namespace("http://example.org/labsafety/rules/")
texts = [str(t) for c in labds.objects(LR.FlagElevatedALT, SRUL_N.hasFilterCondition)
                for t in labds.objects(c, SRUL_N.filterText)]
check("the threshold is a strict comparison of two bound values", texts == ["?value > 3 * ?uln"], str(texts))
minted = labds.value(LR["var/_Review"], SPAT_N.iriTemplate)
check("reviews are minted per subject, not per result",
      minted is not None and str(minted).endswith("/review/{subject}"), str(minted))

print("\n9. the history's terms and its record (VOC-6, SHP-4.23)")
# The record is written by a runner, not by authors, so it is checked here as data: every
# term is declared with a definition and a scope note, the example log conforms, and each
# broken record in the negative example is reported in its own right.
for kind, term in (("Class", "RuleApplication"), ("ObjectProperty", "appliedRule"),
                   ("ObjectProperty", "addedGraph"), ("ObjectProperty", "removedGraph"),
                   ("ObjectProperty", "targetGraph"), ("NamedIndividual", "_Graph_default"),
                   ("Class", "Reversion"), ("ObjectProperty", "reverts"), ("Class", "HistoryRecord")):
    t_ = SRUL[term]
    declared = (t_, rdflib.RDF.type, rdflib.OWL[kind]) in vocab
    noted = all(vocab.value(t_, rdflib.SKOS[x]) is not None for x in ("definition", "scopeNote"))
    check(f"srul:{term} declared, defined and noted", declared and noted)
GIST = rdflib.Namespace("https://w3id.org/semanticarts/ns/ontology/gist/")
# VOC-6.12: a domain or range written for one kind of record must not exclude the other. With the
# kinds disjoint, such a domain makes every record of the other kind inconsistent under a reasoner,
# and SHACL never applies domains, so nothing else would notice.
def supers(c):
    out, todo = set(), [c]
    while todo:
        x = todo.pop()
        for s in vocab.objects(x, rdflib.RDFS.subClassOf):
            if s not in out:
                out.add(s); todo.append(s)
    return out | {c}
KINDS = (SRUL.RuleApplication, SRUL.Reversion)
for prop, axis in ((SRUL.addedGraph, rdflib.RDFS.domain), (SRUL.removedGraph, rdflib.RDFS.domain),
                   (SRUL.reverts, rdflib.RDFS.range)):
    declared = set(vocab.objects(prop, axis))
    check(f"srul:{short(prop)}'s {'domain' if axis == rdflib.RDFS.domain else 'range'} admits both kinds of record",
          declared and all(all(d in supers(k) for k in KINDS) for d in declared),
          str([short(d) for d in declared]))
check("srul:RuleApplication and srul:Reversion are gist:Events, through srul:HistoryRecord",
      all(GIST.Event in supers(k) and SRUL.HistoryRecord in supers(k) for k in KINDS))
check("srul:Reversion is disjoint with srul:RuleApplication",
      (SRUL.Reversion, rdflib.OWL.disjointWith, SRUL.RuleApplication) in vocab)
check("srul:appliedRule is a gist:isBasedOn",
      (SRUL.appliedRule, rdflib.RDFS.subPropertyOf, GIST.isBasedOn) in vocab)


def log_graph(f, iri):
    d = rdflib.Dataset(); rdfio.parse(d, p(f), format="trig")
    return d.graph(rdflib.URIRef(iri))


good = log_graph("example_history.trig", "http://example.org/history/log")
conforms, _, text = pyshacl.validate(good, shacl_graph=shapes, allow_warnings=True)
check("example_history.trig's log conforms", conforms and len(good) > 10,
      "" if conforms else text.strip().splitlines()[0][:200])
bad = log_graph("example_history_invalid.trig", "http://example.org/badhistory/log")
conforms, results, text = pyshacl.validate(bad, shacl_graph=shapes, allow_warnings=True)
check("example_history_invalid.trig's log is rejected", not conforms)
flagged = set(results.objects(None, SH.focusNode))
BADH = rdflib.Namespace("http://example.org/badhistory/")
for node in ("NoSequence", "TextSequence", "TwoRules", "DateOnly", "NoChange", "g6",
             "RevertsNothing", "RevertWithRule"):
    check(f"caught by focus node: {node}", BADH[node] in flagged)
for needle in ("exactly one integer gist:sequence", "exactly one srul:appliedRule",
               "each an xsd:dateTime", "it has at least one srul:addedGraph",
               "names exactly one srul:targetGraph", "names exactly one record it reverts",
               "A reversion applies no rule"):
    check(f"message: {needle}", needle in text)

print("\n10. the triple-term examples (TT-1): RDF 1.2 rules and data")
# examples/triple-terms/run.py runs them under target sparql12; what is checked here is that the files
# read (TriG 1.2, through rdfio), that each rule file's patterns hold a triple term and the data claims
# do, and that the rules conform. Explicit paths: data.trig is also lab-safety's name.
TT_DIR = os.path.join(ROOT, "examples", "triple-terms")
TT_RULES = ("01-accept-trusted.trig", "02-accept-confident.trig", "03-record-derivation.trig")
for f in TT_RULES:
    d = rdflib.Dataset()
    rdfio.parse(d, os.path.join(TT_DIR, f), format="trig")
    held = [o for _, _, o, _ in d.quads((None, None, None, None)) if isinstance(o, rdfio.TripleTerm)]
    check(f"{f} reads, and its patterns hold triple terms", len(held) >= 1, f"{len(held)} triple terms")
tt_data = rdflib.Dataset()
rdfio.parse(tt_data, os.path.join(TT_DIR, "data.trig"), format="trig")
REIFIES = rdflib.URIRef("http://www.w3.org/1999/02/22-rdf-syntax-ns#reifies")
claims = [o for _, _, o, _ in tt_data.quads((None, REIFIES, None, None))]
check("data.trig holds five claims, each reifying a triple term",
      len(claims) == 5 and all(isinstance(c, rdfio.TripleTerm) for c in claims), str(len(claims)))
tt = rdflib.Graph()
for f in TT_RULES:
    rdfio.parse(tt, os.path.join(TT_DIR, f), format="trig")
conforms, _, text = pyshacl.validate(tt, shacl_graph=shapes, allow_warnings=True)
check("the triple-term rules conform", conforms, "" if conforms else text.strip().splitlines()[0][:200])

print("\n" + ("ALL CHECKS PASSED" if ok else "FAILURES ABOVE"))
sys.exit(0 if ok else 1)
