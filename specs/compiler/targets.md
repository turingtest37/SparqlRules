# TGT-1. Targets: SPARQL 1.1, SPARQL 1.2, SPARQL-RL

ID prefix `TGT-1.`. The developer's request is Q-7 (2026-11-13). This file says what a *target* is and
how it is chosen. The SPARQL-RL output is in [`srl-generation.md`](srl-generation.md) (SRL-1). Triple
terms in patterns, which only the 1.2 targets accept, are in [`triple-terms.md`](triple-terms.md) (TT-1).
The SPARQL text itself is in EMIT-1 and EMIT-2.

## Purpose

Until now a rule base compiled only to SPARQL 1.1. A *target* is the language the compiled text is
written in:
- `sparql11`, the default, is today's text;
- `sparql12` is the same text announced as SPARQL 1.2, and it allows RDF 1.2 triple terms in patterns;
- `srl` is one SPARQL 1.2 RL rule set (W3C Working Draft 26 November 2026, SRL-1.1).

A target is not a property of the rules: the same rule files compile to any target that can express
them. It is separate from the *dialect* (EMIT-2.1), which adapts SPARQL text to one engine's quirks.
Following Q-7, `srl` refuses a whole rule base it cannot express rather than compiling part of it. It is
compile-only for now, because no SPARQL-RL engine is available to run it.

## Requirements

### The setting

- **TGT-1.1** [since vNEXT] **Targets.** `RuleBase(..., target=)` takes exactly `"sparql11"` (default),
  `"sparql12"` or `"srl"` (case-sensitive), the members of `TARGETS = ("sparql11", "sparql12", "srl")`
  in `rulebase.py` beside `DIALECTS`. Anything else is refused (RB-6.120). The check runs right after
  the dialect check (RB-1.10, stage 3). The value is kept as `RuleBase.target`.
- **TGT-1.2** [since vNEXT] **Target and dialect** (accepted by the developer, 2026-11-14, Q-7).
  - Under `sparql11` and `sparql12`, every dialect is accepted and means what EMIT-2.1 says.
  - Under `srl`, only `"generic"` is accepted, because the dialects only change SPARQL text. Anything else
    is refused (RB-6.121) right after the target check.
- **TGT-1.3** [since vNEXT] **In an application.** `sparqlrules.toml` takes `target` per `[[ruleset]]` or
  under `[defaults]` (APP-3.18), default `"sparql11"`. `RuleSet.rulebase()` passes it to `RuleBase`, and
  an override passed to `rulebase()` wins. As with `dialect`, the value is checked only when the rule
  base is built.
- **TGT-1.4** [since vNEXT] **On the command line.**
  - `sparqlrules compile --target T` overrides the ruleset's setting (CLI-1.25).
  - `sparqlrules conformance --target T` runs the suite for one target (CLI-1.26, CONF-3.16 to 3.18).
  - No other subcommand takes the option. `check` and `golden` use the ruleset's setting (TGT-1.12).

### `sparql11`

- **TGT-1.5** [since vNEXT] **Unchanged.** Under `sparql11`, every text the compiler writes (`compile`,
  `select`, `construct`, `listing`, `script`, `request`, `item_query`, `archive_text`) is byte for byte
  the text the same rule base gave before targets existed. No `VERSION` line is written. A triple term
  in a pattern is refused (RB-6.124, TT-1.2).

### `sparql12`

