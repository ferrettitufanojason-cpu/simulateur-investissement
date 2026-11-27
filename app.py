"""Interface Streamlit du simulateur d'investissement.

Ce fichier ne contient que l'interface : tous les calculs sont dans le paquet `simulateur`.
Lancement : streamlit run app.py
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from simulateur import graphiques
from simulateur.backtest import backtest, fenetres_glissantes, reference_rendement_fixe
from simulateur.donnees import INDICES, DonneesIndisponibles, charger_prix_mensuels, rendements_mensuels
from simulateur.fiscalite import ParametresFiscaux, TypeCompte, impot_si_retrait
from simulateur.modele import (
    LIBELLES_COLONNES,
    ParametresSimulation,
    Scenario,
    exporter_csv,
    formater_montant,
    formater_pourcentage,
    simuler_deterministe,
)

st.set_page_config(page_title="Simulateur d'investissement", page_icon="📈", layout="wide")


# --- Panneau latéral ------------------------------------------------------------


def panneau_lateral() -> dict:
    """Saisie des paramètres ; retourne les valeurs brutes (taux en décimales)."""
    sb = st.sidebar
    sb.header("Paramètres")
    devise = sb.selectbox("Devise", ["CAD", "USD", "EUR"])
    capital = sb.number_input("Capital initial", min_value=0.0, value=10_000.0, step=1_000.0, format="%.2f")
    versement = sb.number_input("Versement régulier", min_value=0.0, value=200.0, step=50.0, format="%.2f")
    frequence = sb.radio("Fréquence des versements", ["mensuel", "annuel"], horizontal=True)
    horizon = sb.slider("Horizon (années)", min_value=1, max_value=50, value=25)
    inflation = sb.number_input("Inflation estimée (%/an)", min_value=-5.0, max_value=20.0, value=2.0, step=0.1)
    indexer = sb.checkbox("Augmenter les versements chaque année")
    croissance = 0.0
    if indexer:
        croissance = sb.number_input(
            "Hausse annuelle des versements (%)", min_value=0.0, max_value=20.0, value=inflation, step=0.1
        )

    sb.subheader("Scénarios")
    c1, c2 = sb.columns(2)
    nom1 = c1.text_input("Nom 1", "Prudent")
    r1 = c1.number_input("Rendement brut 1 (%)", min_value=-50.0, max_value=30.0, value=4.0, step=0.5)
    nom2 = c2.text_input("Nom 2", "Dynamique")
    r2 = c2.number_input("Rendement brut 2 (%)", min_value=-50.0, max_value=30.0, value=8.0, step=0.5)

    sb.subheader("Frais et impôt")
    appliquer = sb.toggle("Appliquer frais et impôt", value=False)
    frais = 0.0
    fisc = None
    if appliquer:
        frais = sb.number_input("Frais de gestion annuels, RFG (%)", min_value=0.0, max_value=5.0, value=0.25, step=0.05)
        type_compte = sb.selectbox("Type de compte", [t.value for t in TypeCompte])
        sb.caption(
            "Taux d'exemple, à vérifier auprès de l'ARC et de Revenu Québec. "
            "Ils dépendent de votre revenu et changent avec les budgets."
        )
        taux = {}
        if type_compte == TypeCompte.REER.value:
            taux["taux_marginal_retrait"] = sb.number_input(
                "Taux marginal au retrait (%)", 0.0, 100.0, 30.0, 0.5,
                help="Taux combiné fédéral + Québec prévu au moment du retrait (souvent plus bas à la retraite).",
            ) / 100
        elif type_compte == TypeCompte.NON_ENREGISTRE.value:
            taux["taux_inclusion"] = sb.number_input(
                "Taux d'inclusion du gain en capital (%)", 0.0, 100.0, 50.0, 1.0,
                help="Part du gain ajoutée au revenu imposable.",
            ) / 100
            taux["taux_marginal"] = sb.number_input("Taux marginal d'imposition (%)", 0.0, 100.0, 40.0, 0.5) / 100
        try:
            fisc = ParametresFiscaux(TypeCompte(type_compte), **taux)
        except ValueError as erreur:
            st.error(f"Paramètre fiscal invalide : {erreur}")
            st.stop()

    return dict(
        devise=devise, capital=capital, versement=versement, frequence=frequence, horizon=horizon,
        inflation=inflation / 100, croissance=croissance / 100, appliquer=appliquer, frais=frais / 100,
        fisc=fisc, scenarios=[(nom1, r1 / 100), (nom2, r2 / 100)],
    )


def construire_parametres(saisie: dict) -> tuple[ParametresSimulation, list[Scenario]]:
    """Valide la saisie ; affiche un message clair et arrête la page en cas d'erreur."""
    try:
        params = ParametresSimulation(
            capital_initial=saisie["capital"], versement=saisie["versement"], horizon=int(saisie["horizon"]),
            frequence=saisie["frequence"], inflation=saisie["inflation"], frais=saisie["frais"],
            croissance_versements=saisie["croissance"],
        )
        scenarios = [Scenario(nom, r) for nom, r in saisie["scenarios"]]
    except ValueError as erreur:
        st.error(f"Paramètre invalide : {erreur}")
        st.stop()
    if params.capital_initial == 0 and params.versement == 0:
        st.warning("Le capital initial et le versement sont nuls : il n'y a rien à faire fructifier.")
    return params, scenarios


