# Simulateur d'investissement

Simulateur pédagogique et interactif, écrit en Python avec Streamlit. Il montre comment évolue un placement selon :

- le rendement, les frais de gestion et l'inflation ;
- le type de compte (CELI, REER, non enregistré) ;
- les rendements **historiques réels** (backtest) ;
- des milliers de **scénarios aléatoires** (Monte-Carlo).

Le projet privilégie la **rigueur** (formules documentées, 51 tests automatisés) et **l'honnêteté sur les limites** plutôt que le nombre de fonctionnalités.

**▶ Essayer l'application en ligne : https://simulateur-investissement2.streamlit.app/** (sans rien installer)

**📘 Nouveau en finance ? Lisez d'abord [COMPRENDRE.md](COMPRENDRE.md)**, une explication simple et chiffrée de chaque onglet.

> Outil pédagogique : ce n'est pas un conseil financier. Les rendements passés ne garantissent pas les rendements futurs.

![Interface](docs/captures/interface.jpg)

## Fonctionnalités

| Onglet | Ce qu'il fait |
|---|---|
| **Projection** | Compare deux scénarios à rendement fixe (par défaut « Prudent » 4 %, « Dynamique » 8 %) : capital net, plus-value et pouvoir d'achat réel. Le tableau annuel s'exporte en CSV pour Excel français. |
| **Backtest historique** | Rejoue les versements sur les rendements réels d'un indice ou d'un ETF (S&P 500, S&P/TSX, MSCI World), sans lookahead. Affiche le rendement annualisé du marché, le TRI de l'investisseur et le pire drawdown, ainsi que la distribution sur **toutes les fenêtres glissantes**. |
| **Monte-Carlo** | Simule au moins 5 000 trajectoires (loi normale, lognormale ou bootstrap historique par blocs), avec une graine fixable. Affiche la bande des percentiles 10–50–90, la probabilité d'atteindre un objectif et celle de finir sous le total versé. |
| **Méthodologie** | Présente les formules, les hypothèses, les sources et les limites. |

| Projection | Monte-Carlo |
|---|---|
| ![Projection](docs/captures/projection.png) | ![Monte-Carlo](docs/captures/montecarlo.png) |
| **Backtest (SPY depuis 1993)** | **Fenêtres glissantes de 25 ans** |
| ![Backtest](docs/captures/backtest.png) | ![Fenêtres](docs/captures/fenetres.png) |

## Installation

Il faut Python 3.10 ou plus récent. Sous Windows (PowerShell) :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Sous macOS ou Linux, remplacez la 2ᵉ ligne par `source .venv/bin/activate`.

## Lancement

```powershell
streamlit run app.py
```

L'application s'ouvre dans le navigateur à l'adresse http://localhost:8501. Le premier backtest télécharge les données et les met en cache dans `data/`. Les lancements suivants peuvent fonctionner hors ligne.

## Tests

```powershell
python -m pytest
```

Les tests vérifient notamment :

- 10 000 $ à 4 % pendant 10 ans donnent 14 802,44 $ ;
- un rendement de 0 % donne un capital final égal au total versé ;
- des frais plus élevés donnent un capital strictement plus bas ;
- un CELI donne un résultat supérieur ou égal à celui d'un compte non enregistré ;
- le Monte-Carlo est reproductible avec la même graine, et une volatilité nulle redonne exactement la trajectoire déterministe ;
- le backtest n'utilise pas de données futures (absence de lookahead) ;
- le CSV contient une ligne par année, avec les bons séparateurs.

Les tests n'ont pas besoin du réseau : le backtest est testé sur des séries synthétiques.

## Structure

```
app.py                     interface Streamlit uniquement
simulateur/modele.py       moteur déterministe, formatage français, export CSV
simulateur/fiscalite.py    CELI / REER / non enregistré (taux paramétrables)
simulateur/donnees.py      téléchargement yfinance + cache CSV + repli hors ligne
simulateur/backtest.py     backtest, TRI, drawdown, fenêtres glissantes
simulateur/montecarlo.py   simulations vectorisées NumPy
simulateur/graphiques.py   graphiques Matplotlib
tests/                     tests pytest
outils/generer_captures.py régénère les images de ce README
```

Un même moteur, `modele.trajectoires`, sert au calcul déterministe et au backtest, et le Monte-Carlo utilise exactement la même récurrence. Cela garantit que les trois approches sont cohérentes : à volatilité nulle, elles donnent le même résultat.

## Limites principales

Le détail est dans [METHODOLOGIE.md](METHODOLOGIE.md).

- **Les rendements passés ne garantissent pas les rendements futurs.** Le backtest porte sur un marché (les États-Unis depuis 1993) qui a exceptionnellement bien réussi : c'est un biais de survie.
- **Un rendement fixe est irréaliste.** L'ordre des rendements compte (risque de séquence).
- **La fiscalité est très simplifiée.** L'impôt est calculé comme si tout était retiré d'un coup. La déduction REER et l'impôt annuel sur les distributions ne sont pas modélisés. Les taux sont à **vérifier auprès de l'ARC et de Revenu Québec**.
- **Aucune conversion de devise** n'est faite dans le backtest (SPY est en USD).
- **Les fenêtres glissantes se chevauchent** : ce ne sont pas des observations indépendantes.
- **Le modèle ignore** le risque de liquidité, le choix des titres, les frais de transaction et le comportement de l'investisseur.
- **Données Yahoo Finance** (via `yfinance`) : ce n'est pas une source officielle, et l'usage est personnel. Le cache `data/*.csv` n'est donc pas versionné.
