"""Charging models: how long the capacitor takes to recharge after a partition.

This is the extension point for non-ideal energy behaviour. The model asks one question:

    recharge_time(circuit, e_active, t_active, p_sleep, t_start) -> seconds

* ``ConstantPower`` (default) is the closed-form model used so far (constant harvested power,
  ideal capacitor). It ignores ``t_start``.
* Future models plug in here without changes elsewhere, e.g.
  - ``HarvestTrace``: integrate a measured (t, V, I) harvesting trace starting at ``t_start``;
  - capacitor leakage or DC bias: step the capacitor voltage numerically with voltage-dependent
    leakage current or capacitance.

Because recharge may depend on absolute time, ``PartitionPlan.timeline()`` steps through
the round partition by partition and passes each recharge its actual start time. For
time-invariant models like ``ConstantPower`` the timeline reproduces the closed-form
``t_round`` / ``t_ready`` (tested in tests/test_timeline.py).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .circuit import Circuit


class ChargeModel(ABC):
    #: True if recharge_time does not depend on t_start (enables closed-form shortcuts)
    time_invariant: bool = True

    @abstractmethod
    def recharge_time(self, circuit: "Circuit", e_active: float, t_active: float, p_sleep: float,
                      t_start: float = 0.0) -> float:
        """Seconds until the capacitor is back at v_on after a partition that used ``e_active`` J
        over ``t_active`` s, starting at absolute time ``t_start``; the load draws ``p_sleep`` W meanwhile."""


@dataclass(frozen=True)
class ConstantPower(ChargeModel):
    """Constant harvested power, ideal capacitor (the original model)."""

    def recharge_time(self, circuit, e_active, t_active, p_sleep, t_start=0.0):
        return circuit.t_charge(e_active, t_active, p_sleep)
