# Known issues (inherited, intentionally NOT fixed)

The refactor reproduces the original numbers exactly (see `tests/test_golden.py`).
The following suspected bugs and quirks were carried over as they are. Fix them in a follow-up, regenerate
`tests/golden/golden.json` and note which paper figures change. Fixed items are marked **FIXED**.

| # | Where | Issue |
|---|-------|-------|
| 1 | `phy/slots.py` `slots_uwb` | The UWB `ID` slot uses `spec.i_idle`, which the DW3000 spec never sets → idle slots cost 0 J. |
| 2 | old `slots.py` | `DW_I_SLEEP = 850e-9,` and `DW_I_WU = …,` were tuples (trailing commas). They were unused and are dropped in the port. |
| 3 | old `slots.py` | `T_SLOT_*` constants were unused (dropped). `T_SLOT_BLE2M = 0.4016e-6` looks like it should be `e-3`. |
| 4 | `phy/airtime.py` | BLE2M airtime exists, but no radio/slot builder supports it (`Radio("BLE2M")` raises). |
| 5 | `model/optimize.py` `best_plan` | The search runs over λ ≤ `lam_cap`, not `lam_max`. When sync is internal it evaluates `min(λ, lam_sync)` instead of λ, so many λ collapse to the same plan. The returned `lam_max` is the loop variable's last value, not min(lam_cap, lam_sync). |
| 6 | ~~`model/optimize.py` `lam_ebudget`~~ **FIXED** | Used strict `<`, so a cost exactly equal to the budget fell through and returned λ = ρ (infeasible). Now `cost(λ) ≤ E_b − E_wup` as in paper C1; the Glossy costmap stop rule likewise only drops L whose cost *exceeds* `max_weight`. Golden data unaffected (no exact ties). Only the first `rho` costmap entries are considered (intended: λ ≤ ρ). Test: `tests/test_fixes.py`. |
| 7 | ~~`model/partition.py` `Ns`~~ **FIXED** | `ceil(rho / (λ·Np_sync − atom))` was only guarded for `Np_sync == 1 and λ == atom`. Other cases with `λ·Np_sync ≤ atom` gave ZeroDivisionError or a negative Ns. Now `Ns` is `None` whenever `λ·Np_sync ≤ atom` (no data slots between two syncs). Tests: `tests/test_fixes.py`. |
| 8 | ~~`Ns` is `None`~~ **FIXED** | Old code passed `None` on to `calc_tround` (TypeError), and the first refactor silently used 0 syncs. Now `t_round/t_ready/e_round/Np/lam_zero/timeline()` raise `InfeasiblePlan`. Sweeps record it in the `error` column and leave the value empty. `*_at(n_sync)` still work with an explicit count. |
| 9 | `min_round_latency` | Considers λ < atom (partitions shorter than one flood). |
| 10 | legacy explorations | Some scripts truncate the costmap at the *full* energy budget and take its longest entry as λ_eb. That differs from `lam_cap` (budget − wake-up energy). This is reproduced via `"max_weight": "energy_budget"` + `"lambda": "costmap_sync"`. |
| 11 | `t_ready` | The old TODO "include synchronizations outside of the round" is only partly handled: `Ns_external` is clamped to at least 1. |
| 12 | `Circuit` | Capacitor leakage and DC bias are still TODO. |

## Deliberate model changes (differ from the original code)

| Change | Effect |
|---|---|
| BLE/802.15.4 `t_slot` = airtime + buffer (preamble no longer added twice; `get_airtime` already includes it) | Every BLE/802.15.4 slot is shorter by one preamble (38 B: BLE1M 0.546 → 0.538 ms, 802.15.4 1.770 → 1.610 ms). All times change; slot energies change only slightly (idle tail, e.g. 802.15.4 RX 27.48 → 27.42 µJ). Golden tests set `slots.LEGACY_DOUBLE_PREAMBLE = True`. |
| `t_round` / `Ns_external` for λ > ρ' (only a remainder partition) | Old formula subtracted a recharge that never happens → negative `t_round` (seen in `Ns_over_lambda` with 5 nodes). Now `t_round` = the single partition's active time. |
| `default` circuit preset: `efficiency_out` 0.85 → 1 | Larger energy budget, so more feasible λ values and different times for every spec that uses `"preset": "default"`. Golden tests pin 0.85 (`tests/test_golden.py::system_for`). The `camaroptera` preset still uses 0.85. |

## Quirks of the original exploration scripts (reproduced so the paper figures stay identical)

| # | Where | Issue |
|---|-------|-------|
| 13 | `optimization/comparison_plot.py` | The dashed λ_sync reference lines use λ_sync evaluated with the *largest* capacitor of the sweep (50 mF). The original script reused the loop's last `circuit` variable. |
| 14 | `optimization/zoom_plot.py` | The capacitance tick positions are computed with `C * 1e-3`, but C is already in F. The ticks land at E_b ≈ 0, outside the axis, so the axes show no meaningful ticks. |
| 15 | `application/capacitor.py`, `capacitor_power.py`, `3dcappower.py` | Not ported: they were already broken in the original repo (`get_seq_lambda_latency_sync` no longer exists; `get_seq_lambda_best_sync` now returns a dict). Their content is covered by `optimization/comparison`. |
