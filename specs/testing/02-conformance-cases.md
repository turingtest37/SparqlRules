# 2. Conformance cases (CONF-2)

Retrofit spec of the current behaviour, written 2026-10-29 from `validation/conformance/` and
`src/sparqlrules/conformance.py` at the retrofit baseline. How the cases are run and compared is in
[03-conformance-runner.md](03-conformance-runner.md) (CONF-3).

## Purpose

The conformance suite says what each `srul:` term means as runnable cases: a rule base, the data
it runs on, and either the whole dataset expected afterwards or the refusal it must give. It is the
independent reference (the oracle) for rule semantics: `expected.trig` is worked out by hand from
what the rules say, never copied from an engine's output. Any engine for the vocabulary can run
it; the `sparqlrules` compiler runs it on every backend.

## Requirements

- **CONF-2.1** `[since v0.1.0]` A case is any directory under `validation/conformance/` that
  contains a file named `case.toml`; cases are found with `Path.rglob("case.toml")` and sorted by
  path. A case directory may itself contain further case directories (CONF-2.12).
- **CONF-2.2** `[since v0.1.0]` A case directory holds:
  - `case.toml` (CONF-2.3);
  - `rules.trig`: the rule base (patterns as named graphs, variables, rules and rule sets in the
    default graph), read with `RuleBase([d / "rules.trig"], dialect=<dialect>)`;
  - `input.trig`: the data, default graph and named graphs, loaded with
    `Runner.load(<text of input.trig>)`;
  - `expected.trig`: the **whole** dataset after the run (input that survives plus everything
    added), present iff the case does not have `expect_error`. It is read only when the case has
    no `expect_error`.
- **CONF-2.3** `[since v0.1.0]` `case.toml` is TOML (read with `tomllib`). Keys:

  | Key | Type | Required | Meaning |
  |---|---|---|---|
  | `description` | string | by convention (all 95 have it); never read by code | what the case shows |
  | `features` | array of strings | **yes**: missing or empty → FAIL "case.toml lists no features" | features the case needs (CONF-2.5) |
  | `expect_error` | string | no | the case expects a refusal whose message contains this substring; `expected.trig` is then not read |
  | `run_time` | string, ISO 8601 with `Z` or offset | no | passed as `Runner.run(now=...)`; names an archive's copy (`"Z"` is replaced by `"+00:00"` before `datetime.fromisoformat`) |
  | `[history]` | table with `base` (string) | no | [since vNEXT] the case runs with `History(base, clock=<the run_time>)` (CONF-2.13); `run_time` is then required |
  | `[known_failures]` | table: backend name → reason string | no | the case is known to fail on that backend (CONF-3.8) |
  | `[sparql11]` | table with `expect_error` (string) | no | [since vNEXT] under the `sparql11` target the case expects that refusal instead (CONF-2.15) |

  Any other key is ignored without a message (see CONF-2.B1).
- **CONF-2.4** `[since v0.1.0]` `[changed vNEXT: the first entry, F-5]` `[known_failures]` keys are backend names exactly as passed to
  `run_case` (`oxigraph`, `rdflib`, `fuseki`). The dialect is not part of the key. Keys that name
  no backend are ignored. As of 2026-10-29 **no case has a `[known_failures]` table**. Since 2026-11-30 (F-5, CONF-3.3) one has:
  `bindExpression/roundHalfAwayFromZero` on `rdflib`, which types `-ROUND(x)` as `xsd:integer`.
