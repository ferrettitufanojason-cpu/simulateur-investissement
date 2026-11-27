"""Tests de la fiscalité simplifiée par type de compte."""

import numpy as np
import pytest

from simulateur.fiscalite import ParametresFiscaux, TypeCompte, impot_si_retrait
from simulateur.modele import ParametresSimulation, Scenario, simuler_deterministe

PARAMS = ParametresSimulation(capital_initial=10_000, versement=300, horizon=30, frais=0.005)


def _tableau(type_compte, **taux):
    return simuler_deterministe(PARAMS, Scenario("S", 0.07), ParametresFiscaux(type_compte, **taux))


def test_celi_superieur_ou_egal_au_non_enregistre():
    celi = _tableau(TypeCompte.CELI)
    non_enr = _tableau(TypeCompte.NON_ENREGISTRE)
    assert (celi["capital"].to_numpy() >= non_enr["capital"].to_numpy()).all()
    assert celi["capital"].iloc[-1] > non_enr["capital"].iloc[-1]


def test_celi_sans_impot():
    celi = _tableau(TypeCompte.CELI)
    np.testing.assert_allclose(celi["impot"], 0)
    np.testing.assert_allclose(celi["capital"], celi["capital_avant_impot"])


def test_sans_fiscalite_egal_celi():
    sans = simuler_deterministe(PARAMS, Scenario("S", 0.07))
    np.testing.assert_allclose(sans["capital"], _tableau(TypeCompte.CELI)["capital"])


def test_reer_impose_tout_le_retrait():
    reer = _tableau(TypeCompte.REER, taux_marginal_retrait=0.35)
    np.testing.assert_allclose(reer["capital"], reer["capital_avant_impot"] * 0.65)


def test_non_enregistre_impose_seulement_le_gain():
    impot = impot_si_retrait(
        np.array([15_000.0, 8_000.0]), np.array([10_000.0, 10_000.0]),
        ParametresFiscaux(TypeCompte.NON_ENREGISTRE, taux_inclusion=0.5, taux_marginal=0.4),
    )
    # Gain 5 000 × 50 % × 40 % = 1 000 ; perte : aucun impôt (ni remboursement).
    np.testing.assert_allclose(impot, [1_000.0, 0.0])


def test_taux_invalide_refuse():
    with pytest.raises(ValueError, match="taux"):
        ParametresFiscaux(TypeCompte.REER, taux_marginal_retrait=1.5)
