# VOC-1 — Rules, patterns, modes and strategies (the `srul:` core)

## Purpose

The `srul:` rule vocabulary (`ontologies/SparqlRuleDefinitions.ttl`) defines what a rule *is*:
a span L ← I → R of algebraic graph rewriting, written as RDF over `spat:SparqlPattern` named
graphs. This file covers the ontology header and its dependencies, `srul:Rule` and its pattern
properties, the three rewrite modes, the two application strategies, `srul:maxIterations`,
`srul:inGraph` and the `srul:sourceReference` annotation. Computed values (filters, bindings,
expressions, aggregations) are in VOC-2; rule sets, `forEach` and archiving in VOC-3; the SHACL
shapes in SHP-4; `verify.py` and the examples in VOC-5.

The vocabulary is declarative: it says what a term means. Which layer enforces each constraint
(SHACL shapes, or the `sparqlrules` compiler) is noted per requirement; the compiler itself is
specified under `specs/compiler/`.

## Requirements

### Ontology, namespace and dependencies

- **VOC-1.1** `[since v0.1.0]` The rule namespace is `https://w3id.org/sparqlrules/ns/`,
  prefix `srul:`. The ontology IRI is `https://w3id.org/sparqlrules/ontology/SparqlRuleDefinitions`,
  typed `owl:Ontology`, with `owl:versionIRI <https://w3id.org/sparqlrules/ontology/SparqlRuleDefinitionsX.x.x>`
  (a literal placeholder, not a version), `owl:imports <https://w3id.org/sparqlpatterns/ontology/SparqlPatternDefinitionsX.x.x>`,
  `skos:prefLabel "SparqlRules Definitions"` and the `skos:definition` "The rule and graph-rewrite
  vocabulary that the SparqlRules compiler and other Function-Graph engines execute: Rule, RuleSet,
  RewriteMode and their application strategy, and the values a rule computes (Binding, Expression,
  Aggregation), built on the spat: pattern vocabulary (SparqlPattern, SparqlVariable) defined in
  SparqlPatternDefinitions." The file's own default prefix `:` and `@base` are
  `https://w3id.org/sparqlrules/ontology/SparqlRuleDefinitions/` (unused by any term).
- **VOC-1.2** `[since v0.1.0]` The vocabulary declares exactly 55 `srul:` terms: 11 classes,
  24 properties (19 `owl:ObjectProperty`, 4 `owl:DatatypeProperty`, 1 `owl:AnnotationProperty`) and
  20 named individuals (full list in Specifications). Every one carries exactly one `skos:prefLabel` and exactly one
  `skos:definition`; most also carry one or more `skos:scopeNote`s and some a `skos:example`.
- **VOC-1.3** `[since v0.1.0]` The vocabulary file declares no instance of `srul:Rule` (nor of any
  other `srul:` class except the enumeration individuals of VOC-1.13, VOC-1.17, VOC-2.12,
  VOC-2.16). Reason (verify.py comment): a compiler resolving rules by type would otherwise pick up
  a rule declared in the vocabulary when both are loaded into one dataset.
- **VOC-1.4** `[since v0.1.0]` The file re-declares, without definitions, the external terms it
  uses: `gist:isFirstMemberOf`, `gist:isMemberOf`, `gist:providesOrderFor` (`owl:ObjectProperty`);
  `gist:containedText`, `gist:idText` [since vNEXT: VOC-1.22], `gist:sequence` (`owl:DatatypeProperty`); `gist:OrderedCollection`,
  `gist:OrderedMember`, `gist:Specification`, `spat:SparqlPattern`, `spat:SparqlVariable`
  (`owl:Class`); and the annotation properties `skos:definition`, `skos:editorialNote`,
  `skos:example`, `skos:prefLabel`, `skos:scopeNote`. It also asserts `rdf:type rdfs:label "type"`
  (OWL API serialisation residue).
