# Méthodologie

Ce document décrit les formules, les hypothèses, les sources des données et surtout les **limites** du simulateur. Il est affiché tel quel dans l'onglet « Méthodologie » de l'application.

> **En une phrase :** ce simulateur montre des ordres de grandeur et des mécanismes (intérêts composés, frais, impôt, incertitude). Il ne prédit pas l'avenir et ne constitue pas un conseil financier.

---

## 1. Moteur déterministe

**Rendement net.** Les frais de gestion annuels (RFG) sont soustraits du rendement brut :

$$r_{net} = r_{brut} - f$$

**Taux mensuel équivalent.** Il donne exactement $r_{net}$ après 12 mois de capitalisation :

$$i = (1 + r_{net})^{1/12} - 1$$

**Récurrence mensuelle.** Les versements ont lieu en fin de période :

$$C_0 = \text{capital initial}, \qquad C_m = C_{m-1}\,(1 + i) + V_m$$

- En fréquence mensuelle, $V_m$ est versé à la fin de chaque mois. En fréquence annuelle, il est versé à la fin du 12ᵉ mois de chaque année.
- Si les versements augmentent de $g$ par an, le versement de l'année $k$ (avec $k = 0, 1, \dots$) vaut $V \cdot (1+g)^k$.

**Résultats annuels** (années $0$ à $N$) :

| Grandeur | Formule |
|---|---|
| Total versé | capital initial + somme des versements |
| Capital net | $C_{12a}$ moins l'impôt estimé si retrait (section 2) |
| Plus-value nette | capital net − total versé |
| Capital réel | capital net $/ (1 + \pi)^a$, où $\pi$ est l'inflation estimée |

**Vérification :** 10 000 placés à 4 % pendant 10 ans donnent $10\,000 \times 1{,}04^{10} = 14\,802{,}44$ (test automatisé).

> ⚠️ **Hypothèse discutable : les frais soustraits du rendement.** En réalité, le RFG est prélevé sur l'actif, ce qui donne un facteur $(1+r)(1-f)$ plutôt que $1 + r - f$. L'écart vaut $r \cdot f$ : 0,02 point par an pour $r = 8\,\%$ et $f = 0{,}25\,\%$, donc négligeable. Le backtest et le bootstrap utilisent la forme multiplicative, plus fidèle, car ils travaillent sur des rendements mensuels réels.

---

## 2. Fiscalité (Québec / Canada, très simplifiée)

L'impôt est calculé **comme si la totalité du capital était retirée en une fois** à la date considérée. Tous les taux sont **saisis par l'utilisateur**. Les valeurs par défaut sont des exemples, pas des taux officiels.

| Compte | Impôt estimé si retrait |
|---|---|
| CELI | 0 |
| REER | capital × taux marginal au retrait |
| Non enregistré | max(capital − total versé, 0) × taux d'inclusion × taux marginal |

Ce que le modèle **ignore** :

- **REER :** la déduction des cotisations, c'est-à-dire le remboursement d'impôt à l'entrée. C'est le principal avantage du REER, donc le modèle le désavantage nettement face au CELI. Il ignore aussi le retrait étalé sur plusieurs années (en pratique, via un FERR), qui réduit le taux marginal effectif.
- **Non enregistré :** l'impôt annuel sur les dividendes et les distributions, le crédit d'impôt pour dividendes, le calcul du prix de base rajusté et le report des pertes. L'impôt annuel sur les distributions réduirait le capital qui se compose, donc le modèle **surestime** le résultat.
- **Partout :** les plafonds de cotisation (CELI, REER), les prestations soumises à conditions de revenu (SV, SRG), les règles de succession et les retenues à la source sur les dividendes étrangers.

Les taux et les règles changent avec les budgets. **Vérifiez-les auprès de l'[Agence du revenu du Canada](https://www.canada.ca/fr/agence-revenu.html) et de [Revenu Québec](https://www.revenuquebec.ca).**

---

## 3. Backtest historique

**Données.** Elles viennent de Yahoo Finance via la bibliothèque `yfinance`. Les prix de clôture journaliers sont *ajustés* (`auto_adjust=True`) pour les fractionnements et les dividendes, puis on garde le dernier prix de chaque mois. Le mois en cours, incomplet, est exclu. Un cache CSV est écrit dans `data/` et sert de repli si le réseau échoue. L'application indique toujours la source utilisée et sa date.

| Choix proposé | Ce que c'est | Remarque |
|---|---|---|
| SPY | ETF S&P 500, USD | dividendes réinvestis, depuis 1993 |
| XIU.TO | ETF S&P/TSX 60, CAD | dividendes réinvestis, 60 grandes entreprises (pas le composite complet) |
| URTH | ETF MSCI World, USD | historique court (depuis 2012) |
| ^GSPC, ^GSPTSE | indices de **prix** | **sans dividendes** : ils sous-estiment le rendement total d'environ 1,5 à 3 points par an |

**Absence de lookahead.** Le capital initial est investi à la clôture du mois de départ. Le capital du mois $m$ ne dépend que des rendements des mois $1..m$, et le calendrier des versements est fixé à l'avance. Un test vérifie que modifier les rendements « futurs » ne change pas le passé.

**Frais.** Ils sont prélevés chaque mois sur les rendements réels : $(1 + r_m)(1 - f)^{1/12} - 1$.

**Indicateurs :**

- **Rendement annualisé du marché :** il est pondéré par le temps, net de frais, et vaut $\left(\prod (1 + r_m)\right)^{12/n} - 1$. Il mesure ce qu'a fait l'actif sur la période.
- **Rendement annualisé de l'investisseur (TRI) :** c'est le taux qui annule la valeur actuelle des flux (versements négatifs, capital final positif). Il tient compte du *moment* des versements, qui sont souvent faits avant un krach ou après une hausse. Il est résolu par dichotomie.
- **Pire drawdown :** la plus forte baisse depuis un sommet, calculée sur la valeur d'une part plutôt que sur le capital. Sinon, les versements continus masqueraient les baisses.