- **TGT-1.6** [since vNEXT] [changed vNEXT: an item holding a triple term, F-33, Q-16] **The version line** (labels accepted by the developer, 2026-11-14, Q-7). The prologue (EMIT-2.2) starts with one line
  `VERSION "<label>"`. It comes before the `PREFIX` lines and before the allegrograph lines (EMIT-2.18).
  - `<label>` is `1.2` when some pattern of the rule base holds a triple term (TT-1), the `srul:forEach`
    pattern included.
  - `<label>` is also `1.2` in a text that writes a `srul:forEach` item whose value is a triple term
    (bound from the data): `compile(r, item)`, `select(r, item)`, `construct(r, item)` and
    `script(item)`. **Under `sparql11` too**: such a text starts with `VERSION "1.2"`, the one
    `VERSION` line that target writes, since its VALUES row is not SPARQL 1.1 (F-33; the developer's
    choice, Q-16). A text that takes the item as bindings rather than writing it (the rdflib backend,
    RUN-2) has no triple term and is unchanged. [changed vNEXT, Q-19: the rdflib backend writes the item
    into the text for an aggregating rule (RUN-2), and rdflib parses no SPARQL 1.2, so such an item is
    refused there (TGT-1-E3) instead of failing with a parser error.]
  - Otherwise `<label>` is `1.2-basic`.

  The label says the least the text needs. SPARQL 1.2 defines `"1.2-basic"` as 1.2 without triple terms,
  and every 1.1 query also conforms to `"1.2-basic"` (`w3c-sparql12-query.html` §4.4.1). Apart from an
  item holding a triple term, one label holds for the whole rule base, so its texts announce the same
  version. Every text that
  carries the prologue has the line: `select()`, `construct()`, `item_query()`, `compile(...,
  prologue=True)`, and once per `request()` (so `listing()` and `script()` too).
- **TGT-1.7** [since vNEXT] **Same text otherwise.** Apart from the `VERSION` line and the triple terms
  of TT-1, a rule base's `sparql12` text is its `sparql11` text.
- **TGT-1.8** [since vNEXT] **Same results.** A rule base with no triple term gives the same result under
  `sparql12` as under `sparql11` on every backend that runs both. The conformance suite checks this on
  oxigraph, and on Fuseki when it is set (CONF-3.17). A case whose result differs is a finding
  (`specs/FINDINGS.md`), never a loosened comparison (R-3).
- **TGT-1.9** [since vNEXT] **Backends.** This decides which backends run a `sparql12` rule base (BE-1.18).
  - **oxigraph** runs `sparql12` text on both paths (RUN-2): measured with pyoxigraph 0.5.12 on
    2026-11-13 for `VERSION`, the 1.2 built-ins and triple-term patterns and updates.
  - **rdflib** cannot parse any SPARQL 1.2 syntax: rdflib 7.6.0 rejects `VERSION` in queries and updates,
    the 1.2 built-ins and triple terms (measured 2026-11-13). `Runner` therefore refuses an rdflib
    backend for a `sparql12` rule base when it is constructed, before any step runs (TGT-1-E2).
  - **fuseki** is accepted. A Fuseki 5.6.0 server (in memory, `--mem --update`) runs `VERSION` in
    queries sent by POST or GET and in updates, including a `VERSION` line after a `;`, which is how the
    backend joins compiled updates into one request (BE-3.16; measured 2026-11-14).

### `srl`

- **TGT-1.10** [since vNEXT] **What it writes.** Under `srl`:
  - `listing()` returns one SPARQL-RL document for the whole rule base (SRL-1.3);
  - `compile(r, ...)` returns one rule's SPARQL-RL text (SRL-1.13);
  - `select()`, `construct()`, `script()`, `request()`, `item_query()` and `archive_text()` raise
    RB-6.123, because they write SPARQL.
- **TGT-1.11** [since vNEXT] **Refusal of the whole rule base.**
  - The checks of RB-1 to RB-6 run first, unchanged, so a rule base they refuse is refused with the same
    message under every target.
  - Then, as the last construction stage (RB-1.10), the SPARQL-RL checks (SRL-1.10, SRL-1.11) run on
    every step.
  - If any fails, the rule base is refused with one error that lists every reason (RB-6.122), and
    nothing is written.
- **TGT-1.12** [since vNEXT] **Not run.** `Runner` refuses an `srl` rule base when it is constructed
  (TGT-1-E1). `sparqlrules check` builds the rule base with the ruleset's target, so an `srl` ruleset's
  `listing` file (CLI-2.14) holds its SPARQL-RL document. The other check stages are unchanged.

## Specifications

### What each target accepts and writes

| | `sparql11` | `sparql12` | `srl` |
|---|---|---|---|
| dialects | generic, jena, allegrograph | generic, jena, allegrograph | generic only |
| first prologue line | (none) | `VERSION "1.2-basic"`, or `"1.2"` with a triple term | `VERSION "1.2"` (SRL-1.3) |
| triple terms in patterns (TT-1) | refused | accepted | accepted |
| named graphs, Rewrite, Construct, archiving, forEach | accepted | accepted | refused (SRL-1.11) |
| `listing()` | SPARQL Update request | SPARQL Update request | SPARQL-RL document |
| `select`, `construct`, `script`, `request`, `item_query`, `archive_text` | text | text | refused |
| `Runner` with oxigraph / rdflib / fuseki | yes / yes / yes | yes / **refused** / yes | refused |

