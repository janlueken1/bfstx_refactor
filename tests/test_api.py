import math

import pytest

from bfstx import Glossy, Radio, STXProtocol, System, build_system, circuit_from_spec, make_protocol
from bfstx.energy import Circuit
from bfstx.protocols import available_protocols, register
from bfstx.sweep import expand_values, grid, run_sweep

BASE = {"radio": "BLE1M", "payload": 38, "circuit": {"preset": "default"},
        "protocol": {"type": "glossy", "H": 5, "R": 2, "E": 0}, "nodes": 20, "tsync": 60}


def small_system(**kw):
    cfg = dict(BASE, **kw)
    return build_system(**cfg)


# ------------------------------------------------------------------ configs
def test_specs_are_immutable_and_hashable():
    r = Radio("UWB", 38)
    with pytest.raises(Exception):
        r.phy = "BLE1M"
    assert hash(r) == hash(Radio("UWB", 38))
    s = small_system()
    assert s.with_(tsync=5).tsync == 5 and s.tsync == 60


def test_unknown_phy_rejected():
    with pytest.raises(ValueError):
        Radio("BLE2M")


def test_circuit_flat_and_legacy_forms_agree():
    legacy = {"converter": {"efficiency_in": 1, "efficiency_out": 0.85},
              "capacitor": {"capacitance": 1e-3, "v_on": 3, "v_off": 2.2},
              "energy_harv": {"v_harv": 3, "i_harv": 1e-3, "lux": 0.5, "amount": 2}}
    flat = dict(efficiency_in=1, efficiency_out=0.85, capacitance=1e-3, v_on=3, v_off=2.2,
                v_harv=3, i_harv=1e-3, lux=0.5, amount=2)
    assert Circuit.from_config(legacy) == Circuit.from_config(flat)
    c = circuit_from_spec({"preset": "default", "power": 2e-3})
    assert c.power_harv == pytest.approx(2e-3)


# ---------------------------------------------------------------- protocols
def test_protocol_registry_and_extension():
    assert "glossy" in available_protocols()
    assert make_protocol({"type": "glossy", "H": 3, "R": 1}) == Glossy(3, 1, 0)
    with pytest.raises(ValueError):
        make_protocol({"type": "nope"})

    @register
    class Toy(STXProtocol):
        """A protocol whose every slot is a TX (tests that the model is protocol-agnostic)."""
        name = "toy"

        def __init__(self, n=3):
            self.n = n

        @property
        def atom(self):
            return self.n

        def costmap(self, weights, Lmax, max_weight=math.inf):
            from bfstx.protocols import Costmap, Sequence
            return Costmap({L: Sequence(L, L * weights["TX"], ("TX",) * L) for L in range(1, Lmax + 1)})

        def sync_flood(self, weights):
            from bfstx.protocols import Sequence
            return Sequence(self.n, self.n * weights["TX"], ("TX",) * self.n)

    s = small_system(protocol={"type": "toy", "n": 4})
    assert s.atom == 4 and s.rho == 80
    assert s.feasibility.feasible
    assert s.best("tready") is not None


# ------------------------------------------------------------ plans / cache
def test_plan_is_memoised_and_consistent():
    s = small_system(tsync=1)
    p = s.plan(20)
    assert s.plan(20) is p
    assert p.t_period == p.t_partition + p.t_charge
    n_p, lam_zero = p.Np_lamzero_at(p.Ns_eff)
    assert (n_p - (lam_zero > 0)) * 20 + lam_zero == s.rho_sync(p.Ns_eff)
    assert "x" in p.ascii() or p.Ns_eff == 0
    assert set(p.summary()) >= {"lam", "Ns", "t_round", "t_ready", "e_round"}


def test_feasibility_bounds():
    f = small_system().feasibility
    assert f.lam_sync <= f.lam_cap and f.lam_max == min(f.lam_cap, f.lam_sync)
    tiny = small_system(circuit={"preset": "default", "capacitance": 1e-7}).feasibility
    assert not tiny.feasible


# -------------------------------------------------------------------- sweep
def test_expand_values():
    assert expand_values(3) == [3]
    assert expand_values({"range": [1, 5, 2]}) == [1, 3, 5]
    ls = expand_values({"logspace": [1e-3, 1e-1, 3]})
    assert ls[0] == pytest.approx(1e-3) and ls[-1] == pytest.approx(1e-1)


def test_grid_product_zip_and_paths():
    spec = {"base": BASE, "sweep": {"radio": ["BLE1M", "UWB"], "circuit.capacitance": [1e-3, 2e-3]},
            "zip": {"protocol.H": [3, 5], "nodes": [10, 20]}}
    pts = list(grid(spec))
    assert len(pts) == 2 * 2 * 2
    v, cfg = pts[-1]
    assert cfg["circuit"]["capacitance"] == 2e-3 and cfg["protocol"]["H"] == 5 and cfg["nodes"] == 20
    assert BASE["circuit"] == {"preset": "default"}  # base not mutated


def test_run_sweep_system_and_plan_outputs():
    df = run_sweep({"base": BASE, "sweep": {"tsync": [1, 60]}, "lambda": [7, 14],
                    "outputs": ["lam_max", "plan.Ns", "plan.t_ready"]})
    assert len(df) == 4 and set(df.columns) >= {"tsync", "lambda", "lam_max", "plan.Ns", "error"}
    s = small_system(tsync=1)
    row = df[(df.tsync == 1) & (df["lambda"] == 14)].iloc[0]
    assert row["plan.t_ready"] == s.plan(14).t_ready


def test_run_sweep_validation():
    with pytest.raises(KeyError):
        run_sweep({"base": BASE, "outputs": ["nope"]})
    with pytest.raises(ValueError):
        run_sweep({"base": BASE, "outputs": ["plan.Ns"]})
    df = run_sweep({"base": BASE, "sweep": {"radio": ["BLE2M"]}, "outputs": ["lam_max"]})
    assert df.loc[0, "error"].startswith("build")


def test_circuit_rejects_inverted_voltages():
    with pytest.raises(ValueError):
        circuit_from_spec({"preset": "default", "v_on": 2.2, "v_off": 3.0})
    with pytest.raises(ValueError):
        circuit_from_spec({"preset": "default", "capacitance": 0})
