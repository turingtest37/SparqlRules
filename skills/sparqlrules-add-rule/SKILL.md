---
name: sparqlrules-add-rule
description: Add, write or change a rule in a SparqlRules app (a directory with sparqlrules.toml and rules/*.trig in the srul:/spat: vocabularies), including chaining a rule onto another rule's output graph, minting IRIs or graphs, negative conditions, rule order, and fixing `sparqlrules check` / compile errors such as "not a declared variable", "which the match does not bind" or "whose output it reads".
---

> Valid for sparqlrules after the move to `srul:`/`spat:` (unreleased, 2026-11-19). The source is
> `SparqlRules/skills/sparqlrules-add-rule/`; `~/.claude/skills/sparqlrules-add-rule` is a symlink to it. Update it in the same
> commit as any interface change it describes (rule R-11).

How to add a rule to a SparqlRules app so that `sparqlrules check` passes and the rule produces
the right triples. Commands run from the app's root, where `sparqlrules.toml` is. `SR` and `PY` are
that app's `.venv/bin/sparqlrules` and `.venv/bin/python`. If the app has a run skill, use its driver to look at the output. If the app has a developer's guide
(e.g. `docs/DevelopersGuide.md`), it has the long version of everything below.

## Work in a scratch copy first

Don't edit the working tree until the rule is right. The user may have rule or data edits in
progress.

```bash
SR=$PWD/.venv/bin/sparqlrules PY=$PWD/.venv/bin/python
S=$(mktemp -d); git ls-files | tar cf - -T - | (cd $S && tar xf -)
cd $S        # edit rules/*.trig here
```

When it passes, apply the same edit to the real tree (or copy the file back if the tree was clean).

## The checklist, for one new rule

1. **Name its input and output graphs.** A chain is rules joined by graphs: a rule reads graphs
   (`srul:inGraph` on its match patterns) and writes them (`srul:inGraph` on its construct
   patterns). A later rule reads those graphs. An unscoped pattern means the *default* graph only.
   To write several graphs from one match, give the rule several construct patterns, one per
   graph (unreleased, `feature/multiple-construct-patterns`): R is their union, every match writes
   all of them, and a minted IRI is the same node in each. Under `_RewriteMode_construct` each one
   needs a constant graph of the rule's own.
   To record which pattern a result came from, give the pattern `gist:idText "its-id"` (beside its
   `srul:inGraph`) and read it in a match pattern with `<pattern> gist:idText "?id"^^spat:var`.
   This is unreleased, on `feature/pattern-id-text`. The compiler answers that triple from the
   rule base, not the data, so every match has `?id` = `"its-id"`, ready for a mint slot. It works
   only in a match pattern; in a construct pattern the same triple is written as data.
2. **Declare every variable** in the variables-only namespace (e.g. `appv:`). A resource variable
   is `a spat:SparqlVariable ; spat:variableText "?x"`. A literal is `a spat:LiteralVariable ;
   spat:variableText "?id" ; spat:requiresDatatype xsd:string`, written `"?id"^^spat:var` in a
   pattern.
3. **Minted IRIs and graphs**: `spat:isMintedBy` a `spat:MintingFunction` (`spat:namespace`,
   `spat:localTemplate "_Thing:{slot}"`) plus one `spat:hasSlot` per `{slot}`. A minted variable
   is minted where R writes it, including as a `srul:inGraph`, and *checked* where L reads it.
   **L must then bind every slot**, for every minted variable in every pattern L uses.
4. **Patterns**: `appp:_SparqlPattern:X a spat:SparqlPattern ; srul:inGraph G .` in the default
   graph, and the triples in a named graph with the same IRI: `appp:_SparqlPattern:X { ... }`.
   A later rule may read an earlier rule's output graph through the *same* pattern that wrote it.
5. **The rule**: `a srul:Rule ; skos:prefLabel ; srul:rewriteMode` (`_RewriteMode_assert` to
   add, `_RewriteMode_rewrite` to replace, `_RewriteMode_construct` for a constant graph that holds
   only this rule's output and is cleared each run) `; srul:strategy srul:Once ;
   srul:hasMatchPattern ... ; srul:hasConstructPattern ...`, and optionally
   `srul:hasNegativeCondition` (a `FILTER NOT EXISTS`).
6. **Order**: one `gist:OrderedMember` per rule (`gist:isMemberOf` the rule set,
   `gist:providesOrderFor` the rule, `gist:sequence n`). A reader must come after its writer.
   Only the first member has `gist:isFirstMemberOf`.
7. **Check, regenerate, check**:
   ```bash
   $SR check | grep -v '^  PASS'      # fix every FAIL (table below)
   $SR golden --write                 # the compiled listing changes with every rule change
   $SR check | tail -1                # N checks: ALL PASS
   $SR compile <ruleset> | sed -n '/^# Rule 2: Publish/,$p'   # your rule's SPARQL: is the WHERE what you meant?
   ```
8. **Look at the output** (with the app's run skill or driver, if it has one).
   Passing `check` proves the rule compiles, not that it is right.
9. **Add a negative case** for the mistake this rule is easiest to break with, in `sparqlrules.toml`.
   `replace` is a literal text swap in the rule file, so copy the `from` text exactly:
   ```toml
   [[ruleset.negative]]
   label = "a match that reads a minted graph without binding its slot"
   replace = ['srul:hasMatchPattern appp:_SparqlPattern:CleanPlanBase, appp:_SparqlPattern:Plans,',
              'srul:hasMatchPattern appp:_SparqlPattern:CleanPlanBase,']
   expect = "which the match does not bind"
   ```
   `$SR check --only negatives` then lists it as `PASS  compiler refuses <label>`.
10. Commit the `.trig`, `golden/`, and `sparqlrules.toml` together. Never hand-edit `golden/` or
    `sparqlrules.lock`.

## Errors and their fixes

Each message is quoted as the compiler prints it.

| `check` says | Cause | Fix |
|---|---|---|
| `<…/var/_Plan_>: in the variables' namespace but not a declared variable (misspelt, or missing its spat:variableText)` | a typo, or a pattern/data IRI put in the variables namespace | fix the name; keep patterns (`appp:`) and data (e.g. `app3:`) out of the variables namespace |
| `Rule 0: Setup: ?ndcx has no spat:LiteralVariable declaration` | `"?x"^^spat:var` whose text matches no declared `spat:variableText` | declare it, or fix the text |
| `terms … undeclared: hasMember` | a `gist:`/`srul:`/`spat:` term that doesn't exist (only those namespaces are checked; your own ontology's terms are not) | use a real gist term, or your own ontology's |
| `the match reads ?plan_base_clean, which is minted from a template, …; but slot plan_id reads ?planId, which the match does not bind` | L reads a minted IRI or graph but nothing in L binds its slot | add to L a pattern that binds the slot, usually the source the writer read. The lines under the message (unreleased, RB-2.26) say which: `slot … NOT BOUND` marks the missing slot, each `minted by <rule>` line is followed by `where ?x comes from <pattern>` (often `the gist:idText of <pattern>`), and the `hint:` line names the patterns those rules use |
| same, for `?planCoveredItem` … `slot ndc` | reusing a whole output pattern pulls in *every* minted variable in it | bind those slots too (add the pattern that binds them), or read through a smaller pattern of your own |
| `runs Rule 2: Publish (sequence 2) no later than Remove … (sequence 3), whose output it reads` | reader ordered before its writer | swap the `gist:sequence` numbers; or, if the two must cascade (each feeds the other), make the set `srul:ToFixpoint` (unreleased): it then accepts a later rule feeding an earlier one through its match patterns, though never through a negative condition or what a rewrite deletes (RB-5.8); such a set runs only through the runner, not `compile --script`. A class read as `?t a ?c` also depends on a rule writing `?t a ex:C` (unreleased, F-1) |
| `runs B (sequence 1) before A (sequence 3), whose output it reads; a srul:ToFixpoint set allows that cascade, but B adds what C reads in a negative condition, so a conclusion drawn on the first pass would stay` (unreleased, RB-6.137) | a cascade (A feeds B, which runs first) feeds a rule reading its output in a negative condition, or a rewrite deleting what another reads; a repeated pass cannot take back C's first conclusion | order the set so that A runs before B (then nothing cascades), or move C into a later rule set |
| `<set>: holds a cascade …; a script cannot, so run it with the runner` (unreleased) | `compile --script` on a `srul:ToFixpoint` set where a later rule feeds an earlier one | run it with `Runner`; or order the set so nothing cascades |
| `uses a \u or \U escape, which some stores decode before they parse the text` (unreleased, RB-6.138) | a `srul:bindText` or `srul:filterText` holds `\u` or `\U` (also `\\u`, an escaped backslash before `u`) | write the character itself, or use an expression tree (`srul:bindExpression`, `srul:filterExpression`) |
| `has a quote that does not close a string` (unreleased, RB-6.136) | a quote in a text that opens a string it never closes | close the string, or use an expression tree |
| `gist:isFirstMemberOf contradicts gist:sequence` | a sequence number lower than the first member's | renumber, or move `isFirstMemberOf` |
| `a Construct rule writes its own graph, … so its construct pattern needs a srul:inGraph naming a constant graph` | Construct mode with a construct pattern (any of them) with no `inGraph` or a variable one | give every construct pattern a constant graph, or use Assert |
| `needs exactly one srul:hasConstructPattern` | a compiler older than `feature/multiple-construct-patterns`, and a rule with two construct patterns | move `.deps/SparqlRules` to that branch (sparqlrules-update-deps), or split the rule into one per output graph, each with the same match |
| `gist:idText is not a property the compiler implements on a pattern` | a compiler older than `feature/pattern-id-text` | move `.deps/SparqlRules` to that branch (sparqlrules-update-deps) |
| `reads the gist:idText of <P>, which declares none` | a match pattern reads `<P> gist:idText …` and P has no identifier | give P `gist:idText "…"` in the default graph |
| `… so the rule could never match` (pattern identifier) | a string that is not P's identifier, or one variable given two different identifiers | use a variable, or the identifier itself; one variable per identifier |
| `negatives FAIL compiler refuses <label>` with a compile error in the message | the rule base itself doesn't compile, so the negative copy fails for the wrong reason | fix the compile error first; the negatives pass again |
| `golden … regenerate: sparqlrules golden --write` | expected after any rule change | `$SR golden --write` |
| `pattern <P> holds a triple term, which SPARQL 1.1 cannot express; use target sparql12 or srl` | an RDF 1.2 triple term (`<<( s p o )>>`, or `<< s p o ~ v:r >>`) under the default target | set `target = "sparql12"` for the ruleset (unreleased, `feature/sparql12-targets`), and run on oxigraph or fuseki |
| `pattern <P> contains a blank node; declare a variable`, for `<< s p o >> ex:q …` | TriG's `<< s p o >>` with no reifier makes the reifier a blank node | name it: `<< s p o ~ v:r >>`, with `v:r` a declared variable, or write `v:r rdf:reifies <<( s p o )>>` |
| `<set>: cannot be compiled to SPARQL-RL:` and a list of reasons | the ruleset has `target = "srl"` (unreleased) and something SPARQL-RL cannot express: named graphs, Rewrite, Construct, archiving, forEach, SPARQL text, a oneOf generator, or an order SPARQL-RL's dependencies disagree with | fix each reason: the table in `sparqlrules-usage` reference ("SPARQL-RL") and `SparqlRules/documentation/sparql-rl.md`; or use `target = "sparql12"` |

## Gotchas

- **A compile error shows up three times**: under `compile`, and again under each negative case.
  Fix the first one and the others go.
- **Reading through the writer's pattern is the simplest chain, but not free**: every minted
  variable in it must have its slots bound by L, and the triples must all be in the graph. If the
  writer's graph doesn't carry a fact the minting needs (say, which participant is the package), the
  reader also needs the pattern that supplies it.
- **A prefix missing from `output_prefixes` is not an error.** The compiled SPARQL just writes
  the full IRI.
- **Construct mode clears its graph each run**, before its first writer, and needs a constant
  graph. To write one graph per item (minted), use Assert.
- **A negative condition reads the store as it is** when the rule runs (negation as failure, a closed
  world). It does not see what an OWL reasoner would entail: materialise inferences before the rules
  run if a condition should see them.
- **A computation that fails writes part of R.** A division by zero (or, on oxigraph, an integer past
  64 bits) leaves the value unbound; the rule still fires and writes R without the triples holding it,
  silently (under `target = "srl"`, SPARQL-RL drops the match instead: F-37). Guard a division with a
  filter tree: `_Function_if( lessThan(?b, 0), true, lessThan(0, ?b) )`. Digits past the 18th, and some
  result datatypes, differ between stores: `SparqlRules/documentation/numeric-model.md`.
- **Triple terms** (RDF 1.2, `target = "sparql12"` or `"srl"`; guide: `SparqlRules/documentation/triple-terms.md`,
  examples: `SparqlRules/examples/triple-terms/`): a variable inside `<<( … )>>` is one of the
  pattern's variables like any other, at any depth, so L binds it and R may use it. A triple term is a
  term, not a triple of the graph: a rule writing `?s ex:said <<( ?a ex:worksFor ?b )>>` writes `ex:said`,
  and does not feed a rule that reads `ex:worksFor`. In a rule file that holds a triple term, write a
  string constant as plain `"x"` and a language tag in lowercase: such a file is read by pyoxigraph,
  which reads `"x"^^xsd:string` as `"x"` and `@EN` as `@en` (TT-1.12).
