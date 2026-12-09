"""Snapshot the numeric behaviour of the ORIGINAL bfstx lib (read-only).

Usage:  python tests/golden/generate_golden.py /path/to/old/bfstx/lib
Writes: tests/golden/golden.json

Every value the refactor must reproduce exactly is recorded here. Exceptions
raised by the old code are recorded as {"error": "<ExcType>: msg"} so that the
refactor can be checked to fail in the same situations.
"""
import copy
import itertools
import json
import math
import sys
from pathlib import Path

OLD_LIB = Path(sys.argv[1]).resolve()
sys.dont_write_bytecode = True
sys.path.insert(0, str(OLD_LIB))

from model import Model  # noqa: E402
from circuit import Circuit  # noqa: E402
from radio import Radio  # noqa: E402
from protocol import Protocol  # noqa: E402
import configs  # noqa: E402

OUT = Path(__file__).with_name("golden.json")

PHYS = ["BLE1M", "BLE125K", "UWB", "NARROWBAND"]
PAYLOADS = [2, 38, 127]
MODES = ["fsm", "naive"]
PROTOCOLS = [dict(H=5, R=2, E=0), dict(H=3, R=2, E=1)]
N = 20
CAPS = [0.5e-3, 5e-3, 33e-3]
TSYNCS = [5, 60]
POWERS = [0.5e-3, 5e-3]


def num(x):
    if x is None:
        return None
    if isinstance(x, float) and math.isinf(x):
        return "inf" if x > 0 else "-inf"
    return x


def safe(fn):
    try:
        return fn()
    except Exception as exc:  # record failure mode
        return {"error": f"{type(exc).__name__}: {exc}"}


def jsonable(obj):
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    if hasattr(obj, "item") and not isinstance(obj, (str, bytes)):  # numpy scalar
        obj = obj.item()
    if isinstance(obj, float):
        return num(obj)
    return obj


def circuit_cfg(cap, power):
    cfg = copy.deepcopy(configs.circuit_config_default)
    cfg["capacitor"]["capacitance"] = cap
    cfg["energy_harv"]["i_harv"] = power / cfg["energy_harv"]["v_harv"]
    return cfg


def main():
    out = {"radios": {}, "costmaps": {}, "systems": []}

    # --- radio / slot level -------------------------------------------------
    for phy, pld in itertools.product(PHYS, PAYLOADS):
        r = Radio(phy, pld)
        out["radios"][f"{phy}|{pld}"] = jsonable({
            "t_slot": r.t_slot,
            "e_wakeup": r.e_wakeup,
            "slots": {k: {"duration": s.duration, "i_avg": s.i_avg} for k, s in r.slots.items()},
            "weights_fsm": r.slot_weights("fsm"),
            "weights_naive": r.slot_weights("naive"),
        })

    # --- protocol / costmap level -------------------------------------------
    for phy, pld, mode, p in itertools.product(PHYS, PAYLOADS, MODES, PROTOCOLS):
        radio = Radio(phy, pld)
        pcfg = dict(p, N=N, maxnodes=N, mode=mode, tsync=60)
        proto = Protocol.from_config(pcfg, radio)
        key = f"{phy}|{pld}|{mode}|H{p['H']}R{p['R']}E{p['E']}"
        out["costmaps"][key] = jsonable({
            "costmap": proto.costmap,
            "syncflood": proto.syncflood_sequence,
        })

    # --- full model level ---------------------------------------------------
    for phy, pld, mode, p, cap, tsync, power in itertools.product(
            PHYS, [38, 127], MODES, PROTOCOLS, CAPS, TSYNCS, POWERS):
        radio = Radio(phy, pld)
        pcfg = dict(p, N=N, maxnodes=N, mode=mode, tsync=tsync)
        proto = Protocol.from_config(pcfg, radio)
        circ = Circuit.from_config(circuit_cfg(cap, power))
        m = Model.from_components(circ, radio, proto)

        rec = {
            "params": dict(phy=phy, payload=pld, mode=mode, **p, N=N, tsync=tsync,
                           capacitance=cap, power=power),
            "energy_budget": circ.energy_budget,
            "lam_ebudget": safe(lambda: m.get_seq_lambda_ebudget()),
        }
        lam_eb = rec["lam_ebudget"]["L"] if isinstance(rec["lam_ebudget"], dict) and "L" in rec["lam_ebudget"] else None
        rec["lam_sync"] = safe(lambda: m.get_seq_lambda_sync(lam_eb))
        rec["latency"] = safe(lambda: list(m.get_seq_lambda_latency()))
        rec["best_tround"] = safe(lambda: m.get_seq_lambda_best_sync("tround"))
        rec["best_tready"] = safe(lambda: m.get_seq_lambda_best_sync("tready"))
        rec["tsyncflood"] = safe(lambda: list(m.get_tsyncflood()))

        per_lam = {}
        upper = lam_eb if isinstance(lam_eb, int) else proto.atom + 3
        for lam in range(1, upper + 1):
            seq = m.seq_lam(lam)
            e = {}
            e["tpartition"] = safe(lambda: list(m.get_tpartition(lam)))
            e["sync_internal"] = safe(lambda: m.is_synch_internal(seq))
            e["valid_sync"] = safe(lambda: m.is_lambda_valid_for_synch(seq))
            e["Np_sync"] = safe(lambda: m.partitions_per_synch(seq))
            e["Ns"] = safe(lambda: m.calc_synchronization_overhead(seq))
            e["Ns_external"] = safe(lambda: m.calc_Ns_external(seq))
            ns = e["Ns"] if isinstance(e["Ns"], int) else 0
            e["Np_lamzero"] = safe(lambda: list(m.get_Np_and_lamzero(seq, ns)))
            e["tround0"] = safe(lambda: m.calc_tround(seq))
            e["tround"] = safe(lambda: m.calc_tround(seq, ns))
            e["tready"] = safe(lambda: m.calc_tready(seq, ns))
            e["eround"] = safe(lambda: m.calc_eround(seq, ns))
            per_lam[lam] = e
        rec["per_lambda"] = per_lam
        out["systems"].append(jsonable(rec))

    OUT.write_text(json.dumps(out, indent=1))
    print(f"wrote {OUT} : {len(out['radios'])} radios, {len(out['costmaps'])} costmaps, "
          f"{len(out['systems'])} systems")


if __name__ == "__main__":
    main()