### SPARQL version labels (`w3c-sparql12-query.html` §4.4.1, WD 12 November 2026)

| Label | Syntax | Written by |
|---|---|---|
| `"1.1"` | SPARQL 1.1 without a `VERSION` | never: the spec discourages it in a `VERSION` line, since it breaks 1.1 parsers needlessly |
| `"1.2-basic"` | SPARQL 1.2 without triple terms | `sparql12`, a rule base with no triple term |
| `"1.2"` | SPARQL 1.2 | `sparql12`, a rule base with a triple term |

Neither pyoxigraph 0.5.12 nor Jena 5.6.0 checks the label: both run `VERSION "9.9"`, and both run
`VERSION "1.1"` followed by 1.2 syntax (measured 2026-11-13). The label tells a reader and a strict
processor what the text needs. It does not make an engine behave differently.

## Errors and warnings

The `RuleError` texts raised while the rule base is built are rows of RB-6 (the complete list):
- RB-6.120: unknown target;
- RB-6.121: `srl` with a dialect;
- RB-6.122: the SPARQL-RL refusal and its reasons;
- RB-6.123: a SPARQL-only method under `srl`;
- RB-6.124: a triple term under `sparql11`.

The runner's refusals (`RuleError`, raised by `Runner.__init__`):

| ID | When | Message |
|---|---|---|
| TGT-1-E1 [since vNEXT] | `rb.target == "srl"` | `the srl target writes SPARQL-RL, which this runner cannot run; build the rule base with target sparql11 or sparql12` |
| TGT-1-E2 [since vNEXT] | `rb.target == "sparql12"` and the backend is rdflib (by name or instance) | `the rdflib backend reads SPARQL 1.1 only; run target sparql12 on oxigraph or fuseki` |
| TGT-1-E3 [since vNEXT] | the rdflib backend would have a rule's text hold a `srul:forEach` item whose value is a triple term (an aggregating rule, RUN-2); raised by `Runner.run` when that rule is applied with that item | `{label}: the item binds {var} to a triple term, which the rdflib backend cannot read in a query; run it on oxigraph or fuseki` |

The command line's refusals are in CLI-1 (CLI-1.25). No warnings.

## Usage

```toml
[[ruleset]]
name = "billing"
rules = ["rules/*.trig"]
target = "sparql12"          # sparql11 (default) | sparql12 | srl
```

```bash
sparqlrules compile billing --target srl > billing.srl
sparqlrules conformance --target sparql12 --backend oxigraph
```

```python
rb = RuleBase(["rules.trig"], target="sparql12")
print(rb.listing())          # starts: VERSION "1.2-basic"
```

## Implementation map

TGT-1.1 to 1.5 are implemented (Phase 1, 2026-11-14), TGT-1.6 to 1.9 (Phase 2, 2026-11-14), and TGT-1.10
to 1.12 (Phase 4, 2026-11-30, Q-18).

| ID | File | Symbol |
|---|---|---|
| TGT-1.1, 1.2 | `src/sparqlrules/rulebase.py` | `TARGETS`, `check_target`, `RuleBase.__init__` |
| TGT-1.3 | `src/sparqlrules/manifest.py` | `SETTINGS`, `RuleSet.target`, `RuleSet.rulebase`, `load` |
| TGT-1.4 | `src/sparqlrules/cli.py`, `conformance.py` | `main`, `conformance.main`, `run_case` |
| TGT-1.5 | (nothing reads the target yet, so the text is unchanged) | |
| TGT-1.6, 1.7 | `src/sparqlrules/emit.py`, `rulebase.py` | `Emitter.prologue`, given only the item variables the text writes (`Emitter.written`); `item_query`, `items` (RB-4.20) |
| TGT-1.8 | `tests/test_conformance.py`, `src/sparqlrules/conformance.py` | `RUNS`; `_run_case` (the rdflib SKIP) |
| TGT-1.9 | `src/sparqlrules/run.py` | `Runner.__init__` (TGT-1-E2) |
| TGT-1.6 (E3) | `src/sparqlrules/run.py` | `Runner._apply` |
| TGT-1.12 | `src/sparqlrules/run.py` | `Runner.__init__` (TGT-1-E1) |
| TGT-1.10 | `src/sparqlrules/emit.py`, `rulebase.py` | `Emitter._sparql_only` (RB-6.123), called by `select`, `construct`, `script`, `request`, `archive_text` and `RuleBase.item_query`; `Emitter.listing`, `Emitter.compile` and `Emitter.prologue` under `srl` |
| TGT-1.11 | `src/sparqlrules/srl.py`, `rulebase.py` | `srl.check`, the last stage of `RuleBase.__init__` (SRL-1) |

