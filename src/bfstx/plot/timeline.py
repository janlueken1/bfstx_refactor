"""Draw a round's partitioning (``PartitionPlan.timeline()``) — the graphical version of ``plan.ascii()``.

Two views:

* ``draw_timeline``  — real time axis: active (gold, sync part dark), recharge (aquamarine),
  external sync floods (purple); dashed lines every tsync after each sync.
* ``draw_layout``    — one row per partition, one cell per slot (sync slots dark), like ascii().
"""
from __future__ import annotations

import matplotlib.pyplot as plt
from matplotlib.patches import Patch

ACTIVE, SYNC, CHARGE, EXTERNAL = "gold", "darkgoldenrod", "mediumaquamarine", "mediumpurple"


def draw_timeline(timeline, ax=None, show_tsync: bool = True, legend: bool = True):
    if ax is None:
        _, ax = plt.subplots(figsize=(12, 2.2))
    for s in timeline.segments:
        if s.kind == "charge":
            ax.barh(0, s.duration, left=s.start, height=0.6, color=CHARGE, edgecolor="none")
        elif s.kind == "sync_external":
            ax.barh(0, s.duration, left=s.start, height=0.8, color=EXTERNAL, edgecolor="black", linewidth=0.5)
        else:
            ax.barh(0, s.duration, left=s.start, height=0.8, color=ACTIVE, edgecolor="black", linewidth=0.5)
            if s.sync_slots:
                ax.barh(0, s.duration * s.sync_slots / s.length, left=s.start, height=0.8, color=SYNC,
                        edgecolor="none")
    if show_tsync and timeline.tsync:
        for t0 in [0.0] + timeline.sync_times():
            ax.axvline(t0 + timeline.tsync, color="red", linestyle="--", linewidth=1, alpha=0.6)
    ax.axvline(timeline.t_round, color="black", linewidth=1.5)
    ax.set_xlim(0, max(timeline.t_ready, 1e-9) * 1.02)
    ax.set_yticks([])
    ax.set_xlabel("time [s]")
    ax.set_title(f"λ={timeline.lam}: Ns={timeline.n_sync} in-round, {timeline.n_sync_external} external | "
                 f"t_round={timeline.t_round:.4g} s (black line), t_ready={timeline.t_ready:.4g} s", fontsize=10)
    if legend:
        ax.legend(handles=[Patch(color=ACTIVE, label="active (data)"), Patch(color=SYNC, label="active (sync flood)"),
                           Patch(color=CHARGE, label="recharge"), Patch(color=EXTERNAL, label="external sync"),
                           plt.Line2D([], [], color="red", linestyle="--", label="tsync deadline")],
                  loc="upper center", bbox_to_anchor=(0.5, -0.45), ncol=5, fontsize=8, frameon=False)
    return ax


def draw_layout(plan, n_sync: int | None = None, ax=None, max_rows: int = 60):
    """Slot grid: one row per partition (execution order top→bottom)."""
    parts = plan.layout(n_sync)
    shown = parts[:max_rows]
    if ax is None:
        _, ax = plt.subplots(figsize=(10, max(1.5, 0.22 * len(shown) + 0.8)))
    for row, (length, sync_slots) in enumerate(shown):
        y = len(shown) - 1 - row
        if sync_slots:
            ax.barh(y, sync_slots, left=0, height=0.8, color=SYNC, edgecolor="white", linewidth=0.3)
        ax.barh(y, length - sync_slots, left=sync_slots, height=0.8, color=ACTIVE, edgecolor="white", linewidth=0.3)
    ax.set_yticks([len(shown) - 1 - i for i in range(len(shown))])
    ax.set_yticklabels([f"P{i}" for i in range(len(shown))], fontsize=7)
    ax.set_xlabel("slot")
    extra = f" (first {max_rows} of {len(parts)} shown)" if len(parts) > max_rows else ""
    ax.set_title(f"{len(parts)} partitions, dark = sync-flood slots{extra}", fontsize=10)
    return ax
