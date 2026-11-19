# Worked example: a nightly lab-safety job

A clinical-trial monitoring job, written as data. It flags liver-enzyme results that cross a
safety threshold, then opens one safety review per affected subject, and it is safe to run
every night. Two rules and a rule set, run by the `sparqlrules` compiler; every figure below is
copied from a real run of [`run.py`](run.py), not written by hand.

| File | What it is | Vocabulary it exercises |
|---|---|---|
| [`data.trig`](data.trig) | four subjects and six lab results, one named graph | — |
| [`01-flag-elevated-alt.trig`](01-flag-elevated-alt.trig) | R1: flag ALT above 3 × the upper limit of normal | `srul:FilterCondition`, `srul:filterText`, write-side `srul:inGraph` |
| [`02-open-safety-review.trig`](02-open-safety-review.trig) | R2: open one review per flagged subject | minting (`spat:iriTemplate`, slots), `srul:hasNegativeCondition`, two match patterns in two graphs |
| [`lab-safety.trig`](lab-safety.trig) | the set: R1, then R2 | `srul:RuleSet`, `gist:OrderedMember`, `gist:sequence` |
| [`run.py`](run.py) | loads everything and runs the set twice | — |

## Why each piece is there

**The filter.** "Above three times the upper limit" relates two values the match pattern has
bound. No arrangement of triples can express that; a `srul:FilterCondition` can. The text is an
expression, not a clause (the engine supplies `FILTER(…)`), and every variable in it is bound
by L.

**The order.** R2 matches `lsx:ElevatedLiverEnzyme`, which only R1 asserts. Run by hand in the
wrong order, R2 finds nothing and the job silently does nothing. The rule set states the order
once, as data.

**The mint and its guard.** Review IRIs are minted from the *subject*, so S003's two flagged
results produce one review that cites both. The negative condition names the minted review
itself (read it as "no review for this subject yet"), which is what makes a second night add
nothing.

