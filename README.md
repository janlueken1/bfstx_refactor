# bfstx: STX flooding on batteryless devices

An analytical model of synchronous-transmission (Glossy-style) flooding on energy-harvesting nodes.
A round of `N` floods is split into **partitions** of λ slots. Each partition must fit in one capacitor
charge, and the node recharges between partitions. The model computes which λ are feasible
(energy budget, tsync) and the round time, ready time, sync overhead and energy for each λ.

Refactor of the original bfstx scripts (numerically identical, see `tests/test_golden.py`).

## Install
```bash
git clone <repo-url> bfstx_ref && cd bfstx_ref
python -m venv .venv && .venv/bin/pip install -e '.[dev,gui]'
source .venv/bin/activate   # every new terminal
```
**`No module named bfstx`?** You're using the system Python. Activate `.venv` or run `.venv/bin/python`.
For the full walkthrough (project structure, how explorations work), see [docs/GUIDE.md](docs/GUIDE.md).
### Activate
```bash
cd bfstx_ref
source .venv/bin/activate        # this terminal now uses the venv's python and the bfstx command
python explorations/feasibility/lammax_plot.py
# or, without activating:
.venv/bin/python explorations/feasibility/lammax_plot.py
```
In VS Code, pick .venv/bin/python as the interpreter. The install is "editable", so changes you make under src/bfstx take effect immediately without reinstalling.


## GUI
```bash
pip install -e '.[gui]'    # once (streamlit)
bfstx gui                  # opens http://127.0.0.1:8501
```
See [docs/GUIDE.md](docs/GUIDE.md#7-gui) for a tour.

## Python API
```python
from bfstx import build_system

sys = build_system("BLE1M", 38, circuit={"preset": "default", "capacitance": 5e-3},
                   protocol={"type": "glossy", "H": 5, "R": 2, "E": 0}, nodes=20, tsync=60)

sys.feasibility            # Feasibility(lam_cap, lam_sync, atom) -> .lam_max, .feasible
plan = sys.plan(21)        # PartitionPlan, memoised: every quantity computed once, on first access
plan.Ns, plan.Np, plan.t_round, plan.t_ready, plan.e_round, plan.t_charge
plan.t_ready_at(n_sync=2)  # the same quantities for a different number of sync floods
print(plan.ascii())        # partition / sync layout
best = sys.best("tready")  # BestResult(plan, t_round, t_ready, Ns, ...)
sys2 = sys.with_(tsync=5)  # immutable variations; costmaps are cached globally
```

## Layout
| package | content |
|---|---|
| `bfstx.phy` | airtime, slot definitions, `Radio` / `RadioSpec` (nRF52833 BLE + 802.15.4, DW3000 UWB) |
| `bfstx.energy` | `Circuit` (capacitor, converters, harvester) + presets (`default`, `camaroptera`, `riotee`) |
| `bfstx.protocols` | `STXProtocol` interface + registry; `Glossy` (EFSM worst-case costmap) |
| `bfstx.model` | `System`, `PartitionPlan`, `feasibility`, `best_plan`, `min_round_latency` |
| `bfstx.sweep` | JSON sweep specs → tidy DataFrame; metric registry |
| `bfstx.plot` | style + DataFrame-based plotting helpers (never touches the model) |

### Adding a protocol (LWB, Crystal, …)
Subclass `STXProtocol`, implement `atom`, `costmap(weights, Lmax, max_weight)`, `sync_flood(weights)`
and, if needed, `slots_in_round(nodes, n_sync)`, then decorate the class with `@register`. Specs can then use
`"protocol": {"type": "<name>", ...}`. `System`, `PartitionPlan`, the sweeps and the plots need no changes
(see `tests/test_api.py::test_protocol_registry_and_extension`).

## Explorations: data and plots are separate
```bash
bfstx metrics                                              # what can be computed
bfstx run explorations/feasibility/lammax.json             # → results/lammax.csv (+ quick plots in "plots")
python explorations/feasibility/lammax_plot.py             # paper-quality figure from the CSV
bfstx plot my_plotspec.json                                # re-plot an existing CSV
```
Spec format: see the docstring of `bfstx/sweep/runner.py`. In short: `base` system, `sweep`
(Cartesian product) and `zip` (axes varied together; dotted paths like `circuit.capacitance`), optional
`lambda` (`feasible` | `cap` | `all` | `costmap_sync` | list | `{"range": [a, b]}`) for per-partition rows,
`outputs` (metric names), `out`, and optional quick `plots`.

All paper explorations are ported (spec + figure script) and checked pixel by pixel against the original scripts. See [explorations/README.md](explorations/README.md).

## Tests
```bash
.venv/bin/python -m pytest -q
# regenerate golden data from the original code base (read-only access):
.venv/bin/python tests/golden/generate_golden.py <path-to-original-bfstx>/lib
```
