"""Meldungen zum Verlustrisiko (Vergleich mit der gierigen Auswahl ohne Sektor-Obergrenze) in der App, per AppTest an festen Szenarien."""

import os
import sys

from streamlit.testing.v1 import AppTest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import vc_constants as C
from vc_evaluation import evaluate_selection
from vc_heuristics import diversified_greedy_construction, ev_greedy_construction, sector_round_robin_construction, swap_polish
from vc_scenario import generate_deals
from vc_simulation import simulate_portfolio

APP_PATH = os.path.join(ROOT, "app.py")

KEYS = {
    "n_deals": "n_deals_slider", "budget": "budget_slider", "ticket_min": "ticket_min_slider", "ticket_max": "ticket_max_slider",
    "sector_cap_pct": "sector_cap_pct_slider", "p_fail_base": "p_fail_base_slider", "p_homerun_base": "p_homerun_base_slider",
    "moderate_multiple": "moderate_multiple_slider", "homerun_multiple": "homerun_multiple_slider", "seed": "seed_input",
}


def _messages(preset, seed):
    at = AppTest.from_file(APP_PATH)
    for name, value in C.PRESETS[preset].items():
        at.session_state[KEYS[name]] = value
    at.session_state["seed_input"] = seed
    at.run(timeout=120)
    assert not at.exception, [str(e) for e in at.exception]
    return " ".join(e.value for e in list(at.info) + list(at.success))


def test_higher_loss_risk_is_not_reported_as_hardly_any_difference():
    """Spätphasen-Szenario, Zufalls-Seed 10: rund 9 Prozentpunkte höhere Verlustwahrscheinlichkeit bei fast gleichem erwarteten Wert."""
    text = _messages("Später-Phase-Fonds", 10)
    assert "kaum" not in text
    assert "höhere" in text


def test_much_higher_expected_value_is_not_reported_as_similar():
    """Wenige große Wetten, Zufalls-Seed 22: das angezeigte Portfolio hat rund 0,9 Mio. € mehr erwarteten Wert als die Auswahl ohne Obergrenze."""
    text = _messages("Wenige, große Wetten", 22)
    assert "ähnlichem erwarteten Wert" not in text
    assert "höheren erwarteten Wert" in text


def _preset_values(name):
    p = C.PRESETS[name]
    deals = generate_deals(p["n_deals"], p["seed"], p["ticket_min"], p["ticket_max"], p["p_fail_base"], p["p_homerun_base"], p["moderate_multiple"], p["homerun_multiple"])
    cap = p["budget"] * p["sector_cap_pct"] / 100.0
    greedy = diversified_greedy_construction(deals, p["budget"], cap)
    rotation = sector_round_robin_construction(deals, p["budget"], cap)
    value = lambda s: evaluate_selection(deals, s)["expected_value"]
    polished = swap_polish(deals, greedy if value(greedy) >= value(rotation) else rotation, p["budget"], cap)
    best = evaluate_selection(deals, max((greedy, rotation, polished), key=value))
    ev_only = evaluate_selection(deals, ev_greedy_construction(deals, p["budget"]))
    loss = [simulate_portfolio(deals, s["selected_indices"], C.N_SIMULATIONS, seed=p["seed"] + 9973)["p_loss"] for s in (best, ev_only)]
    return dict(
        ev_gap=ev_only["expected_value"] - best["expected_value"], loss_points=100 * (loss[0] - loss[1]),
        sectors=(len(ev_only["sector_invested"]), len(best["sector_invested"])), dealflow=sum(d.ticket for d in deals),
    )


def test_numbers_in_preset_help_texts_and_core_section():
    v = {name: _preset_values(name) for name in C.PRESETS}
    assert (round(v["Ausgewogener Fonds"]["ev_gap"], 2), round(v["Ausgewogener Fonds"]["loss_points"], 1)) == (0.36, 1.5)
    assert (round(v["Wenige, große Wetten"]["ev_gap"], 2), v["Wenige, große Wetten"]["sectors"]) == (3.68, (3, 4))
    assert max(v, key=lambda n: abs(v[n]["ev_gap"])) == "Wenige, große Wetten"
    assert (round(v["Breiter Streuungsfonds"]["dealflow"], 2), v["Breiter Streuungsfonds"]["sectors"][0]) == (10.42, 6)
    assert max(round(abs(x["loss_points"]), 1) for x in v.values()) == 1.5


def _spread_over_dealflow(name):
    """Standardabweichung durch Mittelwert des Multiples eines zufällig gegriffenen Deals (exakt, ohne Ziehung)."""
    p = C.PRESETS[name]
    deals = generate_deals(p["n_deals"], p["seed"], p["ticket_min"], p["ticket_max"], p["p_fail_base"], p["p_homerun_base"], p["moderate_multiple"], p["homerun_multiple"])
    outcomes = [(x, q / len(deals)) for d in deals for x, q in ((0.0, d.p_fail), (d.moderate_multiple, d.p_moderate), (d.homerun_multiple, d.p_homerun))]
    mean = sum(x * q for x, q in outcomes)
    return sum((x - mean) ** 2 * q for x, q in outcomes) ** 0.5 / mean


def test_spread_named_in_the_later_stage_preset_help():
    """Genannt wird die Streuung, nicht die Schiefe (die ist über den Dealflow nicht kleiner als in allen anderen Presets)."""
    spread = {name: _spread_over_dealflow(name) for name in C.PRESETS}
    later = spread.pop("Später-Phase-Fonds")
    assert (round(later, 2), round(min(spread.values()), 2), round(max(spread.values()), 2)) == (1.81, 3.71, 3.91)
