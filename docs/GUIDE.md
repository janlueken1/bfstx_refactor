# bfstx guide

## 1. Setup and "No module named bfstx"

The package is installed in the project's virtual environment (`.venv`), **not** in your system Python.
Always use the venv's Python:

```bash
cd ~/workspace/bfstx_ref
source .venv/bin/activate      # this terminal now uses .venv/bin/python and the `bfstx` command
python explorations/feasibility/lammax_plot.py
# or, without activating:
.venv/bin/python explorations/feasibility/lammax_plot.py
```

In VS Code, select `.venv/bin/python` as the interpreter (Ctrl+Shift+P → "Python: Select Interpreter").
The install is *editable*, so changes in `src/bfstx/` take effect immediately without reinstalling.
To set up from scratch: `python -m venv --system-site-packages .venv && .venv/bin/pip install -e '.[dev]'`.

## 2. Project files

- **`pyproject.toml`** tells pip how to install `src/bfstx` as the package `bfstx`. Once it is installed,
  `import bfstx` works from any folder, so scripts don't need `sys.path.append('../../lib')`. The file also lists the
  dependencies, defines the `bfstx` terminal command (→ `bfstx/cli.py:main`) and holds the pytest settings.
- **`__init__.py`** marks a folder as an importable package. These files contain no logic. They only re-export the
  important names, so that `from bfstx import build_system` works.

## 3. Old file → new location

| New | Old |
|---|---|
| `phy/airtime.py`, `phy/slots.py`, `phy/radio.py` | `air_time_computation.py`, `slots.py`, `radio.py` |
| `energy/circuit.py` | `circuit.py` + circuit dicts in `configs.py` |
| `protocols/glossy.py` (+ interface in `protocols/base.py`) | `fsm.py` (DP code unchanged) + `protocol.py` |
| `model/system.py`, `model/partition.py` | `Model.get_tpartition`, `calc_tround`, `calc_tready`, `calc_synchronization_overhead`, … |
| `model/optimize.py` | `get_seq_lambda_ebudget / _sync / _latency / _best_sync` |
| `sweep/`, `plot/`, `cli.py` | new: replaces the loops and plotting code in each old exploration script |
| `plot/style.py` | plotting constants in `configs.py` |

## 4. Main objects

```
Radio ──┐   slot durations & energies (phy/)
Circuit ┼─> System ──plan(λ)──> PartitionPlan
Protocol┘   (+ nodes, tsync)     Ns, Np, lam_zero, t_round, t_ready, e_round, t_charge, ...
```

- **`System`**: one fully specified scenario. It provides the `costmap` (worst-case energy of L consecutive slots, from
  the protocol), `feasibility` (`lam_cap`, `lam_sync`, `lam_max`) and `best("tready")`. It is immutable, so make
  variations with `system.with_(tsync=5)`.
- **`PartitionPlan`**: everything about splitting the round into partitions of length λ. Each value is computed the
  first time you access it and then reused. `plan.t_ready_at(n)` gives the value for a different number of syncs, and
  `print(plan.ascii())` shows the partition/sync layout.

```python
from bfstx import build_system
s = build_system("BLE1M", 38, circuit={"preset": "default", "capacitance": 5e-3},
                 protocol={"type": "glossy", "H": 5, "R": 2, "E": 0}, nodes=20, tsync=60)
s.feasibility
p = s.plan(21); p.Ns, p.t_ready
```

### Timeline and charging models
`plan.timeline()` steps through the round and returns segments (`active` / `charge` / `sync_external`)
with absolute start and end times. `plan.layout()` gives the partitions as `(length, sync_slots)`. Every recharge
goes through `system.charge_model` (`energy/charging.py`). The default `ConstantPower` model is the original
closed-form formula. Harvesting traces, leakage or DC bias will be new `ChargeModel` classes, used via
`system.with_(charge_model=...)`. They receive each recharge's start time, so the timeline handles time-varying
behaviour automatically.

## 5. Running an exploration: compute the data, then plot it

Example: `explorations/synchronization/Ns_over_lambda.json`

