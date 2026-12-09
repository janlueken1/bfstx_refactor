"""Paper figures: max. network size N meeting a latency bound, for several capacitors / harvesting powers.

Data:  bfstx run explorations/application/scalability_cap.json   (and scalability_power.json)
Plot:  python explorations/application/scalability_plot.py

The sweeps compute the best plan for every N. ``max_nodes`` then replays the original search: for each
latency bound, grow N from the previous result until the best t_round exceeds the bound.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import MaxNLocator

from bfstx.plot import header_legend, save, style

HERE = Path(__file__).parent
LATENCIES = range(1, 51)   # T_epoch = 1 … 50 s (paper)


def max_nodes(g: pd.DataFrame, latencies=LATENCIES, n_min=5) -> pd.DataFrame:
    """Largest N whose best t_ready fits each epoch bound (C3). The original script bounded t_round."""
    by_n = g.set_index("nodes")
    n_top = int(by_n.index.max()) + 1
    rows, checkpoint = [], n_min
    for lat in latencies:
        for N in range(checkpoint, n_top):
            t = by_n.loc[N, "best_tready.t_ready"]   # paper C3: T_ready ≤ T_epoch
            if pd.isna(t) or t > lat:
                break
        if N - 1 > checkpoint:
            checkpoint = N - 1
        rows.append({"lat": lat, "nodes": N - 1 if N - 1 > n_min else None, "lam": by_n.loc[N, "best_tready.lam"]})
    return pd.DataFrame(rows)


def figure(name: str, axis: str, title: str, fmt):
    df = pd.read_csv(HERE / f"results/{name}.csv")
    groups = sorted(df[axis].unique())
    fig, ax = plt.subplots(figsize=(8, 5))
    for i, v in enumerate(groups):
        r = max_nodes(df[df[axis] == v])
        ax.plot(r["lat"], r["nodes"], color=f"C{i}", linestyle="-", linewidth=style.LINEWIDTH)
    ax.set_xlabel("latency", fontsize=style.FONTSIZE)
    ax.set_ylabel("Nodes", fontsize=style.FONTSIZE)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.tick_params(axis="both", labelsize=style.FONTSIZE)
    ax.grid(axis="y")
    save(fig, HERE / f"figures/{name}.pdf")
    save(header_legend(title, [(fmt(v), f"C{i}") for i, v in enumerate(groups)]),
         HERE / f"figures/{name}_legend.pdf")


figure("scalability_cap", "circuit.capacitance", r"$C [mF]$:", lambda C: f"{C * 1e3:.3g}")
figure("scalability_power", "circuit.power", r"$P_{harv} [mW]$:", lambda p: f"{p * 1e3:.3g}")
