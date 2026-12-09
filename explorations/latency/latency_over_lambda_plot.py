"""Paper figures: time (t_round, t_ready) and provisioned energy over λ, fsm vs naive.

Data:  bfstx run explorations/latency/latency_over_lambda.json
Plot:  python explorations/latency/latency_over_lambda_plot.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import ConnectionPatch, Rectangle
from matplotlib.ticker import MaxNLocator

from bfstx.plot import save, style

HERE = Path(__file__).parent
FS, LW = style.FONTSIZE, style.LINEWIDTH
df = pd.read_csv(HERE / "results/latency_over_lambda.csv")
rho = int(df["rho"].iloc[0])
COLORS = {"naive": "C0", "fsm": "C1"}
MODES = ["fsm", "naive"]


def lam_ticks(ax):
    ax.set_xticks([1, rho // 2, rho])
    ax.set_xticklabels(["1", f"{rho // 2}", r"$\rho$"])


# ── time ────────────────────────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))
for m in MODES:
    g = df[df["mode"] == m]
    ax.plot(g["lambda"], g["plan.t_round0"], color=COLORS[m], linestyle="-", linewidth=LW)
    ax.plot(g["lambda"], g["plan.t_ready0"], color=COLORS[m], linestyle="--", linewidth=LW)
ax.set_xlabel("Partition Length (λ)", fontsize=FS)
ax.set_ylabel(r"Time [s]", fontsize=FS)
lam_ticks(ax)
handles = [Line2D([0], [0], color="gray", linestyle="--", linewidth=LW, label=r"$T_{ready}$"),
           Line2D([0], [0], color="gray", linestyle="-", linewidth=LW, label=r"$T_{round}$")]
ax.legend(handles, [h.get_label() for h in handles], fontsize=FS, framealpha=0.5, loc="lower left")
ax.yaxis.set_major_locator(MaxNLocator(integer=True))
ax.tick_params(axis="both", labelsize=FS)
ax.grid(axis="y")
save(fig, HERE / "figures/latency_over_lambda.pdf")

fig, ax = plt.subplots(figsize=(2 * 2.5 + 2, 0.6))
ax.axis("off")
ax.legend(handles=[Line2D([0], [0], color=c, linestyle="-", linewidth=LW, label=m) for m, c in COLORS.items()],
          loc="center", ncol=2, fontsize=FS, frameon=False)
save(fig, HERE / "figures/latency_over_lambda_legend.pdf")

# ── energy with inset ───────────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))
for m in MODES:
    g = df[df["mode"] == m]
    ax.plot(g["lambda"], g["plan.e_round0"] * 1e3, color=COLORS[m], linestyle="-", linewidth=LW)
ins = ax.inset_axes([0.5, 0.25, 0.45, 0.5])
g = df[df["mode"] == "fsm"]
ins.plot(g["lambda"], g["plan.e_round0"] * 1e3, color=COLORS["fsm"], linestyle="-", linewidth=LW)
ins.set_xlim(7, 16)
ins.set_ylim(2.3, 3.2)
ins.tick_params(axis="both", labelsize=FS)
ins.grid(axis="both")
ins.set_xticks([7, 10, 13])
ax.set_xlabel("Partition Length (λ)", fontsize=FS)
ax.set_ylabel(r"Provisioned energy [$mJ$]", fontsize=FS)
lam_ticks(ax)
(x0, x1), (y0, y1) = ins.get_xlim(), ins.get_ylim()
ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, linewidth=1.2, edgecolor="gray", facecolor="none",
                       linestyle="-", zorder=10))
for ya, yb in ((y1, 1), (y0, 0)):
    fig.add_artist(ConnectionPatch(xyA=(x1, ya), coordsA=ax.transData, xyB=(0, yb), coordsB=ins.transAxes,
                                   color="gray", linewidth=1, linestyle="-"))
ax.tick_params(axis="both", labelsize=FS)
ax.grid(axis="y")
save(fig, HERE / "figures/energy.pdf")
