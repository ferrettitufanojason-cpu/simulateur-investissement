# Guide pas à pas (Windows)

Ce guide reprend toutes les commandes dans l'ordre. Ouvrez **PowerShell** (menu Démarrer, tapez « PowerShell »), puis copiez les commandes une par une.

Python 3.12 et toutes les dépendances sont déjà installés dans le dossier `.venv` du projet. Il n'y a rien à réinstaller.

---

## 1. Aller dans le dossier du projet

À faire à chaque nouvelle fenêtre PowerShell :

```powershell
cd "C:\Users\ferre\Documents\simulateur-investissement"
```

## 2. Lancer l'application

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

- Le navigateur s'ouvre sur http://localhost:8501. Sinon, copiez cette adresse dans le navigateur.
- Pour **arrêter** l'application, revenez dans PowerShell et appuyez sur `Ctrl + C`.
- Si vous modifiez un fichier dans `simulateur/`, arrêtez l'application (`Ctrl + C`) et relancez-la.

## 3. Lancer les tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Le résultat attendu est `51 passed`. Si un test échoue, le nom du test indique ce qui ne va plus.

## 4. Régénérer les images du README

À faire seulement si vous modifiez les graphiques :

```powershell
.\.venv\Scripts\python.exe outils\generer_captures.py
```

## 5. Enregistrer vos modifications (git)

```powershell
git status
```

```powershell
git add -A
```

```powershell
git commit -m "Décrivez ici ce que vous avez changé"
```

```powershell
git log --oneline
```

## 6. Publier sur GitHub (pour vos candidatures)

1. Sur https://github.com/new, créez un dépôt vide nommé `simulateur-investissement`. Ne cochez **pas** « Add a README » : le projet en a déjà un.
2. Dans PowerShell, remplacez `VOTRE-NOM` par votre identifiant GitHub :

```powershell
git remote add origin https://github.com/VOTRE-NOM/simulateur-investissement.git
```

```powershell
git push -u origin main
```

Le dépôt affichera directement le README avec les captures.

## 7. Mettre l'application en ligne (facultatif)

Sur https://share.streamlit.io (gratuit), connectez votre compte GitHub, choisissez le dépôt et le fichier `app.py`, puis cliquez sur « Deploy ». Vous obtenez un lien à mettre dans un CV ou une lettre.

---

## Où trouver quoi

| Je veux… | Fichier |
|---|---|
| comprendre les formules et les limites | `METHODOLOGIE.md` |
| changer l'interface | `app.py` |
| changer un calcul | `simulateur/modele.py`, `fiscalite.py`, `backtest.py` ou `montecarlo.py` |
| ajouter un indice au backtest | dictionnaire `INDICES` dans `simulateur/donnees.py` |
| ajouter un test | dossier `tests/` |

## Si quelque chose ne marche pas

| Problème | Solution |
|---|---|
| `streamlit` ou `pytest` « n'est pas reconnu » | Utilisez la commande complète `.\.venv\Scripts\python.exe -m …` comme ci-dessus. |
| « Données indisponibles » dans le backtest | Vérifiez votre connexion internet. Après un premier téléchargement réussi, le cache `data/` prend le relais hors ligne. |
| Le port 8501 est déjà utilisé | L'application tourne déjà dans une autre fenêtre : fermez-la, ou ajoutez `--server.port 8502` à la commande. |
