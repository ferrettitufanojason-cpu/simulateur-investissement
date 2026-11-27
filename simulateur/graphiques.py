"""Graphiques Matplotlib (fonctions pures : elles retournent une Figure)."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from simulateur.modele import formater_nombre

COULEURS = ["#1f6fb2", "#d9822b", "#2e8b57", "#8e44ad"]
GRIS = "#7f7f7f"


def _format_axe_montant(ax, devise: str) -> None:
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: formater_nombre(v, 0)))
    ax.set_ylabel(f"Montant ({devise})")
    ax.grid(axis="y", alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)


def figure_scenarios(tableaux: dict[str, pd.DataFrame], devise: str, reel: bool = False) -> Figure:
    """Capital net de chaque scénario face au total versé, année par année."""
    fig, ax = plt.subplots(figsize=(9, 4.5))
    colonne = "capital_reel" if reel else "capital"
    for (nom, t), couleur in zip(tableaux.items(), COULEURS):
        ax.plot(t["annee"], t[colonne], color=couleur, lw=2.2, label=nom)
    premier = next(iter(tableaux.values()))
    ax.plot(premier["annee"], premier["total_verse"], color=GRIS, lw=1.8, ls="--", label="Total versé")
    ax.set_xlabel("Année")
    _format_axe_montant(ax, devise)
    titre = "Capital en dollars d'aujourd'hui" if reel else "Capital net face au total versé"
    ax.set_title(titre, loc="left", fontsize=12)
    ax.legend(frameon=False)
    fig.tight_layout()
    return fig


def figure_backtest(courbe: pd.DataFrame, reference: pd.Series | None, devise: str) -> Figure:
    """Capital historique (rendements réels) face au total versé et au scénario fixe."""
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(courbe.index, courbe["capital"], color=COULEURS[0], lw=2, label="Capital (rendements historiques)")
    if reference is not None:
        ax.plot(reference.index, reference.values, color=COULEURS[1], lw=1.6, label="Scénario à rendement fixe")
    ax.plot(courbe.index, courbe["total_verse"], color=GRIS, lw=1.6, ls="--", label="Total versé")
    _format_axe_montant(ax, devise)
    ax.set_title("Backtest : capital au fil du temps", loc="left", fontsize=12)
    ax.legend(frameon=False)
    fig.tight_layout()
    return fig


def figure_distribution(finaux: np.ndarray, total_verse: float, devise: str, titre: str) -> Figure:
    """Histogramme des capitaux finaux, avec le total versé et la médiane."""
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.hist(finaux, bins=min(60, max(10, len(finaux) // 10)), color=COULEURS[0], alpha=0.75)
    ax.axvline(total_verse, color=GRIS, ls="--", lw=1.6, label=f"Total versé ({formater_nombre(total_verse, 0)})")
    med = float(np.median(finaux))
    ax.axvline(med, color=COULEURS[1], lw=2, label=f"Médiane ({formater_nombre(med, 0)})")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: formater_nombre(v, 0)))
    ax.set_xlabel(f"Capital final ({devise})")
    ax.set_ylabel("Nombre de cas")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title(titre, loc="left", fontsize=12)
    ax.legend(frameon=False)
    fig.tight_layout()
    return fig


def figure_bande_mc(
    annees: np.ndarray,
    p10: np.ndarray,
    p50: np.ndarray,
    p90: np.ndarray,
    total_verse: np.ndarray,
    devise: str,
    objectif: float | None = None,
) -> Figure:
    """Bande des percentiles 10–90 et médiane des trajectoires Monte-Carlo."""
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.fill_between(annees, p10, p90, color=COULEURS[0], alpha=0.2, label="Percentiles 10 à 90")
    ax.plot(annees, p50, color=COULEURS[0], lw=2.2, label="Médiane (percentile 50)")
    ax.plot(annees, total_verse, color=GRIS, lw=1.6, ls="--", label="Total versé")
    if objectif:
        ax.axhline(objectif, color=COULEURS[2], lw=1.4, ls=":", label="Objectif")
    ax.set_xlabel("Année")
    _format_axe_montant(ax, devise)
    ax.set_title("Monte-Carlo : éventail des résultats possibles", loc="left", fontsize=12)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    return fig
