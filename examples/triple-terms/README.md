# Triple terms: rules about claims

Three rules about *claims*: statements that a source made, with how sure it was, which the data
holds as RDF 1.2 triple terms rather than as facts. The rules decide which claims to believe, flag the
rest for review, and record which claim each derived fact came from. The guide to the feature is
[`documentation/triple-terms.md`](../../documentation/triple-terms.md).

```bash
.venv/bin/python examples/triple-terms/run.py            # run, and print each graph
.venv/bin/python examples/triple-terms/run.py --sparql   # print the compiled SPARQL 1.2
SPARQLRULES_FUSEKI_TEST=http://127.0.0.1:3331/ds \
  .venv/bin/python examples/triple-terms/run.py --backend fuseki   # the same on a scratch Fuseki dataset
```

The rules hold triple terms, so they compile under `target = "sparql12"` only (`run.py` sets it) and
run on oxigraph and Fuseki. Under the default target each file is refused: `holds a triple term, which
SPARQL 1.1 cannot express`.

## The data

[`data.trig`](data.trig), in TriG 1.2. Each claim is a reifier that `rdf:reifies` a triple term and
carries the claim's source and confidence:

```trig
GRAPH <urn:sparqlrules:example:claims:sources> {
    << d:ann ex:worksFor d:acme ~ d:c1 >> ex:source d:hr ; ex:confidence 0.99 .
    << d:dee ex:worksFor d:acme ~ d:c4 >> ex:source d:hr ; ex:confidence 0.97 .
    d:c6 ex:retracts d:c4 .                  # HR withdrew its claim about Dee
    << d:bob ex:worksFor d:acme ~ d:c2 >>   ex:source d:crawler ; ex:confidence 0.62 .
    << d:cy  ex:worksFor d:globex ~ d:c3 >> ex:source d:crawler ; ex:confidence 0.91 .
    << d:eve ex:knows d:ann ~ d:c5 >>       ex:source d:crawler ; ex:confidence 0.95 .
    d:hr a ex:TrustedSource .
    ...
}
```

`<< s p o ~ r >>` is TriG's shorthand for `r rdf:reifies <<( s p o )>>`. Nothing in the data says that
Ann works for Acme, only that HR says so.

## 1. Accept a claim from a trusted source

[`01-accept-trusted.trig`](01-accept-trusted.trig): *reading* a statement about a statement. The match
pattern names the reifier (`~ v:claim`) so it can read the claim's source; the claim's own parts are
variables, its predicate included. A negative condition drops a retracted claim.

```trig
:AcceptTrusted_L {
    << v:who v:rel v:what ~ v:claim >> ex:source v:source .
    v:source a ex:TrustedSource .
}
:AcceptTrusted_N { v:retraction ex:retracts v:claim . }
:AcceptTrusted_R { v:who v:rel v:what . }          # in the accepted graph
```

compiles to (the WHERE of its INSERT):

```sparql
      GRAPH <urn:sparqlrules:example:claims:sources> {
        ?source a ex:TrustedSource .
        ?claim ex:source ?source .
      }
      # not AcceptTrusted_N
      FILTER NOT EXISTS {
        GRAPH <urn:sparqlrules:example:claims:sources> {
          ?retraction ex:retracts ?claim .
        }
      }
      GRAPH <urn:sparqlrules:example:claims:sources> {
        ?claim rdf:reifies <<( ?who ?rel ?what )>> .
      }
```

It accepts Ann's claim. Dee's, also from HR, was retracted.

## 2. Accept a confident claim, or flag it for review

[`02-accept-confident.trig`](02-accept-confident.trig): *filtering* on what is said about a statement,
and *writing* a triple term. Two rules share one match pattern (written in the long form,
`v:claim rdf:reifies <<( … )>>`) and one negative condition (the source is not trusted: those claims are
example 1's). One accepts a claim whose confidence is at least 0.9; the other flags the rest, naming
the statement under review as a triple term:

```trig
:FlagForReview_R {
    v:claim a ex:NeedsReview ;
        ex:about <<( v:who v:rel v:what )>> .
}
```

R has two triples, so the generic dialect writes it as one INSERT with a row per triple, and picks the
triple term with SPARQL 1.2's `TRIPLE` function:

```sparql
      VALUES ?__t { 1 2 }
      BIND(IF(?__t = 1, ?claim, ?claim) AS ?__s)
      BIND(IF(?__t = 1, rdf:type, ex:about) AS ?__p)
      BIND(IF(?__t = 1, ex:NeedsReview, TRIPLE(?who, ?rel, ?what)) AS ?__o)
```

It accepts Cy's claim (0.91) and Eve's (0.95), and flags Bob's (0.62).

## 3. Derive a fact, and record the claim it came from

[`03-record-derivation.trig`](03-record-derivation.trig): *provenance* for derived facts. For each
accepted employment, the rule derives the person's sector from the organisation's, and mints a
reifier, `d:_Derivation_<employee id>`, that reifies the derived triple and says which claim it was
derived from. The claim is found by matching the reifier of the accepted triple:

```trig
:DeriveSector_Accepted { v:who ex:worksFor v:org . }                        # the accepted graph
:DeriveSector_Claim    { v:claim rdf:reifies <<( v:who ex:worksFor v:org )>> .
                         v:who ex:employeeId "?id"^^spat:var . }            # the sources graph
:DeriveSector_Sector   { v:org ex:inSector v:sector . }
:DeriveSector_R {
    v:who ex:worksInSector v:sector .
    v:derivation rdf:reifies <<( v:who ex:worksInSector v:sector )>> ;
        prov:wasDerivedFrom v:claim .
}
```

It reads the accepted graph, which examples 1 and 2 write, so it runs after both: the compiler derives
that order from what each rule reads and writes. Rule 1's R writes `?who ?rel ?what`, with a predicate
known only from inside a triple term, so it counts as writing any property of that graph.

## Results

From `run.py`, oxigraph (Fuseki gives the same):

```
Run order (derived from what each rule reads and writes):
  1. Accept a confident claim from an untrusted source
  2. Accept a claim from a trusted source
  3. Flag an unsure claim for review
  4. Derive a person's sector, and record the claim it came from

<urn:sparqlrules:example:claims:accepted>
  d:ann ex:worksFor d:acme .
  d:cy ex:worksFor d:globex .
  d:eve ex:knows d:ann .

<urn:sparqlrules:example:claims:review>
  d:c2 ex:about <<( d:bob ex:worksFor d:acme )>> .
  d:c2 rdf:type ex:NeedsReview .

<urn:sparqlrules:example:claims:derived>
  d:_Derivation_E1 prov:wasDerivedFrom d:c1 .
  d:_Derivation_E1 rdf:reifies <<( d:ann ex:worksInSector d:energy )>> .
  d:_Derivation_E3 prov:wasDerivedFrom d:c3 .
  d:_Derivation_E3 rdf:reifies <<( d:cy ex:worksInSector d:retail )>> .
  d:ann ex:worksInSector d:energy .
  d:cy ex:worksInSector d:retail .
```

Eve's accepted claim is about whom she knows, not where she works, so no sector is derived for her.
`tests/test_examples.py` checks these results, worked out by hand, on every backend it can run, and
`validation/verify.py` checks that the files read and the rules conform to the shapes.
