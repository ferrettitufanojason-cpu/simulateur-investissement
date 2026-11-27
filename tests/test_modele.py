"""Tests du moteur déterministe et de l'export CSV."""

import numpy as np
import pytest

from simulateur.modele import (
    ParametresSimulation,
    Scenario,
    calendrier_versements,
    exporter_csv,
    formater_montant,
    formater_nombre,
    simuler_deterministe,
)


def test_capital_seul_a_4_pourcent_sur_10_ans():
    params = ParametresSimulation(capital_initial=10_000, versement=0, horizon=10)
    tableau = simuler_deterministe(params, Scenario("Prudent", 0.04))
    assert tableau["capital"].iloc[-1] == pytest.approx(14_802.44, abs=0.01)


def test_rendement_nul_donne_le_total_verse():
    params = ParametresSimulation(capital_initial=5_000, versement=200, horizon=20)
    tableau = simuler_deterministe(params, Scenario("Nul", 0.0))
    np.testing.assert_allclose(tableau["capital"], tableau["total_verse"])
    assert tableau["capital"].iloc[-1] == pytest.approx(5_000 + 200 * 12 * 20)


@pytest.mark.parametrize("frequence", ["mensuel", "annuel"])
def test_frais_plus_eleves_donnent_capital_plus_bas(frequence):
    base = dict(capital_initial=10_000, versement=100, horizon=25, frequence=frequence)
    bas = simuler_deterministe(ParametresSimulation(**base, frais=0.0025), Scenario("S", 0.07))
    haut = simuler_deterministe(ParametresSimulation(**base, frais=0.02), Scenario("S", 0.07))
    assert haut["capital"].iloc[-1] < bas["capital"].iloc[-1]


def test_versement_annuel_en_fin_d_annee():
    # 1 000 versés à la fin de chaque année à 5 % : rente de fin de période.
    params = ParametresSimulation(capital_initial=0, versement=1_000, horizon=3, frequence="annuel")
    capital = simuler_deterministe(params, Scenario("S", 0.05))["capital"].iloc[-1]
    assert capital == pytest.approx(1_000 * (1.05**2 + 1.05 + 1))


def test_versements_croissants():
    params = ParametresSimulation(
        capital_initial=0, versement=100, horizon=3, croissance_versements=0.02
    )
    versements = calendrier_versements(params)
    assert versements[0] == pytest.approx(100)
    assert versements[12] == pytest.approx(102)
    assert versements[24] == pytest.approx(100 * 1.02**2)


def test_capital_reel_deflate_par_l_inflation():
    params = ParametresSimulation(capital_initial=1_000, versement=0, horizon=10, inflation=0.02)
    tableau = simuler_deterministe(params, Scenario("S", 0.02))
    # Rendement = inflation : le pouvoir d'achat reste constant.
    np.testing.assert_allclose(tableau["capital_reel"], 1_000)


@pytest.mark.parametrize(
    "kwargs, message",
    [
        (dict(capital_initial=-1, versement=0, horizon=10), "capital initial"),
        (dict(capital_initial=0, versement=-5, horizon=10), "versement"),
        (dict(capital_initial=0, versement=0, horizon=0), "horizon"),
        (dict(capital_initial=0, versement=0, horizon=51), "horizon"),
        (dict(capital_initial=0, versement=0, horizon=10, frais=-0.01), "frais"),
        (dict(capital_initial=0, versement=0, horizon=10, frequence="hebdo"), "fréquence"),
    ],
)
def test_validation_des_entrees(kwargs, message):
    with pytest.raises(ValueError, match=message):
        ParametresSimulation(**kwargs)


def test_rendement_net_inferieur_a_moins_100_pourcent_refuse():
    params = ParametresSimulation(capital_initial=100, versement=0, horizon=1, frais=0.5)
    with pytest.raises(ValueError):
        simuler_deterministe(params, Scenario("S", -0.6))


def test_csv_une_ligne_par_annee_et_separateurs():
    horizon = 7
    params = ParametresSimulation(capital_initial=10_000, versement=100, horizon=horizon)
    donnees = exporter_csv(simuler_deterministe(params, Scenario("S", 0.04)))
    assert donnees.startswith(b"\xef\xbb\xbf")  # BOM UTF-8
    lignes = donnees.decode("utf-8-sig").strip().split("\r\n")
    assert len(lignes) == horizon + 2  # en-tête + années 0..horizon
    assert lignes[0].startswith("Année;Total versé;")
    annees = [int(l.split(";")[0]) for l in lignes[1:]]
    assert annees == list(range(horizon + 1))
    assert "10000,00" in lignes[1]
    assert all("." not in l for l in lignes[1:])  # aucune décimale à point


def test_formatage_francais():
    assert formater_nombre(1234567.891) == "1 234 567,89"
    assert formater_montant(14802.44, "EUR") == "14 802 €"
