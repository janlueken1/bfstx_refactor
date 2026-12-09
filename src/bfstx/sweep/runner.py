"""JSON-driven parameter sweeps -> tidy pandas DataFrame.

Spec format (all keys except ``base`` and ``outputs`` optional)::

    {
      "name": "lammax",
      "base": {"radio": "BLE1M", "payload": 38,
               "circuit": {"preset": "default", "capacitance": 0.033},
               "protocol": {"type": "glossy", "H": 5, "R": 2, "E": 0},
               "nodes": 20, "tsync": 60, "mode": "fsm"},
      "sweep": {"radio": ["BLE1M", "UWB"],                      # Cartesian product of axes
                "circuit.capacitance": {"logspace": [1e-5, 5e-2, 100]}},
      "zip":   {"payload": [2, 127], "circuit.power": [1e-4, 1e-3]},  # varied together
      "lambda": "feasible",                                    # per-λ rows: feasible|cap|all|[..]|{"range":[a,b]}
      "outputs": ["lam_max", "plan.t_ready"],
      "out": "results/lammax.csv"
    }

Dotted axis names address nested base entries ("circuit.capacitance", "protocol.H").
Every row contains the axis values (column = axis name), ``lambda`` (if requested), the
requested outputs and an ``error`` column (exception text, else empty).
"""
from __future__ import annotations

import copy
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

from ..model.system import build_system
from .metrics import resolve

SYSTEM_KEYS = {"radio", "payload", "circuit", "protocol", "nodes", "tsync", "mode", "maxnodes", "max_weight"}


def expand_values(v) -> list:
    """List, or {"logspace": [a, b, n]} / {"linspace": [a, b, n]} / {"range": [a, b(, step)]} (b inclusive)."""
    if isinstance(v, dict):
        (kind, args), = v.items()
        if kind == "logspace":
            a, b, n = args
            return list(np.logspace(np.log10(a), np.log10(b), int(n)))
        if kind == "linspace":
            return list(np.linspace(*args[:2], int(args[2])))
        if kind == "range":
            a, b, *step = args
            return list(range(a, b + 1, step[0] if step else 1))
        raise ValueError(f"unknown value generator '{kind}'")
    if isinstance(v, list):
        return v
    return [v]


def set_path(cfg: dict, path: str, value):
    keys = path.split(".")
    d = cfg
    for k in keys[:-1]:
        if isinstance(d.get(k), str):  # e.g. circuit: "riotee" -> {"preset": "riotee"}
            d[k] = {"preset": d[k]}
        d = d.setdefault(k, {})
    d[keys[-1]] = value


def grid(spec: dict):
    """Yield (axis_values: dict, config: dict) for every grid point."""
    prod_axes = {k: expand_values(v) for k, v in spec.get("sweep", {}).items()}
    zip_axes = {k: expand_values(v) for k, v in spec.get("zip", {}).items()}
    if zip_axes and len({len(v) for v in zip_axes.values()}) != 1:
        raise ValueError("all 'zip' axes must have the same length")
    zip_rows = [dict(zip(zip_axes, vals)) for vals in zip(*zip_axes.values())] or [{}]
    for combo in itertools.product(*prod_axes.values()):
        point = dict(zip(prod_axes, combo))
        for zr in zip_rows:
            values = {**point, **zr}
            cfg = copy.deepcopy(spec["base"])
            for k, v in values.items():
                set_path(cfg, k, v)
            yield values, cfg


def _lambdas(system, how):
    """λ values for per-partition rows. ``{"mode": <any option below>, "extend": k}`` appends the
    next k λ beyond the range (e.g. to show the first infeasible partition)."""
    if isinstance(how, dict) and "mode" in how:
        lams = list(_lambdas(system, how["mode"]))
        if lams:
            top = min(lams[-1] + how.get("extend", 0), system.costmap.max_L)
            lams += list(range(lams[-1] + 1, top + 1))
        return lams
    f = system.feasibility
    if how == "feasible":
        return range(system.atom, f.lam_max + 1) if f.feasible else []
    if how == "cap":
        return range(system.atom, f.lam_cap + 1) if f.lam_cap is not None and f.lam_cap >= system.atom else []
    if how == "all":
        return sorted(system.costmap)
    if how == "costmap_sync":  # legacy: atom .. min(longest costmap entry, its lam_sync)
        from ..model import lam_sync
        top = system.costmap.max_L
        ls = lam_sync(system, top)
        return range(system.atom, min(top, ls) + 1) if ls is not None else []
    return expand_values(how)


def _eval(fn, obj):
    try:
        return fn(obj), ""
    except (ValueError, ZeroDivisionError, KeyError) as exc:
        return None, f"{type(exc).__name__}: {exc}"


def run_sweep(spec: dict | str | Path, progress: bool = False) -> pd.DataFrame:
    if not isinstance(spec, dict):
        spec = json.loads(Path(spec).read_text())
    outputs = [(name, *resolve(name)) for name in spec["outputs"]]
    lam_how = spec.get("lambda")
    if lam_how is None and any(kind == "plan" for _, kind, _ in outputs):
        raise ValueError("plan.* outputs require a 'lambda' entry in the spec")

    rows = []
    points = list(grid(spec))
    for i, (values, cfg) in enumerate(points):
        if progress:
            print(f"\r[{i + 1}/{len(points)}] {values}", end="", flush=True)
        extra = {k: v for k, v in cfg.items() if k not in SYSTEM_KEYS}
        if extra:
            raise ValueError(f"unknown base keys: {sorted(extra)}")
        try:
            system = build_system(**cfg)
        except (ValueError, KeyError, TypeError) as exc:
            rows.append({**values, "error": f"build: {exc}"})
            continue

        sys_vals, errors = {}, []
        for name, kind, fn in outputs:
            if kind == "system":
                sys_vals[name], err = _eval(fn, system)
                if err:
                    errors.append(f"{name}: {err}")

        if lam_how is None:
            rows.append({**values, **sys_vals, "error": "; ".join(errors)})
            continue
        lams, err = _eval(lambda s: list(_lambdas(s, lam_how)), system)
        base_top = None
        if not err and isinstance(lam_how, dict) and "mode" in lam_how:
            core, _ = _eval(lambda s: list(_lambdas(s, lam_how["mode"])), system)
            base_top = core[-1] if core else None
        if err:
            rows.append({**values, **sys_vals, "error": "; ".join(errors + [f"lambda: {err}"])})
            continue
        for lam in lams:
            plan = system.plan(lam)
            row, perr = {**values, "lambda": lam, **sys_vals}, list(errors)
            if base_top is not None:
                row["lambda_extended"] = lam > base_top   # True for rows added by "extend"
            for name, kind, fn in outputs:
                if kind == "plan":
                    row[name], e = _eval(fn, plan)
                    if e:
                        perr.append(f"{name}: {e}")
            row["error"] = "; ".join(perr)
            rows.append(row)
    if progress:
        print()
    df = pd.DataFrame(rows)
    # keep integer-valued columns integer even when some entries are missing
    for col in df.columns:
        s = df[col]
        if s.dtype == float and s.notna().any() and (s.dropna() % 1 == 0).all() and s.isna().any():
            df[col] = s.astype("Int64")
    return df


def save(df: pd.DataFrame, spec: dict, out: str | Path) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    out.with_suffix(".spec.json").write_text(json.dumps(spec, indent=2))
    return out
