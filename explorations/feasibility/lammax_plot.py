"""Paper figure: lambda_cap over energy budget, with a capacitance top axis.

Data:  bfstx run explorations/feasibility/lammax.json
Plot:  python explorations/feasibility/lammax_plot.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.ticker import LogLocator

from bfstx import circuit_from_spec
from bfstx.plot import legend_figure, line, save, style

HERE = Path(__file__).parent
df = pd.read_csv(HERE / "results/lammax.csv")


def eb_mJ(C):  # energy budget of the default circuit at capacitance C [F]
    return circuit_from_spec({"preset": "default", "efficiency_out": 0.85, "capacitance": C}).energy_budget * 1e3


ax, handles = line(df, "energy_budget", "lam_cap", hue="radio", style_by="payload", scale={"energy_budget": 1e3})
ax.set_xscale("log")
ax.set_xlabel(r"Energy Budget ($E_b$) [mJ]")
ax.set_ylabel(r"$\lambda_{cap}$", va="top")
style.apply(ax)

C_ref = [20e-6, 220e-6, 3.3e-3, 33e-3]
for C in C_ref:
    ax.axvline(eb_mJ(C), color="C3", linestyle="--", linewidth=style.LINEWIDTH)

C_min, C_max = df["circuit.capacitance"].min(), df["circuit.capacitance"].max()
ax.set_xlim(eb_mJ(C_min), eb_mJ(C_max))
ax.set_ylim([0, 500])
ax.set_yticks([0, 500])

top = ax.twiny()
top.set_xscale("log")
top.set_xlim(ax.get_xlim())
top.set_xlabel(r"Capacitance ($C$) [$mF$]", fontsize=style.FONTSIZE)
top.tick_params(axis="x", labelsize=style.FONTSIZE)
top.set_xticks([eb_mJ(C) for C in C_ref])
top.set_xticklabels([f"{C * 1e3:.2g}" for C in C_ref], fontsize=style.FONTSIZE)
minor = LogLocator(base=10, subs=np.arange(2, 10)).tick_values(C_min * 1e6, C_max * 1e6) * 1e-6
minor = minor[(minor >= C_min) & (minor <= C_max)]
top.set_xticks([eb_mJ(C) for C in minor], minor=True)
top.set_xticklabels([], minor=True)

save(ax.figure, HERE / "figures/lammax.pdf")
# phys on row 1, payloads on row 2 (legend fills column-major)
n_phy = df["radio"].nunique()
phy_h, pld_h = handles[:n_phy], handles[n_phy:]
for h in pld_h:
    h.set_label(f"{h.get_label()} B")
save(legend_figure([h for pair in zip(phy_h, pld_h) for h in pair], ncol=n_phy), HERE / "figures/lammax_legend.pdf")
print("wrote", HERE / "figures/lammax.pdf")
