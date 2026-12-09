"""Headless smoke tests of the Streamlit GUI (skipped when streamlit is not installed)."""
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).parents[1] / "src/bfstx/gui/app.py")


def run(at=None):
    at = at or AppTest.from_file(APP, default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    return at


def test_scenario_tab_renders():
    at = run()
    labels = [m.label for m in at.metric]
    assert "λ_max" in labels and "atom (slots/flood)" in labels
    assert not at.error


def test_lambda_slider_and_infeasible_lambda():
    at = run()
    s = [x for x in at.slider if x.label == "Partition length λ"][0]
    s.set_value(s.max).run()
    assert not at.exception


def test_sweep_runs():
    at = run()
    run_btn = [b for b in at.button if b.label == "Run sweep"][0]
    run_btn.click().run()
    assert not at.exception
    assert "last_sweep" in at.session_state


def test_invalid_scenario_shows_error_not_crash():
    at = run()
    cap = [n for n in at.number_input if n.label == "Capacitance [mF]"][0]
    cap.set_value(0.001).run()   # far too small: infeasible, must not crash
    assert not at.exception


def test_explorations_tab_runs_a_spec():
    at = run()
    sel = [x for x in at.selectbox if x.label == "spec"][0]
    hops = [o for o in sel.options if o.endswith("hops.json")][0]
    sel.select(hops).run()
    [b for b in at.button if b.label == "run spec"][0].click().run()
    assert not at.exception
    assert at.session_state["expl_df"] is not None and len(at.session_state["expl_df"]) == 60


def test_scenario_values_match_library():
    """The GUI must show the same numbers as the library for the sidebar's default scenario."""
    import json

    from bfstx import build_system
    at = run()
    cfg = json.loads([c for c in at.code if '"circuit"' in c.value][0].value)
    assert cfg["circuit"]["v_on"] > cfg["circuit"]["v_off"]
    s = build_system(**cfg)
    shown = {m.label: m.value for m in at.metric}
    assert shown["energy budget"] == f"{s.circuit.energy_budget * 1e3:.3g} mJ"
    assert s.circuit.energy_budget > 0
    assert shown["λ_max"] == str(s.feasibility.lam_max)
