"""Tests des simulations de Monte-Carlo."""

import numpy as np
import pytest

from simulateur.modele import ParametresSimulation, Scenario, simuler_deterministe, taux_mensuel
from simulateur.montecarlo import (
    ParametresMC,
    parametres_lognormaux,
    probabilite_atteindre,
    probabilite_sous,
    simuler_mc,
    tirer_rendements_annuels,
)

PARAMS = ParametresSimulation(capital_initial=10_000, versement=200, horizon=20, frais=0.004)


@pytest.mark.parametrize("loi", ["normale", "lognormale"])
def test_meme_graine_memes_resultats(loi):
    a = simuler_mc(PARAMS, ParametresMC(loi=loi, graine=123))
    b = simuler_mc(PARAMS, ParametresMC(loi=loi, graine=123))
    c = simuler_mc(PARAMS, ParametresMC(loi=loi, graine=124))
    np.testing.assert_array_equal(a.capitaux, b.capitaux)
    assert not np.array_equal(a.capitaux, c.capitaux)


def test_bootstrap_reproductible():
    hist = np.random.default_rng(0).normal(0.007, 0.045, 400)
    a = simuler_mc(PARAMS, ParametresMC(loi="bootstrap", graine=7), hist)
    b = simuler_mc(PARAMS, ParametresMC(loi="bootstrap", graine=7), hist)
    np.testing.assert_array_equal(a.capitaux, b.capitaux)


@pytest.mark.parametrize("loi", ["normale", "lognormale"])
def test_volatilite_nulle_donne_le_deterministe(loi):
    res = simuler_mc(PARAMS, ParametresMC(loi=loi, moyenne=0.06, volatilite=0.0, n_trajectoires=50))
    attendu = simuler_deterministe(PARAMS, Scenario("S", 0.06))["capital"].to_numpy()
    for trajectoire in res.capitaux:
        np.testing.assert_allclose(trajectoire, attendu, rtol=1e-12)


def test_bootstrap_sur_historique_constant_donne_le_deterministe():
    sans_frais = ParametresSimulation(capital_initial=5_000, versement=100, horizon=10)
    hist = np.full(300, taux_mensuel(0.05))
    res = simuler_mc(sans_frais, ParametresMC(loi="bootstrap", n_trajectoires=20), hist)
    attendu = simuler_deterministe(sans_frais, Scenario("S", 0.05))["capital"].to_numpy()
    np.testing.assert_allclose(res.capitaux[0], attendu)


def test_au_moins_5000_trajectoires_par_defaut():
    res = simuler_mc(PARAMS, ParametresMC())
    assert res.capitaux.shape == (5_000, PARAMS.horizon + 1)


def test_calibration_lognormale():
    m, s = parametres_lognormaux(0.07, 0.15)
    r, _ = tirer_rendements_annuels(
        ParametresMC(loi="lognormale", moyenne=0.07, volatilite=0.15, n_trajectoires=200_000),
        1, np.random.default_rng(0),
    )
    assert r.mean() == pytest.approx(0.07, abs=0.002)
    assert r.std() == pytest.approx(0.15, abs=0.002)
    assert (r > -1).all()


def test_percentiles_ordonnes():
    p10, p50, p90 = simuler_mc(PARAMS, ParametresMC()).percentiles()
    assert (p10 <= p50).all() and (p50 <= p90).all()


def test_probabilites():
    finaux = np.array([50.0, 100.0, 150.0, 200.0])
    assert probabilite_atteindre(finaux, 150) == 0.5
    assert probabilite_atteindre(finaux, 0) == 1.0
    assert probabilite_sous(finaux, 100) == 0.25


@pytest.mark.parametrize(
    "kwargs", [dict(volatilite=-0.1), dict(n_trajectoires=0), dict(loi="cauchy"), dict(taille_bloc=0)]
)
def test_validation(kwargs):
    with pytest.raises(ValueError):
        ParametresMC(**kwargs)


def test_bootstrap_sans_historique_refuse():
    with pytest.raises(ValueError, match="historiques"):
        simuler_mc(PARAMS, ParametresMC(loi="bootstrap"))
