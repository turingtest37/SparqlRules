# EMIT-2. SPARQL generation: updates, dialects, the listing and the script

ID prefix `EMIT-2.` — file 2 of the SPARQL-generation spec. File 1
([`sparql-generation-1-where.md`](sparql-generation-1-where.md), `EMIT-1.`) specifies the WHERE body
these forms wrap. The rule base (modes, steps, Construct outputs, archiving rules) is specified in
the `rulebase-*.md` files beside this one.

## Purpose

Each rule compiles to one SPARQL 1.1 update that stands alone; a rule base compiles to a *listing*
(every step's update, as one request, with a header that says how the rules run) or to a *script*
(one request a store can run as is, with Construct clears, unrolled fixpoints and dated archives).
The update form depends on the rule's mode (assert, rewrite, construct) and on the *dialect*
(generic, jena, allegrograph). The runner does not always run this text: it usually runs the WHERE as
a SELECT (EMIT-1.19) and applies the result itself; it runs the update text only on a backend that
runs updates in the store (Fuseki, or `OxigraphBackend(updates_in_store=True)`). It describes
the retrofit baseline (version 0.1.0).

## Requirements

### Dialects and the prologue

- **EMIT-2.1** [since v0.1.0] [changed vNEXT: dialects apply to the `sparql11` and `sparql12` targets; `srl` takes only `generic`, TGT-1.2] **Dialects.** `RuleBase(..., dialect=)` takes exactly `"generic"` (default),
  `"allegrograph"` or `"jena"` (case-sensitive); anything else is refused (see Errors). The dialect
  changes only: the prologue (allegrograph, EMIT-2.2) and the assert/construct INSERT form (jena,
  EMIT-2.6). Rewrite updates, SELECT queries and the WHERE body are identical in all three, apart from
  the prologue.
- **EMIT-2.2** [since v0.1.0] [changed vNEXT: under the `sparql12` target the prologue starts with a `VERSION` line, EMIT-2.18] **Prologue** (`prologue`): one line `PREFIX <p>: <ns>` per output prefix,
  sorted by prefix name, each ending in a newline. The output prefixes are the prefixes of the rule
  files' default-graph namespace manager whose name is in `output_prefixes` (default
  `("rdf", "rdfs", "owl", "xsd")`; rdflib binds these four itself, so they are always present by
  default). A name in `output_prefixes` that no rule file binds is silently absent. The allegrograph
  dialect then appends exactly:

  ```
  # AllegroGraph: join the patterns in the order written, which the compiler chose (see
  # _join_order). Its own order can start from a pattern with no link to the rest. To
  # another store this is an unused prefix.
  PREFIX franzOption_clauseReorderer: <franz:identity>
  ```

  The prologue is written at the top of every `select()`, `construct()` and `RuleBase.item_query()`
  text, of `compile(..., prologue=True)`, and once per `request()` (EMIT-2.10).

### One rule as an update

