"""Interface Streamlit du simulateur d'investissement.

Ce fichier ne contient que l'interface : tous les calculs sont dans le paquet `simulateur`.
Lancement : streamlit run app.py
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from simulateur import graphiques
from simulateur.fiscalite import ParametresFiscaux, TypeCompte
from simulateur.modele import (
    LIBELLES_COLONNES,
    ParametresSimulation,
    Scenario,
    exporter_csv,
    formater_montant,
    formater_nombre,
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


# --- Page principale ------------------------------------------------------------------


def main() -> None:
    st.title("Simulateur d'investissement")
    st.caption("Outil pédagogique. Ce n'est pas un conseil financier. Les rendements passés ne garantissent pas les rendements futurs.")
    saisie = panneau_lateral()
    params, scenarios = construire_parametres(saisie)
    (projection,) = st.tabs(["Projection"])
    with projection:
        onglet_projection(params, scenarios, saisie)


main()
