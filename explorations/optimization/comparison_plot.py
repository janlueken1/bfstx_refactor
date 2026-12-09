"""Paper figures: t_ready, t_round and chosen λ of the t_ready-optimal plan over energy budget, per PHY.

Data:  bfstx run explorations/optimization/comparison.json
Plot:  python explorations/optimization/comparison_plot.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import LogLocator, MaxNLocator

from bfstx import circuit_from_spec
from bfstx.plot import save, style

HERE = Path(__file__).parent
FS, LW = style.FONTSIZE, style.LINEWIDTH
df = pd.read_csv(HERE / "results/comparison.csv")
df["Eb"] = df["energy_budget"] * 1e3
PHYS = list(dict.fromkeys(df["radio"]))
C_MIN, C_MAX = df["circuit.capacitance"].min(), df["circuit.capacitance"].max()


def eb_mJ(C):
    return circuit_from_spec({"preset": "default", "efficiency_out": 0.85, "capacitance": C}).energy_budget * 1e3


def capacitance_axis(ax):
    """Top x-axis labelled in capacitance, aligned to the energy-budget axis."""
    C_ref = [20e-6, 220e-6, 3.3e-3, 33e-3]
    top = ax.twiny()
    top.set_xscale("log")
    top.set_xlim(ax.get_xlim())
    top.set_xlabel(r"Capacitance ($C$) [$mF$]", fontsize=FS)
    top.tick_params(axis="x", labelsize=FS)
    top.set_xticks([eb_mJ(C) for C in C_ref])
    top.set_xticklabels([f"{C * 1e3:.2g}" for C in C_ref], fontsize=FS)
    minor = LogLocator(base=10, subs=np.arange(2, 10)).tick_values(C_MIN * 1e6, C_MAX * 1e6)
    minor = minor[(minor >= C_MIN * 1e6) & (minor <= C_MAX * 1e6)] * 1e-6
    top.set_xticks([eb_mJ(C) for C in minor], minor=True)
    top.set_xticklabels([], minor=True)
    top.grid()
    return top


def per_phy(ax, col, **kw):
    for phy in PHYS:
        g = df[df.radio == phy]
        ax.plot(g["Eb"], g[col], color=style.RADIO_COLORS[phy], linewidth=kw.pop("linewidth", LW), **kw)


# ── t_ready ─────────────────────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))
per_phy(ax, "best_tready.t_ready", linestyle="-")
ax.set_xlabel(r"Energy Budget ($E_b$) [mJ]", fontsize=FS)
ax.set_xscale("log")
ax.set_ylabel(r"$T_{ready}$", fontsize=FS)
ax.tick_params(axis="both", labelsize=FS)
ax.set_ylim(-0.2, 18)
ax.set_yticks([0, 5, 10, 15])
yticks, ylim = ax.get_yticks(), ax.get_ylim()
capacitance_axis(ax)
save(fig, HERE / "figures/tready.pdf")

# ── t_round (highlight box) ─────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))
per_phy(ax, "best_tready.t_round", linestyle="-")
ax.set_xlabel(r"Energy Budget ($E_b$) [mJ]", fontsize=FS)
ax.set_xscale("log")
ax.set_ylabel(r"$T_{round}$", fontsize=FS)
ax.tick_params(axis="both", labelsize=FS)
capacitance_axis(ax)
ax.set_ylim(ylim)
ax.set_yticks(yticks)
ax.add_patch(Rectangle((0.35, 1.5), 1, 3.5, facecolor="gold", edgecolor="red", linewidth=2, alpha=0.25))
save(fig, HERE / "figures/tround.pdf")

# ── chosen λ vs λ_cap and λ_sync ────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))
for phy in PHYS:
    g = df[df.radio == phy]
    ax.plot(g["Eb"], g["best_tready.lam"], color=style.RADIO_COLORS[phy], linestyle="-", linewidth=LW)
    ax.plot(g["Eb"], g["best_tready.lam_cap"], color=style.RADIO_COLORS[phy], linestyle=":", linewidth=LW, alpha=0.4)
for phy in PHYS[1:]:
    g = df[df.radio == phy].reset_index(drop=True)
    # λ_sync reference: original script evaluated it with the largest capacitor of the sweep (KNOWN_ISSUES #13)
    lamsync = g.loc[g["circuit.capacitance"].idxmax(), "lam_sync_full"]
    xmax = g.loc[g["best_tready.lam"].ge(lamsync).idxmax(), "Eb"]
    ax.hlines(y=lamsync, xmin=0, xmax=xmax, color=style.RADIO_COLORS[phy], linestyle="--", linewidth=LW * 0.8, alpha=0.4)
ax.set_xscale("log")
ax.set_xlabel(r"Energy Budget ($E_b$) [mJ]", fontsize=FS)
ax.set_ylabel(r"Chosen $\lambda$", fontsize=FS)
ax.yaxis.set_major_locator(MaxNLocator(integer=True))
ax.tick_params(axis="both", labelsize=FS)
ax.set_yticks([l for l in range(0, 141) if l % 35 == 0])
capacitance_axis(ax)
handles = [Line2D([0], [0], color="gray", linestyle=":", linewidth=LW, label=r"$\lambda_{cap}$"),
           Line2D([0], [0], color="gray", linestyle="--", linewidth=LW, label=r"$\lambda_{sync}$")]
ax.legend(handles, [h.get_label() for h in handles], fontsize=FS, framealpha=1, loc="lower right")
save(fig, HERE / "figures/lambda.pdf")

fig, ax = plt.subplots(figsize=(6, 1.0))
ax.axis("off")
ax.legend(handles=[Line2D([0], [0], color=style.RADIO_COLORS[p], linewidth=LW, label=p) for p in PHYS],
          loc="center", ncol=3, frameon=False, fontsize=FS, handlelength=1.5, handletextpad=0.5, columnspacing=1.2)
save(fig, HERE / "figures/legend.pdf")
