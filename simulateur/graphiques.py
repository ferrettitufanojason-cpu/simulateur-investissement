"""Graphiques Matplotlib (fonctions pures : elles retournent une Figure).

Style sobre et compact : fond transparent, peu de traits, couleurs du thème de l'application.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from simulateur.modele import formater_nombre

VERT = "#0f766e"  # couleur principale (identique au thème Streamlit)
AMBRE = "#d97706"
VIOLET = "#7c3aed"
GRIS = "#8a939b"
TEXTE = "#3d4852"
COULEURS = [VERT, AMBRE, VIOLET, "#2563eb"]
TAILLE = (7.0, 3.8)  # pouces : reste lisible sans envahir l'écran

plt.rcParams.update(
    {
        "font.size": 10.5,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelcolor": TEXTE,
        "axes.edgecolor": "#c9d0d4",
        "xtick.color": TEXTE,
        "ytick.color": TEXTE,
        "legend.fontsize": 9.5,
        "figure.dpi": 110,
    }
)


def _nouvelle_figure(titre: str) -> tuple[Figure, plt.Axes]:
    fig, ax = plt.subplots(figsize=TAILLE)
    fig.patch.set_alpha(0)
    ax.set_facecolor("none")
    ax.set_title(titre, loc="left", color=TEXTE, pad=10)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.grid(axis="y", color="#e3e8ea", lw=0.8)
    ax.tick_params(length=0)
    return fig, ax


def _axe_montant(ax, devise: str, axe: str = "y") -> None:
    format_ = FuncFormatter(lambda v, _: formater_nombre(v, 0))
    (ax.yaxis if axe == "y" else ax.xaxis).set_major_formatter(format_)
    if axe == "y":
        ax.set_ylabel(devise, rotation=0, ha="right", va="center")


def _terminer(fig: Figure, ax, legende_loc: str = "upper left") -> Figure:
    ax.legend(frameon=False, loc=legende_loc)
    fig.tight_layout()
    return fig


def figure_scenarios(tableaux: dict[str, pd.DataFrame], devise: str, reel: bool = False) -> Figure:
    """Capital net de chaque scénario face au total versé, année par année."""
    titre = "Capital en dollars d'aujourd'hui" if reel else "Évolution du capital"
    fig, ax = _nouvelle_figure(titre)
    colonne = "capital_reel" if reel else "capital"
    premier = next(iter(tableaux.values()))
    ax.fill_between(premier["annee"], premier["total_verse"], color=GRIS, alpha=0.12, lw=0)
    ax.plot(premier["annee"], premier["total_verse"], color=GRIS, lw=1.5, ls="--", label="Argent versé")
    for (nom, t), couleur in zip(tableaux.items(), COULEURS):
        ax.plot(t["annee"], t[colonne], color=couleur, lw=2.4, label=nom)
        ax.annotate(
            formater_nombre(t[colonne].iloc[-1], 0), (t["annee"].iloc[-1], t[colonne].iloc[-1]),
            xytext=(6, 0), textcoords="offset points", va="center", color=couleur, fontsize=8.5, fontweight="bold",
        )
    ax.set_xlabel("Années")
    ax.margins(x=0.08)
    _axe_montant(ax, devise)
    return _terminer(fig, ax)


def figure_backtest(courbe: pd.DataFrame, reference: pd.Series | None, devise: str) -> Figure:
    """Capital historique (rendements réels) face au total versé et au scénario fixe."""
    fig, ax = _nouvelle_figure("Votre plan rejoué sur la vraie bourse")
    ax.fill_between(courbe.index, courbe["total_verse"], color=GRIS, alpha=0.12, lw=0)
    ax.plot(courbe.index, courbe["total_verse"], color=GRIS, lw=1.5, ls="--", label="Argent versé")
    if reference is not None:
        ax.plot(reference.index, reference.values, color=AMBRE, lw=1.8, label="Rendement fixe")
    ax.plot(courbe.index, courbe["capital"], color=VERT, lw=2.2, label="Rendements historiques")
    _axe_montant(ax, devise)
    return _terminer(fig, ax)


def figure_distribution(finaux: np.ndarray, total_verse: float, devise: str, titre: str) -> Figure:
    """Histogramme des capitaux finaux, avec le total versé et la médiane."""
    fig, ax = _nouvelle_figure(titre)
    ax.hist(finaux, bins=min(50, max(10, len(finaux) // 10)), color=VERT, alpha=0.55, edgecolor="white", lw=0.5)
    ax.axvline(total_verse, color=GRIS, ls="--", lw=1.5, label=f"Argent versé : {formater_nombre(total_verse, 0)}")
    med = float(np.median(finaux))
    ax.axvline(med, color=AMBRE, lw=2, label=f"Médiane : {formater_nombre(med, 0)}")
    _axe_montant(ax, devise, axe="x")
    ax.set_xlabel(f"Capital final ({devise})")
    ax.set_yticks([])
    return _terminer(fig, ax, "upper right")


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
    fig, ax = _nouvelle_figure("L'éventail des futurs possibles")
    ax.fill_between(annees, p10, p90, color=VERT, alpha=0.16, lw=0, label="8 futurs sur 10 sont dans cette zone")
    ax.plot(annees, p50, color=VERT, lw=2.4, label="Futur médian")
    ax.plot(annees, total_verse, color=GRIS, lw=1.5, ls="--", label="Argent versé")
    if objectif:
        ax.axhline(objectif, color=VIOLET, lw=1.3, ls=":", label="Votre objectif")
    ax.set_xlabel("Années")
    _axe_montant(ax, devise)
    return _terminer(fig, ax)
