"""The refactored package must reproduce the original lib bit-for-bit (rel. tol 1e-12).

Golden data: tests/golden/golden.json, produced by tests/golden/generate_golden.py from
the original code base.
"""
import json
import math
from functools import lru_cache
from pathlib import Path

import pytest

from bfstx import Glossy, Radio, System, circuit_from_spec
from bfstx.model import lam_ebudget, lam_sync, min_round_latency

@pytest.fixture(autouse=True)
def legacy_double_preamble(monkeypatch):
    """The original code counts the BLE/802.15.4 preamble twice in t_slot (fixed, see KNOWN_ISSUES)."""
    from bfstx.phy import slots
    monkeypatch.setattr(slots, "LEGACY_DOUBLE_PREAMBLE", True)


GOLDEN = json.loads(Path(__file__).with_name("golden").joinpath("golden.json").read_text())
REL = 1e-12


def is_err(x):
    return isinstance(x, dict) and set(x) == {"error"}


def assert_close(new, old, where=""):
    if old == "inf":
        old = math.inf
    if old is None or isinstance(old, bool) or isinstance(new, bool):
        assert new == old, where
    elif isinstance(old, (int, float)):
        assert new == pytest.approx(old, rel=REL, abs=1e-300), where
    else:
        assert new == old, where


def outcome(fn):
    try:
        return fn()
    except (ValueError, ZeroDivisionError, KeyError) as exc:
        return {"error": type(exc).__name__}


def check(new_fn, old, where):
    new = outcome(new_fn)
    if is_err(old):
        assert is_err(new), f"{where}: expected {old['error']}, got {new}"
        assert old["error"].startswith(new["error"]), where
        return None
    assert not is_err(new), f"{where}: unexpected {new} (old={old})"
    return new


# ----------------------------------------------------------------- radios
@pytest.mark.parametrize("key", sorted(GOLDEN["radios"]))
def test_radio(key):
    phy, pld = key.split("|")
    r, g = Radio(phy, int(pld)), GOLDEN["radios"][key]
    assert_close(r.t_slot, g["t_slot"])
    assert_close(r.e_wakeup, g["e_wakeup"])
    for name, s in g["slots"].items():
        assert_close(r.slots[name].duration, s["duration"], name)
        assert_close(r.slots[name].i_avg, s["i_avg"], name)
    for mode in ("fsm", "naive"):
        for name, w in g[f"weights_{mode}"].items():
            assert_close(r.slot_weights(mode)[name], w, f"{mode}/{name}")


# --------------------------------------------------------------- costmaps
@pytest.mark.parametrize("key", sorted(GOLDEN["costmaps"]))
def test_costmap(key):
    phy, pld, mode, p = key.split("|")
    H, R, E = int(p[1]), int(p[3]), int(p[5])
    weights = Radio(phy, int(pld)).slot_weights(mode)
    proto = Glossy(H, R, E)
    g = GOLDEN["costmaps"][key]
    cm = proto.costmap(weights, 20 * proto.atom)
    assert sorted(cm) == sorted(int(k) for k in g["costmap"])
    for L, v in g["costmap"].items():
        s = cm[int(L)]
        assert_close(s.cost, v["cost"], f"L={L}")
        assert_close(s.avgcost, v["avgcost"], f"L={L}")
        assert list(s.sequence) == v["sequence"], f"L={L}"
    sf = proto.sync_flood(weights)
    assert sf.L == g["syncflood"]["L"]
    assert_close(sf.cost, g["syncflood"]["cost"])
    assert list(sf.sequence) == g["syncflood"]["sequence"]


# ---------------------------------------------------------------- systems
@lru_cache(maxsize=None)
def system_for(i):
    p = GOLDEN["systems"][i]["params"]
    return System(
        radio=Radio(p["phy"], p["payload"]),
        # golden data was generated with the legacy default circuit (efficiency_out=0.85); pin it
        # explicitly so changes to the "default" preset don't affect this regression check
        circuit=circuit_from_spec({"preset": "default", "efficiency_out": 0.85,
                                   "capacitance": p["capacitance"], "power": p["power"]}),
        protocol=Glossy(p["H"], p["R"], p["E"]),
        nodes=p["N"], tsync=p["tsync"], mode=p["mode"],
    )


