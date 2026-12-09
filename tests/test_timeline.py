"""timeline() must agree with the closed-form t_round / t_ready, and pass absolute times to the charge model."""
import itertools
from dataclasses import dataclass

import pytest

from bfstx import build_system
from bfstx.energy.charging import ChargeModel, ConstantPower

CASES = list(itertools.product(["BLE1M", "UWB", "NARROWBAND"], [0.5, 2, 100], [5, 20], [1e-3, 33e-3]))


def make(phy, tsync, N, C, **kw):
    return build_system(phy, 38, circuit={"preset": "default", "efficiency_out": 0.85, "capacitance": C},
                        protocol={"type": "glossy", "H": 5, "R": 2}, nodes=N, tsync=tsync, **kw)


@pytest.mark.parametrize("phy,tsync,N,C", CASES)
def test_timeline_matches_closed_form(phy, tsync, N, C):
    s = make(phy, tsync, N, C)
    checked = 0
    for plan in s.plans():
        try:
            ns, tr, td = plan.Ns_eff, plan.t_round, plan.t_ready
        except (ValueError, ZeroDivisionError):
            continue
        tl = plan.timeline()
        assert tl.n_sync == ns
        assert tl.t_round == pytest.approx(tr, rel=1e-9)
        assert tl.t_ready == pytest.approx(td, rel=1e-9)
        # slot bookkeeping: all slots of the round are scheduled
        assert sum(n for n, _ in plan.layout()) == s.rho_sync(ns)
        checked += 1
    if s.feasibility.feasible:
        assert checked > 0


@dataclass(frozen=True)
class DarkAfter(ChargeModel):
    """Harvester delivers nothing after t_dark: recharge takes ``factor`` times longer."""
    t_dark: float
    factor: float = 3.0
    time_invariant = False

    def recharge_time(self, circuit, e_active, t_active, p_sleep, t_start=0.0):
        base = ConstantPower().recharge_time(circuit, e_active, t_active, p_sleep)
        return base * (self.factor if t_start >= self.t_dark else 1.0)


def test_time_varying_charge_model_receives_start_time():
    s = make("BLE1M", 100, 20, 1e-3)
    plan = s.plan(s.atom * 2)
    base = plan.timeline()
    mid = base.segments[len(base.segments) // 2].start
    s2 = s.with_(charge_model=DarkAfter(t_dark=mid))
    tl = s2.plan(plan.lam).timeline()
    early = [a.duration for a, b in zip(base.segments, tl.segments) if a.kind == "charge" and a.start < mid]
    late_ratio = [b.duration / a.duration for a, b in zip(base.segments, tl.segments)
                  if a.kind == "charge" and b.start >= mid and a.duration > 0]
    assert early and late_ratio
    assert all(r == pytest.approx(3.0) for r in late_ratio)
    assert tl.t_ready > base.t_ready
