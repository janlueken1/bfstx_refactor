"""Plotting helpers that consume sweep DataFrames (never the model directly).

Either call the helpers from a short figure script, or describe figures in a plot spec::

    {"data": "results/lammax.csv",
     "figures": [{"kind": "line", "x": "energy_budget", "y": "lam_cap",
                  "hue": "radio", "style": "payload", "where": {"mode": "fsm"},
                  "xscale": "log", "ylim": [0, 500], "scale": {"energy_budget": 1e3},
                  "xlabel": "Energy budget [mJ]",
                  "out": "figures/lammax.pdf", "legend": "separate"}]}
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from . import style  # noqa: E402


def select(df: pd.DataFrame, where: dict | None = None) -> pd.DataFrame:
    """Filter rows: ``{"radio": "UWB", "payload": [2, 38]}``."""
    if not where:
        return df
    mask = pd.Series(True, index=df.index)
    for col, val in where.items():
        mask &= df[col].isin(val) if isinstance(val, list) else (df[col] == val)
    return df[mask]


def _color_for(value, i):
    return style.RADIO_COLORS.get(value, f"C{i % 10}")


def line(df: pd.DataFrame, x: str, y: str, *, hue: str | None = None, style_by: str | None = None,
         where: dict | None = None, ax=None, scale: dict | None = None, marker: bool = False,
         linewidth: float = style.LINEWIDTH, **plot_kw):
    """One line per (hue, style) group. Returns (ax, legend handles)."""
    data = select(df, where).copy()
    for col, factor in (scale or {}).items():
        data[col] = data[col] * factor
    if ax is None:
        _, ax = style.new_figure()
    hue_vals = list(dict.fromkeys(data[hue])) if hue else [None]
    sty_vals = list(dict.fromkeys(data[style_by])) if style_by else [None]
    for hi, hv in enumerate(hue_vals):
        for si, sv in enumerate(sty_vals):
            g = data
            if hue:
                g = g[g[hue] == hv]
            if style_by:
                g = g[g[style_by] == sv]
            if g.empty:
                continue
            g = g.sort_values(x)
            ax.plot(g[x], g[y], color=_color_for(hv, hi), linestyle=style.LINESTYLES[si % len(style.LINESTYLES)],
                    marker=style.MARKERS[si % len(style.MARKERS)] if marker else None,
                    linewidth=linewidth, **plot_kw)
    handles = []
    if hue:
        handles += [Line2D([0], [0], color=_color_for(v, i), linewidth=linewidth, label=str(v))
                    for i, v in enumerate(hue_vals)]
    if style_by:
        handles += [Line2D([0], [0], color="black", linewidth=linewidth,
                           linestyle=style.LINESTYLES[i % len(style.LINESTYLES)], label=str(v))
                    for i, v in enumerate(sty_vals)]
    return ax, handles


def legend_figure(handles, ncol: int | None = None, fontsize: int = style.FONTSIZE):
    """Stand-alone legend (paper style: legends exported as their own PDF)."""
    ncol = ncol or max(1, len(handles))
    fig, ax = plt.subplots(figsize=(2 * ncol * 0.5 + 2, 1.0))
    ax.axis("off")
    ax.legend(handles=handles, loc="center", ncol=ncol, fontsize=fontsize, frameon=False)
    fig.tight_layout()
    return fig


def save(fig, path: str | Path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, format=path.suffix.lstrip(".") or "pdf", dpi=300, bbox_inches="tight")
    plt.close(fig)
    return path


def figure_from_spec(df: pd.DataFrame, fs: dict, base_dir: Path = Path(".")) -> list[Path]:
    kind = fs.get("kind", "line")
    if kind != "line":
        raise ValueError(f"unsupported figure kind '{kind}' (write a figure script instead)")
    ax, handles = line(df, fs["x"], fs["y"], hue=fs.get("hue"), style_by=fs.get("style"), where=fs.get("where"),
                       scale=fs.get("scale"), marker=fs.get("marker", False))
    ax.set_xlabel(fs.get("xlabel", style.label(fs["x"])))
    ax.set_ylabel(fs.get("ylabel", style.label(fs["y"])))
    for axis in ("x", "y"):
        if f"{axis}scale" in fs:
            getattr(ax, f"set_{axis}scale")(fs[f"{axis}scale"])
        if f"{axis}lim" in fs:
            getattr(ax, f"set_{axis}lim")(fs[f"{axis}lim"])
    style.apply(ax)
    out = base_dir / fs["out"]
    written = []
    legend = fs.get("legend", "inline")
    if legend == "inline" and handles:
        ax.legend(handles=handles, fontsize=style.FONTSIZE * 0.6)
    written.append(save(ax.figure, out))
    if legend == "separate" and handles:
        written.append(save(legend_figure(handles, ncol=fs.get("legend_ncol")),
                            out.with_name(out.stem + "_legend" + out.suffix)))
    return written


def plot_from_spec(spec: dict | str | Path, data: pd.DataFrame | None = None) -> list[Path]:
    base_dir = Path(".")
    if not isinstance(spec, dict):
        base_dir = Path(spec).parent
        spec = json.loads(Path(spec).read_text())
    if data is None:
        data = pd.read_csv(base_dir / spec["data"])
    out = []
    for fs in spec["figures"]:
        out += figure_from_spec(data, fs, base_dir)
    return out


def header_legend(title: str, entries: list[tuple[str, str]], linewidth: float = style.LINEWIDTH,
                  fontsize: int = style.FONTSIZE, linestyles: list[str] | None = None):
    """Single-row legend ``<title>  ── a  ── b …`` (paper style). ``entries`` = [(label, color), ...]."""
    handles = [Line2D([0], [0], color="none", label=title)]
    for i, (lab, col) in enumerate(entries):
        ls = linestyles[i] if linestyles else "-"
        handles.append(Line2D([0], [0], color=col, linewidth=linewidth, linestyle=ls, label=lab))
    fig, ax = plt.subplots(figsize=(len(handles) * 2.0, 0.4))
    ax.axis("off")
    ax.legend(handles=handles, loc="center", ncol=len(handles), fontsize=fontsize, frameon=False,
              handlelength=1.2, handletextpad=0.4, columnspacing=1.0)
    return fig
