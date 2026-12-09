"""Paper figure: lambda_sync over harvested power, with the 220 µF lambda_cap as reference.

Data:  bfstx run explorations/feasibility/lamsync.json
Plot:  python explorations/feasibility/lamsync_plot.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from bfstx import build_system
from bfstx.plot import header_legend, save, style

HERE = Path(__file__).parent
df = pd.read_csv(HERE / "results/lamsync.csv")
tsyncs = sorted(df["tsync"].unique())
FS, LW, YLIM = style.FONTSIZE, style.LINEWIDTH, 150

# reference annotation: lambda_cap of a 220 µF capacitor (independent of power and tsync)
lam_cap_ref = build_system("NARROWBAND", 38, circuit={"preset": "default", "efficiency_out": 0.85, "capacitance": 220e-6},
                           protocol={"type": "glossy", "H": 5, "R": 2}, nodes=100).feasibility.lam_cap

fig, ax = plt.subplots(figsize=(8, 5))
for i, t in enumerate(tsyncs):
    g = df[df.tsync == t].sort_values("circuit.power")
    ax.plot(g["circuit.power"] * 1e6, g["lam_sync"], color=f"C{i}", linestyle="-", linewidth=LW)
ax.set_xlabel(r"$P_{harv}$ [$\mu$W]", fontsize=FS)
ax.set_ylabel(r"$\lambda_{sync}$", fontsize=FS, va="center")
ax.set_xscale("log")
ax.set_xlim([10, 2000])
ax.set_ylim([0, YLIM])
ax.tick_params(axis="both", labelsize=FS)
ax.grid(axis="x")
ax.axhline(y=lam_cap_ref, linestyle="--", color="C3", linewidth=LW)
ax.set_yticks([int(df["atom"].iloc[0]), lam_cap_ref, YLIM])
ax.set_yticklabels([r"$λ_{atom}$", r"$λ_{cap}^{220}$", YLIM])
labels = ax.get_yticklabels()
labels[0].set_verticalalignment("bottom")
labels[1].set_verticalalignment("bottom")
labels[-1].set_verticalalignment("top")
save(fig, HERE / "figures/lamsync.pdf")
save(header_legend(r"$T_{sync}$ [s]:", [(str(t), f"C{i}") for i, t in enumerate(tsyncs)]),
     HERE / "figures/lamsync_legend.pdf")
