"""Génère les images du README dans docs/captures/ à partir des vrais modules de calcul.

Usage : python outils/generer_captures.py
(Le graphique de backtest utilise le cache data/ ou télécharge SPY s'il est absent.)
"""

from __future__ import annotations

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

import numpy as np  # noqa: E402

from simulateur import graphiques  # noqa: E402
from simulateur.backtest import backtest, fenetres_glissantes, reference_rendement_fixe  # noqa: E402
from simulateur.donnees import charger_prix_mensuels, rendements_mensuels  # noqa: E402
from simulateur.modele import ParametresSimulation, Scenario, simuler_deterministe  # noqa: E402
from simulateur.montecarlo import ParametresMC, simuler_mc  # noqa: E402

SORTIE = RACINE / "docs" / "captures"
PARAMS = ParametresSimulation(capital_initial=10_000, versement=200, horizon=25, inflation=0.02, frais=0.0025)


def enregistrer(fig, nom: str) -> None:
    fig.savefig(SORTIE / nom, dpi=130)
    print("écrit :", SORTIE / nom)


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    tableaux = {s.nom: simuler_deterministe(PARAMS, s) for s in (Scenario("Prudent", 0.04), Scenario("Dynamique", 0.08))}
    enregistrer(graphiques.figure_scenarios(tableaux, "CAD"), "projection.png")

    res = simuler_mc(PARAMS, ParametresMC(moyenne=0.07, volatilite=0.15))
    p10, p50, p90 = res.percentiles()
    enregistrer(
        graphiques.figure_bande_mc(np.arange(PARAMS.horizon + 1), p10, p50, p90, res.total_verse, "CAD", 250_000),
        "montecarlo.png",
    )

    prix, source = charger_prix_mensuels("SPY")
    print("source :", source)
    r = rendements_mensuels(prix)
    bt = backtest(PARAMS, r, prix.index[0])
    ref = reference_rendement_fixe(PARAMS, 0.04, bt.courbe.index)
    enregistrer(graphiques.figure_backtest(bt.courbe, ref, "USD"), "backtest.png")
    fen = fenetres_glissantes(PARAMS, r)
    enregistrer(
        graphiques.figure_distribution(
            fen["capital_final"].to_numpy(), float(fen["total_verse"].iloc[0]), "USD",
            "Fenêtres glissantes de 25 ans (SPY)",
        ),
        "fenetres.png",
    )


if __name__ == "__main__":
    main()