Until Phase 4 the feature branch refused `srl` as not implemented yet; that interim refusal is gone.

## Testing

In `tests/test_targets.py` and `tests/test_srl.py`, each test citing its IDs (R-3):

| ID | Test | Reference |
|---|---|---|
| TGT-1.1, 1.2 | `test_targets`, `test_an_unknown_target_is_refused`, `test_srl_takes_only_the_generic_dialect`, `test_the_dialect_is_checked_before_the_target`, `test_srl_is_implemented` | A |
| TGT-1.3, 1.4 | `test_a_manifest_without_target_compiles_to_sparql11`, `test_a_manifest_target_reaches_the_rule_base`, `test_an_override_wins_over_the_manifest`, `test_compile_target_*`, `test_compile_srl_refuses_script_and_item`, `test_conformance_refuses_an_unknown_target_before_any_case` | A |
| TGT-1.5 | `test_sparql11_writes_what_no_target_writes`: for every example and dialect, every text (`listing`, `prologue`, `compile` with and without prologue, `select`, `construct`, `archive_text`, `script` or `item_query`) with `target="sparql11"` equals that with no target, and holds no `VERSION` | A (default vs explicit; that the text equals the previous version's is checked by a diff, since this repository keeps no golden files: on 2026-11-14 every such text of every example, every conformance case and lab-safety, in all three dialects, was identical before and after Phase 1) |
| TGT-1.6, 1.7 | `test_sparql12_is_sparql11_announced_as_1_2_basic` (every example, every dialect: one `VERSION "1.2-basic"` line in each text with a prologue, before its PREFIX lines, after comments only; with it removed, every text is the `sparql11` text), `test_compile_target_sparql12`, `test_items_under_sparql12_run_on_rdflib`; a rule base with a triple term giving `"1.2"`: planned with TT-1 | A |
| TGT-1.8 | `tests/test_conformance.py::test_case[*-oxigraph-sparql12]`, `[*-fuseki-sparql12]` (Fuseki when set): on 2026-11-14, 109 PASS on oxigraph and on a Fuseki 5.6.0 server, and 109 PASS on Fuseki with the `jena` dialect by `sparqlrules conformance` | H |
| TGT-1.9 | `test_the_runner_refuses_rdflib_under_sparql12` (E2), `test_oxigraph_parses_every_sparql12_request`, `test_conformance_target_sparql12` (the rdflib SKIP); `tests/test_fuseki.py::test_sparql12_updates_go_in_one_request` | A |
| TGT-1.12 | `tests/test_srl.py::test_the_runner_refuses_srl` (E1) | A |
| TGT-1.6 (E3) | `tests/test_triple_terms.py::test_rdflib_refuses_a_triple_term_item_written_into_an_aggregation` | H |
| TGT-1.10 | `tests/test_srl.py::test_a_method_that_writes_sparql_is_refused` (six methods), `::test_compile_one_rule_with_and_without_the_prologue`; `tests/test_targets.py::test_compile_target_srl`, `::test_conformance_target_srl`, `::test_an_srl_case_is_checked_by_its_table` (CLI-1.25, CLI-1.26, CONF-3.18) | A |
| TGT-1.11 | SRL-1's tests | see SRL-1 |

## Suspected bugs

None found while writing this. Engines don't check `VERSION` labels (Specifications), so a wrong label
would not be caught by running the text: TGT-1.6 is tested on the text.
