"""Paper figures from results/Ns_over_lambda.csv: tsyncreal, tround, tready, N_s (+ legends).

Data:  bfstx run explorations/synchronization/Ns_over_lambda.json
Plot:  python explorations/synchronization/Ns_over_lambda_plot.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Polygon

from bfstx.plot import save, style

HERE = Path(__file__).parent
OUT = HERE / "figures"
FS, LW = style.FONTSIZE, style.LINEWIDTH
ACTIVE, CHARGE = "gold", "mediumaquamarine"

all_rows = pd.read_csv(HERE / "results/Ns_over_lambda.csv")
TSYNCS = sorted(all_rows["tsync"].unique())                      # [1, 2, 100]
COLORS = {t: f"C{len(TSYNCS) - 1 - i}" for i, t in enumerate(TSYNCS)}
feasible = all_rows[~all_rows["lambda_extended"]]                 # extended rows = first infeasible λ
ATOM = int(feasible["lambda"].min())
RHO = int(all_rows["rho"].iloc[0])


def lam_axis(ax):
    n = RHO // ATOM
    ax.set_xticks([i * ATOM for i in range(1, n + 1)])
    ax.set_xticklabels([i * ATOM if i % 5 == 0 or i == 1 else "" for i in range(1, n)] + [r"$\rho$"])


def mark_ends(ax, col, dy):
    """Red x + dotted riser + 'C7' at the end of each finite-tsync curve."""
    for t in TSYNCS[:2]:
        d = feasible[feasible.tsync == t]
        last = d[col].last_valid_index()
        x, y = d.loc[last, "lambda"], d.loc[last, col]
        ax.plot(x, y, marker="x", color="red", ms=12, mew=1.5, zorder=10)
        ax.vlines(x, y + dy, y, colors="red", linestyles=":", linewidth=LW * 0.8)
        ax.text(x + 1, y + dy, "C7", color="red", ha="center", va="bottom", fontsize=FS)


def finish(ax, ylabel):
    ax.set_xlabel(r"Partition length ($\lambda$)", fontsize=FS)
    ax.set_ylabel(ylabel, fontsize=FS)
    ax.tick_params(axis="both", labelsize=FS)
    ax.grid(axis="both")


# ── tsyncreal: stacked active/charge blocks between two syncs, tsync = 2 ────────────────
tsync = 2
d = feasible[feasible.tsync == tsync].reset_index(drop=True)
brk = all_rows[(all_rows.tsync == tsync) & (all_rows["lambda"] == d["lambda"].max() + 1)].iloc[0]
fs = FS * 0.65
fig, ax = plt.subplots(figsize=(16, 4))
w = 0.6
for _, r in d.iterrows():
    x, tp, tc, bottom = r["lambda"], r["plan.t_partition"], r["plan.t_charge"], 0.0
    for _ in range(int(r["plan.Np_sync"])):
        ax.bar(x, tp, bottom=bottom, width=w, color=ACTIVE, linewidth=1, edgecolor="black")
        bottom += tp
        ax.add_patch(Polygon([(x - w / 2, bottom + tc), (x + w / 2, bottom + tc), (x + w / 2, bottom)],
                             closed=True, facecolor=CHARGE, edgecolor="black", linewidth=0.8, zorder=2))
        bottom += tc
x_brk = brk["lambda"]
ax.set_xlabel(r"Partition length ($\lambda$)", fontsize=fs)
labels = [str(int(l)) if l % 5 == 0 else "" for l in d["lambda"]] + ["C7"]
labels[-2], labels[0] = "", str(ATOM)
ax.set_xticks(list(d["lambda"]) + [x_brk])
ax.set_xticklabels(labels)
ax.get_xticklabels()[-1].set_color("red")
ax.set_ylim([0, tsync + 0.1])
ax.set_xlim(6, len(d) + 8)
ax.set_yticks([0, 1, 2])
ax.set_yticklabels([0, 1, r"$T_{sync}$" + "\n= 2"])
ax.set_ylabel(r"Time $[s]$", fontsize=fs, labelpad=-10)
ax.tick_params(axis="both", labelsize=fs)
ax.grid(axis="y")
ax.axhline(y=tsync, color="black", linestyle="--", linewidth=LW * 0.8)
ax.bar(x_brk, brk["plan.t_partition"] + brk["plan.t_charge"], color="lightgray", linestyle=":",
       edgecolor="red", linewidth=2)
ax.plot(x_brk, 2, marker="x", color="red", ms=12, mew=3, zorder=10)
save(fig, OUT / "tsyncreal.pdf")

fig, ax = plt.subplots(figsize=(2.5, 0.4))
ax.legend(handles=[Patch(facecolor=ACTIVE, edgecolor="black", label="Active"),
                   Patch(facecolor=CHARGE, edgecolor="black", label="Charging")],
          loc="center", ncol=2, fontsize=FS, frameon=False, handlelength=1.2, handletextpad=0.4, columnspacing=1.0)
ax.axis("off")
save(fig, OUT / "tsync_legend.pdf")

# ── tround ──────────────────────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))
for t in TSYNCS:
    g = feasible[feasible.tsync == t]
    ax.plot(g["lambda"], g["plan.t_round"], color=COLORS[t], linewidth=LW)
mark_ends(ax, "plan.t_round", 4)
ax.set_xlim(0, RHO)
lam_axis(ax)
finish(ax, r"$T_{round}$ [s]")
lims = ax.get_xlim(), ax.get_ylim()
save(fig, OUT / "tround.pdf")

handles = [Line2D([0], [0], color="none", label=r"$T_{sync}$ [s]:")]
handles += [Line2D([0], [0], color=COLORS[t], linewidth=LW, label=str(t)) for t in TSYNCS[:-1]]
handles += [Line2D([0], [0], color=COLORS[TSYNCS[-1]], linewidth=LW, label="∞")]
fig, ax = plt.subplots(figsize=(len(handles) * 2.0, 0.4))
ax.axis("off")
ax.legend(handles=handles, loc="center", ncol=len(handles), fontsize=FS, frameon=False,
          handlelength=1.2, handletextpad=0.4, columnspacing=1.0)
save(fig, OUT / "tround_legend.pdf")

# ── N_s ─────────────────────────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))
for t in TSYNCS:
    g = feasible[feasible.tsync == t]
    ax.scatter(g["lambda"], g["plan.Ns"], color=COLORS[t], linewidth=LW)
for t in TSYNCS[:2]:  # end markers at the last valid t_ready, positioned on N_s
    g = feasible[feasible.tsync == t]
    last = g["plan.t_ready"].last_valid_index()
    x, y = g.loc[last, "lambda"], g.loc[last, "plan.Ns"]
    ax.plot(x, y, marker="x", color="red", ms=12, mew=1.5, zorder=10)
    ax.vlines(x, y + 6, y, colors="red", linestyles=":", linewidth=LW * 0.8)
    ax.text(x + 1, y + 6, "C7", color="red", ha="center", va="bottom", fontsize=FS)
finish(ax, r"$N_{s,round}$")
lam_axis(ax)
ax.set_xlim(lims[0])
save(fig, OUT / "N_s.pdf")

# ── tready ──────────────────────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))
for t in TSYNCS:
    g = feasible[feasible.tsync == t]
    ax.plot(g["lambda"], g["plan.t_ready"], color=COLORS[t], linewidth=LW)
mark_ends(ax, "plan.t_ready", 4)
lam_axis(ax)
finish(ax, r"$T_{ready}$ [s]")
ax.set_ylim(lims[1])
ax.set_xlim(lims[0])
save(fig, OUT / "tready.pdf")
print("wrote", sorted(p.name for p in OUT.glob("*.pdf")))