- **VOC-1.5** `[since v0.1.0]` The vocabulary depends on these `spat:` terms of the SparqlPatterns
  repository (`../SparqlPatterns/ontologies/SparqlPatternDefinitions.ttl`), which it does not
  define: `spat:SparqlPattern`, `spat:SparqlVariable`, `spat:LiteralVariable`, the datatype
  `spat:var`, `spat:variableText`, `spat:requiresDatatype`, `spat:instructionText`,
  `spat:TabularDataSource`, `spat:iriTemplate`, `spat:hasSlot`, `spat:TemplateSlot`,
  `spat:slotName`, `spat:hasSlotValue`, `spat:oneOf`, `spat:MintingFunction`,
  `spat:isMintedBy`, `spat:namespace`, `spat:localTemplate`, `spat:IriMintingPolicy`. All 19
  exist in that file. `spat:LiteralVariable` is used (in the `srul:Binding` equivalence) but not
  re-declared here.
- **VOC-1.6** `[since v0.1.0]` `ontologies/catalog-v001.xml` (OASIS XML catalog, `prefer="public"`)
  maps, for Protégé / the OWL API:
  `…/gistCore14.0.0` → `https://w3id.org/semanticarts/ontology/gistCore` (a URL, not a local file);
  `…/SparqlPatternDefinitionsX.x.x` and `…/SparqlPatternDefinitions` →
  `../../SparqlPatterns/ontologies/SparqlPatternDefinitions.ttl`;
  `…/SparqlRuleDefinitionsX.x.x` and `…/SparqlRuleDefinitions` → `SparqlRuleDefinitions.ttl`.
  It has no entry for the shapes ontology. The relative path assumes SparqlPatterns is checked out
  beside this repository.

### Rules and their patterns

- **VOC-1.7** `[since v0.1.0]` `srul:Rule` (`rdfs:subClassOf gist:Specification`): "Binds a
  matching SparqlPattern to a construct SparqlPattern, forming a graph rewrite rule."
  `srul:hasMatchPattern` supplies L, `srul:hasConstructPattern` supplies R. The interface I is
  **never stated**: it is derived as the structural intersection of L and R (literal RDF identity
  of the variable individuals and triples). I is authored by repetition — a triple written in both
  L and R is preserved. The mode (VOC-1.12) decides what happens to L∖I; the mode is never
  inferred from which triples repeat. The scopeNote gives the "R contains all of L" reading per
  mode: Construct = carry input forward; Assert = redundant; Rewrite = degenerates to Assert. An
  empty I (no shared variable) "is usually a modelling error"; it is detected by
  `queries/empty_interface.rq` (SHP-4.20), not by a shape.
- **VOC-1.8** `[since v0.1.0]` `srul:hasMatchPattern` (`owl:ObjectProperty`, domain `srul:Rule`,
  range `spat:SparqlPattern`): one or more per rule. Several are one L, their conjunction; a
  variable shared between them joins them; each is evaluated in its own graph (its own
  `srul:inGraph`). I is taken over the whole of L: a triple of *any* match pattern repeated in R is
  preserved. "An engine may refuse several match patterns under `_RewriteMode_rewrite`."
  Enforced: at least one, IRI-valued — SHP-4.3.
- **VOC-1.9** `[since v0.1.0]` `srul:hasConstructPattern` (domain `srul:Rule`, range
  `spat:SparqlPattern`): one or more per rule [changed vNEXT: was exactly one; several are one R,
  VOC-1.21, Q-9]; "A pattern instantiated into the result graph. One or more; R in the rewrite span is their union." A
  pattern carrying `spat:instructionText` must not be used as R. Enforced: at least one,
  IRI-valued — SHP-4.3, SHP-4.6. (The compiler refuses `spat:instructionText` on any node.)
