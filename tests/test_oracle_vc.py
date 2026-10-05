"""Orakel-Tests gegen unabhängige Rechenwege.

* Exakter Löser und Heuristiken: Vollaufzählung aller Teilmengen (Bitmasken) auf Mini-Instanzen.
* Tauschsuche: Nach `swap_polish` darf kein zulässiger, verbessernder Ein-Tausch (raus/rein) mehr
  existieren. Regression: das Budget wurde beim Tausch doppelt gezählt (das neue Ticket zweimal
  abgezogen), sodass zulässige Tauschzüge übersehen wurden.
* Simulation: Mittelwert, Verlustwahrscheinlichkeit und 5%-Quantil gegen die exakte Verteilung
  (Enumeration aller 3^k Ausgänge) im Rahmen des Stichprobenrauschens.
"""

import itertools
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import vc_constants as C
from vc_evaluation import evaluate_selection
from vc_heuristics import diversified_greedy_construction, sector_round_robin_construction, swap_polish
from vc_reference_solver import solve_exact
from vc_scenario import Deal, generate_deals
from vc_simulation import simulate_portfolio


def _random_deals(rng, n, ties=False):
    deals = []
    for i in range(n):
        sector = C.SECTORS[rng.integers(0, 3 if ties else 6)]
        if ties:
            ticket, ph, pm, mm, hm = float(rng.integers(1, 4)) * 0.5, 0.02, float(rng.choice([0.2, 0.3])), 2.0, 20.0
            pf = 1 - pm - ph
        else:
            ticket = float(rng.uniform(0.1, 2.0))
            ph, pf = float(rng.uniform(0.005, 0.1)), float(rng.uniform(0.3, 0.85))
            pm = 1 - pf - ph
            mm, hm = float(rng.uniform(1.2, 5)), float(rng.uniform(5, 100))
        deals.append(Deal(i, f"S{i}", sector, "Seed", ticket, pf, pm, ph, mm, hm))
    return deals


def _value(deals, sel):
    return sum(d.ticket * (d.p_moderate * d.moderate_multiple + d.p_homerun * d.homerun_multiple)
               for d in deals if d.index in sel)


def _feasible(deals, sel, budget, cap):
    chosen = [d for d in deals if d.index in sel]
    if sum(d.ticket for d in chosen) > budget + 1e-7:
        return False
    by_sector = {}
    for d in chosen:
        by_sector[d.sector] = by_sector.get(d.sector, 0.0) + d.ticket
    return all(v <= cap + 1e-7 for v in by_sector.values())


def _brute_optimum(deals, budget, cap):
    best = 0.0
    n = len(deals)
    for mask in range(1 << n):
        sel = {i for i in range(n) if mask >> i & 1}
        if _feasible(deals, sel, budget, cap):
            best = max(best, _value(deals, sel))
    return best


def _instances(count, seed):
    rng = np.random.default_rng(seed)
    for k in range(count):
        deals = _random_deals(rng, int(rng.integers(5, 11)), ties=(k % 5 == 0))
        budget = float(rng.uniform(1.0, 8.0))
        cap = budget * float(rng.uniform(0.2, 1.0))
        yield deals, budget, cap


def test_exact_solver_and_heuristics_against_brute_force():
    for deals, budget, cap in _instances(25, seed=1):
        opt = _brute_optimum(deals, budget, cap)
        ex = solve_exact(deals, budget, cap, time_limit_seconds=4)
        assert ex.feasible and ex.optimal
        assert ex.objective == pytest.approx(opt, abs=1e-6)
        g = diversified_greedy_construction(deals, budget, cap)
        r = sector_round_robin_construction(deals, budget, cap)
        for sel in (g, r):
            assert _feasible(deals, sel, budget, cap)
            assert _value(deals, sel) <= opt + 1e-7
        start = g if _value(deals, g) >= _value(deals, r) else r
        pol = swap_polish(deals, start, budget, cap)
        assert _feasible(deals, pol, budget, cap)
        assert _value(deals, start) - 1e-9 <= _value(deals, pol) <= opt + 1e-7


def test_swap_polish_leaves_no_feasible_improving_single_swap():
    for deals, budget, cap in _instances(100, seed=99):
        start = diversified_greedy_construction(deals, budget, cap)
        pol = swap_polish(deals, start, budget, cap)
        base = _value(deals, pol)
        for out in pol:
            for inn in range(len(deals)):
                if inn in pol:
                    continue
                trial = (pol - {out}) | {inn}
                if _feasible(deals, trial, budget, cap):
                    assert _value(deals, trial) <= base + 1e-9, (out, inn)


def _exact_distribution(chosen):
    total = sum(d.ticket for d in chosen)
    vals, probs = [], []
    for combo in itertools.product(range(3), repeat=len(chosen)):
        v, pr = 0.0, 1.0
        for d, o in zip(chosen, combo):
            v += d.ticket * (0.0, d.moderate_multiple, d.homerun_multiple)[o]
            pr *= (d.p_fail, d.p_moderate, d.p_homerun)[o]
        vals.append(v / total)
        probs.append(pr)
    return np.array(vals), np.array(probs)


def test_simulation_matches_exact_distribution():
    rng = np.random.default_rng(5)
    n_sims = 8000
    for k in range(25):
        n = int(rng.integers(3, 15))
        deals = generate_deals(n, int(rng.integers(0, 10**6)), ticket_min=0.3, ticket_max=1.5,
                               p_fail_base=float(rng.uniform(0.4, 0.9)), p_homerun_base=float(rng.uniform(0.005, 0.1)),
                               moderate_multiple=float(rng.uniform(1.2, 5)), homerun_multiple=float(rng.uniform(5, 100)))
        sel = set(rng.choice(n, size=int(rng.integers(1, min(n, 6) + 1)), replace=False).tolist())
        chosen = [d for d in deals if d.index in sel]
        vals, probs = _exact_distribution(chosen)
        mean_ex = float((vals * probs).sum())
        var_ex = float(((vals - mean_ex) ** 2 * probs).sum())
        ploss_ex = float(probs[vals < 1].sum())
        assert evaluate_selection(deals, sel)["expected_multiple"] == pytest.approx(mean_ex, abs=1e-9)
        sim = simulate_portfolio(deals, sel, n_sims, 1000 + k)
        assert abs(sim["mean_multiple"] - mean_ex) <= 5 * math.sqrt(var_ex / n_sims) + 1e-9
        assert abs(sim["p_loss"] - ploss_ex) <= 5 * math.sqrt(max(ploss_ex * (1 - ploss_ex), 1e-12) / n_sims) + 1e-9
        q = sim["var5_multiple"]
        lo, hi = probs[vals < q - 1e-12].sum(), probs[vals <= q + 1e-12].sum()
        tol = 5 * math.sqrt(0.05 * 0.95 / n_sims)
        assert lo - tol <= 0.05 <= hi + tol
