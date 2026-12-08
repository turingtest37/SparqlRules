# RB-2 Rule base: variables, datatypes, enumerations and minting

Retrofit specification of how `RuleBase` declares variables, applies `spat:requiresDatatype`
and `spat:oneOf`, and handles IRI templates: which variables are minted, which are verified,
and the `Minted` graph abstraction. Exact refusal texts are in `rulebase-refusals.md` (RB-6).

## Purpose

Variables are RDF individuals, not strings. This part turns their declarations into the tables
the rest of the compiler reads: `var_text`, `text_var`, `literal_vars`, `datatypes`, `enum_text`
and `templates`. It refuses declarations that would match by accident (a misspelt variable
IRI), never match (an empty or ill-typed `oneOf`), or mint ambiguous or relative IRIs. It also
decides, per rule, whether a template variable is minted (written) or verified (read).

## Requirements

### Declaration

- **RB-2.1** [since v0.1.0] A variable is any subject of `spat:variableText` in the default
  graph. Its text is `str(object)`. No `rdf:type` (`spat:SparqlVariable`) is required and the
  text's syntax is not checked: `"x"` without `?` is accepted and written as is. `var_text`
  maps IRI → text. Blank-node subjects count too.
- **RB-2.2** [since v0.1.0] Texts are unique. Walking `var_text` in sorted IRI order, a text
  already seen raises RB-6.20. `text_var` maps text → IRI. `"?x"` and `"$x"` count as
  different texts.
- **RB-2.3** [since v0.1.0] Texts beginning with `?__` are reserved for the compiler. All such
  texts are refused together, as a sorted Python list, by RB-6.21.
- **RB-2.4** [since v0.1.0] Each subject typed `spat:LiteralVariable` must be a declared
  variable (RB-6.22). `literal_vars` maps its text → IRI. In a pattern, a literal-position
  variable is written `"?x"^^spat:var`, and this map is what joins that literal to its
  declaration (RB-3.1).
- **RB-2.5** [since v0.1.0] Variable namespaces. Each declared variable's *namespace* is its
  IRI string with the trailing run of characters other than `/` and `#` removed
  (`re.sub(r"[^/#]*$", "", iri)`). Every IRI in any position of any quad of the dataset is
  checked: subject, predicate, object, and graph name, the default graph's identifier
  included. An IRI that is not a declared variable but whose namespace is a variable namespace
  is a *stray*. All strays are refused together, sorted and joined by `, `, by RB-6.23.
  Variables therefore need a namespace of their own.

### `spat:requiresDatatype`

- **RB-2.6** [since v0.1.0] Each subject of `spat:requiresDatatype` (sorted) is named in
  messages by its text, or by its IRI if it has none. It must be typed `spat:LiteralVariable`
  (RB-6.24). Its single value (`_one`, RB-6.11) must be a `URIRef` (RB-6.25) and must not be in
  `STORE_NORMALIZED` (RB-6.26). `datatypes` maps text → datatype IRI.
- **RB-2.7** [since v0.1.0] `STORE_NORMALIZED` is `xsd:nonPositiveInteger`,
  `negativeInteger`, `long`, `int`, `short`, `byte`, `nonNegativeInteger`, `positiveInteger`,
  `unsignedLong`, `unsignedInt`, `unsignedShort`, `unsignedByte` and `dateTimeStamp`.
- **RB-2.8** [since v0.1.0] `accepted_datatypes(dt)` is `dt` plus every type derived from it
  through `XSD_PARENT`, transitively. `XSD_PARENT` (child → parent) is:
  integer→decimal; nonPositiveInteger→integer; negativeInteger→nonPositiveInteger;
  long→integer; int→long; short→int; byte→short; nonNegativeInteger→integer;
  positiveInteger→nonNegativeInteger; unsignedLong→nonNegativeInteger;
  unsignedInt→unsignedLong; unsignedShort→unsignedInt; unsignedByte→unsignedShort;
  normalizedString→string; token→normalizedString; language→token; NMTOKEN→token;
  Name→token; NCName→Name; ID→NCName; IDREF→NCName; ENTITY→NCName;
  dayTimeDuration→duration; yearMonthDuration→duration; dateTimeStamp→dateTime.
- **RB-2.9** [since v0.1.0] `datatype_test(name)` is the SPARQL test: `isLITERAL(name)` for
  `rdfs:Literal`, otherwise `DATATYPE(name) IN (t1, t2, …)` with the accepted types written by
  `term()` and sorted as strings. `has_datatype(name, value)` is the same test in Python: false
  for a non-literal; true for `rdfs:Literal`; otherwise the literal's datatype (an untyped
  literal counts as `rdf:langString` if it has a language tag, else `xsd:string`) must be
  accepted.

