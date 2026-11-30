# Triple terms: rules about statements

RDF 1.2 lets a triple be a term: `<<( d:ann ex:worksFor d:acme )>>` is the statement "Ann works for
Acme", which another triple can talk about. A **reifier** is the usual way to do that: a node that
`rdf:reifies` the triple term, and carries what is said about the statement, such as who said it, how
sure they are, or when it held.

```trig
d:c1 rdf:reifies <<( d:ann ex:worksFor d:acme )>> ;     # the claim
    ex:source d:hr ;                                    # who made it
    ex:confidence 0.99 .                                # how sure they are

<< d:ann ex:worksFor d:acme ~ d:c1 >> ex:source d:hr .  # TriG shorthand for the first two lines
```

The triple term is not in the graph as a triple: the data above says that HR *claims* Ann works for
Acme, not that she does. A rule can read such claims, decide which to believe, and write either the
plain triple or new statements about statements.

SparqlRules compiles patterns holding triple terms to SPARQL 1.2 (`target = "sparql12"`). Worked
examples, with their compiled SPARQL and results: [`examples/triple-terms/`](../examples/triple-terms/).
The exact behaviour is specified in [`specs/compiler/triple-terms.md`](../specs/compiler/triple-terms.md)
(TT-1) and [`specs/compiler/targets.md`](../specs/compiler/targets.md) (TGT-1).

## Turning it on

Set the target for the ruleset, in `sparqlrules.toml`:

```toml
[[ruleset]]
name = "claims"
rules = ["rules/claims.trig"]
target = "sparql12"
```

or `RuleBase(paths, target="sparql12")` from Python, or `sparqlrules compile --target sparql12`.
Under the default target, `sparql11`, a pattern holding a triple term is refused:

```
Accept a claim from a trusted source: pattern http://example.org/claims/rules/AcceptTrusted_L holds a triple term, which SPARQL 1.1 cannot express; use target sparql12 or srl
```

Under `target = "srl"` a rule base with triple terms compiles to SPARQL 1.2 RL as well (compile-only;
a rule whose R holds a triple term with a variable is a SPARQL-RL *run-once* rule, which the order check
takes into account: `specs/compiler/srl-generation.md`, SRL-1.10).

Run it on **oxigraph** or **Fuseki** (Jena 5.6). The rdflib backend reads SPARQL 1.1 only, so it is
refused under `sparql12`. A rule base with no triple term compiles under `sparql12` to the same text as
under `sparql11`, after a `VERSION "1.2-basic"` line.

## Writing patterns

A triple term may be the **object** of a pattern triple, in any kind of pattern: match, negative
condition, construct, and the `srul:forEach` pattern. RDF 1.2 allows it nowhere else.

```trig
:L {
    # long form: the reifier and what it reifies
    v:claim rdf:reifies <<( v:who v:rel v:what )>> ;
        ex:confidence "?confidence"^^spat:var .
}
:L2 {
    # TriG's shorthand for the same: name the reifier with ~
    << v:who v:rel v:what ~ v:claim >> ex:source v:source .
}
:R {
    # a construct pattern may write one too
    v:claim ex:about <<( v:who v:rel v:what )>> .
}
```

- **Variables inside a triple term are the pattern's variables**, at any depth and in any position,
  the predicate included. L binds them, a negative condition reads them, R may write them, and a
  variable with a template is minted where R uses it, inside a triple term or not.
- **A literal variable** (`"?x"^^spat:var`) may be the object of a triple term, as of a pattern triple.
- **Triple terms nest**: `<<( v:a ex:says <<( v:b ex:worksFor v:c )>> )>>`.
- **Name the reifier.** `<< s p o >>` with no `~` makes the reifier a blank node, and a pattern may not
  hold one, under any target:

  ```
  Assert a claim whose source is HR: pattern https://example.org/conformance/rules/Trust_L contains a blank node; declare a variable
  ```

  Write `<< s p o ~ v:r >>` with `v:r` a declared variable, or `v:r rdf:reifies <<( s p o )>>`.
- **Not a constant elsewhere.** A triple term is not a `spat:oneOf` member, a `srul:inGraph`, or an
  expression constant. A variable in the predicate position inside a triple term stands for a property,
  so its `spat:oneOf` may not list a literal.
