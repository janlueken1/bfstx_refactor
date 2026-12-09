"""Feasible partition lengths and best-λ search (exact ports of ``Model.get_seq_lambda_*``)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .partition import PartitionPlan
    from .system import System


@dataclass(frozen=True)
class Feasibility:
    lam_cap: int | None    # largest λ whose worst-case energy fits the capacitor budget
    lam_sync: int | None   # largest λ (≤ lam_cap) whose partition+recharge fits within tsync
    atom: int

    @property
    def lam_max(self) -> int | None:
        if self.lam_cap is None or self.lam_sync is None:
            return None
        return min(self.lam_cap, self.lam_sync)

    @property
    def feasible(self) -> bool:
        return self.lam_max is not None and self.lam_max >= self.atom


@dataclass(frozen=True)
class BestResult:
    plan: "PartitionPlan"
    t_round: float
    t_ready: float
    Ns: int
    lam_max: int    # NOTE: legacy quirk, value of the loop variable at the end (KNOWN_ISSUES)
    lam_cap: int
    lam_sync: int

    @property
    def lam(self) -> int:
        return self.plan.lam


def _lambdas(system: "System") -> list[int]:
    return sorted(system.costmap.keys())


def lam_ebudget(system: "System") -> int | None:
    """Largest λ whose worst-case cost fits the energy budget: cost(λ) ≤ E_b − E_wup (paper C1).

    Worst-case costs grow with λ, so this is the last λ before the first one that exceeds the budget.
    The old strict ``<`` returned ρ when a cost hit the budget exactly (KNOWN_ISSUES #6, fixed)."""
    costmap = system.costmap
    ebudget = system.energy_budget
    best = None
    for lam in _lambdas(system)[:system.rho]:
        if costmap[lam].cost > ebudget:
            break
        best = lam
    return best


def lam_sync(system: "System", lam_max: int | None) -> int | None:
    """Largest λ ≤ lam_max for which one partition (+ recharge) fits within tsync."""
    atom = system.atom
    if lam_max is None or lam_max < atom:
        return None
    if not system.plan(atom).valid_for_sync:
        return None
    for lam in _lambdas(system)[atom:lam_max]:
        if not system.plan(lam).valid_for_sync:
            return lam - 1
    return lam_max


def feasibility(system: "System") -> Feasibility:
    cap = lam_ebudget(system)
    return Feasibility(cap, lam_sync(system, cap), system.atom)


def min_round_latency(system: "System") -> tuple["PartitionPlan | None", float | None]:
    """λ ≤ lam_max minimising t_round without any synchronisation (legacy get_seq_lambda_latency)."""
    f = system.feasibility
    if not f.feasible:
        return None, None
    best_lam, best = 0, math.inf
    for lam in _lambdas(system)[:f.lam_max]:
        t = system.plan(lam).t_round_at(0)
        if t <= best:
            best, best_lam = t, lam
    return system.plan(best_lam), best


def best_plan(system: "System", metric: str = "tready") -> BestResult | None:
    """λ minimising ``metric`` ('tround' or 'tready') including synchronisation overhead.
    Ties: tround -> smaller tready; tready -> larger λ."""
    if metric not in ("tround", "tready"):
        raise ValueError(f"Unknown metric: {metric}")
    f = system.feasibility
    lam_eb, lam_sy = f.lam_cap, f.lam_sync
    if not f.feasible:
        return None
    atom = system.atom
    lam_max = f.lam_max

    best_lam, tround_best, tready_best, ns_best = 0, math.inf, math.inf, 0
    for lam in _lambdas(system)[:lam_eb]:
        plan = system.plan(lam)
        if lam < atom:
            continue
        if lam == atom and plan.Np_sync <= 1:
            continue
        if not plan.sync_internal:
            nsync = 0
            lam_max = lam_eb
        else:
            lam_max = min(lam, lam_sy)
            plan = system.plan(lam_max)
            nsync = plan.Ns if plan.sync_internal else 0
            if nsync is None:
                continue
        tround = round(plan.t_round_at(nsync), 10)
        tready = round(plan.t_ready_at(nsync), 10)
        if metric == "tround":
            better = tround < tround_best or (tround == tround_best and tready < tready_best)
        else:
            better = tready < tready_best or (tready == tready_best and plan.lam > best_lam)
        if better:
            tround_best, tready_best, best_lam, ns_best = tround, tready, plan.lam, nsync

    if best_lam == 0:
        return None
    return BestResult(system.plan(best_lam), tround_best, tready_best, ns_best, lam_max, lam_eb, lam_sy)
