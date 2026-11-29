"""Run the three triple-term examples over data.trig, and print what each graph holds afterwards.

    python examples/triple-terms/run.py [--backend oxigraph|fuseki] [--sparql]

--sparql prints the compiled SPARQL 1.2 (the listing) instead. Needs the sparqlrules package (pip
install -e . from the repository root). The oxigraph run is in memory, so nothing outside this
directory is touched; fuseki needs $SPARQLRULES_FUSEKI_TEST, a scratch dataset it empties.

The rules hold triple terms, so they compile under target sparql12 only, and run on oxigraph and
Fuseki; rdflib runs SPARQL 1.1 only.
"""

import argparse
from pathlib import Path

from sparqlrules import RuleBase, Runner

HERE = Path(__file__).resolve().parent
RULES = sorted(HERE.glob("0*.trig"))
GRAPHS = ["accepted", "review", "derived"]
GRAPH = "urn:sparqlrules:example:claims:"
NAMES = {"http://example.org/claims/ns/": "ex:", "http://example.org/claims/data/": "d:",
         "http://www.w3.org/1999/02/22-rdf-syntax-ns#": "rdf:", "http://www.w3.org/ns/prov#": "prov:"}


def short(t) -> str:
    """A term as the README writes it: prefixed names, and a triple term as <<( s p o )>>."""
    if isinstance(t, tuple):
        return "<<( " + " ".join(short(x) for x in t) + " )>>"
    s = str(t)
    for ns, prefix in NAMES.items():
        if s.startswith(ns):
            return prefix + s[len(ns):]
    return s


def rule_base() -> RuleBase:
    return RuleBase(RULES, target="sparql12", output_prefixes=["rdf", "xsd", "ex", "prov"])


def run(backend: str = "oxigraph") -> dict:
    """{graph name: sorted lines} after one run."""
    if backend == "fuseki":
        from sparqlrules.backends.fuseki import scratch
        runner = Runner(rule_base(), scratch())
    else:
        runner = Runner(rule_base(), backend)
    runner.load((HERE / "data.trig").read_text())
    runner.run()
    ds = runner.backend.dataset()
    return {name: sorted(" ".join(short(x) for x in t) + " ." for t in ds.graph(GRAPH + name))
            for name in GRAPHS}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--backend", default="oxigraph", choices=["oxigraph", "fuseki"])
    ap.add_argument("--sparql", action="store_true", help="print the compiled SPARQL instead")
    args = ap.parse_args()
    if args.sparql:
        print(rule_base().listing())
        return
    rb = rule_base()
    print("Run order (derived from what each rule reads and writes):")
    for i, step in enumerate(rb.steps, 1):
        print(f"  {i}. {step.label}")
    for name, lines in run(args.backend).items():
        print(f"\n<{GRAPH}{name}>")
        for line in lines or ["(empty)"]:
            print(f"  {line}")


if __name__ == "__main__":
    main()
