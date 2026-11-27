"""The namespaces and fixed term tables of the spat: and srul: vocabularies."""

from rdflib import Namespace
from rdflib.namespace import XSD

SPAT = Namespace("https://w3id.org/sparqlpatterns/ns/")
SRUL = Namespace("https://w3id.org/sparqlrules/ns/")
GIST = Namespace("https://w3id.org/semanticarts/ns/ontology/gist/")

# srul:Function -> (fewest args, most args or None for no limit)
ARITY = {
    SRUL._Function_add: (2, None),
    SRUL._Function_subtract: (2, 2),
    SRUL._Function_multiply: (2, None),
    SRUL._Function_divide: (2, 2),
    SRUL._Function_lessThan: (2, 2),
    SRUL._Function_lessThanOrEqual: (2, 2),
    SRUL._Function_substring: (3, 3),
    SRUL._Function_and: (2, None),
    SRUL._Function_if: (3, 3),
    SRUL._Function_roundHalfAwayFromZero: (1, 1),
}

#  The built-in XSD derivations (child -> parent). A value of a derived type is in the value
#  space of its parent, so a variable requiring xsd:decimal accepts an xsd:integer.
_XSD_PARENT = {
    "integer": "decimal",
    "nonPositiveInteger": "integer", "negativeInteger": "nonPositiveInteger",
    "long": "integer", "int": "long", "short": "int", "byte": "short",
    "nonNegativeInteger": "integer", "positiveInteger": "nonNegativeInteger",
    "unsignedLong": "nonNegativeInteger", "unsignedInt": "unsignedLong",
    "unsignedShort": "unsignedInt", "unsignedByte": "unsignedShort",
    "normalizedString": "string", "token": "normalizedString", "language": "token",
    "NMTOKEN": "token", "Name": "token", "NCName": "Name", "ID": "NCName", "IDREF": "NCName",
    "ENTITY": "NCName",
    "dayTimeDuration": "duration", "yearMonthDuration": "duration",
    "dateTimeStamp": "dateTime",
}
XSD_PARENT = {XSD[c]: XSD[p] for c, p in _XSD_PARENT.items()}

#  Types a store may report as their parent: pyoxigraph answers DATATYPE() = xsd:integer for an
#  xsd:int and xsd:dateTime for an xsd:dateTimeStamp, where rdflib keeps them. A variable
#  requiring one of these would match on one store and not on another, so it is refused.
STORE_NORMALIZED = {XSD[t] for t in ("nonPositiveInteger", "negativeInteger", "long", "int", "short", "byte",
                                      "nonNegativeInteger", "positiveInteger", "unsignedLong", "unsignedInt",
                                      "unsignedShort", "unsignedByte", "dateTimeStamp")}


def accepted_datatypes(dt) -> set:
    """dt and every built-in type derived from it."""
    out, grew = {dt}, True
    while grew:
        more = {c for c, p in XSD_PARENT.items() if p in out} - out
        grew = bool(more)
        out |= more
    return out


#  Every srul:, spat: and gist: property the compiler reads, by the kind of node it sits on.
#  Any other property in those namespaces, on a node of that kind, is refused rather than
#  ignored: a rule that carries a term the compiler does not implement would run as if the
#  term were not there.
TERMS = {
    "rule": {SRUL[t] for t in ("hasMatchPattern", "hasConstructPattern", "hasNegativeCondition", "hasBinding",
                                "hasFilterCondition", "hasAggregation", "rewriteMode", "strategy",
                                "maxIterations")},
    "rule set": {SRUL.forEach, SRUL.orderBy, SRUL.strategy, SRUL.maxIterations},
    "membership": {GIST.isMemberOf, GIST.providesOrderFor, GIST.sequence, GIST.isFirstMemberOf},
    "pattern": {SRUL.inGraph, GIST.idText},
    "variable": {SPAT[t] for t in ("variableText", "requiresDatatype", "oneOf", "iriTemplate", "isMintedBy",
                                    "hasSlot")},
    "binding": {SRUL.bindsVariable, SRUL.bindExpression, SRUL.bindText},
    "filter condition": {SRUL.filterExpression, SRUL.filterText},
    "aggregation": {SRUL.aggregateFunction, SRUL.aggregatesVariable, SRUL.bindsVariable},
    "expression": {SRUL.function, SRUL.args},
    "template slot": {SPAT.slotName, SPAT.hasSlotValue},
    "minting function": {SPAT.namespace, SPAT.localTemplate, GIST.conformsTo},
    "archiving rule": {SRUL.archivesGraph, SRUL.archiveIriTemplate},
}

#  Annotations: read by people, not by the compiler, and allowed on any node.
ANNOTATIONS = {SRUL.sourceReference}

#  Properties only a srul:Rule carries: a subject with one of them must be typed srul:Rule,
#  or it would never be found and never run.
RULE_ONLY = TERMS["rule"] - {SRUL.strategy, SRUL.maxIterations}

#  Terms with a reason of their own for being refused.
REFUSED = {
    SPAT.instructionText: "is guidance for a person or a model, which a compiler cannot execute; "
                           "state the condition as a pattern, a filter or a binding",
    GIST.precedesDirectly: "is deliberately unsupported: order a rule set with gist:sequence",
}

AGGREGATES = {
    SRUL._Aggregate_sum: "SUM",
    SRUL._Aggregate_count: "COUNT",
    SRUL._Aggregate_min: "MIN",
    SRUL._Aggregate_max: "MAX",
    SRUL._Aggregate_avg: "AVG",
}