- **EMIT-2.3** [since v0.1.0] **`compile(r, item=None, prologue=True, assume=None, fanout=None)`** returns
  the header, then the prologue (when `prologue`), then the update body, with no trailing newline.
  The header lines, in order:
  1. `# <label>` — the rule's `skos:prefLabel`, else its IRI;
  2. `# <<iri>>  (<mode>, <strategy>)` — two spaces before `(`; `<mode>` is `assert`, `rewrite` or
     `construct` (the IRI's text after its last `_`, lower-cased); `<strategy>` is `once` for
     srul:Once, else `to a fixpoint, at most <N> times` with N the rule's srul:maxIterations;
  3. for a Construct rule: `# Construct: <<graph>> holds this output alone; a runner clears it once per
     run, before its first writer (see the listing)`; when it writes several graphs [since vNEXT]:
     `# Construct: <<g1>>, <<g2>> hold this output alone; a runner clears each once per run, before
     its first writer (see the listing)`, the graphs sorted by IRI and joined by `, `;
  4. per computed variable that requires a datatype (`r.typed_outputs`), sorted by name:
     `# The runner refuses a computed ?v that is not a <dt>; a store running this text alone does not
     check it` — `<dt>` as `xsd:`/`rdf:`/`rdfs:` prefixed name, else `<iri>`.

  `item`, `assume` and `fanout` are passed to the WHERE body (EMIT-1.6, 1.7, 1.9).
- **EMIT-2.4** [since v0.1.0] **Assert or Construct, generic/allegrograph, R of one triple** (R in one
  graph, EMIT-2.16 [changed vNEXT]):

  ```
  INSERT {
    <R's triple, GRAPH-wrapped at a 2-space indent>
  }
  WHERE {
    { SELECT DISTINCT <R's variables, sorted, including its graph variable; * if none>
      WHERE {
  <the body lines (EMIT-1), each indented two more spaces>
      } }
    # not already there
    FILTER NOT EXISTS {
      <R's triple, GRAPH-wrapped>
    }
  }
  ```

  The DISTINCT keeps a store that holds duplicate triples (AllegroGraph) from getting copies; the
  `NOT EXISTS` skips triples already there.
- **EMIT-2.5** [since v0.1.0] **Assert or Construct, generic/allegrograph, R of n ≥ 2 triples
  (unpivot):** (R in one graph, EMIT-2.16 [changed vNEXT]; its triples are its one group's) one row
  per (solution, construct triple), each tested on its own:

  ```
  INSERT {
    ?__s ?__p ?__o .                       GRAPH-wrapped when R has a graph
  }
  WHERE {
    # the construct's <n> triples, one row each
    { SELECT DISTINCT [?g ]?__s ?__p ?__o  ?g only when R's graph is a variable
      WHERE {
        <the body lines, indented two more spaces>
        VALUES ?__t { 1 2 ... n }
        BIND(<pick of subjects> AS ?__s)
        BIND(<pick of predicates> AS ?__p)
        BIND(<pick of objects> AS ?__o)
      } }
    # not already there
    FILTER NOT EXISTS {
      ?__s ?__p ?__o .                     GRAPH-wrapped when R has a graph
    }
  }
  ```

  For each position the pick is `IF(?__t = 1, t1, IF(?__t = 2, t2, ... IF(?__t = n-1, t(n-1), tn)))`,
  with `tk` the term text (EMIT-1.1) of that position in R's k-th triple in authored order
  (EMIT-1.4) — `rdf:type` as a term, not `a`; identical terms are still repeated. The four trailing
  lines carry six spaces of indent.
- **EMIT-2.6** [since v0.1.0] **Assert or Construct, jena dialect:** the plain form, since Jena keeps a set
  of quads. R is written as its groups (EMIT-2.16) in order, each GRAPH-wrapped [changed vNEXT]:

  ```
  INSERT {
    <R's triples in authored order, GRAPH-wrapped at a 2-space indent>
  }
  WHERE {
  <the body lines, 4-space indent>
  }
  ```

  No DISTINCT, no `?__` variables, no "not already there".
- **EMIT-2.7** [since v0.1.0] **Rewrite, every dialect** (`_rewrite`, `rewrite_templates`):

  ```
  DELETE {
  <L∖I groups>
  }
  INSERT {
  <R∖I groups>
  }
  WHERE {
  <the body lines, 4-space indent>
  }
  ```

  I, the interface, is the set of `(graph, triple)` pairs that occur identically — same terms,
  variables included, same `srul:inGraph` — in some match pattern and in R. L∖I is the match
  patterns' triples (patterns in sorted IRI order, triples in authored order) that are not in I; R∖I
  likewise for R. Each side is grouped by graph, groups in order of first appearance, each written
  by EMIT-1.3 at a two-space indent, groups separated by a newline. An empty side is written as an
  empty line (`DELETE {` / `` / `}`). There is no DISTINCT and no "not already there" guard. Negative
  conditions are never deleted.
- **EMIT-2.8** [since v0.1.0] **Construct mode** compiles exactly like assert (EMIT-2.4–2.6), with the
  extra header line of EMIT-2.3. Clearing the output graph is not part of the rule's update: it is a
  separate `CLEAR SILENT GRAPH` in the script (EMIT-2.12) and the runner's own step.
- **EMIT-2.9** [since v0.1.0] **An archiving rule** (`archive_text(a, now=None)`), always after the
  header `# <label>` / `# <<iri>>  (archive)`:
  - with no `now`, two comment lines and no operation:
    `# ADD SILENT GRAPH <<source>> TO GRAPH <<template>>, with {timestamp} the run's` /
    `# start, UTC, YYYYMMDDTHHMMSSZ; then <copy> prov:wasDerivedFrom and prov:generatedAtTime.`
  - with `now` (timezone-aware; refused otherwise), two operations:

    ```
    ADD SILENT GRAPH <source> TO GRAPH <target> ;
    INSERT DATA { <target> <http://www.w3.org/ns/prov#wasDerivedFrom> <source> ;
        <http://www.w3.org/ns/prov#generatedAtTime> "YYYY-MM-DDTHH:MM:SSZ"^^<http://www.w3.org/2001/XMLSchema#dateTime> }
    ```

    with `<target>` the template with `{timestamp}` replaced by `now` in UTC as `%Y%m%dT%H%M%SZ`, and the
    literal `now` in UTC as `%Y-%m-%dT%H:%M:%SZ` (seconds, no fraction). Unlike the runner, the text
    does not check that the target graph is new.

- **EMIT-2.19** [since vNEXT] (F-2, Q-27) **Indenting never changes a literal.** Where EMIT-2.4, EMIT-2.5
  and EMIT-2.17 indent the body lines "two more spaces", a line that begins inside a long string
  (`"""…"""` or `'''…'''`, written by EMIT-1.1 for a constant with a line break, or inside a
  `srul:bindText` / `srul:filterText`) is written unchanged: the string is the same in the update as
  in the query the runner sends (`select()`). Every other line is indented as before. Lines are split
  at `\n` only: `textwrap.indent` also split at U+2028, U+2029, U+0085, `\x0b`, `\x0c` and `\x1c` to
  `\x1e`, which a short string may hold, and indented after them inside the string. So a text is
  byte-identical to the one written before this requirement unless it holds a long string with a line
  break, or one of those characters in a string, which it now writes intact (found by the review,
  Q-27). Short strings (`"…"`, `'…'`) cannot hold a line break; an IRI (`<…>`) and a `#` comment cannot
  open a string.

### Many operations as one request

- **EMIT-2.10** [since v0.1.0] **`request(ops)`** joins operations into one SPARQL Update request:
  the prologue (EMIT-2.2), an empty line, then the operations joined by `" ;\n\n"` (the `;` at the end of
  the previous operation's last line, then a blank line), then a final newline. An operation made only
  of comment lines and blank lines (an archive shown without `now`) is not an operation: it is
  prefixed, with a newline, to the next operation; if no operation follows, it is appended after the
  text, separated by a blank line (or alone, if there was no operation at all). So PREFIX
  declarations appear exactly once, before any operation, and no empty operation stands between two
  `;`.
- **EMIT-2.11** [since v0.1.0] **`listing()`** — the compiled listing that `sparqlrules compile` prints
  and the `listing` golden file holds. A header, one comment line each:
  1. with no rule set: `# Execution order, derived from what each rule reads and writes:`;
     with a srul:forEach set: `# Execution order, declared by srul:RuleSet <<set>>,` and
     `# run once per item of its srul:forEach pattern, in order of <?k1, ?k2>:` (orderBy names joined
     by `, `); with a plain rule set: `# Execution order, declared by srul:RuleSet <<set>>` and
     `# and checked against what each rule reads and writes:`;
  2. per step, numbered from 1: `#   <i>. <label>` (archiving rules included);
  3. per Construct output graph, for the first rule (in run order) that clears it:
     `# <<graph>> holds Construct output only: cleared before <label>, its first writer, runs.`;
     graphs in the order of their first writers, and a rule's own graphs in IRI order
     [changed vNEXT: a rule's own graphs came in hash order, which changed between processes (F-32)];
  4. with no forEach: `# Dependencies:` then per dependency edge `#   <a label> -> <b label>` (the
     line stands even with no edges); with a forEach: `# Items:`, then each line of the forEach
     pattern written by EMIT-1.3 at a two-space indent and in authored order, prefixed `#  `, then
     `# Each rule below runs with the item's variables bound.`;
  5. an empty line.

  Then `request()` of: per step, `archive_text(step)` (no `now`) for an archiving rule, else
  `compile(step, prologue=False)` with no item (so a forEach set's item variables are assumed bound,
  EMIT-1.7). The listing does not clear Construct output, repeat a ToFixpoint rule or take an
  archive's copy; its comments say what a runner does there.
- **EMIT-2.12** [since v0.1.0] **`script(item, unroll=1, now=None)`** — one request a store can run
  (`sparqlrules compile --script`, default `--unroll 20`). Per step `i` (from 1, written `%02d`):
  - an archiving rule: `#@op <i>` + newline + `archive_text(step, now)`; with `now=None` the script is
    refused (see Errors);
  - before a rule, per graph it clears that no earlier step cleared, sorted:
    `#@op <i> (clear the Construct output)` + newline + `CLEAR SILENT GRAPH <<g>>`;
  - the rule's `compile(r, item, prologue=False)`, once for srul:Once, else `unroll` times, each
    headed `#@op <i> (repeat <k> of <n>)` (just `#@op <i>` when written once).

  All joined by `request()`. [changed vNEXT: F-16] A rule base whose `srul:ToFixpoint` set holds a
  cascade (RB-5.8) is refused (see Errors): only repeating the whole ordered pass computes it. The rule set's own strategy is not unrolled, and a forEach set is
  compiled for the one `item` given (none: item variables assumed bound, EMIT-1.7).
- **EMIT-2.13** [since v0.1.0] **`sparqlrules compile [RULESET]`** (cli.py) writes to stdout:
  with `--script`, `script(item, unroll=--unroll, now=--now)` where `--now` is ISO 8601 and a trailing
  `Z` means UTC; else with one or more `--item VAR=VALUE`, `request([compile(r, item, prologue=False)
  for r in rb.rules])` — no header, no archiving steps; else `listing()`. Errors print
  `sparqlrules: <message>` on stderr, exit status 2.
- **EMIT-2.14** [since v0.1.0] **`destination(r, item)`**: the IRI text of R's graph — `None` for the
  default graph, the constant's IRI, or the item's value for a graph variable (`KeyError` when the item
  lacks it). When R writes several graphs (EMIT-2.16) it raises `RuleError` `{label}: writes {n}
  graphs; destination() names one` [changed vNEXT]. Nothing in the package calls it (the runner has its own `Runner._destination`).
- **EMIT-2.15** [since v0.1.0] **The runner's use of the text** (for reference; specified with the
  runtime): a rule runs as `compile(r, item-or-None, assume=..., fanout=...)` with the prologue when the
  backend runs updates in the store and the rule is not a counted rewrite, has no typed outputs and is
  not guarded; otherwise as `select(...)`. The item is inlined as VALUES (EMIT-1.6) for an
  aggregation, an in-store update, or a backend that takes no bindings.
- **EMIT-2.16** [since vNEXT] **R's groups** (`construct_groups(r)`, Q-9): the construct patterns in
  IRI order, their triples in authored order (EMIT-1.4), grouped by scope (the `srul:inGraph` term,
  `None` for the default graph) in first-seen order, as `[(scope, [triples])]`. A rule with one
  construct pattern has one group, its scope and triples, so its text is what it was. Two construct
  patterns with the same scope make one group. EMIT-2.4 and 2.5 are the forms for R in one group;
  EMIT-2.17 for R in several. `select` (EMIT-1.19) projects the variables of every group and each
  group's graph variable; the runner instantiates every group (RUN-2.5).
- **EMIT-2.17** [since vNEXT] **Assert or Construct, generic/allegrograph, R in k ≥ 2 groups:** one
  INSERT, the unpivot of EMIT-2.5 over all n of R's triples (group order, then authored order), with
  each group's own columns, so that L is evaluated once:

  ```
  INSERT {
    ?__s1 ?__p1 ?__o1 .                    group 1's three, GRAPH-wrapped when it has a graph
    ...
    ?__sk ?__pk ?__ok .                    group k's
  }
  WHERE {
    # the construct's <n> triples in <k> graphs, one row each
    { SELECT DISTINCT <each group's graph variable, sorted, deduplicated> ?__s1 ?__p1 ?__o1 ... ?__sk ?__pk ?__ok
      WHERE {
        <the body lines, indented two more spaces>
        VALUES ?__t { 1 2 ... n }
        BIND(<group 1's pick of subjects> AS ?__s1)
        BIND(<group 1's pick of predicates> AS ?__p1)
        BIND(<group 1's pick of objects> AS ?__o1)
        ...                                (three BINDs per group, in group order)
      } }
    # not already there, in group j's graph
    FILTER(!BOUND(?__sj) || NOT EXISTS {
      ?__sj ?__pj ?__oj .                  GRAPH-wrapped when group j has a graph
    })
    ...                                    (one per group, in group order)
  }
  ```

  Group j's triples are numbered i..m in the VALUES. Its pick for a position is
  `IF(?__t = i, ti, IF(?__t = i+1, t(i+1), ... IF(?__t = m, tm, ?__unbound)))`: on a row of another
  group the pick is `?__unbound`, a variable nothing binds, so the BIND's expression is an error
  and the column is left unbound (SPARQL 1.1 §18.6, Extend). A template triple with an unbound
  variable is not inserted (§3.1.3 of SPARQL 1.1 Update), so each row writes one triple, in its
  group's graph; and `!BOUND(?__sj)` keeps the rows of other groups, which `NOT EXISTS` over an
  unbound triple would drop. The `#` comment lines, indents and line breaks are as in EMIT-2.5.
  Measured 2026-11-26 on pyoxigraph 0.5.12 and rdflib 7.6.0 (a default-graph group and a named one,
  a triple already there skipped); Fuseki is run through the conformance suite.

### Targets

- **EMIT-2.18** [since vNEXT] **The version line.** Under `target="sparql12"`, `prologue()` returns first
  the line `VERSION "1.2"` when some pattern of the rule base holds a triple term (TT-1), else
  `VERSION "1.2-basic"`; then the PREFIX lines and the allegrograph lines as EMIT-2.2 says (TGT-1.6).
  `prologue(version=False)` leaves the version line out, for a query run by rdflib (RB-4.20). Until
  TT-1.9 is decided, no rule file can hold a triple term (RB-6.3), so the line is always
  `VERSION "1.2-basic"`.
  Under `sparql11` it returns exactly what EMIT-2.2 says (TGT-1.5). Under `srl`, the SPARQL texts of this
  file are not written (TGT-1.10); the SPARQL-RL document is specified in SRL-1.

## Specifications

### Forms by mode and dialect

| Mode | generic, allegrograph | jena |
|---|---|---|
| assert, 1 construct triple | EMIT-2.4 (DISTINCT subquery + NOT EXISTS) | EMIT-2.6 plain INSERT |
| assert, n ≥ 2 triples | EMIT-2.5 (unpivot `?__t`) | EMIT-2.6 plain INSERT |
| construct | as assert, + header line | as assert, + header line |
| rewrite | EMIT-2.7 DELETE/INSERT | EMIT-2.7 (same) |
| archiving rule | EMIT-2.9 | EMIT-2.9 (same) |
| `select()` | EMIT-1.19 | identical text (except allegrograph prologue) |

### Operation header lines in a script

| Line | When |
|---|---|
| `#@op 01` | a Once rule, or an archiving rule |
| `#@op 02 (repeat 3 of 20)` | each copy of a ToFixpoint rule, `n = unroll` > 1 |
| `#@op 02 (clear the Construct output)` | before the first writer of a Construct output |

## Errors and warnings

No warnings. Errors (all `RuleError`, a `ValueError`; the CLI prints `sparqlrules: <message>` and exits 2):

| When | Message |
|---|---|
| unknown dialect (`RuleBase.__init__`) | `unknown dialect 'Jena': use one of generic, allegrograph, jena` |
| `script()` on a rule base whose `srul:ToFixpoint` set holds a cascade (RB-5.8) [since vNEXT, F-16] | `<set>: holds a cascade (a later rule feeds an earlier one), which only repeating the whole pass until nothing changes computes; a script cannot, so run it with the runner` |
| `script()` reaches an archiving rule with `now=None` | `<label>: an archiving rule names its copy from the run's time; pass script(..., now=)` |
| `archive_text`/`script` given a naive datetime | `the run's time must say its time zone (a naive datetime is ambiguous)` |
| item errors (`compile`/`script` with an item) | as EMIT-1 Errors (`the item does not bind [...]`, `the item binds ...`) |

`destination()` raises a bare `KeyError` (not a `RuleError`) when the item lacks R's graph variable.
`--now` with an unparsable value raises an uncaught `ValueError` from `datetime.fromisoformat`.

## Usage

All SPARQL below was produced by running the compiler, not written by hand.

**Construct mode, generic** — `examples/example_rule.trig`:

```trig
:PersonToEmployee rdf:type srul:Rule ;
    srul:hasMatchPattern :PersonToEmployee_L ; srul:hasConstructPattern :PersonToEmployee_R ;
    srul:rewriteMode srul:_RewriteMode_construct .
:PersonToEmployee_R rdf:type spat:SparqlPattern ; srul:inGraph <http://example.org/hr/employees> .
:PersonToEmployee_L { v:_Person_1 rdf:type gist:Person ; gist:isIdentifiedBy v:_ID_1 .
                      v:_ID_1 rdf:type gist:ID ; gist:containedText "?idText"^^spat:var . }
:PersonToEmployee_R { v:_Person_1 rdf:type ex:Employee ; ex:employeeNumber "?idText"^^spat:var . }
```

`RuleBase(["examples/example_rule.trig"]).listing()`:

```sparql
# Execution order, derived from what each rule reads and writes:
#   1. Person to Employee
# <http://example.org/hr/employees> holds Construct output only: cleared before Person to Employee, its first writer, runs.
# Dependencies:

PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>

# Person to Employee
# <http://example.org/rules/PersonToEmployee>  (construct, once)
# Construct: <http://example.org/hr/employees> holds this output alone; a runner clears it once per run, before its first writer (see the listing)
INSERT {
  GRAPH <http://example.org/hr/employees> {
    ?__s ?__p ?__o .
  }
}
WHERE {
  # the construct's 2 triples, one row each
  { SELECT DISTINCT ?__s ?__p ?__o
    WHERE {
      ?_ID_1 a <https://w3id.org/semanticarts/ns/ontology/gist/ID> .
      ?_ID_1 <https://w3id.org/semanticarts/ns/ontology/gist/containedText> ?idText .
      FILTER(DATATYPE(?idText) IN (xsd:ENTITY, xsd:ID, xsd:IDREF, xsd:NCName, xsd:NMTOKEN, xsd:Name, xsd:language, xsd:normalizedString, xsd:string, xsd:token))
      ?_Person_1 <https://w3id.org/semanticarts/ns/ontology/gist/isIdentifiedBy> ?_ID_1 .
      ?_Person_1 a <https://w3id.org/semanticarts/ns/ontology/gist/Person> .
      VALUES ?__t { 1 2 }
      BIND(IF(?__t = 1, ?_Person_1, ?_Person_1) AS ?__s)
      BIND(IF(?__t = 1, rdf:type, <http://example.org/hr/employeeNumber>) AS ?__p)
      BIND(IF(?__t = 1, <http://example.org/hr/Employee>, ?idText) AS ?__o)
    } }
  # not already there
  FILTER NOT EXISTS {
    GRAPH <http://example.org/hr/employees> {
      ?__s ?__p ?__o .
    }
  }
}
```

The same rule with `dialect="jena"`:

```sparql
INSERT {
  GRAPH <http://example.org/hr/employees> {
    ?_Person_1 a <http://example.org/hr/Employee> .
    ?_Person_1 <http://example.org/hr/employeeNumber> ?idText .
  }
}
WHERE {
    ?_ID_1 a <https://w3id.org/semanticarts/ns/ontology/gist/ID> .
    ?_ID_1 <https://w3id.org/semanticarts/ns/ontology/gist/containedText> ?idText .
    FILTER(DATATYPE(?idText) IN (xsd:ENTITY, xsd:ID, xsd:IDREF, xsd:NCName, xsd:NMTOKEN, xsd:Name, xsd:language, xsd:normalizedString, xsd:string, xsd:token))
    ?_Person_1 <https://w3id.org/semanticarts/ns/ontology/gist/isIdentifiedBy> ?_ID_1 .
    ?_Person_1 a <https://w3id.org/semanticarts/ns/ontology/gist/Person> .
}
```

**Rewrite** — `examples/example_rewrite_rule.trig` (I = `?_P a gist:Person`, kept):

```sparql
# Flatten identifier
# <http://example.org/rules/FlattenIdentifier>  (rewrite, once)
DELETE {
  ?_I a <https://w3id.org/semanticarts/ns/ontology/gist/ID> .
  ?_I <https://w3id.org/semanticarts/ns/ontology/gist/containedText> ?idText .
  ?_P <https://w3id.org/semanticarts/ns/ontology/gist/isIdentifiedBy> ?_I .
}
INSERT {
  ?_P <http://example.org/hr/employeeNumber> ?idText .
}
WHERE {
    ?_I a <https://w3id.org/semanticarts/ns/ontology/gist/ID> .
    ?_I <https://w3id.org/semanticarts/ns/ontology/gist/containedText> ?idText .
    FILTER(DATATYPE(?idText) IN (xsd:ENTITY, ...))
    ?_P <https://w3id.org/semanticarts/ns/ontology/gist/isIdentifiedBy> ?_I .
    ?_P a <https://w3id.org/semanticarts/ns/ontology/gist/Person> .
}
```

**An archive shown without the run's time goes with the next operation** —
`examples/example_archiving_rule.trig`, listing body:

```sparql
# Keep yesterday's price list
# <http://example.org/shoprules/KeepPrices>  (archive)
# ADD SILENT GRAPH <http://example.org/shop/graph/prices> TO GRAPH <http://example.org/shop/archive/prices/{timestamp}>, with {timestamp} the run's
# start, UTC, YYYYMMDDTHHMMSSZ; then <copy> prov:wasDerivedFrom and prov:generatedAtTime.
# Publish the price list
# <http://example.org/shoprules/PublishPrices>  (construct, once)
...
```

and `script({}, now=datetime(2026, 10, 24, 22, 15, 30, tzinfo=timezone.utc))`:

```sparql
#@op 01
# Keep yesterday's price list
# <http://example.org/shoprules/KeepPrices>  (archive)
ADD SILENT GRAPH <http://example.org/shop/graph/prices> TO GRAPH <http://example.org/shop/archive/prices/20261024T221530Z> ;
INSERT DATA { <http://example.org/shop/archive/prices/20261024T221530Z> <http://www.w3.org/ns/prov#wasDerivedFrom> <http://example.org/shop/graph/prices> ;
    <http://www.w3.org/ns/prov#generatedAtTime> "2026-10-24T22:15:30Z"^^<http://www.w3.org/2001/XMLSchema#dateTime> } ;

#@op 02 (clear the Construct output)
CLEAR SILENT GRAPH <http://example.org/shop/graph/prices> ;

#@op 02
# Publish the price list
...
```

**A forEach listing header** — `examples/example_for_each_rule_set.trig`:

```sparql
# Execution order, declared by srul:RuleSet <http://example.org/bookingrules/Bookings>,
# run once per item of its srul:forEach pattern, in order of ?arrival:
#   1. Accept a request that fits
#   2. Reject a request that does not fit
# Items:
#    ?_Req a <http://example.org/booking/Request> .
#    ?_Req <http://example.org/booking/arrival> ?arrival .
#    ?_Req <http://example.org/booking/status> <http://example.org/booking/Pending> .
# Each rule below runs with the item's variables bound.
```

## Implementation map

| ID | File | Symbol (lines) |
|---|---|---|
| EMIT-2.1 | `src/sparqlrules/rulebase.py` | `DIALECTS` (239), `RuleBase.__init__` (267–269) |
| EMIT-2.2 | `src/sparqlrules/emit.py`, `rulebase.py` | `Emitter.prologue` (41–51); `DEFAULT_OUTPUT_PREFIXES` (47), `self.prefixes` (270–271) |
| EMIT-2.3 | `src/sparqlrules/emit.py` | `Emitter.compile` (310–324); `RuleBase._q_any` (rulebase.py 489–494) |
| EMIT-2.4, 2.5, 2.6 | `src/sparqlrules/emit.py` | `Emitter._insert` (369–404) |
| EMIT-2.7 | `src/sparqlrules/emit.py` | `Emitter.rewrite_templates` (293–308), `Emitter._rewrite` (360–367) |
| EMIT-2.8 | `src/sparqlrules/emit.py` | `compile` (317–319) |
| EMIT-2.9 | `src/sparqlrules/emit.py` | `Emitter.archive_text` (408–422); `rulebase.archive_stamp`, `Archive.target` |
| EMIT-2.10 | `src/sparqlrules/emit.py` | `Emitter.request` (447–462) |
| EMIT-2.11 | `src/sparqlrules/emit.py` | `Emitter.listing` (473–506); golden use in `check.py` (63–64) |
| EMIT-2.12 | `src/sparqlrules/emit.py` | `Emitter.script` (424–445) |
| EMIT-2.13 | `src/sparqlrules/cli.py` | `main`, the `compile` branch (65–77) |
| EMIT-2.14 | `src/sparqlrules/emit.py` | `Emitter.destination` (464–471) |
| EMIT-2.15 | `src/sparqlrules/run.py` | `Runner._apply` (127–178), `Runner._text` (211–221) |
| EMIT-2.18 | `src/sparqlrules/emit.py` | `Emitter.prologue` (41–51) |

## Testing

| ID | Verified by |
|---|---|
| EMIT-2.1 | `tests/test_compile.py::test_unknown_dialect_is_refused` (`match="unknown dialect"`) |
| EMIT-2.2 | `test_allegrograph_pragma_only_in_its_dialect`; `tests/test_examples.py::test_listing_and_script_are_each_one_request` (PREFIX once and first, all three dialects) |
| EMIT-2.3 | none checks the header text; `test_a_comment_only_step_goes_with_the_next_update` checks only `(archive)` |
| EMIT-2.4 | none executes it in `tests/` without Fuseki; parsed by `test_listing_and_script_are_each_one_request`; executed by every single-triple conformance case only on Fuseki (`$SPARQLRULES_FUSEKI_TEST`, generic run) |
| EMIT-2.5 | `test_jena_dialect_writes_a_plain_insert` (`?__t` present in generic); `test_assert_in_store_counts_only_new_triples[generic]` (runs it on pyoxigraph: adds each triple once) |
| EMIT-2.6 | `test_jena_dialect_writes_a_plain_insert` (no `?__`, no `NOT EXISTS`, no `DISTINCT`, GRAPH and triples in INSERT); `test_assert_in_store_counts_only_new_triples[jena]`; conformance on Fuseki in the jena dialect |
| EMIT-2.7 | `test_rewrite_keeps_the_interface_and_its_graph`; `test_rewrite_runs_in_its_graph`; conformance `rewrite`, `forEach/order` (through `rewrite_templates` in the runner) |
| EMIT-2.8 | conformance `construct/*` (through the runner, not this text) |
| EMIT-2.9 | `test_a_comment_only_step_goes_with_the_next_update` (no `; ;`, parses); `test_listing_and_script_are_each_one_request` (script with `now`, parses). The exact text: none |
| EMIT-2.10 | `test_listing_and_script_are_each_one_request`, `test_a_comment_only_step_goes_with_the_next_update` |
| EMIT-2.11 | `test_listing_and_script_are_each_one_request` (syntax only); `test_listing_orders_a_rules_construct_graphs` (item 3, a rule's graphs in IRI order under several hash seeds); an app's `sparqlrules check` golden stage compares it with its committed file. The header text: none |
| EMIT-2.12 | `test_listing_and_script_are_each_one_request` (syntax only, rule bases without forEach, `unroll=2`); the refusal without `now`: none |
| EMIT-2.13 | none (no CLI test) |
| EMIT-2.14 | none; the several-graphs refusal: `test_multi_construct_python_api` |
| EMIT-2.16 | conformance `multiConstruct/*`; `test_two_construct_patterns_in_one_graph_compile_as_one`; one construct pattern's text unchanged: every example and conformance rule compiled on `develop` `ade8489` and on the branch, all three dialects, identical (2026-11-26, by hand, not a test) |
| EMIT-2.17 | conformance `multiConstruct/*` on Fuseki, generic dialect; on oxigraph with `updates_in_store=True` (`test_multi_construct_generic_update_in_store`); `test_multi_graph_generic_text_shape`; RUN-2.8's sum: `test_in_store_count_sums_every_graph` |
| EMIT-2.15 | `test_assert_in_store_counts_only_new_triples`; conformance on Fuseki; specified and tested with the runtime |
| EMIT-2.18 | `tests/test_targets.py::test_sparql12_is_sparql11_announced_as_1_2_basic`, `::test_sparql11_writes_what_no_target_writes` |

No independent reference exists for the update text: the only references are the conformance
suite's `expected.trig`, reached through the text only on Fuseki.

## Suspected bugs

1. **Fixed in vNEXT (EMIT-2.19, F-2).** **EMIT-2.4/2.5 — the generic INSERT re-indents multi-line literals.** `_insert` indents the WHERE
   body with `textwrap.indent`, which also indents the continuation lines of a `"""..."""` literal
   (EMIT-1.1). A pattern constant `"""line one⏎line two"""` becomes `"line one⏎  line two"`. Verified:
   a match on such a literal finds the row through `select()` (oxigraph: 1 change) but nothing as an
   in-store update (`OxigraphBackend(updates_in_store=True)`: 0); a construct constant with a newline
   in an R of two triples is written by the update as `'line one\n  line two'`. Silent wrong data on
   Fuseki (generic dialect), on in-store oxigraph, and in the listing/script. A multi-line
   `bindText`/`filterText` string (`'''...'''`) is altered the same way. (emit.py:384, 397–398.) High.
2. **EMIT-2.3/2.11 — a multi-line label breaks the SPARQL.** `# <label>` (and the listing's
   `#   <i>. <label>`, the archive header, the dependency lines) put a `skos:prefLabel` containing a
   newline on two lines, the second not a comment. A rule labelled `"""Flag⏎notes"""` gives a listing
   that rdflib's `parseUpdate` refuses (`Expected end of text, found 'notes'`); on Fuseki every run of
   that rule fails. (emit.py:316, 413, 488, 497.) Medium.
3. **EMIT-2.12/2.13 — a script or `--item`-less listing of a forEach set is not a per-item job.**
   `script({})` (and `sparqlrules compile --script` without `--item`) compiles a forEach set's rules
   with the item variables *assumed* bound, but nothing binds them in the script: `forEach/graphs`
   would match every graph through `GRAPH ?from` and insert nothing (`GRAPH ?to` unbound);
   `example_for_each_rule_set.trig` would accept or reject every request at once instead of in arrival
   order. No refusal or warning. With an aggregation rule the listing's "runs with the item's variables
   bound" is also wrong for a store that binds them from outside, since outside bindings do not reach
   the grouped subquery (the runner inlines them for that reason). (emit.py:424–445, 286–289.) Medium.
4. **EMIT-2.13 — `compile --item` drops steps and is ignored without a forEach set.** It compiles
   `rb.rules`, not `rb.steps` (archiving rules vanish), with no header and no Construct clear; on a
   rule base with no forEach set every `--item` is silently ignored (no item variables, so no VALUES).
   (cli.py:73–74.) Low.
5. **EMIT-2.12 — `script()` ignores a srul:ToFixpoint rule set.** Only each rule's own strategy is
   unrolled; a set declared `srul:strategy srul:ToFixpoint` runs one pass in the script, and the
   listing header does not mention the set's strategy either. (emit.py:441.) Low.
6. **EMIT-2.9 — the script's archive merges into an existing copy.** `ADD SILENT` adds to a target
   that already holds triples, where the runner refuses (`already holds triples; an archive is a new
   graph`). Two script runs within the same second merge. (emit.py:420.) Low.
7. **Fixed in vNEXT.** **EMIT-2.11 — the listing's Construct-output lines come in hash order for a rule that writes several
   graphs.** Item 3 of EMIT-2.11 writes one `# <<graph>> holds Construct output only: ...` line per graph, but
   `listing()` takes a rule's graphs from `r.clears`, a `set` (rulebase.py:173, filled at 1028), and iterated it
   unsorted (emit.py:541–545). Since Q-9 (VOC-1.21) a Construct rule may write several graphs, and the order of
   their lines then followed Python's string hashing, which changes from one process to the next unless
   `PYTHONHASHSEED` is fixed. Verified 2026-11-28 on `develop` `a511147`:
   `validation/conformance/multiConstruct/construct-two-graphs` prints `badges` before `staff` under 6 of
   `PYTHONHASHSEED` 0 to 7 and `staff` before `badges` under the other 2. Consequences: `sparqlrules compile`
   output differed between runs; a `listing` golden file (APP-3, `sparqlrules check`'s golden stage, check.py:63–64)
   matched in some runs and not in others, so `sparqlrules golden` and `check` could flip; diffs of compiled
   output across commits showed spurious changes. Results were not affected: the runner clears in sorted order
   (run.py:124, 207), as do `script()` (emit.py:485) and the rule's own header comment (emit.py:332). Before Q-9
   a Construct rule had one graph, so the order could not vary; one graph per rule over several rules follows
   rule order and is stable. No test covered a listing with two graphs from one rule. Medium (F-32).
   Fixed by `sorted(r.clears)` at emit.py:542, which changes the listing only where it was unstable: item 3 of EMIT-2.11 now orders a rule's own graphs by IRI;
   `test_listing_orders_a_rules_construct_graphs` checks it under several `PYTHONHASHSEED` values.
