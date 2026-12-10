# RB-6 Rule base: every refusal

The complete list of `RuleError`s that `rulebase.py` and `expr.py` raise, with the exact message
format and the condition that triggers it. Each row is a requirement. Placeholders are in
`{braces}`, with these conventions:

- `{label}`: the rule's `skos:prefLabel`, or else its IRI.
- `{set}`: the rule set's label, or `rules` with no set.
- `{q(p)}`: a `srul:`, `spat:` or `gist:` name written with its prefix (`srul:strategy`),
  anything else in N3.
- `{qa(t)}`: the same with `xsd:`, `rdf:`, `rdfs:` prefixes.
- `{n3(x)}`: the N3 form of a term (`"1.5"^^<http://www.w3.org/2001/XMLSchema#decimal>`).
- `{repr(x)}`: Python's `repr` (quotes included).
- An IRI with no other formatting is `str(iri)`, with no angle brackets unless the message shows
  them.

All messages are raised as `RuleError` (a `ValueError`), level *error*. Nothing in this area
emits a warning. Run-time refusals raised by `run.py` and `emit.script` are not listed here.

## Purpose

To fix the exact text of each refusal, so that tests, the conformance suite (`expect_error`
substrings) and application `negatives` can match them, and so that a rebuild refuses the same
inputs with the same words.

## Requirements

Rows RB-6.1 to RB-6.109 carry `[since v0.1.0]`, and the Targets rows `[since vNEXT]`. "Stage" refers to the construction order (RB-1.10). Within a
stage, rows are listed in the order the code tests them.

### Files, options, run time

| ID | Stage | Condition | Message |
|---|---|---|---|
| RB-6.1 [since v0.1.0] | `archive_stamp(now)` (run time, `emit.archive_text`) | `now.tzinfo is None` | `the run's time must say its time zone (a naive datetime is ambiguous)` |
| RB-6.2 [since v0.1.0] | reference | a reference file fails to parse | `{path}: not valid reference data: {exception}` |
| RB-6.3 [since v0.1.0] | parse | a rule file fails to parse as TriG | `{path}: not valid TriG: {exception}` |
| RB-6.4 [since v0.1.0] | dialect | `dialect` not in `DIALECTS` | `unknown dialect {repr(dialect)}: use one of generic, allegrograph, jena` |

### Rule set and steps

| ID | Stage | Condition | Message |
|---|---|---|---|
| RB-6.5 [since v0.1.0] | rule sets | more than one subject typed `srul:RuleSet` | `{n} srul:RuleSets declared; a rule base has at most one` |
| RB-6.6 [since v0.1.0] | steps, no rule set | a rule may write an archiving rule's source (RB-4.13) | `{archive label}: archives <{source}>, which {writer labels joined by ", "} write(s); whether the copy is taken before or after them must be declared, in a srul:RuleSet` |
| RB-6.7 [since v0.1.0] | steps | two archiving rules share a template string | `two archiving rules share the template {template}, so in one run they would write the same graph` |
| RB-6.8 [since v0.1.0] | archives | `srul:archivesGraph` missing, not an IRI, or a declared variable | `{label}: srul:archivesGraph must name a constant graph by its IRI` |
| RB-6.9 [since v0.1.0] | archives | no `srul:archiveIriTemplate` | `{label}: an archiving rule needs a srul:archiveIriTemplate` |
| RB-6.10 [since v0.1.0] | archives | the slot names are not exactly `["timestamp"]` | `{label}: srul:archiveIriTemplate {template} must have exactly one slot, {timestamp}` (the last `{timestamp}` is literal text) |

### Single values, integers, strategies

