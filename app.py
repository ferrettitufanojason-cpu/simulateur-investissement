"""Interface Streamlit du simulateur d'investissement.

Ce fichier ne contient que l'interface : tous les calculs sont dans le paquet `simulateur`.
Lancement : streamlit run app.py
"""

from __future__ import annotations

import io
from pathlib import Path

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
    formater_nombre,
    formater_pourcentage,
    simuler_deterministe,
)
from simulateur.montecarlo import ParametresMC, probabilite_atteindre, probabilite_sous, simuler_mc

st.set_page_config(page_title="Simulateur d'investissement", page_icon="🌱", layout="wide")

STYLE = """
<style>
[data-testid="stMainBlockContainer"] { max-width: 1180px; padding-top: 2.2rem; }
.hero {
  background: linear-gradient(135deg, #0f766e 0%, #14b8a6 100%);
  color: #ffffff; padding: 1.7rem 2rem 1.5rem; border-radius: 18px; margin-bottom: 1.4rem;
}
.hero h1 { color: #ffffff; font-size: 2.1rem; margin: 0 0 .3rem; padding: 0; }
.hero p { color: #e6fffa; font-size: 1.05rem; margin: 0; }
.etapes { display: flex; gap: .55rem; flex-wrap: wrap; margin-top: 1.1rem; }
.etape { background: rgba(255,255,255,.17); padding: .35rem .85rem; border-radius: 999px; font-size: .9rem; }
.avertissement { color: #cdeee9; font-size: .8rem; margin-top: .9rem; }
.phrase-cle {
  background: #ecf7f5; border-left: 4px solid #0f766e; padding: .9rem 1.1rem;
  border-radius: 10px; font-size: 1.05rem; margin: .4rem 0 1.2rem;
}
.titre-carte { font-weight: 700; font-size: 1.1rem; margin-bottom: .2rem; }
.sous-titre-carte { color: #6b7780; font-size: .85rem; margin-bottom: .4rem; }
[data-testid="stMetricValue"] { font-size: 1.55rem; }
[data-testid="stMetricLabel"] p { font-size: .85rem; color: #56616b; }
</style>
"""

ENTETE = """
<div class="hero">
  <h1>🌱 Que deviendra votre épargne ?</h1>
  <p>Simulez un placement régulier en bourse, puis voyez ce que changent les frais, l'impôt, l'inflation et le hasard des marchés.</p>
  <div class="etapes">
    <span class="etape">① Réglez votre épargne à gauche</span>
    <span class="etape">② Comparez deux scénarios</span>
    <span class="etape">③ Testez-les sur le passé et le hasard</span>
  </div>
  <div class="avertissement">Outil pédagogique, pas un conseil financier. Les rendements passés ne garantissent pas les rendements futurs.</div>
</div>
"""


# --- Petits composants réutilisables ---------------------------------------------------


@st.cache_data(max_entries=64, show_spinner=False)
def png(fabrique: str, *args, **kwargs) -> bytes:
    """Dessine un graphique de `simulateur.graphiques` et le garde en mémoire (PNG).

    Le dessin Matplotlib est l'étape la plus lente de la page : avec ce cache, un graphique
    déjà dessiné pour les mêmes données s'affiche instantanément.
    """
    fig = getattr(graphiques, fabrique)(*args, **kwargs)
    tampon = io.BytesIO()
    fig.savefig(tampon, format="png", dpi=150, transparent=True)
    plt.close(fig)
    return tampon.getvalue()


def afficher_graphique(image: bytes, explication: str) -> None:
    """Graphique à gauche (taille raisonnable), explication « comment lire » à droite."""
    gauche, droite = st.columns([5, 3], gap="large", vertical_alignment="center")
    with gauche:
        st.image(image, width="stretch")
    with droite:
        with st.container(border=True):
            st.markdown(explication, unsafe_allow_html=True)


def tableau_lisible(tableau: pd.DataFrame, devise: str) -> pd.DataFrame:
    """Copie du tableau annuel avec des nombres formatés à la française."""
    lisible = tableau.copy()
    for col in lisible.columns:
        if col != "annee":
            lisible[col] = lisible[col].map(lambda v: formater_montant(v, devise, 2))
    return lisible.rename(columns=LIBELLES_COLONNES)


# --- Panneau latéral ------------------------------------------------------------


