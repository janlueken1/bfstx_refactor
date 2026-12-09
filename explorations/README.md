# Explorations

Each exploration = **spec** (`*.json`, what to compute) + **figure script** (`*_plot.py`, reads only the CSV).
All specs use the paper circuit (`efficiency_out: 0.85`), so the figures match the paper.

```bash
source .venv/bin/activate
bfstx run explorations/<topic>/<name>.json      # -> <topic>/results/<name>.csv
python explorations/<topic>/<name>_plot.py      # -> <topic>/figures/*.pdf
./explorations/run_all.sh                       # everything (scalability_* takes a few minutes)
```

| Spec | Figure script | Figures |
|---|---|---|
| `feasibility/lammax.json` | `lammax_plot.py` | lammax, lammax_legend |
| `feasibility/lamsync.json` | `lamsync_plot.py` | lamsync, lamsync_legend |
| `latency/latency_over_lambda.json` | `latency_over_lambda_plot.py`, `sequence_plot.py` | latency_over_lambda(+legend), energy, sequences |
| `optimization/comparison.json` | `comparison_plot.py` | tready, tround, lambda, legend |
| `optimization/zoom.json` | `zoom_plot.py` | zoom_tround, zoom_legend |
| `synchronization/Ns_over_lambda.json` | `Ns_over_lambda_plot.py` | tsyncreal, tsync_legend, tround(+legend), tready, N_s |
| `synchronization/versatility.json` | `versatility_plot.py` | versatility_norm_fsm, versatility_raw_fsm, versatility_legend_fsm, versatility, versatility_legend |
| `application/hops.json` | `hops_plot.py` | hops, hops_legend |
| `application/scalability_cap.json`, `scalability_power.json` | `scalability_plot.py` | scalability_cap/power (+legends) |

All figures were compared pixel by pixel with the output of the original scripts. They are identical, except for
`lammax` (0.05%: the capacitance grid is generated in F instead of µF) and `zoom_tround` (a garbage tick label, see KNOWN_ISSUES #14).