| ID | Stage | Condition | Message |
|---|---|---|---|
| RB-6.11 [since v0.1.0] | any `_one` | two or more values for a single-valued property (RB-1.11) | `{label or subject}: {n} values for {q(p)}, which takes one`. The labels passed are: the rule or set label (strategy, maxIterations); `pattern {iri}` (inGraph); the variable text or IRI (requiresDatatype, oneOf); `str(slot variable)` (requiresDatatype of a slot's variable); `minting function {iri}`; `a spat:TemplateSlot of {var iri}`; the archive label |
| RB-6.12 [since v0.1.0] | `_integer` | not an `xsd:integer` literal (a boolean, decimal, `xsd:int`, string or IRI) | `{label}: {what} must be an xsd:integer, not {n3(v)}`. `what` is `srul:maxIterations`, or `gist:sequence of {membership}` with `{label}` the set's label |
| RB-6.13 [since v0.1.0] | `_integer` | below `least` (1 for maxIterations) | `{label}: {what} must be at least {least}, not {value}` |
| RB-6.14 [since v0.1.0] | `_strategy` | a strategy other than `srul:Once` or `srul:ToFixpoint` | `{label}: unknown srul:strategy {strategy IRI}` |
| RB-6.15 [since v0.1.0] | `_strategy` | `srul:ToFixpoint` with no `srul:maxIterations` | `{label}: srul:ToFixpoint needs a srul:maxIterations` |
| RB-6.16 [since v0.1.0] | `_strategy` | `srul:Once` (or the default) with `srul:maxIterations` | `{label}: srul:maxIterations is only read under srul:ToFixpoint` |

### Vocabulary terms

| ID | Stage | Condition | Message |
|---|---|---|---|
| RB-6.17 [since v0.1.0] | terms | a subject has a rule-only property (RB-1.13) and is not typed `srul:Rule`, or has `srul:archivesGraph` / `archiveIriTemplate` and is not typed `srul:ArchivingRule` | `{subject} has {q(p)} but is not typed {srul:Rule or srul:ArchivingRule}, so it would never run` |
| RB-6.18 [since v0.1.0] | terms | `spat:instructionText` or `gist:precedesDirectly` on a node of a known kind | `{node} (a {kinds joined " and "}): {q(p)} {reason}`. The reasons are given in RB-1.15 |
| RB-6.19 [since v0.1.0] | terms | any other `srul:`/`spat:`/`gist:` property not implemented for the node's kinds | `{node} (a {kinds joined " and "}): {q(p)} is not a property the compiler implements on a {kinds joined " or "}; it would be ignored` |

### Variables, datatypes, enumerations

| ID | Stage | Condition | Message |
|---|---|---|---|
| RB-6.20 [since v0.1.0] | variables | two variables have the same text | `two variables share the text {text}: {first iri} and {second iri}` (in sorted IRI order) |
| RB-6.21 [since v0.1.0] | variables | some texts start with `?__` | `{sorted list repr}: variable names starting ?__ are the compiler's`, for example `['?__x']: …` |
| RB-6.22 [since v0.1.0] | variables | typed `spat:LiteralVariable` with no `spat:variableText` | `{iri} is a spat:LiteralVariable with no spat:variableText` |
| RB-6.23 [since v0.1.0] | variables | IRIs in a variable namespace that are not declared (RB-2.5) | `{sorted IRIs joined ", "}: in the variables' namespace but not a declared variable (misspelt, or missing its spat:variableText)` |
| RB-6.24 [since v0.1.0] | datatypes | `spat:requiresDatatype` on a subject not typed `spat:LiteralVariable` | `{text or iri}: only a spat:LiteralVariable carries spat:requiresDatatype; a resource variable stands for a node, which has no datatype` |
| RB-6.25 [since v0.1.0] | datatypes | the value is not an IRI | `{text}: spat:requiresDatatype must name a datatype IRI, not {n3(value)}` |
| RB-6.26 [since v0.1.0] | datatypes | the value is in `STORE_NORMALIZED` | `{text} requires {qa(dt)}, which some stores report as its base type (pyoxigraph says xsd:integer for an xsd:int), so it would match on one store and not another; require the base type` |
| RB-6.27 [since v0.1.0] | enums | `spat:oneOf` on an undeclared subject | `{iri} has spat:oneOf but is not a declared variable` |
| RB-6.28 [since v0.1.0] | enums | the value is neither `rdf:nil` nor a blank node with `rdf:first` | `{text}: spat:oneOf must be an rdf:List, not {n3(value)}` |
| RB-6.29 [since v0.1.0] | enums | empty list | `{text}: spat:oneOf is the empty list, so a rule that uses it could never fire` |
| RB-6.30 [since v0.1.0] [changed vNEXT: a triple term too, TT-1.3] | enums | a member is a blank node, a declared variable, a `^^spat:var` literal or a triple term | `{text}: spat:oneOf member {n3(member)} is not a constant IRI or literal` |
| RB-6.31 [since v0.1.0] | enums | a member fails the variable's required datatype | `{text}: spat:oneOf member {n3(member)} is not a {qa(dt)}, which {text} requires, so it could never match` |
| RB-6.32 [since v0.1.0] | enums | the variable also has `spat:iriTemplate` or `spat:isMintedBy` | `{text} carries both spat:oneOf and a template: one says its value is enumerated, the other that it is minted` |

### Templates

| ID | Stage | Condition | Message |
|---|---|---|---|
| RB-6.33 [since v0.1.0] | templates | the total count of `isMintedBy` and `iriTemplate` values is not 1 | `{iri} must carry exactly one spat:isMintedBy or spat:iriTemplate` |
| RB-6.34 [since v0.1.0] | templates | the minting function lacks `spat:namespace` or `spat:localTemplate` | `minting function {iri} needs one spat:namespace and one spat:localTemplate` |
| RB-6.35 [since v0.1.0] | templates | a slot name does not match `SLOT_NAME` | `{{name}} in {template} is not a Level 1 expression` (braces around the name, for example `{a b} in … is not …`) |
| RB-6.36 [since v0.1.0] | templates | `{` or `}` in literal text | `unbalanced braces in {template}` |
| RB-6.37 [since v0.1.0] | templates | the template's slot names ≠ the `hasSlot` names | `template {template} has slots {sorted list repr}, but {var text or iri} binds {sorted list repr}` |
| RB-6.38 [since v0.1.0] | templates | a slot's variable requires `rdf:langString` | `slot {name} of {var text or iri} reads {slot var text}, an rdf:langString: STR() drops the language tag, so "chat"@en and "chat"@fr would mint one IRI` |
| RB-6.39 [since v0.1.0] | `check_template` | not absolute (RB-2.18) | `template {template} does not expand to an absolute IRI: it needs a scheme (e.g. http:) and no spaces, quotes, angle brackets or braces` |
| RB-6.40 [since v0.1.0] | `check_template` | text between two slots fully matches `ENCODED` | `template {template} separates two slots with {repr(between)}, which can also occur inside an encoded value; separate them with a character ENCODE_FOR_URI escapes, such as '/' or ':'` |
| RB-6.41 [since v0.1.0] | slots | a slot lacks a name or a value | `a spat:TemplateSlot of {var iri} needs a spat:slotName and a spat:hasSlotValue` |
| RB-6.42 [since v0.1.0] | slots | the slot value is not a declared variable | `slot {name} of {var text or iri} names {value}, which is not a declared variable` |
| RB-6.43 [since v0.1.0] | slots | a slot name is repeated | `{var iri} binds slot {name} twice` |

### Pattern identifiers [since vNEXT]

| ID | Stage | Condition | Message |
|---|---|---|---|
| RB-6.110 [since vNEXT] | `_load_pattern_ids` | a pattern has several `gist:idText` | `pattern {iri} has {n} gist:idText values; a pattern has at most one identifier` |
| RB-6.111 [since vNEXT] | `_load_pattern_ids` | the value is not a plain string | `pattern {iri}: gist:idText is {n3(value)}; a pattern's identifier is a plain string` |
| RB-6.112 [since vNEXT] | `_resolve_pattern_ids` | a match pattern reads the identifier of a pattern that has none | `{label}: pattern {part} reads the gist:idText of {P}, which declares none` |
| RB-6.113 [since vNEXT] | `_resolve_pattern_ids` | the object is an IRI | `{label}: pattern {part} reads the gist:idText of {P} into {term}; an identifier is a string: write "?x"^^spat:var or the string itself` |
| RB-6.114 [since vNEXT] | `_resolve_pattern_ids` | a string object that is not the identifier | `{label}: pattern {part} requires the gist:idText of {P} to be {n3(object)}, but it is {n3(id)}, so the rule could never match` |
| RB-6.115 [since vNEXT] | `_resolve_pattern_ids` | the variable requires a datatype the identifier does not have | `{label}: {x} would take the gist:idText of {P}, {n3(id)}, which its spat:requiresDatatype refuses` |
| RB-6.116 [since vNEXT] | `_resolve_pattern_ids` | the variable's `spat:oneOf` does not list the identifier | `{label}: {x} would take the gist:idText of {P}, {n3(id)}, which its spat:oneOf does not list` |
| RB-6.117 [since vNEXT] | `_resolve_pattern_ids` | one variable takes two different identifiers | `{label}: {x} takes the gist:idText of {P1} ({n3(id1)}) and of {P2} ({n3(id2)}), so the rule could never match` |
| RB-6.118 [since vNEXT] | `_resolve_pattern_ids`, `_load_for_each` | an identifier triple in a negative condition or the `srul:forEach` pattern | `{where} reads the gist:idText of {P}; a pattern's identifier is read only in a match pattern`, where `{where}` is `{label}: negative condition {iri}` or `{rule set label}: the srul:forEach pattern` |
| RB-6.119 [since vNEXT] | `_resolve_pattern_ids` | every match triple is an identifier triple | `{label}: its match patterns read only pattern identifiers; L must also read the data` |

### Patterns, members, rule loading

| ID | Stage | Condition | Message |
|---|---|---|---|
| RB-6.44 [since v0.1.0] | `_part` | the named graph is empty | `pattern {iri} is empty (is its named graph spelled the same as its IRI?)` |
| RB-6.45 [since v0.1.0] | `_part` | `srul:inGraph` is a literal not of type `spat:var` | `pattern {iri}: srul:inGraph is the literal {n3(value)}; name the graph by its IRI` |
| RB-6.46 [since v0.1.0] | `_part` | the scope is typed `spat:TabularDataSource` | `pattern {iri}: reading a spat:TabularDataSource needs SERVICE, which this compiler does not implement` |
| RB-6.47 [since v0.1.0] | members | not exactly one `providesOrderFor` and one `sequence` | `membership {membership} needs exactly one gist:providesOrderFor and one gist:sequence` |
| RB-6.48 [since v0.1.0] | members | the ordered node is not a rule or archiving rule | `{membership} orders {node}, which is not a srul:Rule or a srul:ArchivingRule` |
| RB-6.49 [since v0.1.0] | members | no memberships | `{set}: a srul:RuleSet with no members runs nothing` |
| RB-6.50 [since v0.1.0] | members | duplicate sequence | `{set}: two members share a gist:sequence` |
| RB-6.51 [since v0.1.0] | members | the same rule ordered twice | `{set}: a rule is a member twice` |
| RB-6.52 [since v0.1.0] | members | a typed rule or archiving rule is not a member | `{sorted IRIs joined ", "}: a srul:Rule or srul:ArchivingRule that is not a member of {set}, so it would never run; give it a gist:OrderedMember` |
| RB-6.53 [since v0.1.0] | members | the `gist:isFirstMemberOf` subjects ≠ {lowest-sequence membership} | `{set}: gist:isFirstMemberOf contradicts gist:sequence` |
| RB-6.54 [since v0.1.0] | forEach | `forEach` or `orderBy` present but not exactly one of each | `{set}: a srul:forEach set needs exactly one srul:forEach and one srul:orderBy` |
| RB-6.55 [since v0.1.0] | `_load` | not exactly one known `srul:rewriteMode` | `{label}: needs exactly one srul:rewriteMode, one of srul:_RewriteMode_assert, _RewriteMode_rewrite and _RewriteMode_construct (found {modes})`, where `{modes}` is the Python list repr of the URIRefs, or `none` |
| RB-6.56 [since v0.1.0] [changed vNEXT: several are allowed, VOC-1.21] | `_load` | no construct pattern | `{label}: needs at least one srul:hasConstructPattern` |
| RB-6.57 [since v0.1.0] | `_load` | no match pattern | `{label}: needs at least one srul:hasMatchPattern` |
| RB-6.58 [since v0.1.0] | `_load` | an aggregation lacks one of its three properties, or has more | `{label}: a srul:Aggregation needs exactly one aggregateFunction, one aggregatesVariable and one bindsVariable` |
| RB-6.59 [since v0.1.0] | `_load` | the function is not in `AGGREGATES` | `{label}: unknown srul:aggregateFunction {iri}` |
| RB-6.60 [since v0.1.0] | `_load` | a binding's `bindsVariable` count ≠ 1, or the count of `bindExpression` plus `bindText` ≠ 1 | `{label}: binding {node} needs one srul:bindsVariable and exactly one of srul:bindExpression or srul:bindText` |
| RB-6.61 [since v0.1.0] | `_load` | the count of `filterExpression` plus `filterText` ≠ 1 | `{label}: filter condition {node} needs exactly one of srul:filterExpression or srul:filterText` |
| RB-6.62 [since v0.1.0] | `_load` | an aggregating rule is not `srul:Once` | `{label}: a rule that aggregates must be applied srul:Once` |
| RB-6.63 [since v0.1.0] | forEach | the orderBy list is empty (or not a list) | `{set}: srul:orderBy is empty` |
| RB-6.64 [since v0.1.0] | forEach | an orderBy key is undeclared or not a forEach variable | `{set}: srul:orderBy names {key}, which the srul:forEach pattern does not bind` |

### Per-rule checks (`_check`)

| ID | Condition | Message |
|---|---|---|
| RB-6.65 [since v0.1.0] | a blank node in a match, negative or construct pattern | `{label}: pattern {iri} contains a blank node; declare a variable` |
| RB-6.66 [since v0.1.0] | a `"?x"^^spat:var` with no `spat:LiteralVariable` of that text | `{label}: {literal string} has no spat:LiteralVariable declaration` |
| RB-6.67 [since v0.1.0] | the IRI of a `spat:LiteralVariable` used in a pattern | `{label}: {iri} is a declaration; inside a pattern write {text}^^spat:var` |
| RB-6.68 [since v0.1.0] | `require_in_graph` and a pattern with no `srul:inGraph` | `{label}: pattern {iri} has no srul:inGraph; every pattern here is read from or written to a named graph` |
| RB-6.69 [since v0.1.0] | the pattern's scope is a blank node | `{label}: pattern {iri} is in a blank-node graph` |
| RB-6.70 [since v0.1.0] [changed vNEXT: followed by the detail lines of RB-2.26, Q-31] | the match reads a template variable whose slot is not matched | `{label}: the match reads {var text}, which is minted from a template, so each match is checked against it; but slot {name} reads {slot text}, which the match does not bind`, then RB-2.26's lines |
| RB-6.83 [since v0.1.0] | (raised next, in `_roles`) a `oneOf` variable in predicate or graph position has literal members | `{label}: {text} stands for a property or a graph, so it can only be an IRI, but its spat:oneOf lists {literal N3s joined ", "}` |
| RB-6.71 [since v0.1.0] | an aggregation's folded or bound variable is undeclared | `{label}: aggregation names {term}, which is not a declared variable` |
| RB-6.72 [since v0.1.0] | the folded variable is not matched | `{label}: aggregation folds {text}, which the match pattern does not bind` |
| RB-6.73 [since v0.1.0] | a binding's variable is undeclared | `{label}: binding {node} binds {term}, which is not a declared variable` |
| RB-6.74 [since v0.1.0] | a binding's variable is not a `spat:LiteralVariable` | `{label}: binding {node} binds {text}, which is not a spat:LiteralVariable; a binding computes a value, and a computed IRI is what spat:iriTemplate is for` |
| RB-6.75 [since v0.1.0] | a computed variable has a `oneOf` | `{label}: {text} has a spat:oneOf, so its values are enumerated, and is also computed by a binding or an aggregation` |
| RB-6.76 [since v0.1.0] | a computed variable is not fresh | `{label}: {text} is computed by more than one binding or aggregation, or is also matched or minted` |
| RB-6.77 [since v0.1.0] | an aggregation in a rewrite rule | `{label}: a rule that aggregates cannot be a srul:_RewriteMode_rewrite` |
| RB-6.78 [since v0.1.0] | no pending binding has its reads bound | `{label}: binding {node} reads {missing sorted, joined ", "}, which nothing binds before it`, plus ` (or the bindings form a cycle)` when more than one binding is pending |
| RB-6.79 [since v0.1.0] | a minted variable's slot is not visible | `{label}: slot {name} of {var text} reads {slot text}, which nothing before the mint binds` |
| RB-6.80 [since v0.1.0] | a filter reads something not visible | `{label}: filter {node} reads {missing sorted, joined ", "}, which nothing binds` |
| RB-6.81 [since v0.1.0] | R reads something not visible | `{label}: the construct pattern reads {text}, which nothing binds`, plus ` after the aggregation folds it` when folded |
| RB-6.82 [since v0.1.0] | a negative condition is scoped to an unbound graph variable | `{label}: negative condition {iri} is scoped to the unbound graph variable {text}` |

(RB-6.83 is listed where it occurs in the sequence of checks.)

### Construct outputs, forEach, set checks, order

| ID | Condition | Message |
|---|---|---|
| RB-6.84 [since v0.1.0] | a Construct rule's construct pattern (any of them [changed vNEXT]) has no scope, or a variable scope | `{label}: a Construct rule writes its own graph, which it clears and refills on each run, so its construct pattern needs a srul:inGraph naming a constant graph` |
| RB-6.85 [since v0.1.0] | a Construct rule is ToFixpoint | `{label}: a Construct rule computes f(G) once; it cannot be srul:ToFixpoint` |
| RB-6.86 [since v0.1.0] | a Construct rule reads a graph it writes (constant scope; any of its construct patterns' graphs [changed vNEXT]) | `{label}: reads <{g}>, the graph it writes; f(G) is computed from its input` |
| RB-6.87 [since v0.1.0] | another kind of rule writes or deletes in a Construct output (constant scope) | `{label}: writes <{g}>, which holds only the output of Construct rule {construct label}` |
| RB-6.88 [since v0.1.0] | an archiving rule in a forEach set | `{set}: {archive label} is an archiving rule, which copies a graph once per run; it cannot be a member of a srul:forEach set` |
| RB-6.89 [since v0.1.0] | a Construct rule in a forEach set | `{set}: {label} is a Construct rule, which clears and refills its graph once per run; it cannot be a member of a srul:forEach set` |
| RB-6.90 [since v0.1.0] | a forEach member mentions no item variable | `{set}: member {label} mentions none of the item's variables, so it would run against the whole graph once per item` |
| RB-6.91 [since v0.1.0] | a declared order runs a reader no later than its writer, unless the edge is a cascade in a `srul:ToFixpoint` set (RB-5.8) [changed vNEXT, F-16] | `{set}: runs {reader label} (sequence {n}) no later than {writer label} (sequence {m}), whose output it reads` |
| RB-6.137 [since vNEXT] (F-16, RB-5.8) | a cascade in a ToFixpoint set feeds a closed read downstream | `{set}: runs {b label} (sequence {n}) before {a label} (sequence {m}), whose output it reads; a srul:ToFixpoint set allows that cascade, but {x label} {what} what {y label} reads{how}, so a conclusion drawn on the first pass would stay`, where `{what}` is `adds` and `{how}` ` in a negative condition`, or `{what}` is `deletes` and `{how}` empty |
| RB-6.92 [since v0.1.0] | an archiving rule in a ToFixpoint set | `{set}: {archive label} is an archiving rule, which copies a graph once per run; a srul:ToFixpoint set would copy it on every pass` |
| RB-6.93 [since v0.1.0] | a Construct rule in a ToFixpoint set | `{set}: {label} is a Construct rule, which computes f(G) once; a srul:ToFixpoint set would union its output over several passes` |
| RB-6.94 [since v0.1.0] | aggregating rules in a ToFixpoint set | `{set}: a srul:ToFixpoint set re-applies every member, so it cannot hold a rule that aggregates ({labels joined ", "})` |
| RB-6.95 [since v0.1.0] | a dependency cycle (no rule set) | `cyclic rule dependencies: {pending labels joined ", "}` |

### Items (run time, `sort_items` / `normalize_item`)

| ID | Condition | Message |
|---|---|---|
| RB-6.96 [since v0.1.0] | an orderBy key mixes Python types (other than int/Decimal/float) | `srul:orderBy key {key} mixes {sorted type names joined ", "}` |
| RB-6.97 [since v0.1.0] | two items have equal key tuples | `two items tie on srul:orderBy {keys joined ", "} = {Python tuple repr}` |
| RB-6.98 [since v0.1.0] | a given item lacks an item variable | `the item does not bind {missing list repr}` |
| RB-6.99 [since v0.1.0] | a given item's value fails the variable's required datatype | `the item binds {var} to {n3(value)}, but {var} requires {qa(dt)}` |

### Expressions (`expr.py`)

| ID | Condition | Message |
|---|---|---|
| RB-6.136 [since vNEXT] (F-3) | a `"` or `'` left once strings and IRIs are removed (RB-3.18 step 0) | `{label}: {kind} {repr(text)} has a quote that does not close a string` |
| RB-6.138 [since vNEXT] (F-3) | a `\u` or `\U` escape anywhere in the text (RB-3.18 step 0) | `{label}: {kind} {repr(text)} uses a \u or \U escape, which some stores decode before they parse the text; write the character itself` |
| RB-6.100 [since v0.1.0] | `{`, `}`, `;` or `#` outside a string or IRI (the first in that order) | `{label}: {kind} {repr(text)} contains {repr(ch)} outside a string or IRI` |
| RB-6.101 [since v0.1.0] | a prefixed name | `{label}: {kind} {repr(text)} uses a prefixed name; write the full <IRI>` |
| RB-6.102 [since v0.1.0] | unbalanced parentheses | `{label}: {kind} {repr(text)} has unbalanced parentheses` |
| RB-6.103 [since v0.1.0] | starts with FILTER or BIND | `{label}: {kind} {repr(text)} is a clause; write the expression only` |
| RB-6.104 [since v0.1.0] | a `^^spat:var` literal in a tree | `{label}: expression argument {string} names a variable by its text; outside a pattern, name the declared variable by its IRI` |
| RB-6.105 [since v0.1.0] | an IRI in a tree that is not a declared variable | `{label}: expression names {iri}, which is not a declared variable` |
| RB-6.106 [since v0.1.0] | not exactly one `srul:function` and one `srul:args` | `{label}: an expression needs exactly one srul:function and one srul:args` |
| RB-6.107 [since v0.1.0] | the function is not in `ARITY` | `{label}: unknown srul:function {iri}` |
| RB-6.108 [since v0.1.0] | the wrong number of arguments | `{label}: {name} takes {low, or "at least {low}"} argument(s), not {n}`, where `{name}` is the IRI after `_Function_` and `{low}` is used alone when the arity is fixed |
| RB-6.109 [since v0.1.0] | `Expressions.sparql` meets an unknown function (unreachable after RB-6.107) | `unknown function {iri}` |

### Targets (TGT-1, TT-1, SRL-1)

Rows RB-6.120 to RB-6.135 carry `[since vNEXT]` (request Q-7). The stage "target" runs right after
"dialect"; the stage "srl" is the last construction stage (RB-1.10). An `srl` reason (RB-6.125 to
6.135) is never raised alone: every reason found is a line of one RB-6.122. `{set}` is as above;
`{scope}` is the graph in N3 (`<iri>` or `?g`).

| ID | Stage | Condition | Message |
|---|---|---|---|
| RB-6.120 [since vNEXT] | target | `target` not in `TARGETS` | `unknown target {repr(target)}: use one of sparql11, sparql12, srl` |
| RB-6.121 [since vNEXT] | target | `target == "srl"` and `dialect != "generic"` | `the srl target has no dialects: dialect must be generic, not {repr(dialect)}` |
| RB-6.122 [since vNEXT] | srl | any reason RB-6.125 to 6.135 (SRL-1.12) | `{set}: cannot be compiled to SPARQL-RL:` then, per reason, a newline and `  - {reason}` |
| RB-6.123 [since vNEXT] | call | under `srl`, a method that writes SPARQL is called (TGT-1.10), or `compile` is given an item | `{method}() writes SPARQL, and this rule base's target is srl`; for `compile` with an item: `compile() takes no item under the srl target, which has no srul:forEach` |
| RB-6.124 [since vNEXT] | patterns | under `sparql11`, a pattern triple holds a triple term (TT-1.2) | `{label}: pattern {iri} holds a triple term, which SPARQL 1.1 cannot express; use target sparql12 or srl` (for the forEach pattern, `{label}` is `{set}`) |
| RB-6.125 [since vNEXT] | srl | a Rewrite rule | `{label}: a Rewrite deletes what it matched, and SPARQL-RL only adds` |
| RB-6.126 [since vNEXT] | srl | a Construct rule | `{label}: a Construct rule writes a graph of its own, and SPARQL-RL has one graph` |
| RB-6.127 [since vNEXT] | srl | a match, negative or construct pattern with `srul:inGraph` (one per pattern) | `{label}: pattern {iri} is in a named graph ({scope}), and SPARQL-RL has one graph` |
| RB-6.128 [since vNEXT] | srl | an archiving rule step | `{archive label}: an archiving rule copies a graph, and SPARQL-RL has one graph` |
| RB-6.129 [since vNEXT] | srl | the rule set has `srul:forEach` | `{set}: a srul:forEach set runs its members once per item, and SPARQL-RL has no items` |
| RB-6.130 [since vNEXT] | srl | a variable only its `spat:oneOf` binds (one per variable, sorted) | `{label}: {var} takes its values from spat:oneOf alone, and SPARQL-RL has no VALUES` |
| RB-6.131 [since vNEXT] | srl | a `srul:bindText` or `srul:filterText` | `{label}: {kind} {repr(text)} is SPARQL text, which may not be SPARQL-RL; write it as an expression tree` (`{kind}` is `srul:bindText` or `srul:filterText`) |
| RB-6.132 [since vNEXT] | srl | an aggregation whose match has a negative condition (SRL-1.9) | `{label}: aggregates over a match with a negative condition, and a SPARQL-RL GROUP holds no NOT` |
| RB-6.133 [since vNEXT] | srl | R1 depends on R2 ≠ R1 and R2 does not run before R1 (SRL-1.10) | `{R1 label} reads what {R2 label} writes but runs before it, so SPARQL-RL would give it more to read` |
| RB-6.134 [since vNEXT] | srl | a closed dependency of a rule on itself (SRL-1.10) | `{label}: reads its own output {where}, which no SPARQL-RL stratification allows` (`{where}`: `in a negative condition`, `in its aggregation`, or `and is run-once in SPARQL-RL, since it computes a value`) |
| RB-6.135 [since vNEXT] | srl | an open dependency of a rule on itself, and the rule is applied once (SRL-1.10) | `{label}: reads its own output but is applied once; SPARQL-RL would apply it until nothing new is added (make it srul:ToFixpoint)` |

## Specifications

Exceptions that are not `RuleError` (defects, see Suspected bugs):

| Exception | Trigger |
|---|---|
| `KeyError` | a template on a subject that is not a declared variable, used in R or a negative condition |
| `TypeError` | an orderBy key mixing naive and time-zoned `xsd:dateTime` values |
| `ValueError` (rdflib) | a cyclic `rdf:rest` in a list the compiler reads |
| (no exception: the load never finishes) | a cyclic expression tree |

## Errors and warnings

This file is the list. No warnings exist in this area.

## Usage

Matching a refusal in a conformance case uses a substring of the message:

```toml
# validation/conformance/refuse/two-strategies/case.toml
expect_error = "values for srul:strategy"
```

## Implementation map

| Rows | File:line |
|---|---|
| RB-6.1 | rulebase.py:207 |
| RB-6.2, 6.3, 6.4 | rulebase.py:235, 262, 268 |
| RB-6.5 | rulebase.py:280 |
| RB-6.6, 6.7 | rulebase.py:312, 321 |
| RB-6.8–6.10 | rulebase.py:335, 337, 341 |
| RB-6.11–6.16 | rulebase.py:369, 376, 378, 386, 388, 390 |
| RB-6.17–6.19 | rulebase.py:404, 438, 439 |
| RB-6.20–6.23 | rulebase.py:449, 453, 459, 467 |
| RB-6.24–6.26 | rulebase.py:478, 482, 484 |
| RB-6.27–6.32 | rulebase.py:519, 523, 526, 529, 531, 534 |
| RB-6.33–6.38 | rulebase.py:546, 551, 561, 563, 565, 570 |
| RB-6.39, 6.40 | rulebase.py:583, 587 |
| RB-6.41–6.43 | rulebase.py:597, 599, 602 |
| RB-6.44–6.46 | rulebase.py:660, 663, 665 |
| RB-6.47–6.53 | rulebase.py:675, 677, 680, 684, 686, 689, 693 |
| RB-6.54, 6.63, 6.64 | rulebase.py:748, 753, 756 |
| RB-6.55–6.62 | rulebase.py:702, 706, 709, 715, 718, 725, 732, 737 |
| RB-6.65–6.69 | rulebase.py:767, 769, 771, 774, 777 |
| RB-6.70 | rulebase.py:792 |
| RB-6.71–6.77 | rulebase.py:802, 804, 809, 811, 821, 827, 830 |
| RB-6.78 | rulebase.py:910 |
| RB-6.79–6.82 | rulebase.py:843, 854, 858, 862 |
| RB-6.83 | rulebase.py:889 |
| RB-6.84–6.87 | rulebase.py:928, 931, 933, 944 |
| RB-6.88–6.90 | rulebase.py:949, 954, 957 |
| RB-6.91–6.94 | rulebase.py:968, 973, 977, 981 |
| RB-6.95 | rulebase.py:1080 |
| RB-6.96–6.99 | rulebase.py:1102, 1107, 1127, 1130 |
| RB-6.100–6.103 | expr.py:37, 39, 46, 48 |
| RB-6.136, 6.138 | expr.py `check_text`, before RB-6.100 |
| RB-6.137 | rulebase.py `_check_set`, `_cascade` |
| RB-6.104–6.109 | expr.py:73, 76, 80, 82, 86, 136 |
| RB-6.120, 6.121 | rulebase.py `check_target` |
| RB-6.124 | rulebase.py `_refuse_triple_terms` |
| RB-6.122, 6.125–6.135 | srl.py `check`, `reasons`, `step_reasons`, `order_reasons` |
| RB-6.123 | emit.py `_sparql_only`; srl.py `compile` (an item) |

## Testing

Conformance cases live in `validation/conformance/<case>` and are run by
`tests/test_conformance.py::test_case`. Each one matches its `expect_error` as a substring.

| Row | Verified by |
|---|---|
| RB-6.4 | `tests/test_compile.py::test_unknown_dialect_is_refused` |
| RB-6.120, 6.121 | `tests/test_targets.py::test_an_unknown_target_is_refused`, `::test_srl_takes_only_the_generic_dialect` |
| RB-6.123 | `tests/test_srl.py::test_a_method_that_writes_sparql_is_refused`, `::test_compile_one_rule_with_and_without_the_prologue` |
| RB-6.124 | `tests/test_rdfio.py::test_a_rule_file_with_a_triple_term_loads_and_is_refused_under_sparql11`; the `[sparql11]` table of every `tripleTerms/*` result case (CONF-2.15) |
| RB-6.122, 6.125–6.135 | `tests/test_srl.py` (each by its message; SRL-1 Testing) and the `[srl] refuses` expectations of the conformance cases (CONF-3.18) |
| RB-6.6 | `archive/refuse-undeclared-order` |
| RB-6.10 | `archive/refuse-template` |
| RB-6.11 | `refuse/two-strategies` |
| RB-6.12 | `refuse/sequence-not-integer` |
| RB-6.13 | `refuse/max-iterations-not-positive` |
| RB-6.16 | `refuse/max-iterations-once` |
| RB-6.17 | `refuse/untyped-rule` |
| RB-6.18 | `refuse/instruction-text`, `refuse/precedes-directly` |
| RB-6.19 | `refuse/unknown-term`; `tests/test_compile.py::test_slot_value_is_named_by_has_slot_value` |
| RB-6.23 | `refuse/undeclared-variable`; `tests/test_compile.py::test_misspelt_variable_is_refused` |
| RB-6.24 | `requiresDatatype/refuse-resource-variable`; `tests/test_reference_and_vocab.py::test_shapes_and_compiler_agree_on_declarations` |
| RB-6.26 | `requiresDatatype/refuse-store-normalized` |
| RB-6.29 | `oneOf/refuse-empty`; `test_shapes_and_compiler_agree_on_declarations`; `tests/test_examples.py::test_example_is_refused` |
| RB-6.30 | `test_shapes_and_compiler_agree_on_declarations` (blank-node and `spat:var` members) |
| RB-6.31 | `oneOf/refuse-member-datatype` |
| RB-6.32 | `oneOf/refuse-template` |
| RB-6.38 | `mint/refuse-langstring-slot` |
| RB-6.39, 6.40 | `mint/refuse-relative-template`, `mint/refuse-unreserved-separator`; `tests/test_reference_and_vocab.py::test_shapes_and_compiler_agree_on_templates` |
| RB-6.45 | `refuse/literal-in-graph` |
| RB-6.46 | `refuse/tabular-source` |
| RB-6.49 | `refuse/empty-rule-set` |
| RB-6.68 | `tests/test_compile.py::test_require_in_graph` |
| RB-6.70 | `mint/refuse-read-unbound-slot` |
| RB-6.74 | `refuse/bind-resource-variable` |
| RB-6.75 | `oneOf/refuse-computed` |
| RB-6.81 | `refuse/unbound-in-construct` |
| RB-6.83 | `oneOf/refuse-literal-predicate` |
| RB-6.84 | `construct/refuse-no-graph`, `construct/refuse-variable-graph` |
| RB-6.85 | `construct/refuse-fixpoint` |
| RB-6.86 | `construct/refuse-reads-own-output` |
| RB-6.87 | `construct/refuse-other-writer` |
| RB-6.88 | `archive/refuse-forEach` |
| RB-6.89 | `construct/refuse-forEach` |
| RB-6.91 | `order/sequence-refused`, `order/sequence-graphs-refused` |
| RB-6.92 | `archive/refuse-fixpoint-set` |
| RB-6.93 | `construct/refuse-fixpoint-set` |
| RB-6.94 | `refuse/fixpoint-set-aggregation` |
| RB-6.97 | `forEach/tie` |

**These rows have no test:** RB-6.1, 6.2, 6.3, 6.5, 6.7, 6.8, 6.9, 6.14, 6.15, 6.20, 6.21, 6.22,
6.25, 6.27, 6.28, 6.33, 6.34, 6.35, 6.36, 6.37, 6.41, 6.42, 6.43, 6.44, 6.47, 6.48, 6.50, 6.51,
6.52, 6.53, 6.54, 6.55, 6.56, 6.57, 6.58, 6.59, 6.60, 6.61, 6.62, 6.63, 6.64, 6.65, 6.66, 6.67,
6.69, 6.71, 6.72, 6.73, 6.76, 6.77, 6.78, 6.79, 6.80, 6.82, 6.90, 6.95, 6.96, 6.98, 6.99, 6.100,
6.101, 6.102, 6.103, 6.104, 6.105, 6.106, 6.107, 6.108, 6.109.

Per R-3, each needs a test, or a strict expected failure where the current behaviour is a
suspected bug. The application-level `negatives` in `sparqlrules check` are not part of this
repository's tests.

## Suspected bugs

- **RB-6.B1** The refusal table is not complete as a safety net. Four inputs end without a
  `RuleError` (see Specifications): `KeyError` (RB-2.B2), `TypeError` (RB-4.B4), rdflib
  `ValueError` and an endless loop (RB-3.B2).
- **RB-6.B2** RB-6.55 prints a Python list repr. RB-6.19 and RB-6.18 read "a archiving rule".
  RB-6.21 and RB-6.98 print Python list reprs, and RB-6.97 a Python tuple repr. The texts are
  stable, but they expose implementation types. Cosmetic.
