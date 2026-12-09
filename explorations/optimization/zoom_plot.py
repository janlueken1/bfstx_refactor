"""Paper figure: best t_round when optimising for t_round (dotted) vs t_ready (solid), 200-500 µF.

Data:  bfstx run explorations/optimization/zoom.json
Plot:  python explorations/optimization/zoom_plot.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D

from bfstx import circuit_from_spec
from bfstx.plot import save, style

HERE = Path(__file__).parent
FS, LW = style.FONTSIZE, style.LINEWIDTH
STYLES = {"tround": (0, (1, 1)), "tready": "-"}      # line style = optimisation metric
df = pd.read_csv(HERE / "results/zoom.csv")
df["Eb"] = df["energy_budget"] * 1e3
color = style.RADIO_COLORS["NARROWBAND"]

fig, ax = plt.subplots(figsize=(8, 5))
for metric in ("tround", "tready"):
    ax.plot(df["Eb"], df[f"best_{metric}.t_round"], color=color, linestyle=STYLES[metric], linewidth=LW)
ax.set_xlabel(r"Energy Budget ($E_b$) [mJ]", fontsize=FS)
ax.set_ylabel(r"$T_{round}$", fontsize=FS)
ax.tick_params(axis="both", labelsize=FS)
ax.grid()
ax.set_xlim(df["Eb"].min(), df["Eb"].max())
# NOTE reproduces the original script: the capacitance (already in F) is scaled by 1e-3 again,
# so these ticks land at Eb≈0, outside the axis (KNOWN_ISSUES #14). Kept for an identical figure.
cap_xticks = [df["circuit.capacitance"].min(), df["circuit.capacitance"].max()]
e_xticks = [round(circuit_from_spec({"preset": "default", "efficiency_out": 0.85, "capacitance": C * 1e-3})
                  .energy_budget * 1e3, 2) for C in cap_xticks]
top = ax.twiny()
top.set_xlim(ax.get_xlim())
ax.set_xticks(e_xticks)
top.set_xticks(e_xticks)
top.set_xticklabels(cap_xticks)
top.set_xlabel(r"Capacitance ($C$) [mF]", fontsize=FS)
top.tick_params(axis="x", labelsize=FS)
save(fig, HERE / "figures/zoom_tround.pdf")

fig, ax = plt.subplots(figsize=(6, 1.0))
ax.axis("off")
ax.legend(handles=[Line2D([], [], color="none", label="Optimized for:")] +
          [Line2D([0], [0], color="black", linewidth=LW, linestyle=STYLES[m], label=m) for m in ("tround", "tready")],
          loc="center", ncol=3, frameon=False, fontsize=FS, handlelength=1.5, handletextpad=0.5, columnspacing=1.2)
save(fig, HERE / "figures/zoom_legend.pdf")