- **CONF-2.5** `[since v0.1.0]` The feature names (`conformance.FEATURES`) are exactly:
  `assert`, `rewrite`, `bindText`, `bindExpression`, `filterText`, `filterExpression`,
  `aggregation`, `mint/iriTemplate`, `mint/isMintedBy`, `mint/read`, `mint/graph`, `nac`,
  `inGraph`, `forEach`, `ToFixpoint`, `ruleSet/sequence`, `refuse`, `order/derived`,
  `check/sequence-dependencies`, `check/variable-namespace`, `oneOf`, `requiresDatatype`,
  `construct`, `archive`, `history` [since vNEXT], `multiConstruct` [since vNEXT], `patternId` [since vNEXT]; plus `fn/<name>` for each `srul:_Function_<name>` in `ns.ARITY`
  (`add`, `and`, `divide`, `if`, `lessThan`, `lessThanOrEqual`, `multiply`,
  `roundHalfAwayFromZero`, `substring`, `subtract`) and `agg/<name>` for each
  `srul:_Aggregate_<name>` in `ns.AGGREGATES` (`sum`, `count`, `min`, `max`, `avg`): 42 names [changed vNEXT: `history` added; `multiConstruct` added, Q-9; `patternId` added, Q-10].
  A case naming any other feature FAILs (CONF-3.2).
- **CONF-2.6** `[since v0.1.0]` `order/derived`, `check/sequence-dependencies` and
  `check/variable-namespace` are an engine's choices, not vocabulary requirements; an engine that
  does not declare them skips those cases. The `sparqlrules` compiler declares every feature
  (`SUPPORTED = frozenset(FEATURES)`), so it never skips.
- **CONF-2.7** `[since v0.1.0]` Authoring rules (README, enforced only by review):
  `expected.trig` is worked out by hand and never copied from an engine's output; data is small
  enough to check by eye and chosen so a plausible wrong reading gives a different answer;
  expected outputs hold **no blank nodes**; numbers may be written in any lexical form of the
  same value.
- **CONF-2.8** `[since v0.1.0]` Every case that expects a result (no `expect_error`) must conform
  to `SparqlPatternsShapes.ttl` (SparqlPatterns) and `SparqlRulesShapes.ttl`. This is checked only
  by `sparqlrules conformance` (CONF-3.10), not by pytest (CONF-3.B2).
- **CONF-2.9** `[since v0.1.0]` A refusal case passes when the engine raises a refusal, at load or
  while running, whose message contains `expect_error` (the `sparqlrules` compiler's wording; an
  engine with other wording checks only that it refuses).
- **CONF-2.10** `[since v0.1.0]` [changed vNEXT: and on every `history/*` case, which use `2026-11-05T12:00:00Z`] `run_time` is given on every `archive/*` case and on no other;
  all use `2026-10-24T22:15:30Z`, so the copy is named `…/20261024T221530Z`.
- **CONF-2.11** `[since v0.1.0]` No `case.toml` or test cites a requirement ID (R-3 asks for it;
  no IDs existed before this retrofit).
- **CONF-2.13** `[since vNEXT]` A case with a `[history]` table runs with
  `Runner(rb, backend, history=History(base, clock=lambda: now))`, `now` being its `run_time`, so
  every record's start and end time is the run time and `expected.trig` can state them. Its
  expected dataset includes the log graph and every added and removed graph (RUN-4.8). Such a case
  names the feature `history`; every `history/*` case has the table, and no other case does. A
  `[history]` table without `run_time` FAILs ("a [history] case needs a run_time").
- **CONF-2.14** `[since vNEXT]` **`[srl]`** (Q-7, SRL-1.14). Every case that expects a result has an
  `[srl]` table saying what the `srl` target does with it, with exactly one of:
  - `expected = "expected.srl"`: a file in the case directory holding the SPARQL-RL document
    (SRL-1.3) **worked out by hand from SRL-1, never copied from compiler output** (as CONF-2.7 says of
    `expected.trig`);
  - `refuses = "<substring>"`: the rule base is refused under `srl` (RB-6.122) with a message
    containing the substring, normally one reason's text;
  - `compiles = true`: it compiles, and no expected text is kept (a smoke check, reported as such).

  A case with `expect_error` whose error RB-1 to RB-6 raise needs no `[srl]` table: under every target
  it must be refused with that error, which comes before the SPARQL-RL checks (TGT-1.11). A case whose
  `expect_error` is raised only when the rules run (by the runner, a backend or the history) has an
  `[srl]` table too, since the `srl` target runs nothing; under `srl` the table replaces `expect_error`,
  as `[sparql11]` does under `sparql11` (CONF-2.15). Found when the tables were written (2026-11-30,
  Q-18): eight such cases, among them `ToFixpoint/limit` and `requiresDatatype/computed-refused`.
