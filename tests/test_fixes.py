"""Regression tests for fixed known issues (KNOWN_ISSUES.md #7, #8)."""
import pytest

from bfstx import build_system
from bfstx.model import InfeasiblePlan


def system(phy, tsync):
    return build_system(phy, 38, circuit={"preset": "default", "efficiency_out": 0.85, "capacitance": 1e-3},
                        protocol={"type": "glossy", "H": 5, "R": 2}, nodes=20, tsync=tsync)


@pytest.mark.parametrize("phy,tsync,lam,old", [
    ("BLE1M", 0.02, 1, "Ns = ceil(140 / (1·1 − 7)) = −23"),      # negative sync count
    ("NARROWBAND", 0.5, 1, "ZeroDivisionError (1·7 − 7 = 0)"),   # division by zero
    ("BLE1M", 0.2, 7, "None (already guarded: λ = atom, Np_sync = 1)"),
])
def test_ns_undefined_when_no_data_slots_between_syncs(phy, tsync, lam, old):
    p = system(phy, tsync).plan(lam)
    assert p.sync_internal and p.lam * p.Np_sync <= p.system.atom
    assert p.Ns is None, old


def test_round_quantities_raise_instead_of_assuming_zero_syncs():
    p = system("BLE1M", 0.02).plan(1)
    for name in ("t_round", "t_ready", "e_round", "Np", "lam_zero"):
        with pytest.raises(InfeasiblePlan):
            getattr(p, name)
    with pytest.raises(InfeasiblePlan):
        p.timeline()
    # explicit sync counts still work, and the summary records None
    assert p.t_round_at(0) > 0
    assert p.summary()["t_round"] is None


def test_feasible_plans_unaffected():
    p = system("BLE1M", 0.2).plan(14)
    assert p.Ns is not None and p.t_ready == p.t_ready_at(p.Ns)


# --------------------------------------------- KNOWN_ISSUES #6: budget check is cost ≤ budget (paper C1)
def test_lam_ebudget_accepts_cost_equal_to_budget():
    from types import SimpleNamespace
    from bfstx.model import lam_ebudget
    cm = {L: SimpleNamespace(cost=float(L)) for L in range(1, 11)}
    fake = lambda budget: SimpleNamespace(costmap=cm, energy_budget=budget, rho=10)
    assert lam_ebudget(fake(4.0)) == 4        # old code: fell through and returned ρ = 10
    assert lam_ebudget(fake(4.5)) == 4
    assert lam_ebudget(fake(0.5)) is None
    assert lam_ebudget(fake(99.0)) == 10


# --------------------------------------------- λ > ρ': single (remainder) partition, t_round ≥ 0
def test_t_round_when_lambda_exceeds_round():
    s = build_system("BLE1M", 38, circuit={"preset": "default", "efficiency_out": 0.85, "capacitance": 33e-3},
                     protocol={"type": "glossy", "H": 5, "R": 2}, nodes=5, tsync=1e9)
    p = s.plan(60)                                           # ρ = 35
    t_active, _ = s.t_partition(s.rho)
    assert p.t_round_at(0) == pytest.approx(t_active)        # old code: negative
    assert p.timeline(0).t_round == pytest.approx(p.t_round_at(0))


# --------------------------------------------- preamble counted once (inside airtime)
def test_t_slot_counts_preamble_once():
    from bfstx import Radio
    from bfstx.phy import airtime as at
    from bfstx.phy.slots import T_SLOT_BUFFER
    for phy in ("BLE1M", "NARROWBAND"):
        assert Radio(phy, 38).t_slot == pytest.approx(at.get_airtime(38, phy) + T_SLOT_BUFFER)
