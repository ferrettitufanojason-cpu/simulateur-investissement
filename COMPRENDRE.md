# Comprendre le simulateur, simplement

Cette fiche explique **ce que fait le simulateur et pourquoi**, sans jargon. Elle ne demande aucune connaissance en finance ni en programmation.

Tous les exemples utilisent les réglages par défaut de l'application :

- **10 000 $** placés au départ ;
- **200 $** ajoutés chaque mois ;
- pendant **25 ans** ;
- avec une inflation de **2 %** par an.

Au total, vous mettez de votre poche **70 000 $** : 10 000 $ + 200 $ × 12 mois × 25 ans.

---

## 1. La question de départ

> « Si je place de l'argent régulièrement, combien j'aurai plus tard ? »

La réponse dépend de quatre choses : **le rendement**, **les frais**, **l'impôt** et **l'inflation**. Et surtout, elle n'est **jamais certaine**. Chaque onglet de l'application éclaire un morceau de ce problème.

---

## 2. Les intérêts composés : le moteur de tout

Placer de l'argent à 8 %, c'est gagner 8 % **sur ce que vous avez déjà**, y compris sur les gains des années précédentes.

| Année | Capital (1 000 $ placés à 8 %) | Gain de l'année |
|---|---|---|
| 0 | 1 000,00 $ | — |
| 1 | 1 080,00 $ | 80,00 $ |
| 2 | 1 166,40 $ | 86,40 $ |
| 3 | 1 259,71 $ | 93,31 $ |

Le gain grossit chaque année, parce que **les gains produisent eux-mêmes des gains**. Sur le long terme, l'effet devient énorme :

- 1 000 $ deviennent **6 848 $ en 25 ans** ;
- ces mêmes 1 000 $ deviennent **46 902 $ en 50 ans**.

Doubler la durée multiplie donc le résultat par presque 7, et non par 2. C'est pour ça que **commencer tôt** compte autant.

**Le calcul se fait mois par mois.** Chaque mois, le simulateur :

1. fait grossir le capital d'un petit pourcentage (le rendement annuel converti en rendement mensuel) ;
2. ajoute le versement de 200 $, à la fin du mois.

Il répète ces deux opérations 300 fois, pour les 300 mois de 25 ans.

---

## 3. Onglet « Projection » : le calcul simple

Ici, on suppose que la bourse rapporte **exactement le même pourcentage chaque année**.

| Scénario | Capital final | Dont gains | Pouvoir d'achat réel |
|---|---|---|---|
| Prudent (4 %) | 128 428 $ | 58 428 $ | 78 281 $ |
| Dynamique (8 %) | 250 283 $ | 180 283 $ | 152 555 $ |

### L'inflation et le pouvoir d'achat réel
Avec 2 % d'inflation par an, les prix sont **1,64 fois plus élevés** dans 25 ans. Vos 250 283 $ futurs achèteront donc autant que **152 555 $ d'aujourd'hui** (250 283 ÷ 1,64). C'est ce chiffre qui compte vraiment.

### Les frais (interrupteur « Appliquer frais et impôt »)
Les fonds prélèvent des frais chaque année (le « RFG »). Ils paraissent petits, mais ils se composent eux aussi :

| Frais annuels | Capital final (scénario 8 %) | Perte due aux frais |
|---|---|---|
| 0 % | 250 283 $ | — |
| 0,25 % (un FNB indiciel) | 239 734 $ | −10 549 $ |
| 2 % (un fonds commun cher) | 178 176 $ | **−72 107 $** |

Avec 2 % de frais, vous perdez **plus que tout l'argent que vous avez versé** (70 000 $).

### L'impôt selon le type de compte
Le simulateur calcule l'impôt **comme si vous retiriez tout à la fin**. Les taux ci-dessous sont des exemples, que vous pouvez modifier dans l'application.

| Compte | Ce qui est imposé | Capital après impôt (8 %) |
|---|---|---|
| **CELI** | rien | 250 283 $ |
| **Non enregistré** | une partie des gains : 50 % des gains, taxés à 40 % | 214 226 $ |
| **REER** | tout le retrait, taxé ici à 30 % | 175 198 $ |