- **CONF-2.15** `[since vNEXT]` **`[sparql11]`** (Q-7, TT-1). A case whose rules SPARQL 1.1 cannot
  express (a triple term, TT-1.2) has a table `[sparql11]` with `expect_error`. Run under `sparql11`, the
  case expects that refusal, as if `expect_error` were the case's own; under every other target it is
  run as the rest of `case.toml` says. A case with a top-level `expect_error` has no `[sparql11]` table.
  Every `tripleTerms/*` case that expects a result has one, with RB-6.124's text.
- **CONF-2.12** `[since v0.1.0]` [changed vNEXT: 104 cases at `<feature>/<case>/`, with the eleven `history/*` cases, `assert/copy-graph`, `nac/nac-only-resource-variable` and `rewrite/non-canonical-literals`] Layout as it is: 90 cases sit at `<feature>/<case>/`; 5 sit at
  the feature folder itself (`aggregation`, `filterExpression`, `filterText`, `nac`, `rewrite`),
  and three of those also contain nested cases (`aggregation/ungrouped`,
  `aggregation/ungrouped-empty`, `filterText/reads-minted`, `nac/minted`). The README describes
  only `<feature>/<case>/`.

## Specifications

### Inventory (2026-10-29): 95 cases, 51 with `expected.trig`, 44 with `expect_error`

| Folder | Result cases | Refusal cases (`expect_error` text) |
|---|---|---|
| `ToFixpoint` | converges | limit (`still deriving`) |
| `aggregation` | (root: sum, count, min, max, avg), ungrouped, ungrouped-empty | — |
| `archive` | basic, after-refresh, before-refresh, empty-source | refuse-existing-target (`already holds triples`), refuse-fixpoint-set (`would copy it on every pass`), refuse-forEach (`cannot be a member of a srul:forEach set`), refuse-template (`must have exactly one slot`), refuse-undeclared-order (`must be declared, in a srul:RuleSet`) |
| `assert` | basic | — |
| `bindExpression` | add, arithmetic, compare-and-if, multiply-zero, roundHalfAwayFromZero, substring | — |
| `bindText` | concat | — |
| `construct` | basic, reader-after, refresh, two-writers | refuse-fixpoint (`cannot be srul:ToFixpoint`), refuse-fixpoint-set (`a srul:ToFixpoint set would union`), refuse-forEach, refuse-no-graph and refuse-variable-graph (`needs a srul:inGraph naming a constant graph`), refuse-other-writer and refuse-other-writer-runtime (`which holds only the output of Construct rule`), refuse-reads-own-output (`the graph it writes`) |
| `filterExpression` | (root: lessThan) | — |
| `filterText` | (root), reads-minted | — |
| `forEach` | graphs, order | tie (`tie`) |
| `inGraph` | constant | — |
| `mint` | graph, iriTemplate, isMintedBy, read | refuse-langstring-slot (`rdf:langString`), refuse-read-unbound-slot (`which the match does not bind`), refuse-relative-template (`does not expand to an absolute IRI`), refuse-unreserved-separator (`separates two slots`) |
| `nac` | (root), minted | — |
| `oneOf` | constrain, constrain-aggregation, forEach-items, generate, generate-aggregation, nac-only, predicate-order | refuse-computed (`is also computed`), refuse-empty (`is the empty list`), refuse-literal-predicate (`can only be an IRI`), refuse-member-datatype (`could never match`), refuse-template (`carries both spat:oneOf and a template`) |
| `order` | derived, derived-deletion, sequence, sequence-graphs | sequence-refused and sequence-graphs-refused (`whose output it reads`) |
| `refuse` | — | bind-resource-variable (`which is not a spat:LiteralVariable`), empty-rule-set (`with no members runs nothing`), fixpoint-set-aggregation (`cannot hold a rule that aggregates`), instruction-text (`spat:instructionText is guidance`), literal-in-graph (`srul:inGraph is the literal`), max-iterations-not-positive (`must be at least 1`), max-iterations-once (`only read under srul:ToFixpoint`), precedes-directly (`gist:precedesDirectly is deliberately unsupported`), sequence-not-integer (`must be an xsd:integer`), tabular-source (`needs SERVICE`), two-strategies (`values for srul:strategy`), unbound-in-construct (`nothing binds`), undeclared-variable (`not a declared variable`), unknown-term (`srul:priority is not a property`), untyped-rule (`is not typed srul:Rule`) |
| `requiresDatatype` | computed-derived-ok, derived, folded, forEach-items, langString, match, nac-only | computed-refused (`requires xsd:integer`), refuse-resource-variable (`only a spat:LiteralVariable carries spat:requiresDatatype`), refuse-store-normalized (`some stores report as its base type`) |
| `rewrite` | (root) | — |

