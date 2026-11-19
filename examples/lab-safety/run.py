"""Run the nightly lab-safety rule set twice, and report what each night did.

    python examples/lab-safety/run.py [--backend oxigraph|rdflib]

Needs the sparqlrules package (pip install -e . from the repository root). Everything runs in
an in-memory store, so nothing outside this directory is touched.
"""

import argparse
from pathlib import Path

from sparqlrules import RuleBase, Runner

HERE = Path(__file__).resolve().parent
DATA = "urn:sparqlrules:example:labsafety"
DERIVED = "urn:sparqlrules:example:labsafety:derived"
NS = "http://example.org/labsafety/"
RULES = ["01-flag-elevated-alt.trig", "02-open-safety-review.trig", "lab-safety.trig"]


def short(t) -> str:
    s = str(t)
    for prefix in (NS + "data/", NS + "ns/"):
        if s.startswith(prefix):
            return s[len(prefix):]
    return s


def report_firings(title, report):
    print(f"\n{title}")
    fired = [(label, n) for label, n, _ in report if n]
    if not fired:
        print("  (no firings -- nothing new to derive)")
    for label, n in fired:
        print(f"  {label:18} Assert  +{n} triples")


def triples_in(be, graph) -> int:
    return len(be.dataset().graph(graph))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", default="oxigraph", choices=["oxigraph", "rdflib"])
    args = ap.parse_args()
    data = (HERE / "data.trig").read_text()

    rb = RuleBase([HERE / f for f in RULES])
    for r in rb.rules:
        print(f"\n---- {r.label} compiles to ----\n")
        print(rb.compile(r))

    # Out of order: the review rule on its own, before anything has been flagged.
    alone = Runner(RuleBase([HERE / "02-open-safety-review.trig"]), args.backend)
    alone.load(data)
    report_firings("Out of order: OpenSafetyReview alone, before anything is flagged", alone.run())

    night = Runner(rb, args.backend)
    night.load(data)
    extract_size = triples_in(night.backend, DATA)
    report_firings("Night 1: the NightlyLabSafety set", night.run())

    ds = night.backend.dataset()
    derived = ds.graph(DERIVED)
    print(f"\nFlagged results in <{DERIVED}>:")
    for row in sorted(derived.query(f"SELECT ?r WHERE {{ ?r a <{NS}ns/ElevatedLiverEnzyme> }}")):
        print(f"  {short(row[0])}")
    print(f"\nSafety reviews in <{DERIVED}>:")
    rows = derived.query(f"""SELECT ?review ?subject ?result WHERE {{
        ?review a <{NS}ns/SafetyReview> ; <{NS}ns/reviews> ?subject ; <{NS}ns/triggeredBy> ?result }}""")
    for review, subject, result in sorted(rows):
        print(f"  {short(review):12} reviews {short(subject):14} triggered by {short(result)}")

    report_firings("Night 2: the same set, run again", night.run())
    print(f"\nThe extract was never written to: {extract_size} triples before, "
          f"{triples_in(night.backend, DATA)} after.")


if __name__ == "__main__":
    main()