def panneau_lateral() -> dict:
    """Saisie des paramètres ; retourne les valeurs brutes (taux en décimales)."""
    sb = st.sidebar
    sb.markdown("## ⚙️ Vos réglages")

    with sb.expander("💰 Votre épargne", expanded=True):
        capital = st.number_input("Somme placée au départ", min_value=0.0, value=10_000.0, step=1_000.0, format="%.0f",
                                  help="Placée une seule fois, au début. Mettez 0 si vous partez de zéro.")
        versement = st.number_input("Versement régulier", min_value=0.0, value=200.0, step=50.0, format="%.0f",
                                    help="Ajouté ensuite à chaque période (chaque mois ou chaque année).")
        frequence = st.radio("Fréquence", ["mensuel", "annuel"], horizontal=True,
                             format_func={"mensuel": "Chaque mois", "annuel": "Chaque année"}.get)
        horizon = st.slider("Durée (années)", min_value=1, max_value=50, value=25)
        devise = st.selectbox("Devise", ["CAD", "USD", "EUR"])

    with sb.expander("📈 Scénarios à comparer", expanded=True):
        c1, c2 = st.columns(2)
        nom1 = c1.text_input("Scénario 1", "Prudent")
        r1 = c1.number_input("Rendement (%/an)", min_value=-50.0, max_value=30.0, value=4.0, step=0.5, key="r1")
        nom2 = c2.text_input("Scénario 2", "Dynamique")
        r2 = c2.number_input("Rendement (%/an)", min_value=-50.0, max_value=30.0, value=8.0, step=0.5, key="r2")
        st.caption("Rendement brut moyen par an, dividendes compris. Ex. : 4 % prudent, 7 à 8 % actions.")

    with sb.expander("🌡️ Inflation"):
        inflation = st.number_input("Inflation estimée (%/an)", min_value=-5.0, max_value=20.0, value=2.0, step=0.1)
        croissance = 0.0
        if st.checkbox("Augmenter mes versements chaque année"):
            croissance = st.number_input("Hausse annuelle des versements (%)", 0.0, 20.0, inflation, 0.1)

    frais, fisc = 0.0, None
    with sb.expander("🧾 Frais et impôt"):
        appliquer = st.toggle("Appliquer frais et impôt", value=False)
        if appliquer:
            frais = st.number_input("Frais de gestion annuels, RFG (%)", 0.0, 5.0, 0.25, 0.05,
                                    help="Environ 0,1 à 0,3 % pour un FNB indiciel ; souvent 2 % pour un fonds commun.")
            type_compte = st.selectbox("Type de compte", [t.value for t in TypeCompte])
            taux = {}
            if type_compte == TypeCompte.REER.value:
                taux["taux_marginal_retrait"] = st.number_input(
                    "Taux marginal au retrait (%)", 0.0, 100.0, 30.0, 0.5,
                    help="Taux combiné fédéral + Québec prévu au moment du retrait (souvent plus bas à la retraite).",
                ) / 100
            elif type_compte == TypeCompte.NON_ENREGISTRE.value:
                taux["taux_inclusion"] = st.number_input(
                    "Taux d'inclusion du gain en capital (%)", 0.0, 100.0, 50.0, 1.0,
                    help="Part du gain ajoutée au revenu imposable.",
                ) / 100
                taux["taux_marginal"] = st.number_input("Taux marginal d'imposition (%)", 0.0, 100.0, 40.0, 0.5) / 100
            st.caption("Taux d'exemple, à vérifier auprès de l'ARC et de Revenu Québec.")
            try:
                fisc = ParametresFiscaux(TypeCompte(type_compte), **taux)
            except ValueError as erreur:
                st.error(f"Paramètre fiscal invalide : {erreur}")
                st.stop()

    return dict(
        devise=devise, capital=capital, versement=versement, frequence=frequence, horizon=horizon,
        inflation=inflation / 100, croissance=croissance / 100, frais=frais / 100,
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
        st.warning("La somme de départ et le versement sont nuls : il n'y a rien à faire fructifier.")
    return params, scenarios


# --- Onglet Projection -------------------------------------------------------------


def phrase_resume(params: ParametresSimulation, saisie: dict, nom: str, taux: float, fin: pd.Series) -> str:
    devise = saisie["devise"]
    periode = "par mois" if params.frequence == "mensuel" else "par an"
    depart = f"<b>{formater_montant(params.capital_initial, devise)}</b> au départ puis " if params.capital_initial else ""
    return (
        f"En plaçant {depart}<b>{formater_montant(params.versement, devise)} {periode}</b> pendant "
        f"<b>{params.horizon} ans</b>, vous versez <b>{formater_montant(fin['total_verse'], devise)}</b>. "
        f"Avec le scénario <b>{nom}</b> ({formater_pourcentage(taux, 1)} par an), vous auriez environ "
        f"<b>{formater_montant(fin['capital'], devise)}</b>, soit "
        f"<b>{formater_montant(fin['capital_reel'], devise)}</b> en argent d'aujourd'hui."
    )


def onglet_projection(params: ParametresSimulation, scenarios: list[Scenario], saisie: dict) -> None:
    devise, fisc = saisie["devise"], saisie["fisc"]
    tableaux: dict[str, pd.DataFrame] = {}
    for sc in scenarios:
        try:
            tableaux[sc.nom] = simuler_deterministe(params, sc, fisc)
        except ValueError as erreur:
            st.error(f"Scénario « {sc.nom} » : {erreur}")
            return

    dernier = scenarios[-1]
    st.markdown(
        f'<div class="phrase-cle">{phrase_resume(params, saisie, dernier.nom, dernier.rendement_brut, tableaux[dernier.nom].iloc[-1])}</div>',
        unsafe_allow_html=True,
    )

    colonnes = st.columns(len(scenarios), gap="medium")
    for col, sc, couleur in zip(colonnes, scenarios, graphiques.COULEURS):
        fin = tableaux[sc.nom].iloc[-1]
        with col, st.container(border=True):
            st.markdown(
                f'<div class="titre-carte" style="color:{couleur}">● {sc.nom}</div>'
                f'<div class="sous-titre-carte">{formater_pourcentage(sc.rendement_brut, 1)} par an'
                f'{", frais déduits" if params.frais else ""}</div>',
                unsafe_allow_html=True,
            )
            st.metric("Capital final", formater_montant(fin["capital"], devise),
                      help="Après frais et, si activé, après l'impôt dû en cas de retrait total.")
            a, b = st.columns(2)
            a.metric("Dont gains", formater_montant(fin["plus_value"], devise), help="Capital final moins l'argent versé.")
            b.metric("En argent d'aujourd'hui", formater_montant(fin["capital_reel"], devise),
                     help="Ce que le capital final permettra d'acheter, aux prix d'aujourd'hui.")

    if fisc is not None:
        note = {
            TypeCompte.REER: " Le remboursement d'impôt obtenu en cotisant au REER n'est pas compté : l'avantage du REER est sous-estimé.",
            TypeCompte.NON_ENREGISTRE: " L'impôt payé chaque année sur les dividendes n'est pas compté : le résultat est un peu surestimé.",
        }.get(fisc.type_compte, "")
        st.info(f"Compte **{fisc.type_compte.value}** : l'impôt est calculé comme si tout était retiré à la fin.{note}")

    st.write("")
    reel = st.toggle("Afficher en argent d'aujourd'hui (corrigé de l'inflation)")
    afficher_graphique(
        png("figure_scenarios", tableaux, devise, reel=reel),
        "**Comment lire ce graphique**\n\n"
        "- La **zone grise** est l'argent que vous avez versé de votre poche.\n"
        "- L'écart entre une courbe et la zone grise, ce sont les **gains**.\n"
        "- Les courbes se redressent avec le temps : ce sont les **intérêts composés**, les gains produisent eux-mêmes des gains.\n\n"
        "⚠️ Ici, le rendement est identique chaque année. En réalité, la bourse monte et descend : "
        "voyez les onglets **Backtest** et **Monte-Carlo**.",
    )

    with st.expander("📋 Voir le détail année par année et télécharger"):
        choix = st.radio("Scénario", list(tableaux), horizontal=True)
        st.dataframe(tableau_lisible(tableaux[choix], devise), hide_index=True, width="stretch")
        st.download_button(
            "⬇️ Télécharger le tableau (CSV pour Excel)", data=exporter_csv(tableaux[choix]),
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


def avertissements_indice(ticker: str, devise: str) -> None:
    devise_indice = "CAD" if ticker.endswith(".TO") or ticker == "^GSPTSE" else "USD"
    if devise_indice != devise:
        st.caption(f"💱 Indice coté en {devise_indice}, sans conversion en {devise} : l'effet du taux de change n'est pas compté.")
    if ticker.startswith("^"):
        st.warning("Indice de prix : les dividendes ne sont pas inclus, ce qui sous-estime le rendement.")


def onglet_backtest(params: ParametresSimulation, scenarios: list[Scenario], saisie: dict) -> None:
    devise = saisie["devise"]
    st.markdown("#### 🕰️ Et si vous aviez commencé dans le passé ?")
    st.caption("On rejoue votre plan sur les **vrais rendements** de la bourse, mois par mois, krachs compris.")

    c1, c2 = st.columns([3, 2])
    libelle = c1.selectbox("Placement", list(INDICES), key="indice_bt")
    charge = charger_rendements(libelle)
    if charge is None:
        return
    rendements, source = charge
    debuts_possibles = list(rendements.index[: len(rendements) - params.n_mois + 1] - pd.offsets.MonthEnd(1))
    if not debuts_possibles:
        st.error(
            f"Historique trop court pour {params.horizon} ans : au plus {len(rendements) // 12} ans avec ce placement. "
            "Réduisez la durée dans vos réglages."
        )
        return
    nom_ref = c2.selectbox("Comparer avec", [s.nom for s in scenarios])
    scenario_ref = next(s for s in scenarios if s.nom == nom_ref)
    debut = st.select_slider(
        "Mois de départ", options=debuts_possibles, value=debuts_possibles[0], format_func=lambda d: f"{d:%m/%Y}",
    )
    avertissements_indice(INDICES[libelle], devise)

    res = backtest(params, rendements, debut)
    reference = reference_rendement_fixe(params, scenario_ref.rendement_brut, res.courbe.index)
    fin = res.courbe.index[-1]

    m = st.columns(4)
    m[0].metric(f"Capital en {fin:%m/%Y}", formater_montant(res.capital_final, devise), border=True)
    m[1].metric("Argent versé", formater_montant(res.total_verse, devise), border=True)
    m[2].metric(f"vs « {nom_ref} »", formater_montant(reference.iloc[-1], devise), border=True,
                delta=formater_montant(res.capital_final - reference.iloc[-1], devise),
                help="Résultat du scénario à rendement fixe. L'écart affiché est : réel moins fixe.")
    m[3].metric("Pire chute", formater_pourcentage(res.drawdown_max), border=True,
                help="Plus forte baisse entre un sommet et le creux suivant (« drawdown »).")
    m = st.columns(4)
    m[0].metric("Rendement du marché", formater_pourcentage(res.rendement_annualise_marche, 2) + "/an", border=True,
                help="Ce qu'a fait la bourse sur la période, net de frais.")
    m[1].metric("Votre rendement (TRI)", formater_pourcentage(res.rendement_annualise_investisseur, 2) + "/an", border=True,
                help="Ce que vous avez réellement gagné, compte tenu des dates de vos versements.")
    if saisie["fisc"] is not None:
        impot = float(impot_si_retrait(np.array([res.capital_final]), np.array([res.total_verse]), saisie["fisc"])[0])
        m[2].metric("Après impôt", formater_montant(res.capital_final - impot, devise), border=True)

    afficher_graphique(
        png("figure_backtest", res.courbe, reference, devise),
        "**Comment lire ce graphique**\n\n"
        "- La **courbe verte** est votre capital avec les vrais rendements.\n"
        "- La **courbe orange** suppose un rendement fixe chaque année.\n"
        "- Les creux sont les krachs (2000, 2008, 2020) : la valeur peut chuter fortement avant de remonter.\n\n"
        f"<small>Source : {source}.</small>",
    )

    st.divider()
    st.markdown("#### 🎯 Le mois de départ change-t-il tout ?")
    st.caption(
        f"On rejoue votre plan pour **chaque mois de départ possible**, puis on compare les résultats après {params.horizon} ans."
    )
    fen = fenetres_glissantes(params, rendements)
    finaux = fen["capital_final"].to_numpy()
    total = float(fen["total_verse"].iloc[0])
    pire, meilleur = fen.loc[fen["capital_final"].idxmin()], fen.loc[fen["capital_final"].idxmax()]
    m = st.columns(4)
    m[0].metric("Pire départ", formater_montant(pire["capital_final"], devise), border=True,
                help=f"Départ en {pire['date_debut']:%m/%Y}")
    m[1].metric("Départ médian", formater_montant(float(np.median(finaux)), devise), border=True)
    m[2].metric("Meilleur départ", formater_montant(meilleur["capital_final"], devise), border=True,
                help=f"Départ en {meilleur['date_debut']:%m/%Y}")
    m[3].metric("Finissent en perte", formater_pourcentage(float(np.mean(finaux < total))), border=True,
                help="Part des départs qui finissent avec moins que l'argent versé.")
    afficher_graphique(
        png("figure_distribution", finaux, total, devise, f"{len(fen)} départs possibles"),
        "**Comment lire ce graphique**\n\n"
        "Chaque barre compte combien de mois de départ ont abouti à ce capital final.\n\n"
        f"L'écart entre le pire ({formater_montant(pire['capital_final'], devise)}) et le meilleur "
        f"({formater_montant(meilleur['capital_final'], devise)}) vient **uniquement** de la date de départ.\n\n"
        "⚠️ Ces départs se chevauchent beaucoup : ce ne sont pas des expériences indépendantes.",
    )


# --- Onglet Monte-Carlo ------------------------------------------------------------------


def onglet_montecarlo(params: ParametresSimulation, saisie: dict) -> None:
    devise, fisc = saisie["devise"], saisie["fisc"]
    st.markdown("#### 🎲 5 000 futurs tirés au hasard")
    st.caption("L'ordinateur invente des milliers d'avenirs possibles pour la bourse, puis compte combien finissent bien ou mal.")

    historiques, source = None, ""
    moyenne, volatilite, bloc = 0.07, 0.15, 12
    with st.expander("⚙️ Réglages de la simulation", expanded=False):
        c1, c2, c3 = st.columns(3)
        loi = c1.radio(
            "Façon de tirer le hasard", ["lognormale", "normale", "bootstrap"],
            format_func={"lognormale": "Lognormale (conseillé)", "normale": "Normale",
                         "bootstrap": "Morceaux du vrai passé"}.get,
        )
        if loi == "bootstrap":
            libelle = c2.selectbox("Historique utilisé", list(INDICES), key="indice_mc")
            charge = charger_rendements(libelle)
            if charge is None:
                return
            rendements, source = charge
            historiques = rendements.to_numpy()
            bloc = c3.number_input("Taille des morceaux (mois)", 1, 60, 12,
                                   help="Des morceaux plus longs gardent l'enchaînement réel des krachs et des reprises.")
        else:
            moyenne = c2.number_input("Rendement moyen (%/an)", -20.0, 30.0, 7.0, 0.5) / 100
            volatilite = c3.number_input("Volatilité (%/an)", 0.0, 60.0, 15.0, 0.5,
                                         help="À quel point les rendements varient d'une année à l'autre. "
                                              "Actions : souvent 15 à 20 %.") / 100
        c1, c2, c3 = st.columns(3)
        n_traj = c1.select_slider("Nombre de futurs", options=[5_000, 10_000, 20_000], value=5_000)
        graine = c2.number_input("Graine du hasard", 0, 2**31 - 1, 42,
                                 help="Même graine = mêmes futurs, pour pouvoir refaire le calcul.")
        if not c3.checkbox("Graine fixe", value=True):
            graine = None

    c1, c2 = st.columns([2, 3], vertical_alignment="bottom")
    objectif = c1.number_input("🎯 Votre objectif de capital", min_value=0.0, value=250_000.0, step=10_000.0, format="%.0f")
    objectif_reel = c2.checkbox("Objectif en argent d'aujourd'hui (corrigé de l'inflation)")

    try:
        pmc = ParametresMC(loi=loi, moyenne=moyenne, volatilite=volatilite, n_trajectoires=n_traj,
                           graine=None if graine is None else int(graine), taille_bloc=int(bloc))
        res = simuler_mc(params, pmc, historiques)
    except ValueError as erreur:
        st.error(f"Simulation impossible : {erreur}")
        return

    finaux = res.finaux
    total = float(res.total_verse[-1])
    if fisc is not None:
        finaux = finaux - impot_si_retrait(finaux, np.full_like(finaux, total), fisc)
    deflateur = (1 + params.inflation) ** params.horizon
    compare = finaux / deflateur if objectif_reel else finaux
    p10, p50, p90 = np.percentile(finaux, [10, 50, 90])

    m = st.columns(5)
    m[0].metric("Futur malchanceux", formater_montant(p10, devise), border=True,
                help="Percentile 10 : 1 futur sur 10 finit encore plus bas.")
    m[1].metric("Futur médian", formater_montant(p50, devise), border=True,
                help="La moitié des futurs finit au-dessus, l'autre moitié en dessous.")
    m[2].metric("Futur chanceux", formater_montant(p90, devise), border=True,
                help="Percentile 90 : 1 futur sur 10 finit encore plus haut.")
    m[3].metric("Objectif atteint", formater_pourcentage(probabilite_atteindre(compare, objectif), 0), border=True,
                help="Part des futurs qui atteignent votre objectif.")
    m[4].metric("Finissent en perte", formater_pourcentage(probabilite_sous(finaux, total), 1), border=True,
                help=f"Part des futurs qui finissent sous l'argent versé ({formater_montant(total, devise)}).")
    if res.n_tronques:
        st.warning(f"Loi normale : {res.n_tronques} pertes annuelles de plus de 99 % ont été corrigées. "
                   "Cette loi n'est pas adaptée à une volatilité aussi forte.")

    q10, q50, q90 = res.percentiles()
    objectif_nominal = objectif * deflateur if objectif_reel else objectif
    note_impot = "Les montants des cartes sont après impôt ; la bande est avant impôt.\n\n" if fisc is not None else ""
    note_source = f"<small>Source : {source}.</small>" if source else ""
    afficher_graphique(
        png("figure_bande_mc", np.arange(params.horizon + 1), q10, q50, q90, res.total_verse, devise,
                                   objectif_nominal or None),
        "**Comment lire ce graphique**\n\n"
        "- La **zone verte** contient 8 futurs sur 10 : plus elle est large, plus l'avenir est incertain.\n"
        "- La **ligne verte** est le futur « du milieu ».\n"
        "- Elle reste **sous** le calcul à rendement fixe : les années de pertes pèsent plus lourd que les années de gains.\n\n"
        f"{note_impot}Montants en dollars de l'époque ; divisez par {formater_nombre(deflateur, 2)} "
        f"pour les avoir en argent d'aujourd'hui.\n\n{note_source}",
    )
    with st.expander("📊 Voir la répartition des 5 000 résultats"):
        afficher_graphique(
            png("figure_distribution", finaux, total, devise, "Capital final de chaque futur simulé"),
            "Chaque barre compte combien de futurs finissent avec ce capital. "
            "La forme est étirée vers la droite : quelques futurs très chanceux tirent la moyenne vers le haut, "
            "d'où l'intérêt de regarder la **médiane**.",
        )


# --- Onglet Méthodologie -----------------------------------------------------------------

FICHIER_METHODOLOGIE = Path(__file__).with_name("METHODOLOGIE.md")


def onglet_methodologie() -> None:
    """Affiche METHODOLOGIE.md : une seule source pour le dépôt et l'application."""
    try:
        st.markdown(FICHIER_METHODOLOGIE.read_text(encoding="utf-8"))
    except OSError:
        st.error("Le fichier METHODOLOGIE.md est introuvable à côté de app.py.")


# --- Page principale ------------------------------------------------------------------


def main() -> None:
    st.markdown(STYLE, unsafe_allow_html=True)
    st.markdown(ENTETE, unsafe_allow_html=True)
    saisie = panneau_lateral()
    params, scenarios = construire_parametres(saisie)
    # on_change="rerun" : seul l'onglet ouvert est calculé (les données de bourse ne sont
    # téléchargées que si l'on ouvre le Backtest ou le bootstrap du Monte-Carlo).
    projection, historique, mc, methodo = st.tabs(
        ["📊 Projection", "🕰️ Backtest historique", "🎲 Monte-Carlo", "📘 Méthodologie"],
        key="onglet", on_change="rerun",
    )
    if projection.open:
        with projection:
            onglet_projection(params, scenarios, saisie)
    if historique.open:
        with historique:
            onglet_backtest(params, scenarios, saisie)
    if mc.open:
        with mc:
            onglet_montecarlo(params, saisie)
    if methodo.open:
        with methodo:
            onglet_methodologie()


main()