def seq_dict(sys_, lam):
    s = sys_.costmap[lam]
    return {"L": lam, "cost": s.cost, "avgcost": s.avgcost, "sequence": list(s.sequence)}


def cmp_seq_dict(new, old, where):
    if old is None:
        assert new is None, where
        return
    assert new is not None, where
    for k in old:
        assert_close(new[k], old[k], f"{where}.{k}")


@pytest.mark.parametrize("i", range(len(GOLDEN["systems"])))
def test_system(i):
    g = GOLDEN["systems"][i]
    sys_ = system_for(i)
    w = str(g["params"])

    assert_close(sys_.circuit.energy_budget, g["energy_budget"], w)

    # feasibility
    cap = check(lambda: lam_ebudget(sys_), g["lam_ebudget"], w + " lam_eb")
    if not is_err(g["lam_ebudget"]):
        cmp_seq_dict(None if cap is None else seq_dict(sys_, cap), g["lam_ebudget"], w + " lam_eb")
    if not is_err(g["lam_sync"]) and not is_err(g["lam_ebudget"]):
        ls = lam_sync(sys_, cap)
        cmp_seq_dict(None if ls is None else seq_dict(sys_, ls), g["lam_sync"], w + " lam_sync")

    # latency (no sync)
    lat = check(lambda: min_round_latency(sys_), g["latency"], w + " latency")
    if lat is not None:
        plan, t = lat
        old_seq, old_t = g["latency"]
        cmp_seq_dict(None if plan is None else seq_dict(sys_, plan.lam), old_seq, w + " latency")
        assert_close(t, old_t, w + " latency.t")

    # best with sync
    for metric in ("tround", "tready"):
        old = g[f"best_{metric}"]
        best = check(lambda: sys_.best(metric), old, f"{w} best_{metric}")
        if is_err(old):
            continue
        if old is None:
            assert best is None, f"{w} best_{metric}"
            continue
        assert best is not None, f"{w} best_{metric}"
        assert best.lam == old["lam_best"]
        assert_close(best.t_round, old["tround"], f"{w} {metric}.tround")
        assert_close(best.t_ready, old["tready"], f"{w} {metric}.tready")
        assert best.Ns == old["Ns"]
        assert best.lam_max == old["lammax"]
        assert best.lam_cap == old["lamcap"]
        assert best.lam_sync == old["lamsync"]

    tsf = check(lambda: sys_.t_syncflood, g["tsyncflood"], w + " tsyncflood")
    if tsf is not None:
        assert_close(tsf[0], g["tsyncflood"][0])
        assert_close(tsf[1], g["tsyncflood"][1])

    # per-lambda plan quantities
    for lam_s, e in g["per_lambda"].items():
        plan = sys_.plan(int(lam_s))
        wl = f"{w} lam={lam_s}"
        v = check(lambda: plan._t, e["tpartition"], wl + " tpartition")
        if v is not None:
            assert_close(v[0], e["tpartition"][0], wl)
            assert_close(v[1], e["tpartition"][1], wl)
        for new_name, old_name in [("sync_internal", "sync_internal"), ("valid_for_sync", "valid_sync"),
                                   ("Np_sync", "Np_sync"), ("Ns", "Ns"), ("Ns_external", "Ns_external")]:
            v = check(lambda: getattr(plan, new_name), e[old_name], f"{wl} {new_name}")
            if v is not None or not is_err(e[old_name]):
                assert_close(v, e[old_name], f"{wl} {new_name}")
        ns = e["Ns"] if isinstance(e["Ns"], int) and not isinstance(e["Ns"], bool) else 0
        v = check(lambda: list(plan.Np_lamzero_at(ns)), e["Np_lamzero"], wl + " Np")
        if v is not None:
            assert v == e["Np_lamzero"], wl
        for fn, key, n in [(plan.t_round_at, "tround0", 0), (plan.t_round_at, "tround", ns),
                           (plan.t_ready_at, "tready", ns), (plan.e_round_at, "eround", ns)]:
            v = check(lambda: fn(n), e[key], f"{wl} {key}")
            if v is not None:
                assert_close(v, e[key], f"{wl} {key}")
