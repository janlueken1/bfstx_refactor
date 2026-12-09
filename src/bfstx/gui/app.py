"""bfstx explorer — Streamlit GUI.  Start with ``bfstx gui``.

The GUI is a thin layer over the library and never computes anything itself:

* sidebar          -> a scenario config dict (same format as the ``base`` of a sweep spec)
* "Scenario" tab   -> ``build_system`` -> feasibility, best plans, ``PartitionPlan`` of a chosen λ,
                      drawn with ``bfstx.plot.timeline``
* "Sweep" tab      -> builds a sweep spec -> ``run_sweep`` -> plot; the spec can be downloaded and run
                      unchanged with ``bfstx run``
* "Explorations"   -> runs/edits the JSON specs in ``explorations/``
"""
from __future__ import annotations

import io
import json
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from bfstx.energy.circuit import PRESETS  # noqa: E402
from bfstx.model import build_system  # noqa: E402
from bfstx.plot.timeline import draw_layout, draw_timeline  # noqa: E402
from bfstx.protocols import available_protocols  # noqa: E402
from bfstx.phy.radio import PHY_SPECS  # noqa: E402
from bfstx.sweep import run_sweep  # noqa: E402
from bfstx.sweep.metrics import PLAN_METRICS, SYSTEM_METRICS  # noqa: E402

st.set_page_config(page_title="bfstx explorer", layout="wide")

# --------------------------------------------------------------------------- sweepable parameters
# key -> (label, kind, default range/values). kind: "log" | "lin" | "int" | "cat"
PARAMS = {
    "circuit.capacitance": ("Capacitance C [F]", "log", (1e-5, 5e-2)),
    "circuit.power": ("Harvested power P [W]", "log", (1e-4, 1e-2)),
    "tsync": ("t_sync [s]", "log", (0.5, 100.0)),
    "nodes": ("Nodes N", "int", (5, 100)),
    "protocol.H": ("Hops H", "int", (1, 19)),
    "protocol.R": ("Retransmissions R", "int", (1, 5)),
    "payload": ("Payload [B]", "int", (2, 127)),
    "circuit.efficiency_out": ("Output converter efficiency", "lin", (0.5, 1.0)),
    "radio": ("PHY", "cat", list(PHY_SPECS)),
    "mode": ("Slot costing", "cat", ["fsm", "naive"]),
    "lambda": ("Partition length λ (per-λ rows)", "lambda", None),
}
CHART_STYLES = ["-", "--", ":", "-."]


def fmt(v):
    return f"{v:.4g}" if isinstance(v, float) else str(v)


# --------------------------------------------------------------------------- sidebar: scenario
def sidebar_config() -> dict:
    sb = st.sidebar
    sb.header("Scenario")
    radio = sb.selectbox("PHY", list(PHY_SPECS), index=list(PHY_SPECS).index("NARROWBAND"))
    payload = sb.number_input("Payload [B]", 1, 255, 38)
    mode = sb.radio("Slot costing", ["fsm", "naive"], horizontal=True,
                    help="fsm: exact worst case from the protocol FSM; naive: every slot costs the most expensive slot")

    sb.subheader("Circuit")
    preset = sb.selectbox("Preset", list(PRESETS), index=0)
    p = PRESETS[preset]
    cap_mF = sb.number_input("Capacitance [mF]", 0.001, 1000.0, float(p["capacitance"] * 1e3), format="%.4g")
    power_mW = sb.number_input("Harvested power [mW]", 0.001, 1000.0,
                               float(p["v_harv"] * p["i_harv"] * p.get("lux", 1) * p.get("amount", 1) * 1e3),
                               format="%.4g")
    eff = sb.slider("Output converter efficiency", 0.5, 1.0, float(p["efficiency_out"]), 0.01,
                    help="The paper figures use 0.85")
    v_off, v_on = sb.slider("v_off / v_on [V]", 1.0, 5.0, (float(p["v_off"]), float(p["v_on"])), 0.05)

    sb.subheader("Protocol & round")
    ptype = sb.selectbox("Protocol", available_protocols())
    c1, c2, c3 = sb.columns(3)
    H = c1.number_input("H", 1, 50, 5, help="network diameter (hops)")
    R = c2.number_input("R", 1, 10, 2, help="retransmissions")
    E = c3.number_input("E", 0, 10, 0, help="tolerated RX errors")
    nodes = sb.number_input("Nodes N", 1, 2000, 20)
    tsync = sb.number_input("t_sync [s]", 0.01, 10000.0, 60.0, format="%.4g")
    maxnodes = sb.number_input("Costmap length (max nodes)", int(nodes), 5000, int(nodes),
                               help="the costmap covers λ up to maxnodes·atom; raise it when sweeping N")
    return {
        "radio": radio, "payload": int(payload), "mode": mode,
        "circuit": {"preset": preset, "capacitance": cap_mF * 1e-3, "power": power_mW * 1e-3,
                    "efficiency_out": eff, "v_on": v_on, "v_off": v_off},
        "protocol": {"type": ptype, "H": int(H), "R": int(R), "E": int(E)},
        "nodes": int(nodes), "tsync": float(tsync), "maxnodes": int(maxnodes),
    }