Feature tags used per case are listed in the `features` key of each `case.toml`; every one of the
39 feature names has at least one case.

### Observed properties of the reference files

- No `input.trig` or `expected.trig` contains a blank node (`_:` or `[`), checked 2026-10-29.
- The `expected.trig` files are hand-formatted (aligned `@prefix` lines, compact statements, no
  `ns1:` prefixes or rdflib default-graph IRIs that a serializer would write). Nothing records who
  derived each file or how; independence rests on the README rule and review.
- No case has both `expect_error` and `expected.trig`.

## Errors and warnings

Per-case FAIL texts produced by case files themselves (the rest are in CONF-3):

- `case.toml lists no features` — `features` missing or empty.
- `case.toml names unknown features ['<name>', ...]` — sorted list of names not in CONF-2.5.
- A missing `expected.trig` on a case without `expect_error` is **not** reported as a case
  failure: `FileNotFoundError` escapes `run_case` (CONF-3.B4).

## Usage

```toml
description = """Nested trees: ((x - y) * 3) / 2. Dividing integers gives a decimal."""
features = ["assert", "bindExpression", "fn/subtract", "fn/multiply", "fn/divide"]
```

```toml
description = """Two items that tie on srul:orderBy leave the order, and so the result, to chance: refused."""
features = ["forEach"]
expect_error = "tie"
```

```toml
features = ["archive"]
run_time = "2026-10-24T22:15:30Z"

[known_failures]
oxigraph = "pyoxigraph 0.5.11: 0.0 * 0.044 raises an error"
```

## Implementation map

| Piece | Where |
|---|---|
| Feature names | `src/sparqlrules/conformance.py:38–46` (`FEATURES`, `SUPPORTED`) |
| Case reading | `src/sparqlrules/conformance.py:101–122` |
| Suite README | `validation/conformance/README.md` |
| Cases | `validation/conformance/**/case.toml` |

## Testing

`tests/test_conformance.py::test_case` runs every case on every runnable backend (CONF-3.7).
`sparqlrules conformance` runs them and the shapes check (CONF-3.10). No test checks the case files
themselves (unknown keys, missing files, blank nodes, stray `expected.trig` next to
`expect_error`).

## Suspected bugs

- **CONF-2.B1** `src/sparqlrules/conformance.py:101–130`: unknown `case.toml` keys are ignored.
  Scenario: a refusal case written with `expect_eror = "tie"` next to a leftover `expected.trig`
  is silently run as a result case; `run_tme = …` on an archive case silently uses the wall clock
  and fails with a confusing missing-triple message. Unlike a misspelt feature (CONF-2.5), a
  misspelt key cannot be caught. Severity: low.
- **CONF-2.B2** `src/sparqlrules/conformance.py:110`: a misspelt `[known_failures]` key
  (e.g. `oxygraph`) is ignored, so the case FAILs instead of XFAILing; the reverse risk (an entry
  silently covering the wrong engine) does not arise. Severity: low.
- **CONF-2.B3** The README's layout (`<feature>/<case>/`) does not hold for 5 root-level cases
  that contain nested cases (CONF-2.12). Informational.
- **CONF-2.B4** README text "runs the suite on both of its backends" is stale: there are three
  (Fuseki) and a `jena` dialect. Informational.