def tableau_lisible(tableau: pd.DataFrame, devise: str) -> pd.DataFrame:
    """Copie du tableau annuel avec des nombres formatés à la française."""
    lisible = tableau.copy()
    for col in lisible.columns:
        if col != "annee":
            lisible[col] = lisible[col].map(lambda v: formater_montant(v, devise, 2))
    return lisible.rename(columns=LIBELLES_COLONNES)


def afficher_figure(fig) -> None:
    st.pyplot(fig, clear_figure=True)
    plt.close(fig)


# --- Onglet Projection -------------------------------------------------------------


def onglet_projection(params: ParametresSimulation, scenarios: list[Scenario], saisie: dict) -> None:
    devise = saisie["devise"]
    tableaux: dict[str, pd.DataFrame] = {}
    for sc in scenarios:
        try:
            tableaux[sc.nom] = simuler_deterministe(params, sc, saisie["fisc"])
        except ValueError as erreur:
            st.error(f"Scénario « {sc.nom} » : {erreur}")
            return

    st.caption(
        "Rendement fixe chaque année : c'est une simplification. Les marchés réels fluctuent "
        "(voir les onglets Backtest et Monte-Carlo)."
    )
    fisc = saisie["fisc"]
    if fisc is not None:
        st.info(
            f"Compte {fisc.type_compte.value} : « capital net » = capital après frais, moins l'impôt qui serait dû "
            "si tout était retiré à la fin de l'année."
            + (" La déduction fiscale des cotisations REER n'est pas modélisée : cela sous-estime l'avantage du REER."
               if fisc.type_compte is TypeCompte.REER else "")
            + (" Les distributions imposables chaque année (dividendes, intérêts) ne sont pas modélisées : "
               "cela surestime le résultat." if fisc.type_compte is TypeCompte.NON_ENREGISTRE else "")
        )
    colonnes = st.columns(len(tableaux))
    for col, (nom, t) in zip(colonnes, tableaux.items()):
        fin = t.iloc[-1]
        with col:
            st.subheader(nom)
            st.metric("Capital final net", formater_montant(fin["capital"], devise))
            st.metric("Plus-value totale", formater_montant(fin["plus_value"], devise))
            st.metric(
                "Pouvoir d'achat réel", formater_montant(fin["capital_reel"], devise),
                help="Capital final exprimé en dollars d'aujourd'hui : divisé par (1 + inflation)^horizon.",
            )
    st.write(f"Total versé sur {params.horizon} ans : **{formater_montant(t.iloc[-1]['total_verse'], devise)}**")

    reel = st.checkbox("Afficher en dollars d'aujourd'hui (corrigé de l'inflation)")
    afficher_figure(graphiques.figure_scenarios(tableaux, devise, reel=reel))

    st.subheader("Tableau annuel")
    choix = st.selectbox("Scénario", list(tableaux))
    st.dataframe(tableau_lisible(tableaux[choix], devise), hide_index=True, use_container_width=True)
    st.download_button(
        "Télécharger le tableau (CSV, Excel français)", data=exporter_csv(tableaux[choix]),
        file_name=f"simulation_{choix.lower().replace(' ', '_')}.csv", mime="text/csv",
    )


# --- Onglet Backtest ----------------------------------------------------------------------


@st.cache_data(ttl=24 * 3600, show_spinner="Chargement des données historiques…")
def prix_historiques(ticker: str) -> tuple[pd.Series, str]:
    """Mise en cache Streamlit (24 h) au-dessus du cache CSV de simulateur.donnees."""
    return charger_prix_mensuels(ticker)


def charger_rendements(libelle: str) -> tuple[pd.Series, str] | None:
    """Rendements mensuels de l'indice choisi, ou None (avec message) si indisponibles."""
    try:
        prix, source = prix_historiques(INDICES[libelle])
        return rendements_mensuels(prix), source
    except (DonneesIndisponibles, ValueError) as erreur:
        st.error(f"Données indisponibles : {erreur}")
        return None


def avertissement_devise(ticker: str, devise: str) -> None:
    devise_indice = "CAD" if ticker.endswith(".TO") or ticker == "^GSPTSE" else "USD"
    if devise_indice != devise:
        st.warning(
            f"Cet indice est coté en {devise_indice} : les rendements sont ceux de la devise d'origine, "
            f"sans conversion en {devise}. Les variations de change ne sont pas modélisées."
        )