### `spat:oneOf`

- **RB-2.10** [since v0.1.0] Each subject of `spat:oneOf` (sorted) must be a declared variable
  (RB-6.27). Its single value (`_one`) must be `rdf:nil` or a blank node with an `rdf:first`
  (RB-6.28). The list's members are read with `rdflib.collection.Collection`.
- **RB-2.11** [since v0.1.0] The list must not be empty (RB-6.29). Each member must be a
  constant. A blank node, a declared variable IRI or a `^^spat:var` literal raises RB-6.30.
  If the variable has a required datatype, each member must pass `has_datatype` (RB-6.31).
  Members are checked in list order.
- **RB-2.12** [since v0.1.0] A variable with `spat:oneOf` must not also carry
  `spat:iriTemplate` or `spat:isMintedBy` (RB-6.32). This is checked after the members.
  `enum_text` maps text → members, in list order.
- **RB-2.13** [since v0.1.0] Roles, per rule (`_roles`, run only when some variable has a
  `oneOf`). Let *matched* be the item variables plus the variables of the match patterns. Let
  *nac* be the variables of the negative conditions. Let *other* be the variables of R, what
  bindings and filters read, and the slot variables of every template variable that R or a
  negative condition uses. Then `enum_constraints = enum ∩ matched`,
  `enum_generators = (enum ∩ other) − matched`, and
  `enum_nac_only = (enum ∩ nac) − matched − enum_generators`. A `oneOf` variable that the rule
  does not mention gets no role. Generators then count as matched for every later check
  (RB-3.3).
- **RB-2.14** [since v0.1.0] In every match, negative and construct pattern of a rule, a
  `oneOf` variable used as a predicate or as the pattern's graph may list only IRIs. The first
  such variable (sorted by text) with literal members raises RB-6.83. Subject positions are not
  checked.

### Templates

- **RB-2.15** [since v0.1.0] Every subject of `spat:isMintedBy` or `spat:iriTemplate` is
  checked in sorted order. It is not required to be a declared variable. It must carry
  exactly one of the two, counting values (RB-6.33). With `isMintedBy F`, F must have one
  `spat:namespace` and one `spat:localTemplate`: two of either is RB-6.11, a missing one is
  RB-6.34. The template is `str(namespace) + str(localTemplate)`, verbatim. With
  `iriTemplate`, the template is its string.
- **RB-2.16** [since v0.1.0] Slots (`_slots(v)`): each `spat:hasSlot` node must have one
  `spat:slotName` and one `spat:hasSlotValue` (two of either is RB-6.11, missing is
  RB-6.41). The value must be a declared variable (RB-6.42). A name may appear only once
  (RB-6.43). The result maps `str(name)` → value IRI.
- **RB-2.17** [since v0.1.0] Template syntax. The template is split with
  `re.split(r"\{([^{}]*)\}", template)`; odd parts are slot names and even parts literal text.
  These checks run in order:
  1. Each name must fully match `SLOT_NAME = [A-Za-z_][A-Za-z0-9_]*` (RB-6.35).
  2. A `{` or `}` left in literal text is refused (RB-6.36).
  3. The *set* of names must equal the set of slot names (RB-6.37). A slot used twice in the
     template is allowed.
  4. `check_template` (RB-2.18).
  5. Each slot's variable whose `spat:requiresDatatype` is `rdf:langString` is refused
     (RB-6.38).