⚠️ **Le REER paraît mauvais ici, mais c'est trompeur.** En vrai, l'argent mis dans un REER vous donne un **remboursement d'impôt** l'année où vous le versez. Le simulateur ne compte pas ce remboursement, et c'est indiqué dans l'application.

### La limite de cet onglet
Aucune bourse ne rapporte 8 % pile chaque année. Certaines années, c'est +25 % ; d'autres, −30 %. Les deux onglets suivants prennent en compte ces variations.

---

## 4. Onglet « Backtest historique » : et si on avait commencé dans le passé ?

« Backtest » veut dire **tester dans le passé**. On prend les **vrais rendements de la bourse**, mois par mois, et on rejoue votre plan dessus. Par exemple, avec SPY (les 500 plus grandes entreprises américaines), à partir de janvier 1993.

**Résultat :** environ **320 000 $**, au lieu des 128 000 $ du scénario prudent. Cette période a été excellente pour la bourse américaine.

### Ce qu'il faut regarder
- **La courbe n'est pas lisse.** On voit nettement les krachs de 2000-2002, 2008 et 2020.
- **Le pire drawdown (−50,8 %)** est la plus forte chute entre un sommet et le creux suivant. Concrètement, en 2008-2009, la moitié de la valeur a disparu temporairement. Beaucoup de gens vendent en panique à ce moment-là, ce qui est souvent la pire décision.
- **Deux rendements différents :**
  - **« Marché » (9,76 %/an)** : ce qu'a fait la bourse sur la période.
  - **« Investisseur, TRI » (9,42 %/an)** : ce que **vous** avez réellement gagné. Il est différent, parce que vos 200 $ mensuels ne sont pas tous restés placés aussi longtemps, ni aux mêmes moments.
- **Pas de triche (« sans lookahead »).** À chaque mois, le calcul n'utilise que les rendements déjà connus à ce moment-là, jamais ceux du futur.

### Les fenêtres glissantes
Le résultat dépend énormément de **la date de départ**. Le simulateur rejoue donc votre plan pour **chaque mois de départ possible** (février 1993, mars 1993, etc.) et montre tous les résultats :

- le pire ;
- celui du milieu (la médiane) ;
- le meilleur.

**L'écart entre le pire et le meilleur est uniquement dû à la malchance du calendrier.**

---

## 5. Onglet « Monte-Carlo » : 5 000 futurs imaginaires

Le passé ne se répétera pas à l'identique. Alors l'ordinateur **invente 5 000 futurs possibles**.

- Pour chaque année de chaque futur, il tire un rendement au hasard, comme un dé truqué.
- En moyenne, ce rendement fait 7 %, mais il varie : c'est la **volatilité**, ici 15 %.
- Certaines années tirées sont donc à +30 %, d'autres à −20 %.

Le nom vient du casino de Monte-Carlo, parce que la méthode repose sur le hasard.

### Comment lire les résultats

| Indicateur | Valeur | Signification |
|---|---|---|
| Percentile 10 | 93 801 $ | 1 futur sur 10 finit **en dessous** : c'est le scénario malchanceux. |
| Médiane | 179 672 $ | La moitié des futurs finit au-dessus, l'autre moitié en dessous. |
| Percentile 90 | 355 323 $ | 1 futur sur 10 finit **au-dessus** : c'est le scénario chanceux. |
| Sous le total versé | 2,9 % | Environ 3 futurs sur 100 finissent avec **moins** que les 70 000 $ versés. |

Sur le graphique, **la bande bleue** couvre les 80 % de futurs « du milieu ».

### La surprise importante
Le calcul fixe à 7 % donne **210 883 $**. Pourtant, la médiane du Monte-Carlo, avec 7 % **en moyenne**, ne donne que **179 672 $**. Pourquoi ?

**Parce que les pertes font plus mal que les gains ne font du bien.**

- Perdre 50 % puis gagner 50 % ne ramène pas au point de départ : 100 $ deviennent 50 $, puis 75 $.
- Plus les rendements varient, plus cet effet grignote le résultat.

C'est l'une des leçons les plus importantes de la finance, et le simulateur la montre concrètement.

