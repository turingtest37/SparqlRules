"""srul: compile, run and check rules written in the srul: rule vocabulary over spat: patterns."""

from .expr import RuleError
from .history import History, Record
from .ns import GIST, SPAT, SRUL
from .rulebase import Binding, Filter, Part, Rule, RuleBase, default_graph
from .run import Runner, run_dataset, run_graph

__all__ = ["GIST", "SPAT", "SRUL", "Binding", "Filter", "History", "Record", "Part", "Rule", "RuleBase", "RuleError",
           "Runner", "default_graph", "run_dataset", "run_graph"]
__version__ = "0.1.0"