**The graphs.** The raw extract is `<urn:sparqlrules:example:labsafety>`, and nothing writes
to it. Both construct patterns carry `srul:inGraph <urn:sparqlrules:example:labsafety:derived>`,
and every pattern that reads a derived fact (R2's flagged result, and its guard) reads that
graph. R2's match is therefore two patterns joined on the result: the flag in the derived graph,
and the result's subject in the extract. If the guard read any other graph it would see no
existing reviews, and every flagged subject would get a new review every night.

## The data, and what should happen

| Subject | ALT / ULN | Expected |
|---|---|---|
| S001 | 162 / 40 = 4.05× | flagged; review opened |
| S002 | 95 / 40 = 2.4× | nothing — below threshold |
| S003 | 130 / 40 = 3.25×, then 151 / 40 = 3.8× | both flagged; **one** review citing both |
| S004 | 120 / 40 = exactly 3.0×; AST 200 / 40 = 5× | nothing — the test is strict, and AST is not ALT |

## Running it

```bash
.venv/bin/python examples/lab-safety/run.py                  # pyoxigraph
.venv/bin/python examples/lab-safety/run.py --backend rdflib
```

Run from the root of this repository, after `pip install -e .`. The store is in memory, so
the script touches nothing else. `tests/test_examples.py` runs the same job and checks the
figures below.

## What the compiler makes of the rules

R1. The last `FILTER` is the `srul:filterText`, verbatim. The two before it come from the
literal variables' `spat:requiresDatatype xsd:decimal`: a value of that type or one derived
from it (an `xsd:integer`, say) matches, and anything else does not. Each `srul:inGraph`
becomes a `GRAPH` block, and an assert adds only what is not there yet:

```sparql
INSERT {
  GRAPH <urn:sparqlrules:example:labsafety:derived> {
    ?_Result a <http://example.org/labsafety/ns/ElevatedLiverEnzyme> .
  }
}
WHERE {
  { SELECT DISTINCT ?_Result
    WHERE {
      GRAPH <urn:sparqlrules:example:labsafety> {
        ?_Result <http://example.org/labsafety/ns/analyte> <http://example.org/labsafety/ns/ALT> .
        ?_Result a <http://example.org/labsafety/ns/LabResult> .
        ?_Result <http://example.org/labsafety/ns/upperLimitOfNormal> ?uln .
      }
      FILTER(DATATYPE(?uln) IN (xsd:byte, xsd:decimal, xsd:int, xsd:integer, xsd:long, xsd:negativeInteger, xsd:nonNegativeInteger, xsd:nonPositiveInteger, xsd:positiveInteger, xsd:short, xsd:unsignedByte, xsd:unsignedInt, xsd:unsignedLong, xsd:unsignedShort))
      GRAPH <urn:sparqlrules:example:labsafety> {
        ?_Result <http://example.org/labsafety/ns/value> ?value .
      }
      FILTER(DATATYPE(?value) IN (xsd:byte, xsd:decimal, xsd:int, xsd:integer, xsd:long, xsd:negativeInteger, xsd:nonNegativeInteger, xsd:nonPositiveInteger, xsd:positiveInteger, xsd:short, xsd:unsignedByte, xsd:unsignedInt, xsd:unsignedLong, xsd:unsignedShort))
      FILTER(?value > 3 * ?uln)
    } }
  # not already there
  FILTER NOT EXISTS {
    GRAPH <urn:sparqlrules:example:labsafety:derived> {
      ?_Result a <http://example.org/labsafety/ns/ElevatedLiverEnzyme> .
    }
  }
}
```

R2. The mint becomes a `BIND` built from the template. The negative condition becomes
`FILTER NOT EXISTS`, placed after the `BIND` so that it can name the minted review. The inner
`SELECT`'s match, of the full update `run.py` prints:

```sparql
GRAPH <urn:sparqlrules:example:labsafety:derived> {
  ?_Result a <http://example.org/labsafety/ns/ElevatedLiverEnzyme> .
}
GRAPH <urn:sparqlrules:example:labsafety> {
  ?_Result <http://example.org/labsafety/ns/subject> ?_Subject .
  ?_Subject <https://w3id.org/semanticarts/ns/ontology/gist/idText> ?subjectId .
}
FILTER(DATATYPE(?subjectId) IN (xsd:ENTITY, xsd:ID, xsd:IDREF, xsd:NCName, xsd:NMTOKEN, xsd:Name, xsd:language, xsd:normalizedString, xsd:string, xsd:token))
BIND(IRI(CONCAT("http://example.org/labsafety/data/review/", ENCODE_FOR_URI(STR(?subjectId)))) AS ?_Review)
# not OpenSafetyReview_NoReviewYet
FILTER NOT EXISTS {
  GRAPH <urn:sparqlrules:example:labsafety:derived> {
    ?_Review a <http://example.org/labsafety/ns/SafetyReview> .
  }
}
```

## What happened

```
Out of order: OpenSafetyReview alone, before anything is flagged
  (no firings -- nothing new to derive)

Night 1: the NightlyLabSafety set
  Flag elevated ALT  Assert  +3 triples
  Open safety review Assert  +9 triples

Flagged results in <urn:sparqlrules:example:labsafety:derived>:
  _LabResult_1001
  _LabResult_1003
  _LabResult_1004

Safety reviews in <urn:sparqlrules:example:labsafety:derived>:
  review/S001  reviews _Subject_S001  triggered by _LabResult_1001
  review/S003  reviews _Subject_S003  triggered by _LabResult_1003
  review/S003  reviews _Subject_S003  triggered by _LabResult_1004

Night 2: the same set, run again
  (no firings -- nothing new to derive)

The extract was never written to: 44 triples before, 44 after.
```

The +9 is two reviews: S001's has four triples (two types, `reviews`, one `triggeredBy`),
and S003's has five (the same, plus a second `triggeredBy`).

## A limit worth knowing

The guard is per subject. A *new* elevated result for a subject already under review is not
attached to that review by R2, because the guard drops the whole match. Attaching new evidence
to an open review is a different rule with a different guard, for example one that matches the
existing review and adds `lsx:triggeredBy` for results it does not yet cite.

`validation/verify.py` checks what can be checked without a store: the files conform to the shapes,
the set orders R1 before R2, the filter is the strict comparison, and reviews are minted per
subject.
