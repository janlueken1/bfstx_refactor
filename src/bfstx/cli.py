"""Command line interface.

  bfstx run   SPEC.json [-o OUT.csv] [--no-plot]   run a sweep (and its "plots", if any)
  bfstx plot  PLOTSPEC.json                        plot from an existing results file
  bfstx metrics                                    list available output metrics
  bfstx gui                                        open the explorer GUI in the browser
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main(argv=None):
    ap = argparse.ArgumentParser(prog="bfstx")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run a sweep spec")
    r.add_argument("spec")
    r.add_argument("-o", "--out")
    r.add_argument("--no-plot", action="store_true")
    r.add_argument("-q", "--quiet", action="store_true")
    p = sub.add_parser("plot", help="plot from a plot spec")
    p.add_argument("spec")
    sub.add_parser("metrics", help="list output metrics")
    g = sub.add_parser("gui", help="start the Streamlit explorer")
    g.add_argument("--port", default="8501")
    args = ap.parse_args(argv)

    if args.cmd == "metrics":
        from .sweep import describe_metrics
        print(describe_metrics())
        return 0

    if args.cmd == "gui":
        import subprocess
        import sys
        app = Path(__file__).with_name("gui") / "app.py"
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(app),
                                "--server.port", args.port, "--server.address", "127.0.0.1",
                                "--browser.gatherUsageStats", "false"])

    if args.cmd == "plot":
        from .plot import plot_from_spec
        for f in plot_from_spec(args.spec):
            print(f"wrote {f}")
        return 0

    from .sweep import run_sweep, save
    spec_path = Path(args.spec)
    spec = json.loads(spec_path.read_text())
    df = run_sweep(spec, progress=not args.quiet)
    out = Path(args.out) if args.out else spec_path.parent / spec.get("out", f"results/{spec_path.stem}.csv")
    save(df, spec, out)
    n_err = int((df.get("error", "") != "").sum()) if "error" in df else 0
    print(f"wrote {out} ({len(df)} rows, {n_err} with errors)")
    if spec.get("plots") and not args.no_plot:
        from .plot.figures import figure_from_spec
        for fs in spec["plots"]:
            for f in figure_from_spec(df, fs, spec_path.parent):
                print(f"wrote {f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
