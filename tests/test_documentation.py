"""Documentation that states facts the code also states: checked so the two cannot drift apart."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_the_fragment_page_names_every_srl_refusal():
    """SRL-1.17: documentation/datalog-fragment.md has one row per refusal of SRL-1.11, so it names
    exactly the RB-6 rows whose stage is srl, other than RB-6.122 (the refusal that holds them)."""
    page = (ROOT / "documentation" / "datalog-fragment.md").read_text()
    outside = page.split("## Outside the line", 1)[1].split("\n## ", 1)[0]
    cited = re.findall(r"^\|[^|]*\| (RB-6\.\d+) \|", outside, re.M)
    refusals = (ROOT / "specs" / "compiler" / "rulebase-refusals.md").read_text()
    srl_rows = re.findall(r"^\| (RB-6\.\d+) \[since [^]]*\] \| srl \|", refusals, re.M)
    assert sorted(cited, key=lambda i: int(i.split(".")[1])) == cited          # in RB-6 order
    assert set(srl_rows) - {"RB-6.122"} == set(cited) and len(cited) == len(set(cited))


def test_the_readme_links_the_pages():
    """SRL-1.17, BE-1.19: the README points to both pages."""
    readme = (ROOT / "README.md").read_text()
    assert "documentation/datalog-fragment.md" in readme and "documentation/numeric-model.md" in readme