- **VOC-1.10** `[since v0.1.0]` `[changed vNEXT: the closed-world scope note, B-11, Q-29]` `srul:hasNegativeCondition` (domain `srul:Rule`, range
  `spat:SparqlPattern`): zero or more; each is a pattern that must NOT match (a negative
  application condition). It is a Basic Graph Pattern — no FILTER, OPTIONAL or UNION, hence no
  `spat:instructionText` (SHP-4.7). Each compiles to its own `FILTER NOT EXISTS`, so several are
  conjunctive (every one must fail to match). A variable shared with L is bound when the condition
  is evaluated ("no such thing for THIS binding"); a variable only in the condition is
  existentially quantified there. It may mention a **minted** variable, because the condition is
  emitted after the BIND that mints it ("only create this if it does not already exist").
  Inequality ("no OTHER person…") is not expressible in a NAC; that is `hasFilterCondition`'s job.
  A scope note says it is **negation as failure** over the dataset the rule runs on: "does not match"
  means "is not in the store now", a closed-world reading that OWL's open world does not share. A
  reasoner adding entailed triples later can make a condition match that did not; to read entailments,
  materialise them before the rules run. (The scope note's sentence "unlike hasConstructPattern which is
  exactly one" is corrected: VOC-1.21 allows several.)
- **VOC-1.11** `[since v0.1.0]` A pattern IS its named graph: the pattern's IRI names a TriG named
  graph holding exactly the pattern's triples and nothing else. Descriptions — the rule, the
  pattern's `rdf:type spat:SparqlPattern`, its `srul:inGraph`, and every variable declaration —
  live in the default graph (layout comment in `examples/example_rule.trig` lines 6–15). Resource
  variables are IRIs typed `spat:SparqlVariable`; literal-position variables are written
  `"?x"^^spat:var` inside patterns and declared as `spat:LiteralVariable` with the same
  `spat:variableText` (CLAUDE.md, examples/README.md).
- **VOC-1.22** `[since vNEXT]` A pattern's identifier (Q-10, 2026-11-26). A pattern may carry one
  `gist:idText`, a plain string, in the default graph with its other descriptions
  (`:P a spat:SparqlPattern ; gist:idText "p-17"`). On its own it changes nothing the rule does.
  A match pattern reads it with the triple `<P> gist:idText O`, where `P` is a pattern of the rule
  base, which may be the pattern holding the triple. That triple is answered from the rule base when
  the rule is compiled, not matched in the data. With `O` a literal variable (`"?id"^^spat:var`),
  every solution of L binds `?id` to `P`'s identifier. With `O` a string, the triple holds if
  that string is the identifier, and the rule is refused if it is not (it could never match).
  The triple reads no graph, so it does not take part in rule order (RB-4). Only a match pattern
  reads an identifier this way: in a negative condition or the `srul:forEach` pattern the triple is
  refused, and in a construct pattern it is an ordinary triple, written to R's graph like any other.

### Rewrite modes

- **VOC-1.12** `[since v0.1.0]` `srul:rewriteMode` (domain `srul:Rule`, range
  `srul:RewriteMode`): "Relates a Rule to the mode under which its result is taken." Exactly one
  per rule, one of the three individuals below (SHP-4.3). `srul:RewriteMode`
  (`subClassOf gist:Specification`) is a closed enumeration: the mode is an explicit property of the
  rule, never inferred.
- **VOC-1.13** `[since v0.1.0]` `srul:_RewriteMode_assert` (prefLabel "Assert"): inflationary,
  result G ∪ f(G). R's instances are added to the graph R names (the default graph if it names
  none; each construct pattern's to its own, VOC-1.21 [changed vNEXT]), once, or under `srul:ToFixpoint` until nothing new is added. Monotone; the inference-rule
  reading. Compiles to `INSERT { R } WHERE { L }`, adding only what is not there yet.
- **VOC-1.14** `[since v0.1.0]` `srul:_RewriteMode_construct` (prefLabel "Construct"): pure
  function, result f(G), "kept in a graph of its own". R must name its graph with a **constant**
  `srul:inGraph` (every construct pattern, when there are several, each a graph of the rule's own
  [changed vNEXT: VOC-1.21]); that graph holds f(G) and nothing else. A runner empties it once per run, just
  before the first Construct rule that writes it; every Construct rule writing it adds its
  instances; several Construct rules may share one graph. No other kind of rule may write it; a
  Construct rule may not read the graph it writes; a rule that reads it runs after its writers.
  Applied once: it cannot be `srul:ToFixpoint`, nor a member of a `srul:ToFixpoint` set or a
  `srul:forEach` set. The input is never written. Shapes enforce "R has an IRI `inGraph`" and "not
  ToFixpoint" (SHP-4.4, SHP-4.5); the rest is the compiler's.
- **VOC-1.21** `[since vNEXT]` Several construct patterns are one R, their union (Q-9,
  2026-11-26). Every solution of L instantiates every construct pattern, each into the graph its
  own `srul:inGraph` names (the default graph when it names none), in the same application, so a
  variable, a minted IRI or a computed value has the same value in all of them. Construct
  patterns with the same `srul:inGraph` write the same graph. I (VOC-1.7) is taken over the whole
  of R: a match triple repeated in any construct pattern, in the same graph, is preserved. Under
  `_RewriteMode_construct` every construct pattern names a constant graph (VOC-1.14), the rule
  clears every one, and it may read none of them. The shape used to allow one construct pattern
  because "which R would be a guess"; read as a union, like several match patterns, there is
  nothing to guess.
- **VOC-1.15** `[since v0.1.0]` `srul:_RewriteMode_rewrite` (prefLabel "Rewrite"): stateful
  in-place rewrite: triples in L∖I removed, triples in R∖I added. Compiles to
  `DELETE { L∖I } INSERT { R∖I } WHERE { L }` — single-pushout (SPO); no dangling check (in RDF it
  is vacuous); a guard against orphaning belongs in a negative condition.

### Strategies and iteration budget

- **VOC-1.16** `[since v0.1.0]` `srul:strategy` (domain `owl:unionOf (srul:Rule srul:RuleSet)`,
  range `srul:ApplicationStrategy`): a rule's or a set's application strategy. At most one
  (SHP-4.3, SHP-4.16). On a set it governs how many times the whole ordered pass is made; each
  member still iterates by its own strategy. The vocabulary states no default; README.md says
  `srul:Once` is the default and the compiler defaults to `srul:Once` when it is absent.
  `srul:ApplicationStrategy` (`subClassOf gist:Specification`) is distinct from the mode; the two
  are independent except that Construct is always `srul:Once`.
- **VOC-1.17** `[since v0.1.0]` The two strategies:
  `srul:Once` (prefLabel "Once", "Apply the rule exactly once."; the right default for Construct
  and Rewrite) and `srul:ToFixpoint` (prefLabel "To Fixpoint", "Apply the rule repeatedly until an
  application derives nothing new."; terminates on its own only for monotone rules over a fixed set
  of terms; with minting it may not, so "maxIterations is the backstop, and it is not optional").
- **VOC-1.18** `[since v0.1.0]` `srul:maxIterations` (`owl:DatatypeProperty`, domain
  `owl:unionOf (srul:Rule srul:RuleSet)`, range `xsd:positiveInteger`): "Hard limit on the number
  of applications under the ToFixpoint strategy." Reaching the limit is an **error**, not a
  stopping condition. Shapes accept at most one value that is an `xsd:integer` ≥ 1 (SHP-4.3,
  SHP-4.16) — note: a literal typed `xsd:positiveInteger` is rejected (see Suspected bugs). Shapes
  do **not** require it with `ToFixpoint`, nor forbid it with `Once`; the compiler refuses both
  ("srul:ToFixpoint needs a srul:maxIterations", "srul:maxIterations is only read under
  srul:ToFixpoint").

### Graph scope

- **VOC-1.19** `[since v0.1.0]` `srul:inGraph` (`owl:ObjectProperty`, domain `spat:SparqlPattern`,
  **no range**): at most one per pattern, an IRI (SHP-4.8). It scopes a whole pattern, never a
  single triple (one pattern cannot mix scoped and unscoped triples or two graphs; use several match
  patterns). Its value reads by what it **is**:
  1. a declared `spat:SparqlVariable` → a graph variable, `GRAPH ?v { … }`, binding which graph
     each match came from;
  2. an IRI typed `spat:TabularDataSource` → a SPARQL Anything source, `SERVICE <x-sparql-anything:>`
     (the `sparqlrules` compiler refuses this: "needs SERVICE");
  3. any other IRI → a constant graph, `GRAPH <iri> { … }`.
  No literal can name a graph. A pattern with no `inGraph` matches **the default graph only**
  (named graphs are not merged into it). On R it says where the output is written (default graph
  when absent); a graph variable on R writes each match to the graph it binds; R scoped to a
  `TabularDataSource` is refused. Only the triple patterns are scoped: VALUES, BIND and each
  FILTER NOT EXISTS stay outside the `GRAPH` group (a NAC nested inside `GRAPH ?g` would
  re-quantify `?g`).
- **VOC-1.20** `[since v0.1.0]` `srul:sourceReference` (`owl:AnnotationProperty`, prefLabel
  "source reference"): where a rule was taken from (legacy program lines, a regulation clause).
  Example `"Finance Act 2018, article 1641, paragraph II"`. An annotation, not an input: no engine
  reads it; a rule means the same with or without it. It is the only `srul:` term the compiler
  allows on any node (`ns.ANNOTATIONS`).

## Specifications

### Term inventory (all 55 `srul:` terms)

| Kind | Terms | Spec |
|---|---|---|
| Classes (11) | `Rule`, `RewriteMode`, `ApplicationStrategy` | VOC-1 |
| | `FilterCondition`, `Binding`, `Expression`, `Function`, `Aggregation`, `AggregateFunction` | VOC-2 |
| | `RuleSet`, `ArchivingRule` | VOC-3 |
| Object properties (19) | `hasMatchPattern`, `hasConstructPattern`, `hasNegativeCondition`, `rewriteMode`, `strategy`, `inGraph` | VOC-1 |
| | `hasFilterCondition`, `filterExpression`, `hasBinding`, `bindExpression`, `bindsVariable`, `function`, `args`, `hasAggregation`, `aggregateFunction`, `aggregatesVariable` | VOC-2 |
| | `forEach`, `orderBy`, `archivesGraph` | VOC-3 |
| Datatype properties (4) | `maxIterations` | VOC-1 |
| | `filterText`, `bindText` | VOC-2 |
| | `archiveIriTemplate` | VOC-3 |
| Annotation property | `sourceReference` | VOC-1 |
| Individuals (20) | `_RewriteMode_assert`, `_RewriteMode_construct`, `_RewriteMode_rewrite`, `Once`, `ToFixpoint` | VOC-1 |
| | 10 `_Function_*`, 5 `_Aggregate_*` | VOC-2 |

### Domain / range / cardinality (this file)

| Property | Type | Domain | Range | Cardinality (enforced by) |
|---|---|---|---|---|
| `hasMatchPattern` | Object | `Rule` | `spat:SparqlPattern` | ≥1, IRI (shape + compiler) |
| `hasConstructPattern` | Object | `Rule` | `spat:SparqlPattern` | ≥1, IRI (shape + compiler) [changed vNEXT: was exactly 1] |
| `hasNegativeCondition` | Object | `Rule` | `spat:SparqlPattern` | ≥0, IRI (shape) |
| `rewriteMode` | Object | `Rule` | `RewriteMode` | exactly 1 of 3 (shape + compiler) |
| `strategy` | Object | `Rule` ∪ `RuleSet` | `ApplicationStrategy` | ≤1, `Once`/`ToFixpoint` (shape + compiler) |
| `maxIterations` | Datatype | `Rule` ∪ `RuleSet` | `xsd:positiveInteger` | ≤1, `xsd:integer` ≥1 (shape + compiler) |
| `inGraph` | Object | `spat:SparqlPattern` | — | ≤1, IRI (shape); literal refused by compiler unless `spat:var` |
| `sourceReference` | Annotation | — | — | any |

### Mode × compiled form

| Mode | Result | Compiled form | Strategy allowed |
|---|---|---|---|
| `_RewriteMode_assert` | G ∪ f(G) | `INSERT { R } WHERE { L }` (only new triples) | Once, ToFixpoint |
| `_RewriteMode_rewrite` | G − (L∖I) + (R∖I) | `DELETE { L∖I } INSERT { R∖I } WHERE { L }` | Once, ToFixpoint |
| `_RewriteMode_construct` | f(G) in R's own constant graph, cleared before its first writer each run | `INSERT { GRAPH <g> { R } } WHERE { L }` | Once only |

## Errors and warnings

All vocabulary constraints surface as SHACL `sh:Violation` results (exact texts in SHP-4) or as
compiler `RuleError`s. Shape messages relevant here:

| Situation | Level | Exact message (shape) |
|---|---|---|
| no / non-IRI match pattern | Violation | `A Rule must have at least one srul:hasMatchPattern (its L; several are a conjunction).` |
| no / non-IRI construct pattern | Violation | `A Rule must have at least one srul:hasConstructPattern (its R; several are one R, written together).` |
| non-IRI negative condition | Violation | `srul:hasNegativeCondition must name a SparqlPattern by IRI; the pattern IS its named graph.` |
| bad / two strategies | Violation | `srul:strategy must be srul:Once or srul:ToFixpoint.` |
| bad maxIterations | Violation | `srul:maxIterations must be a single integer of at least 1. Zero or a negative bound cannot be satisfied by any run.` |
| missing / bad rewriteMode | Violation | `A Rule must state exactly one srul:rewriteMode, one of srul:_RewriteMode_construct, srul:_RewriteMode_assert or srul:_RewriteMode_rewrite. The fork between f(G), G union f(G) and DELETE/INSERT is semantic and must not be left implied.` |
| Construct without R graph | Violation | `A srul:_RewriteMode_construct rule writes its own graph, which a runner clears and fills again on each run: each of its construct patterns needs a srul:inGraph naming that graph.` |
| Construct ToFixpoint | Violation | `A srul:_RewriteMode_construct rule computes f(G) once: it cannot be srul:ToFixpoint.` |
| literal inGraph | Violation | `srul:inGraph must name a graph by IRI -- either a declared spat:SparqlVariable or a constant graph. No literal can name a graph.` |
| instructionText on R | Violation | `A pattern used as srul:hasConstructPattern must not carry spat:instructionText: instruction such as a FILTER is meaningless in a construct template.` |
| instructionText on a NAC | Violation | `A negative condition is a Basic Graph Pattern like any other SparqlPattern: no FILTER, OPTIONAL or UNION, and so no instructionText to splice into one. A test needing an inequality is not expressible as a NAC.` |

Compiler-side messages for the same terms (from `rulebase.py`; listed so the layering is visible,
specified in `specs/compiler/`): `"{label}: needs exactly one srul:rewriteMode, one of
srul:_RewriteMode_assert, _RewriteMode_rewrite and _RewriteMode_construct (found …)"`,
`"{label}: needs at least one srul:hasConstructPattern"`, `"{label}: needs at least one
srul:hasMatchPattern"`, `"{label}: unknown srul:strategy {strategy}"`, `"{label}:
srul:ToFixpoint needs a srul:maxIterations"`, `"{label}: srul:maxIterations is only read under
srul:ToFixpoint"`, `"{label}: srul:maxIterations must be an xsd:integer, not {n3}"`,
`"{label}: srul:maxIterations must be at least 1, not {n}"`, `"pattern {p}: srul:inGraph is the
literal {n3}; name the graph by its IRI"`, `"pattern {p}: reading a spat:TabularDataSource needs
SERVICE, which this compiler does not implement"`.

## Usage

```trig
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix :  <http://example.org/rules/> .
@prefix v: <http://example.org/rules/var/> .

:PerBook a srul:Rule ;
    srul:hasMatchPattern      :PerBook_L ;
    srul:hasConstructPattern  :PerBook_R ;
    srul:hasNegativeCondition :PerBook_NoTag ;
    srul:rewriteMode          srul:_RewriteMode_assert ;
    srul:strategy             srul:Once ;
    srul:sourceReference      "Ops manual, section 4" .
:PerBook_L     a spat:SparqlPattern ; srul:inGraph v:_Book .   # graph variable
:PerBook_NoTag a spat:SparqlPattern ; srul:inGraph v:_Book .
:PerBook_R     a spat:SparqlPattern .                           # default graph
v:_Book a spat:SparqlVariable ; spat:variableText "?_Book" .
v:_Sec  a spat:SparqlVariable ; spat:variableText "?_Sec" .
:PerBook_L     { v:_Sec a <http://example.org/bk/Security> . }
:PerBook_R     { v:_Sec <http://example.org/bk/heldIn> v:_Book . }
:PerBook_NoTag { v:_Sec a <http://example.org/bk/Tagged> . }
```

ToFixpoint with its budget: `srul:strategy srul:ToFixpoint ; srul:maxIterations 10 .`
(bare `10` is an `xsd:integer`, which is what the shape and compiler accept).

## Implementation map

| ID | Where |
|---|---|
| VOC-1.1 | `ontologies/SparqlRuleDefinitions.ttl:1-17` |
| VOC-1.2 | whole file; inventory as listed |
| VOC-1.3 | checked by `validation/verify.py:74-84` (section 1b) |
| VOC-1.4 | `SparqlRuleDefinitions.ttl:23-40`, `474-483`, `578-583`, `814-831`, `1035` |
| VOC-1.5 | `SparqlRuleDefinitions.ttl` (uses), `../SparqlPatterns/ontologies/SparqlPatternDefinitions.ttl` (definitions) |
| VOC-1.6 | `ontologies/catalog-v001.xml` |
| VOC-1.7 | `SparqlRuleDefinitions.ttl:720-762` (`srul:Rule`); `queries/derived_interface.rq`, `queries/empty_interface.rq` |
| VOC-1.8 | `SparqlRuleDefinitions.ttl:288-311`; compiler `rulebase.RuleBase._load` |
| VOC-1.9 | `SparqlRuleDefinitions.ttl:250-256`; `ns.REFUSED` |
| VOC-1.10 | `SparqlRuleDefinitions.ttl:314-346` |
| VOC-1.11 | `examples/example_rule.trig:1-15`, `examples/README.md` "Conventions"; compiler `rulebase.RuleBase._part` |
| VOC-1.12 | `SparqlRuleDefinitions.ttl:445-450`, `705-717`; compiler `RuleBase._load` |
| VOC-1.13–1.15 | `SparqlRuleDefinitions.ttl:974-1028` |
| VOC-1.16–1.17 | `SparqlRuleDefinitions.ttl:453-471`, `606-617`, `838-861`; compiler `RuleBase._strategy` |
| VOC-1.18 | `SparqlRuleDefinitions.ttl:561-575`; compiler `RuleBase._strategy`, `RuleBase._integer` |
| VOC-1.19 | `SparqlRuleDefinitions.ttl:349-419`; compiler `RuleBase._part`, `RuleBase.is_var` |
| VOC-1.20 | `SparqlRuleDefinitions.ttl:43-53`; `src/sparqlrules/ns.py` `ANNOTATIONS` |

## Testing

`pytest` does not parse or validate the vocabulary file itself; the vocabulary is exercised by
`validation/verify.py` (not run by pytest) and by the compiler's conformance cases.

| ID | Verified by |
|---|---|
| VOC-1.1 | verify.py §1 parses the file (≥40 triples). Header values: **no test**. |
| VOC-1.2 | **No test** (counted by hand for this spec). |
| VOC-1.3 | verify.py §1b `no srul:Rule instances in the vocabulary` (only `srul:Rule` is checked). |
| VOC-1.4 | **No test**. |
| VOC-1.5 | Indirect: `tests/test_reference_and_vocab.py` loads SparqlPatterns shapes; **no test** that the 19 terms exist. |
| VOC-1.6 | **No test**. |
| VOC-1.7 | verify.py §5, §6, §7c; `examples/example_rewrite_rule.trig`. |
| VOC-1.8 | verify.py §3 (`example_multi_match_rule.trig conforms`), §6 (multi-match not empty-I); conformance `inGraph/constant`, `order/sequence-graphs`. |
| VOC-1.9 | verify.py §3 `example_multi_construct_rule.trig conforms`, §4 `caught: instructionText on R`; conformance `multiConstruct/*`, `refuse/instruction-text`. |
| VOC-1.21 | conformance `multiConstruct/*` (assert, rewrite and Construct; one graph, two, a graph variable, a shared mint; the refusals); verify.py §4 focus `TwoConstructs`. |
| VOC-1.10 | verify.py §4 `caught: instructionText on a NAC`, §7d; conformance `nac`, `nac/minted`, `oneOf/nac-only`. |
| VOC-1.11 | verify.py §2 (`L graph populated` 4 triples, `R graph populated` 2 triples). |
| VOC-1.12 | verify.py §4 `caught: missing rewriteMode` (weak, see Suspected bugs). |
| VOC-1.13 | conformance `assert/basic`. |
| VOC-1.14 | verify.py §4 `caught: Construct with no output graph`, `caught: Construct run to a fixpoint`; conformance `construct/*` (12 cases). |
| VOC-1.15 | verify.py §7c; conformance `rewrite`, `order/derived-deletion`. |
| VOC-1.16 | verify.py §4 `caught: unknown strategy`; conformance `refuse/two-strategies`. |
| VOC-1.17 | conformance `ToFixpoint/converges`, `ToFixpoint/limit`. |
| VOC-1.18 | verify.py §4 `caught: zero maxIterations`; conformance `refuse/max-iterations-not-positive`, `refuse/max-iterations-once`, `ToFixpoint/limit`. The `xsd:positiveInteger` range: **no test**. |
| VOC-1.19 | verify.py §4 `caught: literal graph scope`; conformance `inGraph/constant`, `forEach/graphs`, `refuse/literal-in-graph`, `refuse/tabular-source`. `"?x"^^spat:var` as `inGraph`: **no test**. |
| VOC-1.20 | `examples/example_aggregation_rule.trig` uses it and conforms (verify.py §3). Compiler acceptance: indirect via `tests/test_examples.py::test_example_compiles`. |

## Suspected bugs

1. **`maxIterations` range contradicts its checks** (`SparqlRuleDefinitions.ttl:568` vs
   `SparqlRulesShapes.ttl:74`, `rulebase.py:376`). The declared range is `xsd:positiveInteger`,
   but the shape demands `sh:datatype xsd:integer` and the compiler accepts only `xsd:integer`.
   Scenario: `srul:maxIterations "5"^^xsd:positiveInteger` — correct per the ontology — fails SHACL
   with "srul:maxIterations must be a single integer of at least 1…" and the compiler refuses
   "must be an xsd:integer". Low.
2. **Compiler accepts a `spat:var` literal as `srul:inGraph`** (`rulebase.py:662` only refuses a
   literal whose datatype is *not* `spat:var`). VOC-1.19 and the shape say no literal can name a
   graph. Scenario: `:P_L srul:inGraph "?_Book"^^spat:var` compiles to `GRAPH ?_Book { … }` but
   fails SHACL with "No literal can name a graph"; `refuse/literal-in-graph` tests only a plain
   string, while `examples/example_rule_invalid.trig:222-223` (`:LiteralScope_L srul:inGraph
   "?_Book"^^spat:var`) is exactly this spelling, listed as a negative case. Low–medium (the two
   layers disagree on validity).
3. **Shapes weaker than the vocabulary on strategy/budget**: ToFixpoint without `maxIterations`
   ("not optional", VOC-1.17) and `maxIterations` under `Once` both conform to the shapes; only the
   compiler refuses. Scenario: `sparqlrules check` passes its `shacl` stage, then fails `compile`.
   Low.
4. **Untyped rules escape every rule shape** (`SparqlRulesShapes.ttl:26` uses `sh:targetClass
   srul:Rule`). Scenario: `:r srul:hasMatchPattern :L ; srul:hasConstructPattern :R .` with no
   type and no mode conforms (probed). The compiler refuses ("is not typed srul:Rule"), so low.
5. **Stale example comments** about this file's terms: `examples/example_rule.trig:100-102` refers
   to a "NonEmptyInterfaceShape warning" that does not exist (SHP-4.20 says I is deliberately not a
   shape); `examples/example_rewrite_rule.trig:91-92` says negative-condition vocabulary "does not
   exist yet" although `srul:hasNegativeCondition` exists. Low.
