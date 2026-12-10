# Essai « le puits dans le moteur » — préenregistrement

Texte validé par l'auteur le 2026-12-10 à 7 h 10 (« Je valide »), écrit avant tout code de l'essai. Suite de l'essai
des mots-clés de page (échec le 2026-12-10, registre/motscles-pages.json), qui a montré que l'espace « actualité » du
moteur ne compte que ≈ 35 articles par jour, alors que le puits (registre/puits, collecte_rss) en reçoit 3 000 à 4 600.

## Question

Le moteur trouve-t-il plus d'articles utiles quand le puits est cherchable ?

## Versement

- Articles du puits : lien, titre, date (de publication), site, noms propres déjà extraits par la collecte (puits.charger,
  normalisés). Jamais le texte.
- Versés dans une COPIE de l'index et une copie du fichier de vecteurs, faites au moment du banc ; l'index en service
  n'est pas touché (précision de mise en œuvre : plus strict que le simple marquage « genre puits » du texte validé).
  Dans la copie, genre « puits » ; un article déjà présent garde sa ligne.
- Titres du puits non traduits (titre_fr = '') : trop nombreux pour le service de traduction ; cherchables par le sens
  (vecteurs, même modèle) et par leurs mots d'origine.

## Mesure

- Les 60 questions du banc 1 (banc_recherche_hybride.questions()).
- Fenêtre de 14 jours avant le 2026-12-10 (du 2026-11-26 au 2026-12-10), bornée par l'échéance de la question ;
  entièrement couverte par le puits.
- C : recherche hybride actuelle (mots en OU classés BM25 + sens, fusion RRF) sur l'index actuel.
- CP : la même, sur l'index actuel plus le puits.
- Même juge à l'aveugle, même consigne que le banc 1, sur l'union mélangée des 5 premiers de C et de CP
  (~60 appels, moins de 1 $).

## Critères (tous les trois)

1. Précision@5(CP) − précision@5(C) ≥ 5 points, borne basse de l'intervalle à 95 % (rééchantillonnage apparié des
   questions) > 0.
2. Au moins 5 questions sans aucun article utile dans les 5 premiers de C en gagnent au moins un avec CP.
3. Au plus 2 questions perdent leur article utile.

Si les trois tiennent : le puits entre dans l'espace « actualité » en service et il est versé chaque nuit (travail
séparé). Sinon : les copies sont effacées, rien ne change.

Confirmation : le banc 2 du 2026-12-21 (preenregistrements/recherche-hybride-2.md) rapportera aussi CP contre C, sans
critère.

## Un seul passage

Résultat : registre/puits-moteur.json, enregistré tel quel.

## Limites déclarées

- Mêmes questions que le banc 1 : déjà jugées, mais jamais avec le puits.
- Fenêtre de 14 jours, plus courte que celle du banc 1 (60 jours), imposée par l'âge du puits.
- Le juge est plus sévère que l'auteur (23 accords sur 30).
- Une partie des questions peut n'avoir rien d'utile dans ces 14 jours, quelle que soit la version.
