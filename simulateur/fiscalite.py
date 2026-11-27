"""Fiscalité simplifiée par type de compte (Québec / Canada).

AVERTISSEMENT : modèle pédagogique très simplifié. Tous les taux sont des paramètres
saisis par l'utilisateur, et non des valeurs officielles. Vérifiez-les auprès de l'ARC
(canada.ca) et de Revenu Québec (revenuquebec.ca).

Hypothèse commune : l'impôt est calculé comme si TOUT le capital était retiré
en une seule fois à la date considérée (« impôt si retrait »).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np


class TypeCompte(str, Enum):
    CELI = "CELI"
    REER = "REER"
    NON_ENREGISTRE = "Non enregistré"


@dataclass(frozen=True)
class ParametresFiscaux:
    """Taux saisis par l'utilisateur (décimales). Les valeurs par défaut sont des EXEMPLES."""

    type_compte: TypeCompte
    taux_marginal_retrait: float = 0.30  # REER : taux marginal au moment du retrait
    taux_inclusion: float = 0.50  # non enregistré : part imposable du gain en capital
    taux_marginal: float = 0.40  # non enregistré : taux marginal appliqué à la part imposable

    def __post_init__(self) -> None:
        for nom in ("taux_marginal_retrait", "taux_inclusion", "taux_marginal"):
            valeur = getattr(self, nom)
            if not 0 <= valeur <= 1:
                raise ValueError(f"Le taux « {nom.replace('_', ' ')} » doit être compris entre 0 % et 100 %.")

    @property
    def taux_effectif_gain(self) -> float:
        """Non enregistré : impôt par dollar de gain = inclusion × taux marginal."""
        return self.taux_inclusion * self.taux_marginal


def impot_si_retrait(capital: np.ndarray, total_verse: np.ndarray, fisc: ParametresFiscaux) -> np.ndarray:
    """Impôt dû si tout le capital était retiré (vectorisé).

    - CELI : aucun impôt.
    - REER : le retrait complet est imposé au taux marginal de retrait.
      (La déduction des cotisations à l'entrée n'est PAS modélisée.)
    - Non enregistré : gain = capital - total versé ; impôt = gain × inclusion × taux marginal.
      Les pertes ne donnent pas de remboursement ; distributions annuelles non modélisées.
    """
    capital = np.asarray(capital, dtype=float)
    total_verse = np.asarray(total_verse, dtype=float)
    if fisc.type_compte is TypeCompte.CELI:
        return np.zeros_like(capital)
    if fisc.type_compte is TypeCompte.REER:
        return np.maximum(capital, 0.0) * fisc.taux_marginal_retrait
    gain = np.maximum(capital - total_verse, 0.0)
    return gain * fisc.taux_effectif_gain
