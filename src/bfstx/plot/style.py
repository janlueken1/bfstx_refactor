"""Shared paper style (from the original configs.py)."""
import matplotlib.pyplot as plt

FONTSIZE = 27
LINEWIDTH = 4
PHYS = ["BLE1M", "UWB", "NARROWBAND"]
RADIO_COLORS = {"UWB": "C0", "BLE1M": "C2", "NARROWBAND": "C1", "BLE125K": "C4", "BLE500K": "C5"}
LINESTYLES = ["-", "--", ":", "-."]
MARKERS = ["o", "s", "^", "D", "v"]

LABELS = {
    "circuit.capacitance": r"Capacitance ($C$) [F]",
    "energy_budget": r"Energy Budget ($E_b$) [J]",
    "lam_cap": r"$\lambda_{cap}$",
    "lam_sync": r"$\lambda_{sync}$",
    "lam_max": r"$\lambda_{max}$",
    "lambda": r"$\lambda$",
    "plan.t_round": r"$t_{round}$ [s]",
    "plan.t_ready": r"$t_{ready}$ [s]",
    "plan.Ns": r"$N_s$",
    "tsync": r"$t_{sync}$ [s]",
    "nodes": r"$N$",
}


def label(col: str) -> str:
    return LABELS.get(col, col)


def apply(ax, fontsize: int = FONTSIZE, grid: bool = True):
    ax.tick_params(axis="both", labelsize=fontsize)
    ax.xaxis.label.set_size(fontsize)
    ax.yaxis.label.set_size(fontsize)
    if grid:
        ax.grid(True)


def new_figure(figsize=(8, 5)):
    return plt.subplots(figsize=figsize)
