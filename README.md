# Startup-Portfolio-Optimierung

**[→ Demo live ausprobieren](https://sebastianhanisch-vc-portfolio-demo.streamlit.app/)**

Interaktive Demo zur Portfoliokonstruktion für einen VC-Fonds: aus einem Dealflow von
Startups mit stark schief verteilten Renditen wird die Deal-Auswahl gesucht,
die den erwarteten Portfolio-Wert unter einer Obergrenze je Sektor maximiert.
Kombiniert ein **deterministisches** Auswahlmodell (0/1-Knapsack mit
Sektor-Nebenbedingungen) mit einer **stochastischen** Monte-Carlo-Simulation der
Ausgänge, die neben dem Erwartungswert auch die Verlustwahrscheinlichkeit zeigt.
Die Ausgänge werden je Deal unabhängig gezogen; der Sektor geht in keine
Wahrscheinlichkeit ein, ein gemeinsamer Ausfall einer Branche ist nicht modelliert.

## Das Modell

Jeder Deal $i$ verlangt ein festes Ticket $t_i$ (alles-oder-nichts) und gehört zu einem
Sektor und einer Finanzierungsphase (Pre-Seed / Seed / Series A). Er zieht einen von drei
Ausgängen: Totalausfall (Multiple 0), moderater Erfolg oder Homerun (Multiple je nach Reglern und Phase,
in der Voreinstellung rund 13 bis 63) - mit
phasenabhängigen Wahrscheinlichkeiten. Gesucht ist die Auswahl $x_i \in \{0,1\}$, die

$$\max \sum_i t_i \mu_i x_i \quad \text{unter} \quad \sum_i t_i x_i \le B, \quad \sum_{i: s(i)=s} t_i x_i \le \kappa B \ \forall s$$

maximiert ($\mu_i$ = erwartetes Multiple je Deal, $B$ = Fondsvolumen, $\kappa$ =
Sektor-Obergrenzenanteil). Details und Herleitung im Expander "📐 Mathematische
Formulierung" der App.

Vier Verfahren stehen nebeneinander:

- **EV-Greedy (diversifiziert)** - Greedy nach erwartetem Multiple, respektiert Budget
  und Sektor-Obergrenze.
- **Sektor-Rotation** - rotiert über Sektoren, streut strukturell anders als Greedy.
- **Greedy + Politur** - startet bei der besseren der beiden obigen Lösungen, füllt
  Restkapazität auf und sucht paarweise Tauschzüge.
- **Exakt (OR-Tools)** - gemischt-ganzzahliges Referenzmodell (SCIP), beweist die
  Optimalität für kleine bis mittlere Dealflows praktisch immer innerhalb des
  4-Sekunden-Zeitlimits. Läuft bewusst nur auf Klick (Button "🧮 Mit OR-Tools lösen" im Reiter
  "🧮 Exakt (OR-Tools)" des Methodenvergleichs), nicht automatisch bei jeder Regler-Änderung - dient nur als Cross-Check,
  nicht für das primäre (immer schnelle) Heuristik-Ergebnis.

Zusätzlich wird ein **undiversifiziertes** Vergleichsportfolio (Greedy
nach erwartetem Multiple, nur budgetbeschränkt, keine Sektor-Obergrenze; in der App "Nur Erwartungswert",
trotz des Namens nicht das Maximum) berechnet und beiden Portfolios eine
Monte-Carlo-Simulation (8.000 Läufe, nicht unbedingt mit denselben Zufallsausgängen je Deal) der Ergebnisverteilung gegenübergestellt
- der Kernvergleich der Demo (Abschnitt "📐 Warum reicht Erwartungswert-Maximierung bei
Startups nicht?").

## Setup & Ausführung

```bash
python -m venv venv
venv\Scripts\activate      # Windows
pip install -r requirements-dev.txt
streamlit run app.py
```

Die App läuft in diesem Portfolio üblicherweise unter `--server.port 8516`, siehe
`../.claude/launch.json`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

Deckt die zentralen Invarianten ab: Wahrscheinlichkeiten je Deal summieren sich zu 1,
alle Heuristiken respektieren Budget- und Sektor-Nebenbedingung, `swap_polish` wird nie
schlechter als sein Startpunkt, der exakte Solver erreicht mindestens den Wert der besten
Heuristik, und die Monte-Carlo-Verlustwahrscheinlichkeit liegt in [0, 1] und ihr
Mittelwert konvergiert (im Rahmen des Simulationsrauschens) gegen den analytischen
Erwartungswert. `tests/test_verdicts.py` prüft zwei Meldungen zum Verlustrisiko
und die Zahlen der Preset-Hilfetexte.

## Projektstruktur

- `app.py` - Streamlit-Oberfläche.
- `vc_scenario.py` - Zufällige Erzeugung des Dealflows.
- `vc_heuristics.py` - Die drei Konstruktionsheuristiken + Politur.
- `vc_reference_solver.py` - Exakter MILP-Löser (OR-Tools).
- `vc_simulation.py` - Monte-Carlo-Simulation der Ergebnisverteilung.
- `vc_evaluation.py`, `vc_visualization.py`, `vc_pdf_export.py`, `vc_ui_panel.py`,
  `vc_presets.py`, `vc_constants.py` - Auswertung, Charts, PDF-Export, UI-Bausteine,
  Presets/Permalink, Konstanten.
- `tests/` - pytest-Suite.

---

Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). Mehr zu den Demos: [Interaktive Demos](https://sebastianhanisch.net/demos.html).