- **RB-2.18** [since v0.1.0] `check_template(template, parts=None)` is a static method, also
  used for archive templates. It joins the literal parts with `"x"` in place of each slot; the
  result must fully match `ABSOLUTE = [A-Za-z][A-Za-z0-9+.-]*:[^\x00-\x20<>"{}|^`\\]*`
  (RB-6.39). The literal text between two consecutive slots must not fully match
  `ENCODED = [A-Za-z0-9._~%-]*`, and the empty string matches it (RB-6.40). So `{a}{b}`,
  `{a}_{b}` and `{a}%{b}` are refused, and `{a}/{b}` and `{a}:{b}` are accepted.
- **RB-2.19** [since v0.1.0] `templates` maps each template subject → `(template, {slot name:
  slot variable text})`.

### Minted and verified variables (per rule, in `_check`)

- **RB-2.20** [since v0.1.0] Verified. A template variable that appears in a match pattern,
  in any triple position or as the pattern's `srul:inGraph`, is matched, not minted. Every
  slot variable of its template must be in *matched* (item variables plus match-pattern
  variables); otherwise RB-6.70. Such variables are appended to `Rule.verified` in sorted IRI
  order. Emit then keeps a row only if `?v = IRI(CONCAT(...))` of those slots.
- **RB-2.21** [since v0.1.0] Mint candidates (`_mint_candidates(r, bound)`): the template
  variables that appear in R or in a negative condition, in a triple or as the pattern's
  graph, and whose text is not in `bound`, sorted by IRI. After the bindings are ordered
  (RB-3.11), each candidate not in *visible* is minted. Each of its slot variables must be in
  *visible*, meaning matched (generators included) minus folded, plus aggregation outputs,
  plus binding outputs; otherwise RB-6.79. Minted variables are appended to `Rule.minted` and
  only then added to *visible*. So one minted variable cannot feed another's slot, and a
  binding cannot read a minted variable.
- **RB-2.22** [since v0.1.0] A template variable bound only by a `srul:forEach` item, and not
  read by a match pattern, is neither minted nor verified (it is in *matched*).

### Minted graphs (for dependencies and guarding)

- **RB-2.23** [since v0.1.0] `Minted(template)` is a frozen dataclass with equality by
  template. `tokens()` splits the template on `\{[^{}]*\}`: each literal character is a token,
  and each slot is `None`. `could_be(iri)` holds when `str(iri)` fully matches the regex in
  which each slot is `[A-Za-z0-9._~%-]*` (possibly empty) and the other characters are
  escaped literally.
- **RB-2.24** [since v0.1.0] `overlaps(other)` answers whether two templates could mint the
  same IRI. It is a reachability search over position pairs `(i, j)` starting at `(0, 0)`.
  A slot may end (advance past `None`). Two equal literal characters advance together. A slot
  facing a literal character `c` in `_SLOT_CHAR` consumes it. The answer is True if both ends
  are reached together.
- **RB-2.25** [since v0.1.0] `graphs_meet(x, y)` (each a constant IRI, `None` for the default
  graph, `ANY`, or a `Minted`). It is True if `x == y`. It is False if either is `None`
  (otherwise). It is True if either is `ANY`. For two `Minted`, it is `overlaps`. For a
  `Minted` and a constant, it is `could_be`. Two different constants give False.

### Diagnostics

- **RB-2.26** [since vNEXT] The refusal RB-6.70 says where the slots come from (Q-29). Its first
  line is RB-6.70's message, unchanged. Each line after it starts with two spaces; terms are shown as
  *display names*: a variable by its text; an IRI as `prefix:local` under the longest namespace the
  rule files declare in their own `@prefix`/`PREFIX` lines, read from the files' text (rdflib's own
  bindings, and its renaming of a prefix that collides with one of them, play no part; the empty prefix included; on a tie, the first prefix in
  alphabetical order) whose remainder matches `[A-Za-z0-9_][A-Za-z0-9_:.-]*` not ending in
  `.`, otherwise `<iri>`; a literal in N3. The lines, in this order:
  1. `rule {rule IRI}`.
  2. For each match pattern of the rule that reads the variable (in a triple or as its
     `srul:inGraph`), in the rule's order: `read by match pattern {pattern} in {graph}`, where
     *graph* is the constant graph's name, the graph variable's text, or `the default graph`.
  3. `template {template}`: the expanded template of RB-2.19.
  4. One line per slot, in slot-name order, the names and texts left-aligned in columns:
     `slot {name} {text} bound by {sources}`, or `slot {name} {text} NOT BOUND`. A source, here, is
     what puts the text in *matched* (RB-2.20): a match pattern that binds it (`{pattern}`), a
     pattern identifier (`the gist:idText of {pattern} ("{identifier}")`, RB-3.24), or the
     `srul:forEach` item (`the srul:forEach item`); several are joined with `, `.
  5. The *minting rules*: every other rule of the rule base, in load order, with a construct pattern
     that holds the variable (in a triple or as its `srul:inGraph`) and no match pattern that does.
     For each, one line: `minted by {label} ({rule IRI}) in {construct patterns joined ", "}`, then,
     per unbound slot text, `    where {text} comes from {sources}`, sources as in 4 plus
     `binding {node}` (`a binding` when the node is blank), `an aggregation` and, when the minting rule
     does not match the text, `its spat:oneOf` (a generator, RB-2.13) (RB-2.21's *visible*), or
     `    where nothing binds {text}`. With no minting rule, one line instead:
     `no rule here mints {var text}, so it must already be in the data`.
  6. `hint: add to the match a pattern that binds {unbound texts joined ", "}`, followed, when the
     minting rules name patterns as sources of those texts (match patterns or pattern identifiers),
     by `; the rules that mint {var text} use {those patterns, sorted, joined ", "}`.

## Specifications

`templates` value example: `{v:card: ("https://ex/card/{first}/{last}", {"first": "?first",
"last": "?last"})}`.

Mint SPARQL (written by `emit`, listed for completeness):
`BIND(IRI(CONCAT("lit", ENCODE_FOR_URI(STR(?slot)), …)) AS ?v)`. Verify:
`FILTER(?v = IRI(CONCAT(…)))`.

## Errors and warnings

All are `RuleError`. Exact texts: RB-6.20–RB-6.43, RB-6.70, RB-6.79, RB-6.83.

## Usage

```trig
v:id   a spat:SparqlVariable , spat:LiteralVariable ; spat:variableText "?id" ;
       spat:requiresDatatype xsd:string .
