"""``System``: one fully specified scenario (radio + circuit + protocol + round).

Everything is immutable, so every derived value can be cached safely:

>>> sys = System(Radio("BLE1M", 38), circuit_from_spec("default"), Glossy(5, 2), nodes=20, tsync=60)
>>> plan = sys.plan(14)          # PartitionPlan, memoised per lambda
>>> plan.t_ready, plan.Ns, plan.e_round
>>> sys.feasibility.lam_max
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from functools import cached_property

from ..energy.charging import ChargeModel, ConstantPower
from ..energy.circuit import Circuit
from ..phy.radio import Radio
from ..protocols.base import Costmap, Sequence, STXProtocol


@dataclass(frozen=True)
class System:
    radio: Radio
    circuit: Circuit
    protocol: STXProtocol
    nodes: int                      # N: nodes (data floods) per round
    tsync: float = 60.0             # s, max time between synchronisations
    mode: str = "fsm"               # slot weighting: "fsm" (exact) or "naive" (worst slot everywhere)
    maxnodes: int | None = None     # costmap length = maxnodes * atom (defaults to nodes)
    max_weight: float = math.inf    # optional costmap truncation (legacy ``max_weight``)
    charge_model: ChargeModel = ConstantPower()   # how recharge time is computed (energy/charging.py)
    _plans: dict = field(default_factory=dict, init=False, repr=False, compare=False, hash=False)

    def with_(self, **changes) -> "System":
        """Copy with some fields replaced (cheap: costmaps are cached globally)."""
        return replace(self, **changes)

    # ------------------------------------------------------------------ basics
    @property
    def atom(self) -> int:
        return self.protocol.atom

    @property
    def rho(self) -> int:
        """Data slots per round."""
        return self.protocol.slots_in_round(self.nodes, 0)

    def rho_sync(self, n_sync: int) -> int:
        """Slots per round including ``n_sync`` sync operations."""
        return self.protocol.slots_in_round(self.nodes, n_sync)

    @cached_property
    def weights(self) -> dict[str, float]:
        return self.radio.slot_weights(self.mode)

    @cached_property
    def costmap(self) -> Costmap:
        maxnodes = self.maxnodes if self.maxnodes is not None else self.nodes
        return self.protocol.costmap(self.weights, maxnodes * self.atom, self.max_weight)

    @cached_property
    def sync_flood(self) -> Sequence:
        return self.protocol.sync_flood(self.weights)

    @property
    def energy_budget(self) -> float:
        """Energy available for the slots of one partition (capacitor budget minus wake-up)."""
        return self.circuit.energy_budget - self.radio.e_wakeup

    # ------------------------------------------------------- partition timing
    def seq(self, lam: int) -> Sequence:
        return self.costmap[lam]

    def e_active(self, lam: int) -> float:
        """Energy of a partition of length lam (worst-case slots + wake-up)."""
        return self.costmap[lam].cost + self.radio.e_wakeup

    def t_active(self, lam: int) -> float:
        return lam * self.radio.t_slot + self.radio.t_wu

    def t_partition(self, lam: int) -> tuple[float, float]:
        """(active time, recharge time) of a partition of length lam."""
        t = self.t_active(lam)
        return t, self.recharge(self.e_active(lam), t)

    def recharge(self, e_active: float, t_active: float, t_start: float = 0.0) -> float:
        """Recharge time after spending e_active over t_active, starting at absolute time t_start."""
        return self.charge_model.recharge_time(self.circuit, e_active, t_active, self.radio.p_sleep, t_start)

    @cached_property
    def t_syncflood(self) -> tuple[float, float]:
        """(active time, recharge time) of a stand-alone sync flood."""
        sf = self.sync_flood
        e = sf.cost + self.radio.e_wakeup
        t = sf.L * self.radio.t_slot + self.radio.t_wu
        return t, self.recharge(e, t)

    # ---------------------------------------------------------------- plans
    def plan(self, lam: int):
        """Memoised :class:`PartitionPlan` for partition length ``lam``."""
        from .partition import PartitionPlan
        p = self._plans.get(lam)
        if p is None:
            p = self._plans[lam] = PartitionPlan(self, lam)
        return p

    def plans(self, lams=None):
        """Plans for ``lams`` (default: atom .. feasibility.lam_max)."""
        if lams is None:
            f = self.feasibility
            lams = range(self.atom, f.lam_max + 1) if f.feasible else ()
        return [self.plan(l) for l in lams]

    @cached_property
    def feasibility(self):
        from .optimize import feasibility
        return feasibility(self)

    def best(self, metric: str = "tready"):
        from .optimize import best_plan
        return best_plan(self, metric)


def build_system(radio: str | Radio, payload: int | None = None, *, circuit, protocol,
                 nodes: int, **kw) -> System:
    """Convenience constructor accepting plain values / dict specs."""
    from ..energy.circuit import circuit_from_spec
    from ..protocols import make_protocol
    if not isinstance(radio, Radio):
        radio = Radio(radio, payload) if payload is not None else Radio(radio)
    if not isinstance(circuit, Circuit):
        circuit = circuit_from_spec(circuit)
    # legacy costmap truncation expressed relative to the circuit (see KNOWN_ISSUES.md)
    if kw.get("max_weight") == "energy_budget":
        kw["max_weight"] = circuit.energy_budget
    elif kw.get("max_weight") == "energy_budget_minus_wakeup":
        kw["max_weight"] = circuit.energy_budget - radio.e_wakeup
    return System(radio, circuit, make_protocol(protocol), nodes, **kw)
