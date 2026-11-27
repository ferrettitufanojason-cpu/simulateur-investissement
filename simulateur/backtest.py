"""Backtest : rejouer le plan de versements sur des rendements historiques réels.

Pas de lookahead : le capital du mois m ne dépend que des rendements des mois 1..m,
et le calendrier de versements est fixé à l'avance (il ne réagit pas aux marchés).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from simulateur.modele import ParametresSimulation, calendrier_versements, taux_mensuel, trajectoires


def rendements_nets(rendements: np.ndarray, frais: float) -> np.ndarray:
    """Retire les frais annuels sous forme de ponction mensuelle : (1 + r)(1 - frais)^(1/12) - 1."""
    return (1.0 + np.asarray(rendements, dtype=float)) * (1.0 - frais) ** (1.0 / 12.0) - 1.0


def tri_annuel(flux: np.ndarray) -> float:
    """Taux de rendement interne annualisé de flux mensuels (convention : sorties < 0).

    Résolution par dichotomie sur le taux mensuel, cherché entre -50 % et +50 % par mois
    (bornes assez larges en pratique, et qui évitent les débordements numériques sur 600 mois).
    NaN si aucune solution n'est encadrée.
    """
    flux = np.asarray(flux, dtype=float)
    t = np.arange(len(flux))

    def van(i: float) -> float:
        return float(np.sum(flux / (1.0 + i) ** t))

    bas, haut = -0.5, 0.5
    v_bas, v_haut = van(bas), van(haut)
    if not (np.isfinite(v_bas) and np.isfinite(v_haut)) or np.sign(v_bas) == np.sign(v_haut):
        return float("nan")
    for _ in range(200):
        milieu = (bas + haut) / 2
        if np.sign(van(milieu)) == np.sign(van(bas)):
            bas = milieu
        else:
            haut = milieu
    return (1.0 + (bas + haut) / 2) ** 12 - 1.0


def drawdown_max(valeurs: np.ndarray) -> float:
    """Pire baisse depuis un sommet (valeur négative, ex. -0,34 pour -34 %)."""
    valeurs = np.asarray(valeurs, dtype=float)
    return float(np.min(valeurs / np.maximum.accumulate(valeurs) - 1.0))


@dataclass(frozen=True)
class ResultatBacktest:
    courbe: pd.DataFrame  # index : fins de mois ; colonnes capital, total_verse, valeur_part
    rendement_annualise_marche: float  # rendement pondéré par le temps (net de frais)
    rendement_annualise_investisseur: float  # TRI : tient compte du calendrier des versements
    drawdown_max: float  # calculé sur la valeur d'une part, pour ne pas être masqué par les versements

    @property
    def capital_final(self) -> float:
        return float(self.courbe["capital"].iloc[-1])

    @property
    def total_verse(self) -> float:
        return float(self.courbe["total_verse"].iloc[-1])


def _verifier_longueur(disponibles: int, params: ParametresSimulation) -> None:
    if disponibles < params.n_mois:
        raise ValueError(
            f"Données insuffisantes : {disponibles} mois disponibles après la date de début, "
            f"{params.n_mois} nécessaires pour un horizon de {params.horizon} ans."
        )


def backtest(params: ParametresSimulation, rendements: pd.Series, debut: pd.Timestamp) -> ResultatBacktest:
    """Investit le capital initial à la fin du mois `debut`, puis rejoue les mois suivants."""
    futurs = rendements[rendements.index > pd.Timestamp(debut)]
    _verifier_longueur(len(futurs), params)
    futurs = futurs.iloc[: params.n_mois]
    r = rendements_nets(futurs.to_numpy(), params.frais)
    versements = calendrier_versements(params)
    capital = trajectoires(params.capital_initial, versements, r)[0]
    total = params.capital_initial + np.concatenate(([0.0], np.cumsum(versements)))
    valeur_part = np.concatenate(([1.0], np.cumprod(1.0 + r)))
    index = pd.DatetimeIndex([pd.Timestamp(debut)]).append(futurs.index)
    courbe = pd.DataFrame({"capital": capital, "total_verse": total, "valeur_part": valeur_part}, index=index)

    flux = -np.concatenate(([params.capital_initial], versements))
    flux[-1] += capital[-1]
    return ResultatBacktest(
        courbe=courbe,
        rendement_annualise_marche=float(valeur_part[-1] ** (12.0 / params.n_mois) - 1.0),
        rendement_annualise_investisseur=tri_annuel(flux),
        drawdown_max=drawdown_max(valeur_part),
    )


def reference_rendement_fixe(params: ParametresSimulation, rendement_brut: float, index: pd.DatetimeIndex) -> pd.Series:
    """Trajectoire mensuelle du scénario à rendement fixe, sur les mêmes dates que le backtest."""
    mensuel = taux_mensuel(rendement_brut - params.frais)
    versements = calendrier_versements(params)
    capital = trajectoires(params.capital_initial, versements, np.full((1, params.n_mois), mensuel))[0]
    return pd.Series(capital, index=index, name="reference")


def fenetres_glissantes(params: ParametresSimulation, rendements: pd.Series) -> pd.DataFrame:
    """Résultat final pour chaque date de départ possible (fenêtres qui se chevauchent).

    Colonnes : date_debut, capital_final, total_verse, rendement_annualise_marche.
    """
    _verifier_longueur(len(rendements), params)
    r = rendements_nets(rendements.to_numpy(), params.frais)
    fenetres = sliding_window_view(r, params.n_mois)  # (nb_fenetres, n_mois), sans copie
    versements = calendrier_versements(params)
    finaux = trajectoires(params.capital_initial, versements, fenetres)[:, -1]
    croissance = np.prod(1.0 + fenetres, axis=1)
    debuts = rendements.index[: len(fenetres)] - pd.offsets.MonthEnd(1)
    return pd.DataFrame(
        {
            "date_debut": debuts,
            "capital_final": finaux,
            "total_verse": params.capital_initial + versements.sum(),
            "rendement_annualise_marche": croissance ** (12.0 / params.n_mois) - 1.0,
        }
    )