def onglet_backtest(params: ParametresSimulation, scenarios: list[Scenario], saisie: dict) -> None:
    devise = saisie["devise"]
    libelle = st.selectbox("Indice ou ETF", list(INDICES), key="indice_bt")
    charge = charger_rendements(libelle)
    if charge is None:
        return
    rendements, source = charge
    st.caption(
        f"Source : {source}. {len(rendements)} mois de rendements, "
        f"de {rendements.index[0]:%m/%Y} à {rendements.index[-1]:%m/%Y}."
    )
    avertissement_devise(INDICES[libelle], devise)
    if INDICES[libelle].startswith("^"):
        st.warning("Indice de prix : les dividendes ne sont pas inclus, ce qui sous-estime le rendement total.")

    debuts_possibles = list(rendements.index[: len(rendements) - params.n_mois + 1] - pd.offsets.MonthEnd(1))
    if not debuts_possibles:
        annees_max = len(rendements) // 12
        st.error(
            f"Historique trop court pour un horizon de {params.horizon} ans : "
            f"au plus {annees_max} ans avec cet indice. Réduisez l'horizon dans le panneau latéral."
        )
        return

    c1, c2 = st.columns(2)
    debut = c1.select_slider(
        "Date de début (fin de mois)", options=debuts_possibles, value=debuts_possibles[0],
        format_func=lambda d: f"{d:%m/%Y}",
    )
    nom_ref = c2.selectbox("Comparer au scénario à rendement fixe", [s.nom for s in scenarios])
    scenario_ref = next(s for s in scenarios if s.nom == nom_ref)

    res = backtest(params, rendements, debut)
    reference = reference_rendement_fixe(params, scenario_ref.rendement_brut, res.courbe.index)

    m = st.columns(4)
    m[0].metric("Capital final", formater_montant(res.capital_final, devise))
    m[1].metric("Total versé", formater_montant(res.total_verse, devise))
    m[2].metric(
        "Scénario fixe", formater_montant(reference.iloc[-1], devise),
        delta=formater_montant(res.capital_final - reference.iloc[-1], devise),
        help=f"Scénario « {nom_ref} » à rendement fixe. Écart affiché = backtest - scénario. Capitaux avant impôt.",
    )
    m[3].metric("Pire drawdown", formater_pourcentage(res.drawdown_max),
                help="Pire baisse depuis un sommet de la valeur d'une part (net de frais).")
    m = st.columns(4)
    m[0].metric("Marché (%/an)", formater_pourcentage(res.rendement_annualise_marche, 2),
                help="Pondéré par le temps, net de frais : ce qu'a fait le marché sur la période.")
    m[1].metric("Investisseur, TRI (%/an)", formater_pourcentage(res.rendement_annualise_investisseur, 2),
                help="Taux de rendement interne : tient compte du moment où chaque versement a été fait.")
    if saisie["fisc"] is not None:
        impot = float(impot_si_retrait(np.array([res.capital_final]), np.array([res.total_verse]), saisie["fisc"])[0])
        m[2].metric("Après impôt", formater_montant(res.capital_final - impot, devise))
    afficher_figure(graphiques.figure_backtest(res.courbe, reference, devise))

    st.subheader("Toutes les fenêtres glissantes")
    st.caption(
        f"Pour chaque date de départ possible, résultat final après {params.horizon} ans. "
        "Les fenêtres se chevauchent fortement : ce ne sont pas des observations indépendantes, "
        "et l'historique ne contient que quelques périodes réellement distinctes."
    )
    fen = fenetres_glissantes(params, rendements)
    finaux = fen["capital_final"].to_numpy()
    total = float(fen["total_verse"].iloc[0])
    pire, meilleur = fen.loc[fen["capital_final"].idxmin()], fen.loc[fen["capital_final"].idxmax()]
    m = st.columns(4)
    m[0].metric("Minimum", formater_montant(pire["capital_final"], devise), help=f"Départ en {pire['date_debut']:%m/%Y}")
    m[1].metric("Médiane", formater_montant(float(np.median(finaux)), devise))
    m[2].metric("Maximum", formater_montant(meilleur["capital_final"], devise), help=f"Départ en {meilleur['date_debut']:%m/%Y}")
    m[3].metric(
        "Sous le total versé", formater_pourcentage(float(np.mean(finaux < total))),
        help="Part des fenêtres qui finissent avec moins que le total versé.",
    )
    st.write(f"{len(fen)} fenêtres de {params.horizon} ans ; total versé : {formater_montant(total, devise)}.")
    afficher_figure(graphiques.figure_distribution(finaux, total, devise, "Distribution des capitaux finaux historiques"))


# --- Page principale ------------------------------------------------------------------


def main() -> None:
    st.title("Simulateur d'investissement")
    st.caption("Outil pédagogique. Ce n'est pas un conseil financier. Les rendements passés ne garantissent pas les rendements futurs.")
    saisie = panneau_lateral()
    params, scenarios = construire_parametres(saisie)
    projection, historique = st.tabs(["Projection", "Backtest historique"])
    with projection:
        onglet_projection(params, scenarios, saisie)
    with historique:
        onglet_backtest(params, scenarios, saisie)


main()
