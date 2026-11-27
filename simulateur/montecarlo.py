"""Simulations de Monte-Carlo vectorisées (NumPy).

Trois façons de tirer les rendements :
- « normale »    : rendement annuel R ~ N(moyenne, volatilité²) ;
- « lognormale » : ln(1 + R) ~ N(m, s²), calibrée pour que E[R] = moyenne et écart-type(R) = volatilité ;
- « bootstrap »  : rééchantillonnage par blocs de rendements MENSUELS historiques.
Pour les lois normale et lognormale, un rendement annuel est tiré par année et appliqué
uniformément aux 12 mois de l'année (même convention que le moteur déterministe).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

from simulateur.backtest import rendements_nets
from simulateur.modele import ParametresSimulation, calendrier_versements, total_verse_annuel

Loi = Literal["normale", "lognormale", "bootstrap"]
RENDEMENT_PLANCHER = -0.99  # une perte annuelle de plus de 99 % est tronquée (loi normale)


@dataclass(frozen=True)
class ParametresMC:
    """Paramètres de la simulation (moyenne et volatilité annuelles, en décimales)."""

    loi: Loi = "lognormale"
    moyenne: float = 0.07
    volatilite: float = 0.15
    n_trajectoires: int = 5_000
    graine: int | None = 42
    taille_bloc: int = 12  # bootstrap : longueur des blocs en mois (1 = tirages indépendants)

    def __post_init__(self) -> None:
        if self.loi not in ("normale", "lognormale", "bootstrap"):
            raise ValueError("La loi doit être « normale », « lognormale » ou « bootstrap ».")
        if self.moyenne <= -1:
            raise ValueError("La moyenne des rendements doit être supérieure à -100 %.")
        if self.volatilite < 0:
            raise ValueError("La volatilité ne peut pas être négative.")
        if self.n_trajectoires < 1:
            raise ValueError("Il faut au moins une trajectoire.")
        if self.taille_bloc < 1:
            raise ValueError("La taille des blocs doit être d'au moins un mois.")


@dataclass(frozen=True)
class ResultatMC:
    capitaux: np.ndarray  # (n_trajectoires, horizon + 1), capital en fin d'année, avant impôt
    total_verse: np.ndarray  # (horizon + 1,)
    n_tronques: int  # nombre de rendements annuels tronqués à -99 % (loi normale)

    def percentiles(self, q: tuple[float, ...] = (10, 50, 90)) -> np.ndarray:
        """Percentiles par année : tableau (len(q), horizon + 1)."""
        return np.percentile(self.capitaux, q, axis=0)

    @property
    def finaux(self) -> np.ndarray:
        return self.capitaux[:, -1]


def parametres_lognormaux(moyenne: float, volatilite: float) -> tuple[float, float]:
    """(m, s) tels que si ln(1 + R) ~ N(m, s²), alors E[R] = moyenne et écart-type(R) = volatilité."""
    s2 = np.log1p((volatilite / (1.0 + moyenne)) ** 2)
    return float(np.log1p(moyenne) - s2 / 2.0), float(np.sqrt(s2))


def tirer_rendements_annuels(pmc: ParametresMC, horizon: int, rng: np.random.Generator) -> tuple[np.ndarray, int]:
    """Matrice (n_trajectoires, horizon) de rendements annuels bruts, et nombre de valeurs tronquées."""
    taille = (pmc.n_trajectoires, horizon)
    if pmc.loi == "normale":
        r = rng.normal(pmc.moyenne, pmc.volatilite, size=taille)
        n_tronques = int(np.sum(r < RENDEMENT_PLANCHER))
        return np.maximum(r, RENDEMENT_PLANCHER), n_tronques
    m, s = parametres_lognormaux(pmc.moyenne, pmc.volatilite)
    return np.expm1(rng.normal(m, s, size=taille)), 0


def tirer_bootstrap(historiques: np.ndarray, n_traj: int, n_mois: int, bloc: int, rng: np.random.Generator) -> np.ndarray:
    """Rééchantillonnage par blocs consécutifs de rendements mensuels historiques."""
    historiques = np.asarray(historiques, dtype=float)
    if len(historiques) < bloc:
        raise ValueError("L'historique est plus court que la taille d'un bloc.")
    n_blocs = -(-n_mois // bloc)  # division arrondie vers le haut
    debuts = rng.integers(0, len(historiques) - bloc + 1, size=(n_traj, n_blocs))
    indices = (debuts[:, :, None] + np.arange(bloc)).reshape(n_traj, -1)[:, :n_mois]
    return historiques[indices]


def simuler_mc(
    params: ParametresSimulation, pmc: ParametresMC, historiques: np.ndarray | None = None
) -> ResultatMC:
    """Fait évoluer toutes les trajectoires mois par mois (vectorisé sur les trajectoires).

    Frais : soustraits du rendement annuel tiré (lois paramétriques, comme le moteur déterministe),
    ou prélevés mensuellement (bootstrap, comme le backtest).
    """
    rng = np.random.default_rng(pmc.graine)
    versements = calendrier_versements(params)
    n_tronques = 0
    if pmc.loi == "bootstrap":
        if historiques is None or len(historiques) == 0:
            raise ValueError("Le bootstrap nécessite des rendements historiques.")
        mensuels = rendements_nets(
            tirer_bootstrap(historiques, pmc.n_trajectoires, params.n_mois, pmc.taille_bloc, rng), params.frais
        )
        taux_du_mois = lambda m: mensuels[:, m]  # noqa: E731
    else:
        annuels, n_tronques = tirer_rendements_annuels(pmc, params.horizon, rng)
        nets = np.maximum(annuels - params.frais, RENDEMENT_PLANCHER)
        mensuels_par_annee = (1.0 + nets) ** (1.0 / 12.0) - 1.0
        taux_du_mois = lambda m: mensuels_par_annee[:, m // 12]  # noqa: E731

    capitaux = np.empty((pmc.n_trajectoires, params.horizon + 1))
    capital = np.full(pmc.n_trajectoires, float(params.capital_initial))
    capitaux[:, 0] = capital
    for m in range(params.n_mois):
        capital = capital * (1.0 + taux_du_mois(m)) + versements[m]
        if m % 12 == 11:
            capitaux[:, m // 12 + 1] = capital
    return ResultatMC(capitaux=capitaux, total_verse=total_verse_annuel(params), n_tronques=n_tronques)


def probabilite_atteindre(finaux: np.ndarray, objectif: float) -> float:
    """Part des trajectoires dont le capital final atteint ou dépasse l'objectif."""
    return float(np.mean(np.asarray(finaux) >= objectif))


def probabilite_sous(finaux: np.ndarray, seuil: float) -> float:
    """Part des trajectoires qui finissent strictement sous le seuil (ex. le total versé)."""
    return float(np.mean(np.asarray(finaux) < seuil))
