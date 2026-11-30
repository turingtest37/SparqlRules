# Numbers in rules

A rule computes with SPARQL's numbers: `xsd:integer`, `xsd:decimal`, `xsd:float` and `xsd:double`, with
the usual promotions (an integer times a decimal is a decimal, and so on). The `srul:Function` members
compile to SPARQL's operators, so a rule's arithmetic is the store's arithmetic. Most of the time every
store gives the same answer. At the edges they do not, and this page says where, and what to do about it.

The table is BE-1.19 in [`specs/runtime/backend-interface.md`](../specs/runtime/backend-interface.md),
measured on 2026-11-30 (pyoxigraph 0.5.12, rdflib 7.6.0); `tests/test_numeric_model.py` fails if a store
upgrade changes it. For Fuseki 5.6.0 only some cells have been measured.

## Where the stores differ

| Expression | oxigraph | rdflib | Fuseki | SPARQL says |
|---|---|---|---|---|
| `1 / 3` | `0.333333333333333333`: 18 fraction digits | `0.3333333333333333333333333333`: 28 significant digits | 24 fraction digits | a decimal; the precision is the store's |
| `2 / 3` | `…666`, truncated | `…667`, rounded | rounded | |
| `4 / 2`, `0.1 + 0.2` | `2`, `0.3`, decimals | the same | not measured | exact decimals |
| `1 / 0` (integers or decimals) | error | error | not measured | error |
| `1e0 / 0` (a double) | `INF` | error | not measured | `INF` |
| an integer past 64 bits, a decimal with more than 18 fraction digits | error | exact | not measured | a store may keep fewer digits (at least 18), rounding or truncating past them, and may give an error past the range it supports |
| `10000000000000000000 * 10` | error | a decimal | not measured | an error, or an integer |
| a float times an integer | a float | a decimal | not measured | a float |
| `ROUND` of a half | toward positive infinity: `-2.5` → `-2` | the same | the same | toward positive infinity |
| `-ROUND(x)`, `x` a decimal | a decimal | an integer | a decimal | a decimal |

`srul:_Function_roundHalfAwayFromZero` rounds a half away from zero (`-2.5` → `-3`) on every store; on
rdflib a negative result comes back as an integer rather than a decimal, the last row above.

## An error writes part of the rule

When a computation fails (a division by zero, or a number too large for oxigraph) the value is left
unbound, as SPARQL does. The rule still fires, and writes its construct pattern **without the triples
that hold that value**, or anything computed from it: a rule writing `?n ex:share ?q ; ex:done true`
writes `ex:done true` alone. So the same rule on the same data can write a triple on rdflib and leave it
out on oxigraph, without any error. (RUN-2.6, measured on both; Fuseki not measured.)

SPARQL-RL does otherwise: there a failed computation drops the match, and the rule writes nothing for it.
So under the `srl` target such a rule means something else (F-37, not yet resolved).

## What to do

- **Guard a division**, so that a rule which cannot compute its value does not fire at all. The
  `srul:Function` members have no "not equal", but a filter tree can say it:
  `srul:_Function_if( lessThan(?b, 0), true, lessThan(0, ?b) )`, or just `lessThan(0, ?b)` when the divisor
  is never negative. The SPARQL text `srul:filterText "?b != 0"` works too, but text is outside the
  Datalog line (`documentation/datalog-fragment.md`).
- **Round before you compare or mint.** Digits past the 18th differ between stores. Round with
  `srul:_Function_roundHalfAwayFromZero` before a value is compared, used in a filter, or written into an
  IRI. It rounds to a whole number; for cents, multiply by 100 first and divide after.
- **Keep integers within 64 bits on oxigraph**, and decimals within 18 fraction digits. Past them oxigraph
  gives an error, and the rule writes part of its pattern, as above.
- **Declare the datatype of a computed value** with `spat:requiresDatatype`. A value outside it is then
  refused when the rule runs (RUN-2-E1) instead of being written: rdflib's decimal for a float times an
  integer is caught under `xsd:float`. A datatype accepts its subtypes, so `xsd:decimal` accepts an
  integer, and an unbound value is not checked at all.
- **Test on the store you run on.** The conformance suite runs every case on each backend for this reason.
