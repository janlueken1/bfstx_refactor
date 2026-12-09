"""Named output metrics for sweeps, so users never need to know where a value is computed.

System-level metrics take a ``System``; plan-level metrics (prefix ``plan.``) take a
``PartitionPlan`` and require a ``lambda`` axis in the sweep.
"""
from __future__ import annotations

from typing import Callable


def _best(metric, attr):
    def f(s):
        b = s.best(metric)
        if b is None:
            return None
        return b.lam if attr == "lam" else getattr(b, attr)
    return f


def _latency(attr):
    def f(s):
        from ..model import min_round_latency
        plan, t = min_round_latency(s)
        if plan is None:
            return None
        return plan.lam if attr == "lam" else t
    return f


def _lam_sync_full(s):
    from ..model import lam_sync
    return lam_sync(s, s.costmap.max_L)


def _lam_sync_at(p):
    from ..model import lam_sync
    return lam_sync(p.system, p.lam)


SYSTEM_METRICS: dict[str, tuple[Callable, str]] = {
    "atom": (lambda s: s.atom, "slots per flood"),
    "rho": (lambda s: s.rho, "data slots per round"),
    "t_slot": (lambda s: s.radio.t_slot, "slot duration [s]"),
    "e_wakeup": (lambda s: s.radio.e_wakeup, "radio wake-up energy [J]"),
    "energy_budget": (lambda s: s.circuit.energy_budget, "usable capacitor energy [J]"),
    "power_in": (lambda s: s.circuit.power_in, "harvested input power [W]"),
    "lam_cap": (lambda s: s.feasibility.lam_cap, "largest λ fitting the energy budget"),
    "lam_sync": (lambda s: s.feasibility.lam_sync, "largest λ whose partition fits within tsync"),
    "lam_max": (lambda s: s.feasibility.lam_max, "min(lam_cap, lam_sync)"),
    "feasible": (lambda s: s.feasibility.feasible, "lam_max >= atom"),
    "lam_sync_full": (lambda s: _lam_sync_full(s), "lam_sync searched over the whole costmap (ignores lam_cap)"),
    "syncflood.t": (lambda s: s.t_syncflood[0], "sync flood active time [s]"),
    "syncflood.tc": (lambda s: s.t_syncflood[1], "sync flood recharge time [s]"),
    "latency.lam": (_latency("lam"), "λ minimising t_round without sync"),
    "latency.t_round": (_latency("t"), "that minimal t_round [s]"),
}
for _m in ("tround", "tready"):
    for _a, _d in [("lam", "best λ"), ("t_round", "t_round [s]"), ("t_ready", "t_ready [s]"), ("Ns", "sync floods"),
                   ("lam_max", "legacy lam_max"),
                   ("lam_cap", "lam_cap"), ("lam_sync", "lam_sync")]:
        SYSTEM_METRICS[f"best_{_m}.{_a}"] = (_best(_m, _a), f"{_d} of the λ minimising {_m}")

PLAN_METRICS: dict[str, tuple[Callable, str]] = {
    "plan.cost": (lambda p: p.cost, "worst-case slot energy of a partition [J]"),
    "plan.e_partition": (lambda p: p.e_partition, "partition energy incl. wake-up [J]"),
    "plan.t_partition": (lambda p: p.t_partition, "partition active time [s]"),
    "plan.t_charge": (lambda p: p.t_charge, "recharge time after a partition [s]"),
    "plan.valid_for_sync": (lambda p: p.valid_for_sync, "partition+recharge <= tsync"),
    "plan.sync_internal": (lambda p: p.sync_internal, "sync needed inside the round"),
    "plan.Np_sync": (lambda p: p.Np_sync, "partitions between two syncs"),
    "plan.Ns": (lambda p: p.Ns, "sync floods inside the round"),
    "plan.Ns_external": (lambda p: p.Ns_external, "sync floods between rounds"),
    "plan.Np": (lambda p: p.Np, "partitions per round"),
    "plan.lam_zero": (lambda p: p.lam_zero, "remainder partition length"),
    "plan.t_round": (lambda p: p.t_round, "round duration [s]"),
    "plan.t_round0": (lambda p: p.t_round_at(0), "round duration ignoring sync [s]"),
    "plan.t_ready": (lambda p: p.t_ready, "time until round done and recharged [s]"),
    "plan.t_ready0": (lambda p: p.t_ready_at(0), "t_ready ignoring in-round sync [s]"),
    "plan.e_round": (lambda p: p.e_round, "energy per round [J]"),
    "plan.e_round0": (lambda p: p.e_round_at(0), "energy per round ignoring in-round sync [J]"),
    "plan.lam_sync_at": (lambda p: _lam_sync_at(p), "largest λ' <= λ whose partition fits within tsync"),
    "plan.t_sync_real": (lambda p: p.t_sync_real, "actual time between syncs [s]"),
    "plan.sequence": (lambda p: " ".join(p.seq.sequence), "worst-case slot sequence (space-separated)"),
}


def describe() -> str:
    lines = ["System metrics:"]
    lines += [f"  {k:<22} {d}" for k, (_, d) in SYSTEM_METRICS.items()]
    lines += ["Plan metrics (need a 'lambda' axis):"]
    lines += [f"  {k:<22} {d}" for k, (_, d) in PLAN_METRICS.items()]
    return "\n".join(lines)


def resolve(name: str):
    if name in SYSTEM_METRICS:
        return "system", SYSTEM_METRICS[name][0]
    if name in PLAN_METRICS:
        return "plan", PLAN_METRICS[name][0]
    raise KeyError(f"unknown metric '{name}'. Run `bfstx metrics` for the list.")