**A. Write the spec**
```json
"base":    {"radio": "NARROWBAND", "payload": 38, "circuit": {"preset": "default"},
            "protocol": {"type": "glossy", "H": 5, "R": 2, "E": 0}, "nodes": 5, "tsync": 60},
"sweep":   {"tsync": [1, 2, 100]},          // all combinations of these values
"lambda":  "costmap_sync",                  // optional: one row per partition length λ
"outputs": ["plan.Ns", "plan.t_round", "plan.t_ready"],
"out":     "results/Ns_over_lambda.csv"
```
- `sweep` keys can use dotted paths into `base`: `"circuit.capacitance"`, `"protocol.H"`.
- Values: a list, `{"logspace": [a, b, n]}`, `{"linspace": [a, b, n]}` or `{"range": [a, b, step]}`.
- `zip`: axes that change together instead of in all combinations.
- `lambda`: `feasible` (atom..lam_max), `cap`, `all`, `costmap_sync` (legacy), a list or a range.
- `bfstx metrics` lists every output name. Names starting with `plan.` need a `lambda` entry.

**B. Run it:** `bfstx run explorations/synchronization/Ns_over_lambda.json`

What happens inside (`sweep/runner.py`):
1. `grid(spec)`: makes one config per combination (a copy of `base` with the swept values inserted).
2. `build_system(**cfg)`: turns the config into a `System`.
3. For each λ: `system.plan(λ)`. Each output name is looked up in `sweep/metrics.py` and evaluated.
4. Rows go to the CSV: swept parameters, `lambda`, the outputs and `error`. Errors are recorded
   in the row and don't stop the run. A `.spec.json` copy of the spec is saved next to the CSV.

**C. Plot it**
- Quick figures: add a `"plots"` list to the spec (see `feasibility/lammax.json`). They are created by `bfstx run`.
- Paper figures: write a short script that only reads the CSV (see `feasibility/lammax_plot.py`):
  `pd.read_csv` → `bfstx.plot.line(...)` → matplotlib tweaks → `bfstx.plot.save(...)`.

### Checklist for a new exploration
1. Copy an existing `.json` and change `base`, `sweep` and `outputs`.
2. `bfstx run my.json` and check the CSV and its `error` column.
3. Add quick plots to the spec, or write a `*_plot.py` script for the final figure.
4. If you need a quantity that isn't listed by `bfstx metrics`, add a property to `PartitionPlan` or `System`
   and one line in `sweep/metrics.py`.

## 6. Tests
`pytest -q` checks against `tests/golden/golden.json` (values from the old code) and the API tests.
Run it after every model change.

## 7. GUI

`bfstx gui` (with `.venv` active) starts the explorer at http://127.0.0.1:8501. It is only reachable from
your own machine. Stop it with Ctrl+C. The GUI is a thin layer: it only calls `build_system`, `PartitionPlan`
and `run_sweep`, so whatever you see can be reproduced in code or with `bfstx run`.

- **Sidebar**: the scenario (PHY, payload, circuit, protocol, N, tsync). "Scenario as JSON" shows it in the
  same format as the `base` of a spec.
- **Scenario & partitioning**: λ_cap, λ_sync, λ_max, the best λ for t_ready and t_round, and a λ slider. For the
  chosen λ you see all plan quantities, the **timeline** (active partitions in gold, sync-flood part dark,
  recharge in green, external syncs in purple, red dashed line = tsync deadline after each sync, black line =
  t_round), the **slot layout** (one row per partition, the graphical `ascii()`), the raw segments, and t_round/t_ready over
  all feasible λ. λ beyond λ_max is allowed, so you can see *why* it fails.
- **Sweep**: choose an x parameter (range or log range), optionally a "one line per value of" parameter
  (e.g. λ = 14, 21, 28) and outputs. Then click *Run sweep*. You can download the plot (PDF), the data (CSV) and
  the **spec (JSON)**. The spec runs unchanged with `bfstx run`, so a GUI experiment can become a scripted
  exploration.
- **Explorations**: pick any spec in `explorations/`, edit it in place (edits are not saved), run it or load
  its existing CSV, and plot any column. Paper figures still come from the `*_plot.py` scripts.

The drawings are also available in code: `bfstx.plot.timeline.draw_timeline(plan.timeline())` and
`draw_layout(plan)`.