v:node a spat:SparqlVariable ; spat:variableText "?node" ;
       spat:iriTemplate "https://example.org/n/{id}" ;
       spat:hasSlot [ a spat:TemplateSlot ; spat:slotName "id" ; spat:hasSlotValue v:id ] .
v:cc   a spat:SparqlVariable ; spat:variableText "?cc" ; spat:oneOf ( ex:FR ex:DE ) .
:Mint_L { v:t ex:id "?id"^^spat:var . }          # binds ?id
:Mint_R { v:t ex:node v:node . }                  # ?node minted from ?id
```

A rule whose match reads `v:node` verifies it instead, and must also bind `?id`.

## Implementation map

| Requirement | File:line | Symbol |
|---|---|---|
| RB-2.1–2.5 | rulebase.py:444–471 | `_load_variables` |
| RB-2.6, 2.7 | rulebase.py:472–487; ns.py:44 | `_load_datatypes`, `STORE_NORMALIZED` |
| RB-2.8 | ns.py:26–56 | `_XSD_PARENT`, `XSD_PARENT`, `accepted_datatypes` |
| RB-2.9 | rulebase.py:496–512 | `datatype_test`, `has_datatype` |
| RB-2.10–2.12 | rulebase.py:514–536 | `_load_enums` |
| RB-2.13, 2.14 | rulebase.py:865–890 | `_roles` |
| RB-2.15–2.19 | rulebase.py:538–604 | `_templates`, `check_template`, `_slots` |
| RB-2.20 | rulebase.py:781–795 | `_check` |
| RB-2.26 | rulebase.py:298–308, 1049–1116 | `declared_namespaces`, `display`, `_sources`, `_holds`, `_unbound_slot` |
| RB-2.21 | rulebase.py:838–846, 892–898 | `_check`, `_mint_candidates` |
| RB-2.23, 2.24 | rulebase.py:52–100 | `Minted` |
| RB-2.25 | rulebase.py:103–118 | `graphs_meet` |

## Testing

| ID | Verified by |
|---|---|
| RB-2.1 | indirectly by all tests |
| RB-2.2, 2.3, 2.4 | none (no test triggers RB-6.20, 6.21, 6.22) |
| RB-2.5 | `tests/test_compile.py::test_misspelt_variable_is_refused`; conformance `refuse/undeclared-variable` |
| RB-2.6 | conformance `requiresDatatype/refuse-resource-variable`; `tests/test_reference_and_vocab.py::test_shapes_and_compiler_agree_on_declarations` (`requiresDatatype xsd:string` on a non-literal variable); RB-6.25: none |
| RB-2.7 | conformance `requiresDatatype/refuse-store-normalized` |
| RB-2.8, 2.9 | conformance `requiresDatatype/derived`, `match`, `langString`, `computed-derived-ok`, `nac-only`, `folded` |
| RB-2.10, 2.11 | conformance `oneOf/refuse-empty`; `test_shapes_and_compiler_agree_on_declarations` (empty list, blank-node member, `spat:var` member, mixed members accepted); `tests/test_examples.py::test_example_is_refused` (`example_rule_invalid.trig`, empty list); RB-6.27, 6.28: none |
| RB-2.11 (datatype) | conformance `oneOf/refuse-member-datatype` |
| RB-2.12 | conformance `oneOf/refuse-template` |
| RB-2.13 | conformance `oneOf/constrain`, `generate`, `nac-only`, `constrain-aggregation`, `generate-aggregation`, `forEach-items` |
| RB-2.14 | conformance `oneOf/refuse-literal-predicate` (predicate); graph position: none |
| RB-2.15 | conformance `mint/isMintedBy`, `mint/iriTemplate`; RB-6.33, 6.34: none |
| RB-2.16 | `tests/test_compile.py::test_slot_value_is_named_by_has_slot_value`; RB-6.41–6.43: none |
| RB-2.17 | conformance `mint/refuse-langstring-slot`; RB-6.35–6.37: none |
| RB-2.18 | `tests/test_reference_and_vocab.py::test_shapes_and_compiler_agree_on_templates` (7 templates, checked against SparqlPatterns' shapes as an independent reference); conformance `mint/refuse-relative-template`, `mint/refuse-unreserved-separator` |
| RB-2.19 | indirectly (`test_slot_value_is_named_by_has_slot_value`) |
| RB-2.20 | conformance `mint/read`, `mint/graph`, `mint/refuse-read-unbound-slot`; `tests/test_compile.py::test_a_minted_graph_is_read_with_a_check_and_written_without_one` |
| RB-2.21 | conformance `mint/iriTemplate`, `nac/minted`, `filterText/reads-minted`; RB-6.79: none |
| RB-2.22 | none |
| RB-2.26 | `tests/test_compile.py::test_an_unbound_slot_says_where_it_comes_from`, `::test_an_unbound_slot_names_every_kind_of_source` (both worked by hand), `::test_an_unbound_slot_with_no_minting_rule`, `::test_a_refusal_names_iris_by_the_prefixes_the_files_declare`; conformance `mint/refuse-read-unbound-slot` (first line); the `srul:forEach` item as a source: none |
| RB-2.23, 2.24, 2.25 | `tests/test_compile.py::test_what_a_template_could_mint` |

## Suspected bugs

- **RB-2.B1** `"?x"` and `"$x"` are accepted as two different variables (rulebase.py:445–450),
  but in SPARQL they are the same variable. Scenario: `v:a` with text `"?x"` and `v:b` with
  text `"$x"`, both used in a rule. It loads, and the compiled query silently joins the two.
  In the same way, `"$__s"` gets past the `?__` reservation and can collide with the
  compiler's `?__s`. A text with no `?`/`$` (`"x"`) compiles to invalid SPARQL (`SELECT
  DISTINCT x`), against the `spat:variableText` definition. Verified by a probe.
- **RB-2.B2** A template on a subject that is not a declared variable crashes with `KeyError`
  instead of a `RuleError` (rulebase.py:543 accepts it; `self.var_text[t]` at rulebase.py:898
  fails). Scenario: `ex:thing spat:iriTemplate "https://x/{id}" ; spat:hasSlot [ … ]` with
  `ex:thing` used as a constant in R → `KeyError: URIRef('…/thing')`. Verified by a probe.
- **RB-2.B3** IRIs with no `/` or `#` cannot be variables (rulebase.py:463–465). The
  namespace of `urn:v:t` is `""`. Every IRI with no `/` or `#` then counts as a stray,
  including rdflib's default-graph identifier `urn:x-rdflib:default`. Scenario: declare
  `<urn:v:t>` → `urn:x-rdflib:default: in the variables' namespace but not a declared
  variable …`. Verified by a probe.
