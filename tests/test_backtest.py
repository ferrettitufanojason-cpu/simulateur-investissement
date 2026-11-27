"""Tests du backtest et du chargement des données (sans réseau : séries synthétiques)."""

from datetime import timedelta

import numpy as np
import pandas as pd
import pytest

from simulateur.backtest import (
    backtest,
    drawdown_max,
    fenetres_glissantes,
    reference_rendement_fixe,
    tri_annuel,
)
from simulateur.donnees import (
    DonneesIndisponibles,
    charger_prix_mensuels,
    mensualiser,
    rendements_mensuels,
)
from simulateur.modele import ParametresSimulation, Scenario, simuler_deterministe, taux_mensuel


def serie_mensuelle(valeurs, debut="2000-01-31"):
    return pd.Series(valeurs, index=pd.date_range(debut, periods=len(valeurs), freq="ME"))


def test_rendements_constants_egalent_le_deterministe():
    params = ParametresSimulation(capital_initial=10_000, versement=150, horizon=10)
    r = serie_mensuelle(np.full(200, taux_mensuel(0.06)))
    res = backtest(params, r, r.index[0] - pd.offsets.MonthEnd(1))
    attendu = simuler_deterministe(params, Scenario("S", 0.06))["capital"].iloc[-1]
    assert res.capital_final == pytest.approx(attendu)
    assert res.rendement_annualise_marche == pytest.approx(0.06)
    assert res.rendement_annualise_investisseur == pytest.approx(0.06, abs=1e-6)


def test_pas_de_lookahead():
    params = ParametresSimulation(capital_initial=1_000, versement=100, horizon=5)
    rng = np.random.default_rng(0)
    r1 = serie_mensuelle(rng.normal(0.005, 0.04, 120))
    r2 = r1.copy()
    r2.iloc[30:] = -0.5  # on modifie seulement le « futur » après le mois 30
    debut = r1.index[0] - pd.offsets.MonthEnd(1)
    c1 = backtest(params, r1, debut).courbe["capital"]
    c2 = backtest(params, r2, debut).courbe["capital"]
    np.testing.assert_allclose(c1.iloc[:31], c2.iloc[:31])  # passé identique
    assert c1.iloc[-1] != c2.iloc[-1]


def test_drawdown():
    assert drawdown_max(np.array([100, 110, 55, 80])) == pytest.approx(-0.5)
    assert drawdown_max(np.array([1, 2, 3])) == 0


def test_tri_simple():
    # 100 investis, 110 récupérés 12 mois plus tard : 10 %/an.
    flux = np.zeros(13)
    flux[0], flux[-1] = -100, 110
    assert tri_annuel(flux) == pytest.approx(0.10, abs=1e-9)


@pytest.mark.parametrize("horizon", [10, 25, 50])
def test_tri_long_horizon_sans_debordement(horizon):
    # Avec un rendement constant, le TRI doit égaler ce rendement, même sur 600 mois.
    params = ParametresSimulation(capital_initial=10_000, versement=200, horizon=horizon)
    r = serie_mensuelle(np.full(12 * horizon, taux_mensuel(0.07)))
    res = backtest(params, r, r.index[0] - pd.offsets.MonthEnd(1))
    assert res.rendement_annualise_investisseur == pytest.approx(0.07, abs=1e-6)


def test_donnees_insuffisantes():
    params = ParametresSimulation(capital_initial=1_000, versement=0, horizon=10)
    r = serie_mensuelle(np.full(60, 0.01))
    with pytest.raises(ValueError, match="insuffisantes"):
        backtest(params, r, r.index[0])
    with pytest.raises(ValueError, match="insuffisantes"):
        fenetres_glissantes(params, r)


def test_fenetres_glissantes():
    params = ParametresSimulation(capital_initial=1_000, versement=50, horizon=2)
    rng = np.random.default_rng(1)
    r = serie_mensuelle(rng.normal(0.006, 0.04, 100))
    fen = fenetres_glissantes(params, r)
    assert len(fen) == 100 - 24 + 1
    # La première fenêtre est identique au backtest démarrant à la même date.
    res = backtest(params, r, fen["date_debut"].iloc[0])
    assert fen["capital_final"].iloc[0] == pytest.approx(res.capital_final)
    assert fen["date_debut"].iloc[0] == pd.Timestamp("1999-12-31")


def test_reference_rendement_fixe():
    params = ParametresSimulation(capital_initial=1_000, versement=0, horizon=1)
    index = pd.date_range("1999-12-31", periods=13, freq="ME")
    ref = reference_rendement_fixe(params, 0.05, index)
    assert ref.iloc[-1] == pytest.approx(1_050)


def test_mensualiser_exclut_le_mois_incomplet():
    jours = pd.bdate_range("2024-01-01", "2024-03-14")
    prix = pd.Series(np.arange(len(jours), dtype=float) + 100, index=jours)
    mensuel = mensualiser(prix)
    assert list(mensuel.index) == [pd.Timestamp("2024-01-31"), pd.Timestamp("2024-02-29")]


def test_repli_sur_le_cache(tmp_path):
    jours = pd.bdate_range("2020-01-01", "2020-12-31")
    prix = pd.Series(np.linspace(100, 120, len(jours)), index=jours)

    serie, source = charger_prix_mensuels("TEST", tmp_path, telecharger=lambda t: prix)
    assert "téléchargé" in source and len(serie) == 12

    def echec(_):
        raise ConnectionError("pas de réseau")

    # Cache récent : utilisé directement, sans appel réseau.
    serie_recente, _ = charger_prix_mensuels("TEST", tmp_path, telecharger=echec)
    np.testing.assert_allclose(serie_recente.to_numpy(), serie.to_numpy())

    # Cache jugé périmé : on tente le réseau, qui échoue, puis on se replie sur le cache.
    serie_cache, source_cache = charger_prix_mensuels(
        "TEST", tmp_path, telecharger=echec, age_max_cache=timedelta(0)
    )
    assert "cache local" in source_cache
    np.testing.assert_allclose(serie_cache.to_numpy(), serie.to_numpy())


def test_aucune_donnee_ni_cache(tmp_path):
    def echec(_):
        raise ConnectionError("pas de réseau")

    with pytest.raises(DonneesIndisponibles):
        charger_prix_mensuels("INCONNU", tmp_path, telecharger=echec)


def test_rendements_mensuels():
    r = rendements_mensuels(serie_mensuelle([100.0, 110.0, 99.0]))
    np.testing.assert_allclose(r.to_numpy(), [0.10, -0.10])