**Fenêtres glissantes.** Pour un horizon donné, la même simulation est rejouée pour chaque mois de départ possible, et on affiche la distribution des capitaux finaux (minimum, médiane, maximum, part sous le total versé).

> ⚠️ **Hypothèse discutable :** les fenêtres se chevauchent presque entièrement. Avec 33 ans de données et un horizon de 25 ans, les ~100 fenêtres partagent la majorité de leurs mois. Ce ne sont **pas** 100 expériences indépendantes : l'historique ne contient qu'un ou deux épisodes réellement distincts. Le minimum observé n'est pas le pire cas possible.

> ⚠️ **Devise :** les rendements sont ceux de la devise de cotation (USD pour SPY). Aucun taux de change n'est appliqué. Pour un investisseur canadien, l'effet USD/CAD peut ajouter ou retirer plusieurs points par an sur certaines périodes.

---

## 4. Monte-Carlo

Le Monte-Carlo simule de nombreuses trajectoires possibles (5 000 par défaut, jusqu'à 20 000). Le calcul est vectorisé avec NumPy, et une graine fixe rend les résultats reproductibles.

**Loi normale.** Un rendement annuel $R \sim \mathcal N(\mu, \sigma^2)$ est tiré pour chaque année, puis appliqué uniformément aux 12 mois.

- Cette loi peut produire $R < -100\,\%$, ce qui est absurde. Ces valeurs sont tronquées à −99 % et l'application le signale.
- Ses queues sont trop minces : les krachs extrêmes sont sous-représentés.

**Loi lognormale.** On pose $\ln(1+R) \sim \mathcal N(m, s^2)$, calibrée pour que $E[R] = \mu$ et $\text{écart-type}(R) = \sigma$ :

$$s^2 = \ln\!\left(1 + \frac{\sigma^2}{(1+\mu)^2}\right), \qquad m = \ln(1+\mu) - \frac{s^2}{2}$$

Elle garantit $R > -100\,\%$. Ses queues restent toutefois plus minces que celles des marchés réels.

**Bootstrap historique.** Il tire avec remise des **blocs** de rendements mensuels consécutifs (12 mois par défaut). Les blocs conservent une partie de l'enchaînement des rendements (krachs suivis de reprises), ce que détruiraient des tirages mois par mois indépendants. Ce n'est pas un modèle des changements de régime.

**Effet de la volatilité.** Avec $\mu = 7\,\%$ et $\sigma = 15\,\%$, la **médiane** des trajectoires est nettement inférieure au résultat déterministe à 7 %. Le rendement *géométrique* (composé) est d'environ $\mu - \sigma^2/2$, soit à peu près 5,9 %. C'est un résultat attendu, pas un bogue, et il est pédagogiquement important.

**Probabilités affichées.** Ce sont des proportions de trajectoires simulées. Avec $n = 5\,000$, l'erreur d'échantillonnage vaut au plus $\pm 1{,}96\sqrt{0{,}25/5\,000} \approx \pm 1{,}4$ point. Le risque de **modèle** (la loi et ses paramètres sont-ils justes ?) est bien plus grand que cette erreur.

**Vérifications automatisées :**

- même graine, mêmes résultats ;
- volatilité nulle, trajectoire déterministe exacte ;
- moyenne et écart-type empiriques de la lognormale égaux aux paramètres ;
- bootstrap sur un historique constant égal au déterministe.

---

## 5. Limites (à lire)

1. **Les rendements passés ne garantissent pas les rendements futurs.** Le backtest et le bootstrap rejouent *un* passé, celui d'un marché qui a particulièrement bien réussi.
2. **Un rendement fixe est irréaliste.** Aucun portefeuille ne rapporte exactement 4 % ou 8 % chaque année. L'ordre des rendements compte (« risque de séquence »), surtout quand on verse ou retire de l'argent.
3. **La fiscalité est simplifiée** (section 2). Les résultats après impôt sont des ordres de grandeur.
4. **Il n'y a aucun modèle du risque de liquidité, du choix des titres ou du comportement.** On suppose un indice détenu sans jamais vendre en panique, sans frais de transaction, sans écart de suivi de l'ETF et sans besoin imprévu de liquidités.
5. **Les données peuvent avoir un biais de survie.** Les indices remplacent les entreprises qui échouent, et l'on étudie les marchés américain et canadien *parce qu'*ils ont réussi. Des marchés comme le Japon après 1989 ont connu des décennies sans gain.
6. **Il n'y a pas de conversion de devise** dans le backtest (section 3).
7. **L'inflation est constante** et saisie par l'utilisateur. En réalité, elle varie et elle est corrélée aux rendements.
8. **Les paramètres du Monte-Carlo** (moyenne, volatilité) sont des hypothèses. Le résultat est très sensible à la moyenne choisie.
9. **Les données Yahoo Finance** ne sont pas une source officielle : erreurs possibles, ajustements modifiés a posteriori, usage personnel.

---

## 6. Sources

- Données de marché : Yahoo Finance, via la bibliothèque libre [`yfinance`](https://github.com/ranaroussi/yfinance) (non affiliée à Yahoo).
- Fiscalité : [Agence du revenu du Canada](https://www.canada.ca/fr/agence-revenu.html) (CELI, REER, gains en capital) et [Revenu Québec](https://www.revenuquebec.ca).
- Concepts : intérêts composés, TRI, drawdown, bootstrap par blocs (Künsch, 1989), effet de la volatilité sur le rendement géométrique.