- **The checks look inside**: an undeclared literal variable, a blank node, or a misspelt variable in
  the variables' namespace is refused inside a triple term as anywhere else, and the empty-interface
  check counts a variable inside one as shared.

## What it means for rule order

A triple term is a term, not a triple of the graph. A rule that writes
`?who ex:said <<( ?who ex:worksFor ?org )>>` writes `ex:said`, and does **not** feed a rule that reads
`ex:worksFor`: nothing in the graph says Ann works anywhere. The dependency check keys on the outer
predicate only; `rdf:reifies` is an ordinary predicate. A predicate variable that occurs only inside a
triple term, as `?rel` above, could be any property, so a rule writing `?who ?rel ?what` comes before
every rule that reads that graph.

## The SPARQL it compiles to

```sparql
VERSION "1.2"
...
      GRAPH <urn:sparqlrules:example:claims:sources> {
        ?claim rdf:reifies <<( ?who ?rel ?what )>> .
      }
```

- The text announces `VERSION "1.2"` when any pattern of the rule base holds a triple term, and
  `"1.2-basic"` otherwise.
- A triple term is written `<<( s p o )>>`, with `a` for `rdf:type`, in WHERE patterns, `NOT EXISTS`,
  INSERT and DELETE templates and CONSTRUCT templates.
- Where the generic dialect writes an R of several triples as one row per triple, a triple term is
  picked with SPARQL 1.2's `TRIPLE` function: `IF(?__t = 1, ex:NeedsReview, TRIPLE(?who, ?rel, ?what))`.
  Jena 5.6.0 evaluates a `<<( ?who … )>>` expression as unbound inside a subquery that does not
  project `?who`, and that INSERT's subquery does not; `TRIPLE(…)` gives the right value on Jena and
  oxigraph alike.
- **A `srul:forEach` item may be a triple term** (a `?t` bound by `?r rdf:reifies ?t`). A text that
  writes such an item into its VALUES row announces `VERSION "1.2"` under every target, `sparql11`
  included, since that row is not SPARQL 1.1. On the rdflib backend the item is passed as a binding,
  not as text, and nothing changes. `RuleBase.items(g)`, which reads items with rdflib, refuses a
  `srul:forEach` pattern holding a triple term; `Runner.items()` reads them through the backend.

## Running

The runner fills the variables inside a triple term from each match, and skips an instantiated triple
that is not legal RDF, inside a triple term too (a literal subject, a predicate that is not an IRI), as
SPARQL skips it in a template. oxigraph stores triple terms natively; Fuseki is sent `<<( … )>>` and its
SPARQL 1.2 JSON results are read back. A history (`Runner(..., history=)`) records quads holding
triple terms like any others.

## How files with triple terms are read

rdflib, which SparqlRules uses as its graph model, cannot parse RDF 1.2 (rdflib 7.6.0). So every TriG,
Turtle, N-Triples and N-Quads file, rule files and data alike, is read by `sparqlrules.rdfio.parse`:

1. **rdflib's own parser first.** A file it can read is read exactly as before: the same terms,
   prefixes and blank nodes, and the same error message for a file that is not valid.
2. **pyoxigraph only when rdflib fails.** Its triple terms become `rdfio.TripleTerm` nodes, which
   rdflib's serializers, its SPARQL engine and pyshacl all accept.

pyoxigraph reads two things differently, which matters only in a file that uses RDF 1.2 syntax:

- an explicit `"x"^^xsd:string` reads as a plain `"x"` (the same term in RDF 1.1, but not to rdflib);
- a language tag is lowercased: `"x"@EN` reads as `"x"@en`.

So in such a file, **write string constants as plain `"x"` and language tags in lowercase**. A literal
with a base direction (`"x"@en--ltr`) is refused, since rdflib has no term for it.

SHACL validation is unchanged: pyshacl is given a rule file's default graph, where the rules and
variables are described, and triple terms sit in the pattern graphs.

## Not yet

- **rdflib** runs no SPARQL 1.2, so it cannot run these rules; nor can SparqlPatterns' own
  `validation/verify.py` read an example holding a triple term.