@st.cache_resource(show_spinner="computing costmap …")
def get_system(cfg_json: str):
    return build_system(**json.loads(cfg_json))


@st.cache_data(show_spinner="running sweep …")
def cached_sweep(spec_json: str) -> pd.DataFrame:
    return run_sweep(json.loads(spec_json))


def fig_to_st(fig, key=None):
    st.pyplot(fig, clear_figure=True)
    buf = io.BytesIO()
    fig.savefig(buf, format="pdf", bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


# --------------------------------------------------------------------------- tab: scenario
def tab_scenario(cfg: dict):
    try:
        sys_ = get_system(json.dumps(cfg, sort_keys=True))
        f = sys_.feasibility
    except Exception as exc:  # invalid scenario: show, don't crash
        st.error(f"Invalid scenario: {exc}")
        return

    c = st.columns(6)
    c[0].metric("atom (slots/flood)", sys_.atom)
    c[1].metric("ρ (data slots/round)", sys_.rho)
    c[2].metric("energy budget", f"{sys_.circuit.energy_budget * 1e3:.3g} mJ")
    c[3].metric("λ_cap", fmt(f.lam_cap))
    c[4].metric("λ_sync", fmt(f.lam_sync))
    c[5].metric("λ_max", fmt(f.lam_max))
    if not f.feasible:
        st.warning("No feasible partitioning: λ_max < atom (a single flood does not fit the capacitor or t_sync).")

    best = {m: sys_.best(m) for m in ("tready", "tround")}
    rows = [{"optimised for": m, "λ": b.lam, "t_round [s]": b.t_round, "t_ready [s]": b.t_ready, "Ns": b.Ns}
            for m, b in best.items() if b is not None]
    if rows:
        st.caption("Best partition lengths")
        st.dataframe(pd.DataFrame(rows), hide_index=True)

    lam_hi = sys_.costmap.max_L
    default = best["tready"].lam if best["tready"] else min(sys_.atom, lam_hi)
    lam = st.slider("Partition length λ", 1, lam_hi, int(default),
                    help="λ beyond λ_max is allowed so you can see why it fails")
    plan = sys_.plan(lam)
    if f.lam_max is not None and lam > f.lam_max:
        st.info(f"λ={lam} exceeds λ_max={f.lam_max}: this partitioning is not feasible.")

    left, right = st.columns([1, 2])
    with left:
        summ = plan.summary()
        st.dataframe(pd.DataFrame({"quantity": list(summ), "value": [fmt(v) for v in summ.values()]}),
                     hide_index=True, height=530)
    with right:
        try:
            tl = plan.timeline()
            fig, ax = plt.subplots(figsize=(12, 2.4))
            draw_timeline(tl, ax=ax)
            st.download_button("timeline.pdf", fig_to_st(fig), "timeline.pdf", key="dl_tl")
            fig, ax = plt.subplots(figsize=(12, max(1.6, 0.2 * min(len(plan.layout()), 40) + 0.8)))
            draw_layout(plan, ax=ax, max_rows=40)
            fig_to_st(fig)
            with st.expander("ASCII layout (plan.ascii())"):
                st.code(plan.ascii() or "(empty)")
            with st.expander("Segments table (plan.timeline().to_frame())"):
                st.dataframe(tl.to_frame(), hide_index=True)
        except Exception as exc:
            st.error(f"No timeline for λ={lam}: {exc}")

    # overview of all feasible λ
    if f.feasible:
        lams = list(range(sys_.atom, f.lam_max + 1))
        vals = []
        for l in lams:
            s = sys_.plan(l).summary()
            vals.append((l, s["t_round"], s["t_ready"], s["Ns"]))
        d = pd.DataFrame(vals, columns=["λ", "t_round", "t_ready", "Ns"])
        fig, ax = plt.subplots(figsize=(12, 3))
        ax.plot(d["λ"], d["t_round"], label="t_round")
        ax.plot(d["λ"], d["t_ready"], label="t_ready")
        ax.axvline(lam, color="red", linestyle="--", linewidth=1)
        ax.set_xlabel("λ")
        ax.set_ylabel("time [s]")
        ax.grid(alpha=0.4)
        ax.legend()
        st.caption("All feasible λ (red: selected)")
        fig_to_st(fig)


# --------------------------------------------------------------------------- tab: sweep
def values_input(key: str, prefix: str):
    label, kind, default = PARAMS[key]
    if kind == "cat":
        return st.multiselect(f"{label} values", default, default=default[:2], key=prefix + "cat")
    if kind == "int":
        c1, c2, c3 = st.columns(3)
        lo = c1.number_input("from", value=int(default[0]), key=prefix + "lo")
        hi = c2.number_input("to", value=int(default[1]), key=prefix + "hi")
        step = c3.number_input("step", 1, 1000, 1, key=prefix + "st")
        return {"range": [int(lo), int(hi), int(step)]}
    c1, c2, c3 = st.columns(3)
    lo = c1.number_input("from", value=float(default[0]), format="%.4g", key=prefix + "lo")
    hi = c2.number_input("to", value=float(default[1]), format="%.4g", key=prefix + "hi")
    n = c3.number_input("points", 2, 2000, 50, key=prefix + "n")
    return {("logspace" if kind == "log" else "linspace"): [lo, hi, int(n)]}


def tab_sweep(cfg: dict):
    st.markdown("Sweep one parameter (x), optionally for several values of a second one (lines). "
                "Everything else comes from the sidebar.")
    a, b = st.columns(2)
    with a:
        x = st.selectbox("x-axis parameter", list(PARAMS), format_func=lambda k: PARAMS[k][0])
        x_vals = None
        if x == "lambda":
            x_vals = st.radio("λ range", ["feasible", "cap", "all"], horizontal=True,
                              help="feasible: atom..λ_max, cap: atom..λ_cap, all: whole costmap")
        else:
            x_vals = values_input(x, "x_")
    with b:
        group_opts = ["(none)"] + [k for k in PARAMS if k != x]
        g = st.selectbox("one line per value of", group_opts,
                         format_func=lambda k: k if k == "(none)" else PARAMS[k][0])
        g_vals = None
        if g == "lambda":
            g_vals = [int(v) for v in st.text_input("λ values (comma-separated)", "14, 21, 28").split(",") if v.strip()]
        elif g != "(none)":
            if PARAMS[g][1] == "cat":
                g_vals = values_input(g, "g_")
            else:
                txt = st.text_input(f"{PARAMS[g][0]} values (comma-separated)", "")
                g_vals = [float(v) if PARAMS[g][1] != "int" else int(float(v)) for v in txt.split(",") if v.strip()]

    has_lambda = x == "lambda" or g == "lambda"
    metric_names = list(SYSTEM_METRICS) + (list(PLAN_METRICS) if has_lambda else [])
    defaults = ["plan.t_ready"] if has_lambda else ["lam_max"]
    ys = st.multiselect("outputs (y)", metric_names, default=defaults,
                        help="plan.* metrics need λ as x-axis or line parameter")
    logx = st.checkbox("log x", value=x in PARAMS and PARAMS[x][1] == "log")
    logy = st.checkbox("log y", value=False)
    st.session_state["logx_flag"], st.session_state["logy_flag"] = logx, logy

    spec = {"name": "gui_sweep", "base": cfg, "sweep": {}, "outputs": ys}
    if x == "lambda":
        spec["lambda"] = x_vals
    else:
        spec["sweep"][x] = x_vals
    if g == "lambda":
        spec["lambda"] = g_vals
    elif g != "(none)" and g_vals:
        spec["sweep"][g] = g_vals

    st.download_button("download spec (.json, runnable with `bfstx run`)", json.dumps(spec, indent=2),
                       "sweep.json", key="dl_spec")
    if not ys:
        st.info("Choose at least one output.")
        return
    if not st.button("Run sweep", type="primary"):
        return
    try:
        df = cached_sweep(json.dumps(spec, sort_keys=True))
    except Exception as exc:
        st.error(f"Sweep failed: {exc}")
        return
    st.session_state["last_sweep"] = (spec, df)


def show_sweep_result():
    if "last_sweep" not in st.session_state:
        return
    spec, df = st.session_state["last_sweep"]
    x = "lambda" if "lambda" in spec and spec["lambda"] in ("feasible", "cap", "all") else next(iter(spec["sweep"]), "lambda")
    groups = [k for k in spec["sweep"] if k != x] + (["lambda"] if x != "lambda" and "lambda" in spec else [])
    g = groups[0] if groups else None
    n_err = int(df["error"].notna().sum()) if "error" in df else 0
    st.caption(f"{len(df)} rows, {n_err} with errors (missing values are not plotted)")
    ys = spec["outputs"]
    fig, axes = plt.subplots(len(ys), 1, figsize=(10, 3 * len(ys)), sharex=True, squeeze=False)
    for ax, y in zip(axes[:, 0], ys):
        for i, (gv, sub) in enumerate(df.groupby(g) if g else [(None, df)]):
            sub = sub.sort_values(x)
            yv = pd.to_numeric(sub[y], errors="coerce")
            ax.plot(sub[x], yv, marker="." if len(sub) < 60 else None, label=None if g is None else f"{g}={fmt(gv)}")
        ax.set_ylabel(y)
        ax.grid(alpha=0.4)
        if st.session_state.get("logy_flag"):
            ax.set_yscale("log")
        if g:
            ax.legend(fontsize=8)
    axes[-1, 0].set_xlabel(x)
    if st.session_state.get("logx_flag"):
        axes[-1, 0].set_xscale("log")
    pdf = fig_to_st(fig)
    c1, c2 = st.columns(2)
    c1.download_button("plot.pdf", pdf, "plot.pdf", key="dl_pdf")
    c2.download_button("results.csv", df.to_csv(index=False), "results.csv", key="dl_csv")
    with st.expander("data"):
        st.dataframe(df, hide_index=True)


# --------------------------------------------------------------------------- tab: explorations
def explorations_root() -> Path:
    env = os.environ.get("BFSTX_EXPLORATIONS")
    if env:
        return Path(env)
    for base in [Path.cwd(), *Path.cwd().parents, Path(__file__).resolve().parents[3]]:
        if (base / "explorations").is_dir():
            return base / "explorations"
    return Path.cwd() / "explorations"


def tab_explorations():
    root = explorations_root()
    specs = sorted(p for p in root.glob("*/*.json"))
    if not specs:
        st.info(f"No specs found in {root} (set BFSTX_EXPLORATIONS to point elsewhere).")
        return
    choice = st.selectbox("spec", specs, format_func=lambda p: str(p.relative_to(root)))
    text = st.text_area("spec (editable; edits are not saved to disk)", choice.read_text(), height=300)
    try:
        spec = json.loads(text)
    except json.JSONDecodeError as exc:
        st.error(f"Invalid JSON: {exc}")
        return
    st.caption(spec.get("description", ""))
    out = choice.parent / spec.get("out", f"results/{choice.stem}.csv")
    c1, c2 = st.columns(2)
    df = None
    if out.exists() and c1.button(f"load existing results ({out.name})"):
        df = pd.read_csv(out)
    if c2.button("run spec", type="primary"):
        try:
            df = cached_sweep(json.dumps(spec, sort_keys=True))
        except Exception as exc:
            st.error(f"Run failed: {exc}")
    if df is not None:
        st.session_state["expl_df"] = df
    df = st.session_state.get("expl_df")
    if df is None:
        return
    cols = list(df.columns)
    a, b, c = st.columns(3)
    x = a.selectbox("x", cols, index=0)
    y = b.selectbox("y", [k for k in cols if k != x], index=min(1, len(cols) - 2))
    g = c.selectbox("lines", ["(none)"] + [k for k in cols if k not in (x, y)])
    fig, ax = plt.subplots(figsize=(10, 4))
    for gv, sub in (df.groupby(g) if g != "(none)" else [(None, df)]):
        sub = sub.sort_values(x)
        ax.plot(sub[x], pd.to_numeric(sub[y], errors="coerce"), label=None if gv is None else f"{g}={fmt(gv)}")
    if st.checkbox("log x", key="ex_logx"):
        ax.set_xscale("log")
    ax.set_xlabel(x)
    ax.set_ylabel(y)
    ax.grid(alpha=0.4)
    if g != "(none)":
        ax.legend(fontsize=8)
    fig_to_st(fig)
    st.caption(f"Paper-quality figures: `python {choice.parent / (choice.stem + '_plot.py')}` (if present)")
    with st.expander("data"):
        st.dataframe(df, hide_index=True)


# --------------------------------------------------------------------------- main
def main():
    st.title("bfstx explorer")
    cfg = sidebar_config()
    t1, t2, t3 = st.tabs(["Scenario & partitioning", "Sweep", "Explorations"])
    with t1:
        tab_scenario(cfg)
    with t2:
        tab_sweep(cfg)
        show_sweep_result()
    with t3:
        tab_explorations()
    with st.sidebar.expander("scenario as JSON"):
        st.code(json.dumps(cfg, indent=2), language="json")


main()
