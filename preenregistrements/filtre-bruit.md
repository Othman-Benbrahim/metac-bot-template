# Filtre anti-bruit de l'index (préenregistrement, 2026-12-03, 8 h 10)

Demande de l'auteur (7 h 52) : retirer du registre les titres sans rapport, de près ou de loin, avec nos thèmes, par
une liste de termes d'exclusion ; (7 h 56) s'assurer que le répertoire est propre avant de comparer notre index à
Keenable. Écrit avant tout calcul de modèle et avant le jugement de l'échantillon.

## Outils (`filtre_bruit.py`)
- **L (liste de l'auteur)** : termes d'exclusion sans ambiguïté (horoscope, recette, code promo, bons plans, mots
  croisés, loterie, tapis rouge, maquillage, « où regarder »…), mot entier. Exclus volontairement : les mots à double
  sens (« Gemini », « Kings », « Mercury »), qui retireraient aussi des articles utiles. Constat avant la mesure : la
  liste touche 814 titres de l'index brut (0,7 %), 2 sur les 300 de l'échantillon ; précise mais étroite.
- **M (modèle)** : 12 phrases décrivent le hors-sujet (célébrités, divertissement, mode de vie, jeux et loterie,
  faits divers locaux sans portée, comptes rendus de matchs mineurs), en français et en anglais. Un titre est écarté
  s'il est plus proche du hors-sujet que de tous les 18 domaines (descriptions v2). Aucun seuil réglé.
- **L+M** : écarté par l'un ou l'autre.
Le sport de haut niveau, la culture (prix, box-office) et les entreprises restent des thèmes (Metaculus en pose).

## Mesure
300 titres tirés au hasard dans l'index nettoyé (graine 20261218), aucun déjà jugé. Un contrôleur indépendant dit,
pour chacun, s'il pourrait servir, **même de loin**, à une question de prévision sur l'actualité (consigne indulgente :
dans le doute, utile). Il juge avant que le modèle tourne et ne voit aucune décision.

## Critère (pour chaque outil)
**Bruit retiré ≥ 50 % et titres utiles retirés ≤ 3 %.** Le second compte le plus : un filtre qui jette de bons
articles fait plus de mal que le bruit. Rapporté aussi : propreté de l'index avant et après (part des titres utiles
parmi ceux gardés). L'outil qui passe (le meilleur s'il y en a plusieurs) est appliqué à tout l'index avant la
comparaison avec Keenable. Un seul passage.
Conflit d'intérêts : liste, descriptions et contrôleur viennent d'un modèle d'Anthropic ; le petit modèle, non.
