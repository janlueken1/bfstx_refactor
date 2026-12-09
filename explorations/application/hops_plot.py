"""Paper figure: t_ready over network diameter H for fixed λ.

Data:  bfstx run explorations/application/hops.json
Plot:  python explorations/application/hops_plot.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import MaxNLocator

from bfstx.plot import header_legend, save, style

HERE = Path(__file__).parent
df = pd.read_csv(HERE / "results/hops.csv")
lams = sorted(df["lambda"].unique())

fig, ax = plt.subplots(figsize=(8, 5))
for i, lam in enumerate(lams):
    g = df[df["lambda"] == lam].sort_values("protocol.H")
    ax.plot(g["protocol.H"], g["plan.t_ready0"], color=f"C{i}", linestyle="-", linewidth=style.LINEWIDTH)
ax.set_xlabel("hops", fontsize=style.FONTSIZE)
ax.set_ylabel("tready", fontsize=style.FONTSIZE)
ax.yaxis.set_major_locator(MaxNLocator(integer=True))
ax.tick_params(axis="both", labelsize=style.FONTSIZE)
ax.grid(axis="y")
save(fig, HERE / "figures/hops.pdf")
save(header_legend(r"\lambda:", [(str(l), f"C{i}") for i, l in enumerate(lams)]), HERE / "figures/hops_legend.pdf")
