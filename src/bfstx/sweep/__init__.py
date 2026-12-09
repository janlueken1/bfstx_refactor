"""JSON-driven parameter sweeps -> CSV (data generation). New; replaces the loops in old exploration scripts."""
from .metrics import describe as describe_metrics
from .runner import expand_values, grid, run_sweep, save

__all__ = ["run_sweep", "save", "grid", "expand_values", "describe_metrics"]
