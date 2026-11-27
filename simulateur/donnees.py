"""Chargement des données historiques (yfinance) avec cache CSV local dans data/.

Stratégie : on tente un téléchargement ; s'il réussit, le cache est mis à jour.
S'il échoue (pas de réseau, ticker indisponible…), on se replie sur le cache.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

import pandas as pd

DOSSIER_DATA = Path(__file__).resolve().parent.parent / "data"

# Libellé affiché -> ticker Yahoo Finance.
# Les ETF sont « ajustés » (dividendes réinvestis) ; les indices ^ sont des indices de PRIX.
INDICES: dict[str, str] = {
    "S&P 500 : ETF SPY (USD, dividendes réinvestis, depuis 1993)": "SPY",
    "S&P/TSX 60 : ETF XIU.TO (CAD, dividendes réinvestis, depuis 1999)": "XIU.TO",
    "MSCI World : ETF URTH (USD, dividendes réinvestis, depuis 2012)": "URTH",
    "S&P 500 : indice ^GSPC (prix seul, SANS dividendes, depuis 1927)": "^GSPC",
    "S&P/TSX composite : indice ^GSPTSE (prix seul, SANS dividendes)": "^GSPTSE",
}


class DonneesIndisponibles(Exception):
    """Ni le téléchargement ni le cache local n'ont fourni de données."""


def chemin_cache(ticker: str, dossier: Path = DOSSIER_DATA) -> Path:
    """Fichier CSV de cache pour un ticker (caractères spéciaux remplacés)."""
    nom = ticker.replace("^", "IDX_").replace(".", "_").replace("/", "_")
    return Path(dossier) / f"{nom}.csv"


def mensualiser(prix_journaliers: pd.Series) -> pd.Series:
    """Dernier prix de chaque mois, en excluant le mois en cours s'il est incomplet."""
    prix = prix_journaliers.dropna().sort_index()
    if prix.empty:
        return prix
    mensuel = prix.resample("ME").last().dropna()
    derniere = prix.index[-1]
    if (derniere + pd.offsets.BDay(1)).month == derniere.month:
        mensuel = mensuel.iloc[:-1]  # le dernier mois n'est pas terminé
    mensuel.name = "prix"
    mensuel.index.name = "date"
    return mensuel


def telecharger_yfinance(ticker: str) -> pd.Series:
    """Prix de clôture journaliers ajustés (dividendes et fractionnements) via yfinance."""
    import yfinance as yf  # import local : le reste du module fonctionne hors ligne

    df = yf.download(ticker, period="max", interval="1d", auto_adjust=True, progress=False, threads=False)
    if df is None or df.empty:
        raise DonneesIndisponibles(f"Aucune donnée reçue pour {ticker}.")
    cloture = df["Close"]
    if isinstance(cloture, pd.DataFrame):  # colonnes multi-niveaux selon la version de yfinance
        cloture = cloture.iloc[:, 0]
    cloture.index = pd.to_datetime(cloture.index).tz_localize(None)
    return cloture.astype(float)


def lire_cache(chemin: Path) -> pd.Series:
    """Lit un cache CSV (colonnes date, prix)."""
    df = pd.read_csv(chemin, parse_dates=["date"], index_col="date")
    return df["prix"].astype(float)


def charger_prix_mensuels(
    ticker: str,
    dossier: Path = DOSSIER_DATA,
    telecharger: Callable[[str], pd.Series] = telecharger_yfinance,
    hors_ligne: bool = False,
    age_max_cache: timedelta = timedelta(days=1),
) -> tuple[pd.Series, str]:
    """Prix mensuels et description de la source utilisée (téléchargement ou cache).

    Un cache de moins de `age_max_cache` est utilisé directement, sans réseau : les données
    étant mensuelles, un téléchargement par jour suffit largement.
    """
    chemin = chemin_cache(ticker, dossier)
    if chemin.exists() and datetime.now() - datetime.fromtimestamp(chemin.stat().st_mtime) < age_max_cache:
        date = datetime.fromtimestamp(chemin.stat().st_mtime)
        return lire_cache(chemin), f"Yahoo Finance via yfinance, téléchargé le {date:%d/%m/%Y}"
    erreur_reseau: Exception | None = None
    if not hors_ligne:
        try:
            prix = mensualiser(telecharger(ticker))
            if len(prix) < 2:
                raise DonneesIndisponibles(f"Historique trop court pour {ticker}.")
            chemin.parent.mkdir(parents=True, exist_ok=True)
            prix.to_frame().to_csv(chemin)
            return prix, f"Yahoo Finance via yfinance, téléchargé le {datetime.now():%d/%m/%Y}"
        except Exception as erreur:  # réseau, API modifiée, ticker inconnu…
            erreur_reseau = erreur
    if chemin.exists():
        prix = lire_cache(chemin)
        date = datetime.fromtimestamp(chemin.stat().st_mtime)
        motif = f" (échec du téléchargement : {erreur_reseau})" if erreur_reseau else ""
        return prix, f"cache local du {date:%d/%m/%Y}{motif}"
    raise DonneesIndisponibles(
        f"Impossible de télécharger {ticker} et aucun cache local n'existe dans {dossier}. "
        f"Détail : {erreur_reseau}"
    )


def rendements_mensuels(prix: pd.Series) -> pd.Series:
    """Rendements simples mois sur mois (indexés par la fin du mois du rendement)."""
    prix = prix.dropna().sort_index()
    if len(prix) < 2:
        raise ValueError("Il faut au moins deux prix mensuels pour calculer des rendements.")
    if (prix <= 0).any():
        raise ValueError("Les prix doivent être strictement positifs.")
    return prix.pct_change().dropna().rename("rendement")
