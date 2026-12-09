"""Paper figure: worst-case slot sequences for a few λ (fsm costing).

Data:  bfstx run explorations/latency/latency_over_lambda.json   (column plan.sequence)
Plot:  python explorations/latency/sequence_plot.py
"""
from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import pandas as pd

from bfstx.plot import save, style

HERE = Path(__file__).parent
LAMS = [7, 10, 13]
OFFSETS = {13: 0, 10: 1, 7: 6}            # starting slot index per λ
BOUNDARIES = [3, 10]                       # flood boundaries (slot index)
FILL = {"TX": "#FFE6CC", "RX": "#F8CECC", "RE": "#F5F5F5", "ID": "#F5F5F5"}
EDGE = {"TX": "#D6B656", "RX": "#B85450", "RE": "#666666", "ID": "#666666"}
GRAY = "#C8C8C8"
SLOT_W, ROW_SPACING, HEIGHT = 2, 0.5, 0.35

df = pd.read_csv(HERE / "results/latency_over_lambda.csv")
rows = df[(df["mode"] == "fsm") & df["lambda"].isin(LAMS)].sort_values("lambda")
fig, ax = plt.subplots(1, 1, figsize=(20, 4))
max_slots = 0
for i, (_, r) in enumerate(rows.iterrows()):
    y, slots, off = i * ROW_SPACING, r["plan.sequence"].split(), OFFSETS[r["lambda"]]
    max_slots = max(max_slots, off + len(slots))
    for j, s in enumerate(slots):
        x = (j + off) * SLOT_W
        ax.add_patch(mpatches.FancyBboxPatch((x, y - HEIGHT / 2), SLOT_W * 0.92, HEIGHT, boxstyle="round,pad=0.02",
                                             facecolor=FILL.get(s, GRAY), edgecolor=EDGE.get(s, GRAY), linewidth=0.5))
        ax.text(x + SLOT_W * 0.46, y, s, ha="center", va="center", fontsize=style.FONTSIZE * 1.1,
                color="#333", fontweight="bold")   # all fill colours are light -> dark text
ax.set_xlim(-0.2, max_slots * SLOT_W)
ax.set_ylim(-0.6 * ROW_SPACING, (len(rows) - 1) * ROW_SPACING + 0.3)
ax.set_yticks([i * ROW_SPACING for i in range(len(rows))])
for lab in ax.set_yticklabels([f"λ={l}" for l in rows["lambda"]], fontsize=style.FONTSIZE):
    lab.set_multialignment("left")
ax.set_xticks([])
ax.tick_params(left=False)
for sp in ax.spines.values():
    sp.set_visible(False)
for off in BOUNDARIES:
    ax.axvline(off * SLOT_W - 0.08, color="gray", linewidth=4, zorder=0)
fig.tight_layout()
fig.savefig(HERE / "figures/sequences.pdf", dpi=150, bbox_inches="tight", format="pdf")