### La « graine »
La graine est le numéro de départ du hasard. Avec la même graine, on obtient exactement les mêmes 5 000 futurs. Ça permet de **refaire et vérifier** un calcul.

### Les trois façons de tirer le hasard
- **Lognormale** (par défaut) : la plus réaliste des deux formules mathématiques. Elle ne peut jamais perdre plus de 100 %.
- **Normale** : la plus simple, mais elle peut produire des pertes impossibles. Le simulateur les corrige et le signale.
- **Bootstrap historique** : au lieu d'inventer des rendements, on pioche au hasard des morceaux de 12 mois du **vrai passé**, et on les remet bout à bout dans un ordre différent.

---

## 6. Ce que le simulateur ne sait PAS faire (les limites)

1. **Prédire l'avenir.** Personne ne le peut. Ces chiffres sont des ordres de grandeur.
2. **Tenir compte de tout l'impôt.** Le calcul est simplifié, et les vrais taux dépendent de votre revenu. Les références sont l'ARC et Revenu Québec.
3. **Convertir les devises.** SPY est en dollars américains, et le simulateur ne convertit pas en dollars canadiens.
4. **Éviter l'optimisme du passé.** La bourse américaine depuis 1993 a été l'une des meilleures de l'histoire. D'autres pays, comme le Japon après 1990, ont connu 30 ans sans gain. C'est le **biais de survie** : on étudie les marchés qui ont réussi.
5. **Modéliser votre comportement.** Le simulateur suppose que vous ne vendez jamais en panique et que vous n'avez jamais besoin de retirer l'argent plus tôt.

---

## 7. Comment le programme est organisé

```
Vous changez un réglage dans l'application
        │
        ▼
app.py ─────────────── l'affichage : boutons, onglets, graphiques
        │ demande les calculs à…
        ▼
simulateur/
  modele.py       → les intérêts composés mois par mois (le « moteur »)
  fiscalite.py    → l'impôt selon CELI, REER ou non enregistré
  donnees.py      → télécharge les vrais prix de la bourse (Yahoo Finance)
  backtest.py     → rejoue le plan sur le passé
  montecarlo.py   → invente les 5 000 futurs
  graphiques.py   → dessine les courbes
        │
        ▼
tests/ ─────────────── 51 vérifications automatiques
```

L'**affichage** et les **calculs** sont séparés. On peut donc vérifier les calculs sans ouvrir l'application.

Les **tests** sont de petits programmes qui contrôlent que les calculs sont justes. Par exemple :

- 10 000 $ à 4 % pendant 10 ans doivent donner 14 802,44 $ ;
- un CELI ne doit jamais donner moins qu'un compte non enregistré ;
- avec un hasard nul, le Monte-Carlo doit retrouver exactement le calcul simple.

Si quelqu'un modifie le code et casse un calcul, un test le signale aussitôt.

---

## 8. Petit lexique

| Mot | Sens simple |
|---|---|
| **Rendement** | ce que rapporte un placement en un an, en % |
| **Intérêts composés** | gagner des intérêts sur ses intérêts |
| **Inflation** | la hausse des prix, qui réduit ce que l'argent permet d'acheter |
| **RFG** | les frais annuels prélevés par un fonds |
| **CELI** | compte où les gains ne sont jamais imposés |
| **REER** | compte qui réduit l'impôt aujourd'hui, mais où les retraits sont imposés plus tard |
| **ETF / FNB** | un « panier » d'actions qu'on achète en une fois (ex. SPY = 500 entreprises) |
| **Indice** | une mesure de la bourse (ex. S&P 500, TSX) |
| **Volatilité** | à quel point les rendements varient d'une année à l'autre |
| **Drawdown** | une chute entre un sommet et le creux qui suit |
| **Backtest** | tester une stratégie sur des données passées |
| **Monte-Carlo** | simuler beaucoup de futurs au hasard pour voir l'éventail des possibles |
| **Médiane** | la valeur du milieu : la moitié des cas fait mieux, l'autre moitié fait moins bien |
| **Percentile 10** | la valeur sous laquelle tombent 10 % des cas |
| **TRI** | le rendement réellement obtenu par l'investisseur, en tenant compte de ses dates de versement |
