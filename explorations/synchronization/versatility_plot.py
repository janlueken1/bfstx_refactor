"""Paper figures: robustness of fixed partition lengths against harvested power.

  versatility_norm_fsm / versatility_raw_fsm / versatility_legend_fsm   (λ = 10, 24, 26, 27)
  versatility / versatility_legend                                     (λ = 10, 26, 27, 60; condensed)

Data:  bfstx run explorations/synchronization/versatility.json
Plot:  python explorations/synchronization/versatility_plot.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from bfstx import circuit_from_spec
from bfstx.plot import header_legend, save, style

HERE = Path(__file__).parent
OUT = HERE / "figures"
FS, LW = style.FONTSIZE, style.LINEWIDTH
df = pd.read_csv(HERE / "results/versatility.csv")
df["P_mW"] = df["circuit.power"] * 1e3
RHO = int(df["lambda"].max())
BASE_P = circuit_from_spec({"preset": "default", "efficiency_out": 0.85}).power_harv * 1e3   # red dashed line


def curve(lam: int) -> pd.DataFrame:
    """t_round/t_ready of λ: without sync if sync is external, NaN if λ breaks tsync, else with Ns syncs."""
    g = df[df["lambda"] == lam].sort_values("circuit.power").copy()
    external = ~g["plan.sync_internal"].astype(bool)
    broken = ~external & (g["plan.lam_sync_at"].isna() | (g["plan.lam_sync_at"] < lam))
    g["tround"] = np.where(external, g["plan.t_round0"], g["plan.t_round"])
    g["tready"] = np.where(external, g["plan.t_ready0"], g["plan.t_ready"])
    g.loc[broken, ["tround", "tready"]] = np.nan
    return g


baseline = df[df["lambda"] == RHO].sort_values("circuit.power")["plan.t_ready0"].to_numpy()


def log_power_axis(ax):
    ax.set_xlabel(r"$P_{harv}$ [$mW$]", fontsize=FS)
    ax.set_xscale("log")
    ax.set_xlim([0.1, 10])
    ax.set_xticks([0.1, 1, 10])
    ax.set_xticklabels([0.1, 1, 10])


# ── full version: λ = 10, 24, 26, 27 ────────────────────────────────────────────────────
LAMS = [10, 24, 26, 27]
curves = {l: curve(l) for l in LAMS}

fig, (top, ax) = plt.subplots(2, 1, figsize=(8, 5), sharex=True, gridspec_kw={"height_ratios": [1, 3]})
ins = ax.inset_axes([0.55, 0.7, 0.4, 0.6])
for i, l in enumerate(LAMS):
    g = curves[l]
    norm = g["tready"].to_numpy() / baseline
    top.plot(g["P_mW"], norm, color=f"C{i + 1}", linewidth=LW)
    ax.plot(g["P_mW"], norm, color=f"C{i + 1}", linewidth=LW)
    ins.plot(g["P_mW"], norm, color=f"C{i + 1}", linewidth=LW, alpha=1 if l in (26, 27) else 0.2)
top.set_ylim(3.9, 4.5)
ax.set_ylim(0.9, 2.1)
top.spines["bottom"].set_visible(False)
ax.spines["top"].set_visible(False)
top.tick_params(axis="x", which="both", bottom=False, top=False, labelbottom=False, labeltop=False)
ax.xaxis.tick_bottom()
d = 0.01   # broken-axis diagonals
kw = dict(transform=top.transAxes, color="k", clip_on=False)
top.plot((-d, +d), (-d, +d), **kw)
top.plot((1 - d, 1 + d), (-d, +d), **kw)
kw.update(transform=ax.transAxes)
ax.plot((-d, +d), (1 - d, 1 + d), **kw)
ax.plot((1 - d, 1 + d), (1 - d, 1 + d), **kw)
ins.set_xlim(0.45, 0.6)
ins.set_ylim(1.25, 1.7)
ins.set_xticklabels([])
ins.set_yticklabels([])
ax.indicate_inset_zoom(ins, edgecolor="black", linewidth=LW * 0.5)
ins.tick_params(axis="both", labelsize=FS)
ins.axvline(x=BASE_P, color="red", linewidth=LW * 0.8, linestyle="--")
log_power_axis(ax)
ax.set_ylabel(r"Normalized $T_{ready}$", fontsize=FS)
ax.yaxis.set_label_coords(-0.08, 0.6)
ax.set_yticks([1, 2])
top.set_yticks([4.3])
top.tick_params(axis="both", labelsize=FS)
ax.tick_params(axis="both", labelsize=FS)
ax.grid(axis="x")
top.grid(axis="x")
ax.axhline(y=1, color="C0", linewidth=LW)
for a in (ax, top):
    a.axvline(x=BASE_P, color="red", linewidth=LW * 0.8, linestyle="--")
fig.tight_layout()
fig.subplots_adjust(hspace=0.05)
fig.savefig(OUT / "versatility_norm_fsm.pdf", format="pdf", dpi=300, bbox_inches="tight")
plt.close(fig)

fig, ax = plt.subplots(figsize=(8, 5))
ax.plot(curves[10]["P_mW"], baseline, color="C0", linewidth=LW)
for i, l in enumerate(LAMS):
    ax.plot(curves[l]["P_mW"], curves[l]["tready"], color=f"C{i + 1}", linewidth=LW)
log_power_axis(ax)
ax.axvline(x=BASE_P, color="red", linewidth=LW * 0.8, linestyle="--")
ax.set_ylabel(r"$T_{ready}$ [s]", fontsize=FS)
ax.set_yscale("log")
ax.tick_params(axis="both", labelsize=FS)
ax.grid(axis="x")
save(fig, OUT / "versatility_raw_fsm.pdf")

entries = [(r"$\rho$", "C0")] + [(str(l), f"C{i + 1}") for i, l in enumerate(LAMS)]
save(header_legend(r"$\lambda$:", entries), OUT / "versatility_legend_fsm.pdf")

# ── condensed version: λ = 10, 26, 27, 60 ───────────────────────────────────────────────
LAMS_C = [10, 26, 27, 60]
fig, ax = plt.subplots(figsize=(8, 5))
ins = ax.inset_axes([0.50, 0.5, 0.48, 0.48])
for i, l in enumerate(LAMS_C):
    g = curve(l)
    ax.plot(g["P_mW"], g["tready"], color=f"C{i + 1}", linewidth=LW)
    ins.plot(g["P_mW"], g["tready"], color=f"C{i + 1}", linewidth=LW, alpha=1 if l in (26, 27) else 0.6)
ins.set_xlim(0.46, 0.54)
ins.set_ylim(4, 9)
ins.set_xticklabels([])
ins.set_yticklabels([])
ax.indicate_inset_zoom(ins, edgecolor="black", linewidth=LW * 0.5)
ins.tick_params(axis="both", labelsize=FS)
ins.axvline(x=BASE_P, color="red", linewidth=LW * 0.8, linestyle="--")
log_power_axis(ax)
ax.axvline(x=BASE_P, color="red", linewidth=LW * 0.8, linestyle="--")
ax.set_ylabel(r"$T_{ready}$ [s]", fontsize=FS)
ax.set_yscale("log")
ax.tick_params(axis="both", labelsize=FS)
ax.grid(axis="x")
save(fig, OUT / "versatility.pdf")
save(header_legend(r"$\lambda$:", [(str(l), f"C{i + 1}") for i, l in enumerate(LAMS_C)], linewidth=LW * 1.2),
     OUT / "versatility_legend.pdf")