- **RB-2.B4** A `oneOf` with literal members is accepted for a variable used in subject
  position (rulebase.py:882–890 checks only predicate and graph). Scenario: `v:s spat:oneOf
  ("lit" ex:iri)` with R `{ v:s ex:about v:t }` loads. The `"lit"` row produces an ill-formed
  triple, which the runner (`well_formed`) and SPARQL INSERT drop silently. Verified (it
  loads).
- **RB-2.B5** A template variable bound only by a `srul:forEach` item is neither minted nor
  verified (RB-2.22), yet `_graph` treats it as `Minted` (rulebase.py:1024). Its values come
  from data unchecked, so the claim "a graph variable with a template names only graphs it
  could mint" does not hold for it. This is latent today: forEach sets have no order check
  and cannot hold Construct rules, so nothing reads the wrong answer. Low.
- **RB-2.B6** A template whose scheme is a slot passes `ABSOLUTE` (rulebase.py:582), because
  the slot is replaced by `"x"`. Scenario: `"{s}:thing"` is accepted, but a value such as
  `"1a"` or `""` mints the non-IRI `1a:thing` or `:thing`. Low.
- **RB-2.B7** The docs disagree with the code. SparqlPatterns' `spat:hasSlotValue` scopeNote
  says "The value must be bound by the match pattern". The code also accepts slots bound by
  bindings, aggregations, `oneOf` generators and forEach items (RB-2.21), as the
  `srul:hasBinding` scopeNote intends. Doc drift, low.
