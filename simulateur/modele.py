"""Moteur déterministe : intérêts composés mensuels, versements, inflation.

Toutes les fonctions sont pures (aucune dépendance à Streamlit).
Les taux sont exprimés en décimales : 0.04 signifie 4 %.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd

from simulateur.fiscalite import ParametresFiscaux, impot_si_retrait

Frequence = Literal["mensuel", "annuel"]
HORIZON_MAX = 50


@dataclass(frozen=True)
class Scenario:
    """Scénario nommé avec un rendement annuel brut (avant frais)."""

    nom: str
    rendement_brut: float

    def __post_init__(self) -> None:
        if not self.nom.strip():
            raise ValueError("Le scénario doit avoir un nom.")
        if self.rendement_brut <= -1:
            raise ValueError("Le rendement annuel doit être supérieur à -100 %.")


@dataclass(frozen=True)
class ParametresSimulation:
    """Paramètres communs à toutes les simulations (immuables et validés)."""

    capital_initial: float
    versement: float
    horizon: int
    frequence: Frequence = "mensuel"
    inflation: float = 0.0
    frais: float = 0.0
    croissance_versements: float = 0.0

    def __post_init__(self) -> None:
        if self.capital_initial < 0:
            raise ValueError("Le capital initial ne peut pas être négatif.")
        if self.versement < 0:
            raise ValueError("Le versement régulier ne peut pas être négatif.")
        if not isinstance(self.horizon, (int, np.integer)) or isinstance(self.horizon, bool):
            raise ValueError("L'horizon doit être un nombre entier d'années.")
        if not 1 <= self.horizon <= HORIZON_MAX:
            raise ValueError(f"L'horizon doit être compris entre 1 et {HORIZON_MAX} ans.")
        if self.frequence not in ("mensuel", "annuel"):
            raise ValueError("La fréquence doit être « mensuel » ou « annuel ».")
        if self.inflation <= -1:
            raise ValueError("L'inflation doit être supérieure à -100 %.")
        if not 0 <= self.frais < 1:
            raise ValueError("Les frais de gestion doivent être compris entre 0 % et 100 %.")
        if self.croissance_versements <= -1:
            raise ValueError("La croissance des versements doit être supérieure à -100 %.")

    @property
    def n_mois(self) -> int:
        """Nombre total de mois simulés."""
        return 12 * self.horizon


def taux_mensuel(taux_annuel: float) -> float:
    """Taux mensuel équivalent : (1 + r)^(1/12) - 1."""
    if taux_annuel <= -1:
        raise ValueError("Un taux annuel net inférieur ou égal à -100 % n'a pas de sens.")
    return (1.0 + taux_annuel) ** (1.0 / 12.0) - 1.0


def calendrier_versements(params: ParametresSimulation) -> np.ndarray:
    """Montant versé à la fin de chaque mois (tableau de longueur 12 × horizon).

    En fréquence annuelle, le versement tombe à la fin du 12e mois de chaque année.
    Le versement de l'année k (k = 0, 1, …) vaut versement × (1 + croissance)^k.
    """
    annees = np.arange(params.n_mois) // 12
    montants = params.versement * (1.0 + params.croissance_versements) ** annees
    if params.frequence == "annuel":
        fin_annee = (np.arange(params.n_mois) % 12) == 11
        montants = np.where(fin_annee, montants, 0.0)
    return montants.astype(float)


def trajectoires(
    capital_initial: float, versements: np.ndarray, rendements: np.ndarray
) -> np.ndarray:
    """Fait évoluer le capital mois par mois pour plusieurs trajectoires à la fois.

    rendements : matrice (n_trajectoires, n_mois) de rendements mensuels nets.
    Chaque mois : capital = capital × (1 + rendement) + versement (versement en fin de mois).
    Retourne une matrice (n_trajectoires, n_mois + 1), la colonne 0 étant le capital initial.
    C'est le moteur commun au calcul déterministe, au backtest et au Monte-Carlo.
    """
    rendements = np.atleast_2d(np.asarray(rendements, dtype=float))
    n_traj, n_mois = rendements.shape
    if len(versements) != n_mois:
        raise ValueError("Le calendrier de versements et les rendements n'ont pas la même durée.")
    sortie = np.empty((n_traj, n_mois + 1))
    capital = np.full(n_traj, float(capital_initial))
    sortie[:, 0] = capital
    for m in range(n_mois):
        capital = capital * (1.0 + rendements[:, m]) + versements[m]
        sortie[:, m + 1] = capital
    return sortie


def total_verse_annuel(params: ParametresSimulation) -> np.ndarray:
    """Total versé cumulé (capital initial inclus) à la fin de chaque année 0..horizon."""
    cumul = params.capital_initial + np.concatenate(([0.0], np.cumsum(calendrier_versements(params))))
    return cumul[::12]


def facteur_deflation(inflation: float, horizon: int) -> np.ndarray:
    """(1 + inflation)^année pour les années 0..horizon."""
    return (1.0 + inflation) ** np.arange(horizon + 1)


def tableau_annuel(
    params: ParametresSimulation, capital_annuel: np.ndarray, fisc: ParametresFiscaux | None = None
) -> pd.DataFrame:
    """Construit le tableau annuel à partir du capital (avant impôt) des années 0..horizon.

    « capital » est le capital net de frais et de l'impôt qui serait dû en cas de retrait total.
    """
    total = total_verse_annuel(params)
    impot = np.zeros_like(capital_annuel) if fisc is None else impot_si_retrait(capital_annuel, total, fisc)
    net = capital_annuel - impot
    return pd.DataFrame(
        {
            "annee": np.arange(params.horizon + 1),
            "total_verse": total,
            "capital_avant_impot": capital_annuel,
            "impot": impot,
            "capital": net,
            "plus_value": net - total,
            "capital_reel": net / facteur_deflation(params.inflation, params.horizon),
        }
    )


def simuler_deterministe(
    params: ParametresSimulation, scenario: Scenario, fisc: ParametresFiscaux | None = None
) -> pd.DataFrame:
    """Tableau annuel (années 0..horizon) à rendement fixe.

    Rendement net = rendement brut - frais (approximation documentée dans METHODOLOGIE.md).
    Colonnes : annee, total_verse, capital_avant_impot, impot, capital, plus_value, capital_reel.
    """
    r_net = scenario.rendement_brut - params.frais
    mensuel = taux_mensuel(r_net)
    versements = calendrier_versements(params)
    rendements = np.full((1, params.n_mois), mensuel)
    capital = trajectoires(params.capital_initial, versements, rendements)[0, ::12]
    return tableau_annuel(params, capital, fisc)


# --- Formatage à la française -------------------------------------------------

SYMBOLES_DEVISE = {"CAD": "$", "USD": "$ US", "EUR": "€"}
_ESPACE_FINE = " "  # espace fine insécable, séparateur de milliers en français


def formater_nombre(valeur: float, decimales: int = 2) -> str:
    """1234567.891 -> '1 234 567,89' (espace fine insécable, virgule décimale)."""
    if valeur is None or not np.isfinite(valeur):
        return "—"
    texte = f"{valeur:,.{decimales}f}"
    return texte.replace(",", _ESPACE_FINE).replace(".", ",")


def formater_montant(valeur: float, devise: str = "CAD", decimales: int = 0) -> str:
    """Montant suivi du symbole de la devise : '14 802 $'."""
    return f"{formater_nombre(valeur, decimales)} {SYMBOLES_DEVISE.get(devise, devise)}"


def formater_pourcentage(valeur: float, decimales: int = 1) -> str:
    """0.0425 -> '4,3 %'."""
    if valeur is None or not np.isfinite(valeur):
        return "—"
    return f"{formater_nombre(100 * valeur, decimales)} %"


# --- Export CSV ---------------------------------------------------------------

LIBELLES_COLONNES = {
    "annee": "Année",
    "total_verse": "Total versé",
    "capital_avant_impot": "Capital avant impôt",
    "impot": "Impôt estimé si retrait",
    "capital": "Capital net",
    "plus_value": "Plus-value nette",
    "capital_reel": "Capital réel (pouvoir d'achat)",
}


def exporter_csv(tableau: pd.DataFrame) -> bytes:
    """CSV compatible Excel français : séparateur ';', décimale ',', UTF-8 avec BOM."""
    lisible = tableau.rename(columns=LIBELLES_COLONNES)
    texte = lisible.to_csv(sep=";", decimal=",", index=False, float_format="%.2f", lineterminator="\r\n")
    return ("﻿" + texte).encode("utf-8")
